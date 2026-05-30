"""Aggregate existing SimCourt evaluation artifacts.

This script is intentionally offline and dependency-free.  It recomputes
judgment-prediction metrics from stored JSON outputs, aggregates process
preference statistics, and summarizes ProcGuard audit reports.  The goal is
to make paper/report numbers reproducible without re-calling any LLM API.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean
from typing import Any, Dict, Iterable, List, Optional, Tuple


Prediction = Dict[str, Any]
GroundTruth = Dict[int, Dict[str, Any]]


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def as_float(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        value = value.strip()
        try:
            return float(value)
        except ValueError:
            return None
    return None


def values_equal(left: Any, right: Any) -> bool:
    left_num = as_float(left)
    right_num = as_float(right)
    if left_num is not None and right_num is not None:
        return abs(left_num - right_num) < 1e-9
    return str(left).strip() == str(right).strip()


def collect_ground_truth(root: Path) -> GroundTruth:
    data_root = root / "data" / "data_judgment_prediction"
    gold: GroundTruth = {}
    for path in sorted(data_root.glob("*/data_anonymized.json")):
        try:
            case_id = int(path.parent.name)
        except ValueError:
            continue
        item = load_json(path)
        gold[case_id] = {
            "term": item.get("term"),
            "fine": item.get("fine"),
            "reprieve": item.get("reprieve"),
            "charge": item.get("charge"),
        }
    return gold


def normalize_records(raw: Any) -> List[Prediction]:
    if isinstance(raw, dict):
        raw = list(raw.values())
    if not isinstance(raw, list):
        return []

    records: List[Prediction] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        pred = item.get("my") if isinstance(item.get("my"), dict) else item
        case_id = pred.get("id", item.get("id"))
        if case_id is None:
            continue
        try:
            case_id = int(case_id)
        except (TypeError, ValueError):
            continue
        if not all(key in pred for key in ("term", "fine", "reprieve")):
            continue
        records.append(
            {
                "id": case_id,
                "term": pred.get("term"),
                "fine": pred.get("fine"),
                "reprieve": pred.get("reprieve"),
            }
        )
    return records


def discover_prediction_files(root: Path) -> List[Path]:
    base = root / "experiments" / "judgment_prediction" / "LJP_results"
    candidates: List[Path] = []
    patterns = [
        "*/result*.json",
        "*/from_result*.json",
        "*/case_refine_result.json",
        "*/from_court.json",
        "Ablation_Study/*/*result*.json",
        "Ablation_Study/*/from_court.json",
    ]
    for pattern in patterns:
        candidates.extend(base.glob(pattern))

    unique = []
    seen = set()
    for path in sorted(candidates):
        if path.name.startswith("judge_"):
            continue
        if path not in seen:
            unique.append(path)
            seen.add(path)
    return unique


def method_name(root: Path, path: Path) -> str:
    rel = path.relative_to(root / "experiments" / "judgment_prediction" / "LJP_results")
    parts = rel.parts
    if parts[0] == "Ablation_Study" and len(parts) >= 3:
        return f"Ablation/{parts[1]}/{path.stem}"
    return f"{parts[0]}/{path.stem}"


def evaluate_predictions(path: Path, root: Path, gold: GroundTruth) -> Dict[str, Any]:
    records = normalize_records(load_json(path))
    rows: List[Tuple[Prediction, Dict[str, Any]]] = []
    for record in records:
        case_gold = gold.get(int(record["id"]))
        if case_gold:
            rows.append((record, case_gold))

    def numeric_errors(key: str) -> List[float]:
        errors = []
        for pred, gt in rows:
            pred_num = as_float(pred.get(key))
            gt_num = as_float(gt.get(key))
            if pred_num is not None and gt_num is not None:
                errors.append(abs(pred_num - gt_num))
        return errors

    term_errors = numeric_errors("term")
    fine_errors = numeric_errors("fine")
    reprieve_errors = numeric_errors("reprieve")
    term_within_1 = 0
    term_within_3 = 0
    finite_terms = 0
    fine_within_20pct = 0
    numeric_fines = 0
    joint_exact = 0
    exact = {"term": 0, "fine": 0, "reprieve": 0}

    for pred, gt in rows:
        if all(values_equal(pred.get(k), gt.get(k)) for k in ("term", "fine", "reprieve")):
            joint_exact += 1
        for key in exact:
            if values_equal(pred.get(key), gt.get(key)):
                exact[key] += 1

        pred_term = as_float(pred.get("term"))
        gt_term = as_float(gt.get("term"))
        if pred_term is not None and gt_term is not None:
            finite_terms += 1
            diff = abs(pred_term - gt_term)
            term_within_1 += int(diff <= 1.0)
            term_within_3 += int(diff <= 3.0)

        pred_fine = as_float(pred.get("fine"))
        gt_fine = as_float(gt.get("fine"))
        if pred_fine is not None and gt_fine is not None:
            numeric_fines += 1
            denom = max(abs(gt_fine), 1.0)
            fine_within_20pct += int(abs(pred_fine - gt_fine) / denom <= 0.2)

    count = len(rows)
    return {
        "method": method_name(root, path),
        "path": str(path.relative_to(root)),
        "records": len(records),
        "matched_cases": count,
        "term_mae_months": round(mean(term_errors), 3) if term_errors else None,
        "term_rmse_months": round(math.sqrt(mean([x * x for x in term_errors])), 3) if term_errors else None,
        "term_exact": round(exact["term"] / count, 4) if count else None,
        "term_within_1_month": round(term_within_1 / finite_terms, 4) if finite_terms else None,
        "term_within_3_months": round(term_within_3 / finite_terms, 4) if finite_terms else None,
        "fine_mae_yuan": round(mean(fine_errors), 3) if fine_errors else None,
        "fine_exact": round(exact["fine"] / count, 4) if count else None,
        "fine_within_20pct": round(fine_within_20pct / numeric_fines, 4) if numeric_fines else None,
        "reprieve_mae_months": round(mean(reprieve_errors), 3) if reprieve_errors else None,
        "reprieve_exact": round(exact["reprieve"] / count, 4) if count else None,
        "joint_exact": round(joint_exact / count, 4) if count else None,
    }


def aggregate_process_stats(root: Path) -> Dict[str, Any]:
    stats_root = root / "experiments" / "process_evaluation" / "LLM_eval"
    files = {
        "SimCourt_vs_human": stats_root / "sim_human_compare_stats.json",
        "SimCourt_vs_AgentCourt": stats_root / "sim_AgentCourt_compare_stats.json",
        "SimCourt_vs_AgentsCourt": stats_root / "sim_AgentsCourt_compare_stats.json",
    }
    results: Dict[str, Any] = {}
    for name, path in files.items():
        if not path.exists():
            continue
        stats = load_json(path)
        sim_wins = ties = opponent_wins = 0
        dimensions = {}
        for key, value in stats.items():
            if not isinstance(value, list) or len(value) != 3:
                continue
            a, c, b = value
            sim_wins += int(a)
            ties += int(c)
            opponent_wins += int(b)
            dimensions[key] = {"simcourt": a, "tie": c, "opponent": b}
        total = sim_wins + ties + opponent_wins
        non_tie = sim_wins + opponent_wins
        results[name] = {
            "path": str(path.relative_to(root)),
            "dimensions": len(dimensions),
            "simcourt_preferred": sim_wins,
            "tie": ties,
            "opponent_preferred": opponent_wins,
            "simcourt_share_all": round(sim_wins / total, 4) if total else None,
            "simcourt_win_rate_non_tie": round(sim_wins / non_tie, 4) if non_tie else None,
            "per_dimension": dimensions,
        }
    return results


def aggregate_procguard(root: Path) -> Dict[str, Any]:
    report_path = root / "experiments" / "procguard" / "procguard_report.json"
    if not report_path.exists():
        return {}
    reports = load_json(report_path)
    scores = []
    categories: Counter[str] = Counter()
    severities: Counter[str] = Counter()
    traces: Counter[str] = Counter()
    for item in reports:
        report = item.get("report", {})
        if "score" in report:
            scores.append(float(report["score"]))
        for finding in report.get("findings", []):
            categories[finding.get("category", "unknown")] += 1
            severities[finding.get("severity", "unknown")] += 1
        traces.update(report.get("trace_summary", {}))
    return {
        "path": str(report_path.relative_to(root)),
        "files_audited": len(reports),
        "average_score": round(mean(scores), 3) if scores else None,
        "min_score": min(scores) if scores else None,
        "max_score": max(scores) if scores else None,
        "findings_by_category": dict(categories),
        "findings_by_severity": dict(severities),
        "trace_summary": dict(traces),
    }


def build_markdown(summary: Dict[str, Any]) -> str:
    lines = [
        "# SimCourt Evaluation Artifact Summary",
        "",
        "This file is generated from existing local artifacts and does not call an LLM API.",
        "",
        "## Legal Judgment Prediction",
        "",
        "| Method | Cases | Term MAE | Term <=3mo | Fine exact | Reprieve exact | Joint exact |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for item in summary["judgment_prediction"][:12]:
        lines.append(
            "| {method} | {matched_cases} | {term_mae_months} | {term_within_3_months} | "
            "{fine_exact} | {reprieve_exact} | {joint_exact} |".format(**item)
        )

    lines.extend(["", "## Process Preference", ""])
    lines.append("| Comparison | Dimensions | SimCourt | Tie | Opponent | SimCourt share |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for name, item in summary["process_preference"].items():
        lines.append(
            f"| {name} | {item['dimensions']} | {item['simcourt_preferred']} | {item['tie']} | "
            f"{item['opponent_preferred']} | {item['simcourt_share_all']} |"
        )

    procguard = summary.get("procguard", {})
    if procguard:
        lines.extend(["", "## ProcGuard Audit", ""])
        lines.append(f"- Files audited: {procguard.get('files_audited')}")
        lines.append(f"- Average score: {procguard.get('average_score')}")
        lines.append(f"- Findings by category: {procguard.get('findings_by_category')}")
        lines.append(f"- Trace summary: {procguard.get('trace_summary')}")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Aggregate SimCourt evaluation artifacts.")
    parser.add_argument("--root", default=".", help="Repository root.")
    parser.add_argument("--output", default=None, help="Optional JSON output path.")
    parser.add_argument("--markdown", default=None, help="Optional Markdown output path.")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    gold = collect_ground_truth(root)
    prediction_results = [
        evaluate_predictions(path, root, gold) for path in discover_prediction_files(root)
    ]
    prediction_results.sort(
        key=lambda x: (
            x["term_mae_months"] is None,
            x["term_mae_months"] if x["term_mae_months"] is not None else float("inf"),
            x["method"],
        )
    )
    summary = {
        "judgment_prediction": prediction_results,
        "process_preference": aggregate_process_stats(root),
        "procguard": aggregate_procguard(root),
    }

    if args.output:
        write_json(Path(args.output), summary)
    if args.markdown:
        markdown_path = Path(args.markdown)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(build_markdown(summary), encoding="utf-8")
    if not args.output and not args.markdown:
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
