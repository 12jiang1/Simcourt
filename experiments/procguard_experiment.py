"""Offline ProcGuard experiment over existing SimCourt transcripts."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from simcourt_guard import SimCourtGuard, load_transcript  # noqa: E402


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _case_id(path: Path) -> Optional[str]:
    match = re.search(r"case_(\d+)", path.stem)
    return match.group(1) if match else None


def _case_material(case_root: Path, transcript: Path) -> Any:
    cid = _case_id(transcript)
    if cid is None:
        return None
    path = case_root / cid / "data_anonymized.json"
    if path.exists():
        return _load_json(path)
    return None


def _write_summary(output_path: Path, reports: List[Dict[str, Any]]) -> None:
    scores = [item["report"]["score"] for item in reports]
    category_counts: Counter[str] = Counter()
    severity_counts: Counter[str] = Counter()
    trace_counts: Counter[str] = Counter()
    for item in reports:
        for finding in item["report"]["findings"]:
            category_counts[finding["category"]] += 1
            severity_counts[finding["severity"]] += 1
        trace_counts.update(item["report"].get("trace_summary", {}))

    lines = [
        "# ProcGuard Offline Audit Summary",
        "",
        f"- Files audited: {len(reports)}",
        f"- Average score: {mean(scores):.2f}" if scores else "- Average score: NA",
        f"- Min score: {min(scores):.2f}" if scores else "- Min score: NA",
        f"- Max score: {max(scores):.2f}" if scores else "- Max score: NA",
        "",
        "## Findings by Category",
        "",
    ]
    for category, count in category_counts.most_common():
        lines.append(f"- {category}: {count}")
    lines.extend(["", "## Findings by Severity", ""])
    for severity, count in severity_counts.most_common():
        lines.append(f"- {severity}: {count}")
    lines.extend(["", "## Proof Trace Summary", ""])
    for key, count in trace_counts.most_common():
        lines.append(f"- {key}: {count}")
    lines.extend(["", "## Lowest-Scored Cases", ""])
    for item in sorted(reports, key=lambda x: x["report"]["score"])[:10]:
        lines.append(f"- {item['transcript']}: {item['report']['score']}")

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(args: argparse.Namespace) -> None:
    transcript_dir = Path(args.transcript_dir)
    case_root = Path(args.case_root)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    guard = SimCourtGuard(args.law_path)
    reports: List[Dict[str, Any]] = []
    transcripts = sorted(transcript_dir.glob(args.pattern))
    if args.limit:
        transcripts = transcripts[: args.limit]

    for transcript in transcripts:
        record = load_transcript(transcript)
        material = _case_material(case_root, transcript)
        report = guard.audit_record(record, case_material=material)
        brief = guard.build_verified_brief(record, case_material=material) if args.write_briefs else ""
        reports.append(
            {
                "transcript": str(transcript),
                "case_id": _case_id(transcript),
                "has_case_material": material is not None,
                "report": report.to_dict(),
                "verified_brief": brief,
            }
        )

    report_path = output_dir / "procguard_report.json"
    report_path.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_summary(output_dir / "procguard_summary.md", reports)
    print(f"Wrote {report_path}")
    print(f"Wrote {output_dir / 'procguard_summary.md'}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run ProcGuard audit on existing transcripts.")
    parser.add_argument(
        "--transcript_dir",
        default="experiments/process_evaluation/Trials/SimCourt",
        help="Directory containing transcript files.",
    )
    parser.add_argument("--pattern", default="case_*.json", help="Glob pattern for transcripts.")
    parser.add_argument(
        "--case_root",
        default="data/data_process_evaluation",
        help="Directory containing per-case data_anonymized.json files.",
    )
    parser.add_argument("--law_path", default="resource/law.json", help="Path to law.json.")
    parser.add_argument("--output_dir", default="experiments/procguard", help="Where to write reports.")
    parser.add_argument("--limit", type=int, default=0, help="Optional maximum number of files.")
    parser.add_argument("--write_briefs", action="store_true", help="Include verified judgment briefs in JSON.")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
