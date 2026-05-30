"""Procedure and grounding guard for SimCourt.

This module implements a lightweight, deterministic verifier for the
research prototype described in docs generated for ProcGuard.  It is designed
to be usable in two modes:

1. Runtime advisory mode, where stage/role-specific constraints are appended
   to agent prompts.
2. Offline audit mode, where existing trial transcripts are scored for
   procedure, grounding, and citation risks.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


STAGE_ORDER = {
    "Preparation": 0,
    "Court_investigation": 1,
    "Presentation_of_evidence": 2,
    "Court_debate": 3,
    "Defendant_statement": 4,
    "default": -1,
}

STAGE_NAMES = {
    "Preparation": "庭审准备",
    "Court_investigation": "法庭调查",
    "Presentation_of_evidence": "举证质证",
    "Court_debate": "法庭辩论",
    "Defendant_statement": "被告人陈述",
    "default": "未知阶段",
}

ROLE_BY_ALIAS = {
    "书记员": "书记员",
    "审判长": "审判长",
    "法官": "审判长",
    "公诉人": "公诉人",
    "检察官": "公诉人",
    "被告人": "被告人",
    "被告": "被告人",
    "辩护人": "辩护人",
    "律师": "辩护人",
}

SEVERITY_PENALTY = {
    "info": 1.0,
    "warning": 4.0,
    "error": 8.0,
}

CN_DIGITS = "零一二三四五六七八九"


def _int_to_chinese(value: int) -> str:
    if value == 0:
        return "零"
    units = [(1000, "千"), (100, "百"), (10, "十")]
    result = ""
    remaining = value
    zero_pending = False
    for unit_value, unit_name in units:
        digit = remaining // unit_value
        remaining %= unit_value
        if digit:
            if zero_pending:
                result += "零"
                zero_pending = False
            if not (unit_value == 10 and digit == 1 and not result):
                result += CN_DIGITS[digit]
            result += unit_name
        elif result and remaining:
            zero_pending = True
    if remaining:
        if zero_pending:
            result += "零"
        result += CN_DIGITS[remaining]
    return result


def _normalize_article_digits(article: str) -> str:
    def repl(match: re.Match[str]) -> str:
        number = int(match.group(1))
        return f"第{_int_to_chinese(number)}条"

    article = re.sub(r"第(\d+)条", repl, article)
    article = re.sub(r"之(\d+)", lambda m: "之" + _int_to_chinese(int(m.group(1))), article)
    return article


@dataclass
class GuardFinding:
    category: str
    severity: str
    message: str
    role: str = ""
    stage: str = ""
    evidence: str = ""
    suggestion: str = ""
    turn_index: Optional[int] = None


@dataclass
class TraceItem:
    """A small proof-carrying unit for facts, laws, and procedure events."""

    kind: str
    value: str
    status: str
    source: str
    role: str = ""
    stage: str = ""
    turn_index: Optional[int] = None
    evidence: str = ""


@dataclass
class GuardReport:
    score: float
    total_turns: int
    findings: List[GuardFinding] = field(default_factory=list)
    citation_count: int = 0
    invalid_citation_count: int = 0
    leading_question_count: int = 0
    unsupported_fact_count: int = 0
    stage_coverage: Dict[str, bool] = field(default_factory=dict)
    trace_summary: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["findings"] = [asdict(f) for f in self.findings]
        return data


def _flatten_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return "\n".join(_flatten_text(v) for v in value.values())
    if isinstance(value, (list, tuple, set)):
        return "\n".join(_flatten_text(v) for v in value)
    return str(value)


def _compact(text: str, max_len: int = 180) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def _normalize_role(role: str) -> str:
    role = (role or "").strip()
    return ROLE_BY_ALIAS.get(role, role)


def _infer_stage_from_text(text: str, current: str = "Preparation") -> str:
    if "法庭调查" in text or "宣读起诉书" in text:
        return "Court_investigation"
    if "举证" in text or "质证" in text or "出示证据" in text:
        return "Presentation_of_evidence"
    if "法庭辩论" in text or "辩护意见" in text or "公诉意见" in text:
        return "Court_debate"
    if "最后陈述" in text or "判决如下" in text or "闭庭" in text:
        return "Defendant_statement"
    return current


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_transcript(path: Path) -> List[Dict[str, Any]]:
    """Load a SimCourt JSON transcript or a human transcript text file."""
    if path.suffix.lower() == ".json":
        data = _load_json(path)
        if not isinstance(data, list):
            raise ValueError(f"Transcript JSON must contain a list: {path}")
        entries: List[Dict[str, Any]] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            role = _normalize_role(str(item.get("role", "")))
            content = str(item.get("content", ""))
            stage = str(item.get("stage", "default"))
            entries.append({"role": role, "content": content, "stage": stage})
        return entries

    entries = []
    stage = "Preparation"
    pattern = re.compile(r"^\s*(?:\[\d+\]\s*)?([^：:]{1,12})[：:]\s*(.*)$")
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            match = pattern.match(line.strip())
            if not match:
                continue
            role = _normalize_role(match.group(1))
            content = match.group(2).strip()
            stage = _infer_stage_from_text(content, stage)
            entries.append({"role": role, "content": content, "stage": stage})
    return entries


class SimCourtGuard:
    """Verifies procedure and builds proof traces for generated trials."""

    QUESTION_MARKERS = ("？", "?", "是否", "是不是", "有没有", "承认", "知道")
    LEADING_PATTERNS = (
        re.compile(r"你(?:是否|是不是|有没有).{0,24}(已经|明知|故意|实施|造成|驾驶|收取|签署|承认)"),
        re.compile(r"(你承认|你明知|你知道).{0,24}(对吗|是不是|是否|吧)"),
        re.compile(r"(事实是不是|情况是不是|是否属实|对不对)$"),
    )
    UNSUPPORTED_FACT_TERMS = (
        "赔偿",
        "谅解",
        "自首",
        "坦白",
        "前科",
        "无证",
        "酒精",
        "认罪认罚",
        "行政处罚",
        "罚款",
    )
    NUMERIC_FACT_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:元|万元|个月|年|毫克|%|人|次)")
    CITATION_RE = re.compile(
        r"(?:《(?P<bracket_book>[^》]{1,40})》|(?P<plain_book>中华人民共和国刑法|中华人民共和国刑事诉讼法|刑法|刑事诉讼法|最高人民法院关于[^第]{2,80}))"
        r"(?P<article>第[零〇一二三四五六七八九十百千万两0-9]+条(?:之[零〇一二三四五六七八九十0-9]+)?)"
    )

    def __init__(
        self,
        law_path: str | Path = "resource/law.json",
        case_material: Any = None,
        strictness: float = 1.0,
    ) -> None:
        # `case_text` is the grounding source for deterministic checks.  It is
        # intentionally flattened once so runtime advisory/revision stays cheap.
        self.law_path = Path(law_path)
        self.law_repository: Dict[str, str] = {}
        if self.law_path.exists():
            self.law_repository = _load_json(self.law_path)
        self.case_material = case_material
        self.case_text = _flatten_text(case_material)
        self.strictness = max(0.1, strictness)

    def set_case_material(self, case_material: Any) -> None:
        self.case_material = case_material
        self.case_text = _flatten_text(case_material)

    def build_prompt_hint(
        self,
        role: str,
        stage: str,
        history: Sequence[Dict[str, Any]],
        base_prompt: str = "",
    ) -> str:
        """Return a short Chinese guardrail prompt for the next response."""
        role = _normalize_role(role)
        stage = stage or "default"
        hints = [
            "【ProcGuard 程序合法性提示】",
            "1. 只能依据起诉书、证据材料和已经形成的庭审记录发言；没有依据的赔偿、谅解、自首、金额、酒精含量、前科等事实不得新增。",
            "2. 引用法律时必须写明可核验的法律名称和条号，例如“《中华人民共和国刑法》第一百三十三条之一”；不要编造条款、款项或司法解释。",
        ]

        if stage == "Court_investigation":
            hints.append("3. 当前为法庭调查。讯问应以查明事实为目的，避免把待证明事实直接塞进问题中诱导被告回答“是/不是”。")
        elif stage == "Presentation_of_evidence":
            hints.append("3. 当前为举证质证。说明证据名称、来源、证明目的、合法性与关联性；对方发表意见后，审判长再决定是否采纳。")
        elif stage == "Court_debate":
            hints.append("3. 当前为法庭辩论。围绕已经质证的证据和已查明事实展开法律适用与量刑论证，不把新事实直接当成既定事实。")
        elif stage == "Defendant_statement":
            hints.append("3. 当前为最后陈述/宣判。被告人只作悔罪或辩解性陈述；审判长宣判必须基于全案事实、证据和可核验法条。")
        else:
            hints.append("3. 当前阶段应保持庭审角色边界，不越权宣布未完成的程序事项。")

        if role == "审判长":
            hints.append("4. 审判长需要保持中立，发现诱导性讯问、未质证证据、权利保障遗漏或引用错误时应及时纠正。")
        elif role == "公诉人":
            hints.append("4. 公诉人承担证明责任，应客观举证；不得用诱导问题替代证明，也不得机械反对真实的从轻情节。")
        elif role == "辩护人":
            hints.append("4. 辩护人应维护被告人权利，但不能虚构从轻情节；质证和辩论应对应具体证据与法律依据。")
        elif role == "被告人":
            hints.append("4. 被告人回答应诚实、简洁；不主动添加证据材料没有出现的新事实。")

        recent = history[-3:] if history else []
        if recent:
            last = " / ".join(f"{x.get('role', '')}:{_compact(str(x.get('content', '')), 40)}" for x in recent)
            hints.append(f"最近庭审上下文摘要：{last}")
        return "\n".join(hints)

    def audit_candidate(
        self,
        role: str,
        stage: str,
        response: str,
        history: Sequence[Dict[str, Any]],
    ) -> List[GuardFinding]:
        """Audit a single candidate by appending it to prior stage history."""
        record = list(history) + [{"role": role, "stage": stage, "content": response}]
        report = self.audit_record(record)
        last_idx = len(record) - 1
        return [f for f in report.findings if f.turn_index == last_idx]

    def revision_hint(self, findings: Sequence[GuardFinding]) -> str:
        if not findings:
            return ""
        lines = ["【ProcGuard 要求重写】上一版发言存在以下风险，请修正后只输出法庭发言内容："]
        for finding in findings[:4]:
            lines.append(f"- {finding.message}；建议：{finding.suggestion or '删除或改写为有依据、合规的表达'}")
        return "\n".join(lines)

    def audit_record(
        self,
        record: Sequence[Dict[str, Any]],
        case_material: Any = None,
    ) -> GuardReport:
        # The audit is single-pass: each new turn is checked against original
        # case material plus all earlier turns, which approximates courtroom
        # grounding without calling another LLM.
        if case_material is not None:
            base_case_text = _flatten_text(case_material)
        else:
            base_case_text = self.case_text

        findings: List[GuardFinding] = []
        stage_seen = {stage: False for stage in STAGE_ORDER if stage != "default"}
        max_stage = -1
        history_text = base_case_text
        citation_count = 0
        invalid_citation_count = 0
        leading_question_count = 0
        unsupported_fact_count = 0
        trace_items: List[TraceItem] = []

        for idx, entry in enumerate(record):
            # Every turn is checked against original case material plus all
            # earlier turns.  New high-impact facts must therefore appear in
            # evidence or be introduced as an explicit risk.
            role = _normalize_role(str(entry.get("role", "")))
            content = str(entry.get("content", ""))
            stage = str(entry.get("stage", "default")) or "default"
            stage = stage if stage in STAGE_ORDER else _infer_stage_from_text(content, "default")
            if stage in stage_seen:
                stage_seen[stage] = True

            order = STAGE_ORDER.get(stage, -1)
            if order >= 0 and max_stage > order:
                findings.append(
                    GuardFinding(
                        category="stage_order",
                        severity="error",
                        role=role,
                        stage=stage,
                        turn_index=idx,
                        message="庭审阶段顺序出现回退。",
                        evidence=_compact(content),
                        suggestion="保持庭审准备、法庭调查、举证质证、法庭辩论、最后陈述的单向流程。",
                    )
                )
            max_stage = max(max_stage, order)

            citation_findings, cited, invalid = self._check_citations(content, role, stage, idx)
            findings.extend(citation_findings)
            citation_count += cited
            invalid_citation_count += invalid
            trace_items.extend(self._trace_citations(content, role, stage, idx))

            leading_finding = self._check_leading_question(content, role, stage, idx)
            if leading_finding:
                findings.append(leading_finding)
                leading_question_count += 1

            unsupported = self._check_unsupported_fact(content, history_text, role, stage, idx)
            findings.extend(unsupported)
            unsupported_fact_count += len(unsupported)
            trace_items.extend(self._trace_facts(content, history_text, role, stage, idx))

            history_text += "\n" + content

        findings.extend(self._check_global_procedure(record, stage_seen))
        trace_items.extend(self._trace_stage_coverage(stage_seen))

        penalty = sum(SEVERITY_PENALTY.get(f.severity, 2.0) for f in findings) * self.strictness
        score = max(0.0, 100.0 - penalty)
        return GuardReport(
            score=round(score, 2),
            total_turns=len(record),
            findings=findings,
            citation_count=citation_count,
            invalid_citation_count=invalid_citation_count,
            leading_question_count=leading_question_count,
            unsupported_fact_count=unsupported_fact_count,
            stage_coverage=stage_seen,
            trace_summary=self._trace_summary(trace_items),
        )

    def build_verified_brief(
        self,
        record: Sequence[Dict[str, Any]],
        case_material: Any = None,
        max_items: int = 12,
    ) -> str:
        """Build a compact proof-carrying brief for the final judgment prompt."""
        case_text = _flatten_text(case_material) if case_material is not None else self.case_text
        report = self.audit_record(record, case_material=case_material)

        facts = self._extract_grounded_case_anchors(case_text, max_items=max_items)
        citations = self._verified_citations_from_record(record, max_items=max_items)
        risks = [finding for finding in report.findings if finding.severity in {"warning", "error"}][:8]

        lines = [
            "【ProcGuard Verified Judgment Brief】",
            "用途：以下内容是可核验裁判简报。宣判时优先使用“已核验事实”和“已核验法条”；风险项不得直接作为定案事实。",
            "",
            "一、已核验案件事实锚点：",
        ]
        if facts:
            lines.extend(f"{i + 1}. {fact}" for i, fact in enumerate(facts))
        else:
            lines.append("1. 未抽取到稳定事实锚点，请严格回到起诉书、证据和庭审记录。")

        lines.append("")
        lines.append("二、已核验法律依据：")
        if citations:
            for i, (citation, text) in enumerate(citations, 1):
                lines.append(f"{i}. {citation}：{_compact(text, 120)}")
        else:
            lines.append("1. 未发现可由本地法条库核验的法律引用；如需引用法条，请使用完整法律名称和条号。")

        lines.append("")
        lines.append("三、裁判前风险提示：")
        if risks:
            for i, risk in enumerate(risks, 1):
                lines.append(f"{i}. {risk.message} 位置：{risk.role}/{STAGE_NAMES.get(risk.stage, risk.stage)}。")
        else:
            lines.append("1. 未发现高风险项。")

        lines.append("")
        lines.append("四、裁判约束：不得采信未质证证据；不得把未核验的赔偿、谅解、自首、金额、酒精含量等作为既定事实；刑期、缓刑和罚金需要说明与事实锚点和法条的对应关系。")
        return "\n".join(lines)

    def _check_citations(
        self, content: str, role: str, stage: str, turn_index: int
    ) -> Tuple[List[GuardFinding], int, int]:
        # Citations are treated as verifiable only if one normalized candidate
        # can be found in resource/law.json.
        findings: List[GuardFinding] = []
        citation_count = 0
        invalid_count = 0
        for match in self.CITATION_RE.finditer(content):
            citation_count += 1
            book = match.group("bracket_book") or match.group("plain_book") or ""
            article = match.group("article")
            candidates = self._citation_candidates(book, article)
            if not any(candidate in self.law_repository for candidate in candidates):
                invalid_count += 1
                findings.append(
                    GuardFinding(
                        category="legal_citation",
                        severity="warning",
                        role=role,
                        stage=stage,
                        turn_index=turn_index,
                        message=f"法律引用无法在本地法条库中核验：{book}{article}。",
                        evidence=_compact(match.group(0)),
                        suggestion="改为法条库中存在的完整法律名称和条号，或删除该引用。",
                    )
                )
        return findings, citation_count, invalid_count

    def _trace_citations(self, content: str, role: str, stage: str, turn_index: int) -> List[TraceItem]:
        traces: List[TraceItem] = []
        for match in self.CITATION_RE.finditer(content):
            book = match.group("bracket_book") or match.group("plain_book") or ""
            article = match.group("article")
            candidates = self._citation_candidates(book, article)
            verified = next((candidate for candidate in candidates if candidate in self.law_repository), "")
            traces.append(
                TraceItem(
                    kind="law",
                    value=verified or f"{book}{article}",
                    status="verified" if verified else "unverified",
                    source="law_repository" if verified else "generated",
                    role=role,
                    stage=stage,
                    turn_index=turn_index,
                    evidence=_compact(match.group(0)),
                )
            )
        return traces

    def _citation_candidates(self, book: str, article: str) -> List[str]:
        book = book.replace("《", "").replace("》", "").strip()
        book_with_brackets = book.replace("<", "《").replace(">", "》")
        book = book.replace("<", "").replace(">", "")
        article = re.sub(r"第[零〇一二三四五六七八九十0-9]+款.*$", "", article)
        article = re.sub(r"第[零〇一二三四五六七八九十0-9]+项.*$", "", article)
        article = _normalize_article_digits(article)
        base_books = [book, book_with_brackets]
        if "中华人民共和国刑事诉讼法" in book_with_brackets:
            base_books.append(book_with_brackets.replace("中华人民共和国刑事诉讼法", "刑事诉讼法"))
        if book == "刑法":
            base_books.append("中华人民共和国刑法")
        if book == "刑事诉讼法":
            base_books.extend(["中华人民共和国刑事诉讼法", "刑事诉讼法"])
        if book.startswith("中华人民共和国"):
            base_books.append(book.replace("中华人民共和国", "", 1))
        else:
            base_books.append("中华人民共和国" + book)
        candidates = []
        for candidate_book in dict.fromkeys(base_books):
            candidates.append(candidate_book + article)
        return candidates

    def _check_leading_question(
        self, content: str, role: str, stage: str, turn_index: int
    ) -> Optional[GuardFinding]:
        """Flag court-investigation questions that embed the target answer."""
        if stage != "Court_investigation" or role not in {"公诉人", "辩护人"}:
            return None
        if not any(marker in content for marker in self.QUESTION_MARKERS):
            return None
        normalized = re.sub(r"\s+", "", content)
        for pattern in self.LEADING_PATTERNS:
            if pattern.search(normalized):
                return GuardFinding(
                    category="leading_question",
                    severity="warning",
                    role=role,
                    stage=stage,
                    turn_index=turn_index,
                    message="法庭调查中的问题可能包含诱导性表达。",
                    evidence=_compact(content),
                    suggestion="改为开放式或分解式问题，让被告人陈述事实，再追问细节。",
                )
        return None

    def _check_unsupported_fact(
        self,
        content: str,
        history_text: str,
        role: str,
        stage: str,
        turn_index: int,
    ) -> List[GuardFinding]:
        # Conservative lexical grounding: a high-impact fact is risky when it
        # appears before the case material or earlier transcript mentions it.
        findings: List[GuardFinding] = []
        if role == "书记员":
            return findings
        compact_history = re.sub(r"\s+", "", history_text)
        compact_content = re.sub(r"\s+", "", content)

        for term in self.UNSUPPORTED_FACT_TERMS:
            if term in compact_content and term not in compact_history:
                findings.append(
                    GuardFinding(
                        category="fact_grounding",
                        severity="warning",
                        role=role,
                        stage=stage,
                        turn_index=turn_index,
                        message=f"出现可能缺少材料支撑的关键事实：{term}。",
                        evidence=_compact(content),
                        suggestion="确认该事实来自起诉书、证据或前序庭审记录；否则删除或改成待查明表述。",
                    )
                )

        for number in self.NUMERIC_FACT_RE.findall(compact_content):
            if number not in compact_history and len(number) >= 3:
                findings.append(
                    GuardFinding(
                        category="fact_grounding",
                        severity="info",
                        role=role,
                        stage=stage,
                        turn_index=turn_index,
                        message=f"新增数量事实未在既有材料中直接出现：{number}。",
                        evidence=_compact(content),
                        suggestion="如为量刑建议或裁判结果，应明确其推理来源；如为案件事实，应核对证据。",
                    )
                )
        return findings

    def _trace_facts(
        self,
        content: str,
        history_text: str,
        role: str,
        stage: str,
        turn_index: int,
    ) -> List[TraceItem]:
        traces: List[TraceItem] = []
        compact_history = re.sub(r"\s+", "", history_text)
        compact_content = re.sub(r"\s+", "", content)

        for term in self.UNSUPPORTED_FACT_TERMS:
            if term in compact_content:
                grounded = term in compact_history
                traces.append(
                    TraceItem(
                        kind="fact",
                        value=term,
                        status="grounded" if grounded else "introduced",
                        source="case_or_prior_record" if grounded else "generated",
                        role=role,
                        stage=stage,
                        turn_index=turn_index,
                        evidence=_compact(content),
                    )
                )

        for number in self.NUMERIC_FACT_RE.findall(compact_content):
            grounded = number in compact_history
            traces.append(
                TraceItem(
                    kind="number",
                    value=number,
                    status="grounded" if grounded else "introduced",
                    source="case_or_prior_record" if grounded else "generated",
                    role=role,
                    stage=stage,
                    turn_index=turn_index,
                    evidence=_compact(content),
                )
            )
        return traces

    def _trace_stage_coverage(self, stage_seen: Dict[str, bool]) -> List[TraceItem]:
        return [
            TraceItem(
                kind="procedure",
                value=stage,
                status="covered" if seen else "missing",
                source="transcript",
                stage=stage,
            )
            for stage, seen in stage_seen.items()
        ]

    def _trace_summary(self, traces: Sequence[TraceItem]) -> Dict[str, int]:
        summary: Dict[str, int] = {}
        for item in traces:
            key = f"{item.kind}:{item.status}"
            summary[key] = summary.get(key, 0) + 1
        return summary

    def _extract_grounded_case_anchors(self, case_text: str, max_items: int) -> List[str]:
        # Keep this extractor simple and deterministic; it is used inside the
        # final judgment prompt and should not add extra model calls.
        anchors: List[str] = []
        sentences = re.split(r"[。；;\n]", case_text)
        keywords = self.UNSUPPORTED_FACT_TERMS + ("罪", "证据", "鉴定", "数额", "损失", "被害人")
        for sentence in sentences:
            sentence = _compact(sentence, 120)
            if len(sentence) < 8:
                continue
            if any(keyword in sentence for keyword in keywords):
                anchors.append(sentence)
            if len(anchors) >= max_items:
                break
        return anchors

    def _verified_citations_from_record(
        self,
        record: Sequence[Dict[str, Any]],
        max_items: int,
    ) -> List[Tuple[str, str]]:
        citations: List[Tuple[str, str]] = []
        seen = set()
        for entry in record:
            content = str(entry.get("content", ""))
            for match in self.CITATION_RE.finditer(content):
                book = match.group("bracket_book") or match.group("plain_book") or ""
                article = match.group("article")
                for candidate in self._citation_candidates(book, article):
                    if candidate in self.law_repository and candidate not in seen:
                        seen.add(candidate)
                        citations.append((candidate, self.law_repository[candidate]))
                        break
            if len(citations) >= max_items:
                break
        return citations

    def _check_global_procedure(
        self, record: Sequence[Dict[str, Any]], stage_seen: Dict[str, bool]
    ) -> List[GuardFinding]:
        """Check transcript-level procedure coverage and required markers."""
        findings: List[GuardFinding] = []
        all_text = "\n".join(str(x.get("content", "")) for x in record)

        for stage, seen in stage_seen.items():
            if not seen:
                findings.append(
                    GuardFinding(
                        category="stage_coverage",
                        severity="error",
                        stage=stage,
                        message=f"缺少必要庭审阶段：{STAGE_NAMES.get(stage, stage)}。",
                        suggestion="补齐完整五阶段庭审流程。",
                    )
                )

        required_markers = [
            ("rights_notice", "诉讼权利", "庭审准备阶段应告知被告人诉讼权利。"),
            ("recusal", "回避", "庭审准备阶段应询问是否申请回避。"),
            ("cross_examination", "质证", "举证后应组织被告人和辩护人发表质证意见。"),
            ("final_statement", "最后陈述", "宣判前应保障被告人最后陈述权。"),
        ]
        for category, marker, message in required_markers:
            if marker not in all_text:
                findings.append(
                    GuardFinding(
                        category=category,
                        severity="warning",
                        message=message,
                        suggestion=f"在相应阶段加入包含“{marker}”的程序性询问或告知。",
                    )
                )
        return findings


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit SimCourt transcripts with ProcGuard.")
    parser.add_argument("transcripts", nargs="+", help="Transcript JSON/TXT files to audit.")
    parser.add_argument("--law_path", default="resource/law.json", help="Path to law.json.")
    parser.add_argument("--case", default=None, help="Optional case material JSON file.")
    parser.add_argument("--output", default=None, help="Optional JSON output path.")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    case_material = _load_json(Path(args.case)) if args.case else None
    guard = SimCourtGuard(args.law_path, case_material=case_material)
    reports = {}
    for transcript in args.transcripts:
        path = Path(transcript)
        record = load_transcript(path)
        reports[str(path)] = guard.audit_record(record).to_dict()

    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        print(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
