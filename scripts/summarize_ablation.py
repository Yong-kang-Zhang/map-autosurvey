import json
import sys
from pathlib import Path


def load_json(path):
    if not Path(path).exists():
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def summarize_run(run_dir, topic):
    run_dir = Path(run_dir)
    result_json = load_json(run_dir / f"{topic}.json")
    evaluation_json = load_json(run_dir / f"{topic}_evaluation.json")
    package_summary = load_json(run_dir / "reports" / "package_summary.json")
    outputs = result_json.get("research_map_outputs", {})
    return {
        "criteria_scores": evaluation_json.get("criteria_scores", {}),
        "citation_recall": evaluation_json.get("citation_recall"),
        "citation_precision": evaluation_json.get("citation_precision"),
        "verification_summary": evaluation_json.get("verification_summary", {}),
        "defect_summary": evaluation_json.get("defect_summary", {}),
        "gap_map_directions": evaluation_json.get("gap_map_directions"),
        "reproducibility_rows": evaluation_json.get("reproducibility_rows"),
        "citation_trace_sentences": evaluation_json.get("citation_trace_sentences"),
        "repair_delta": outputs.get("repair_delta", {}),
        "reference_count": len(result_json.get("reference", {})),
        "package_summary": package_summary,
    }


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: python scripts/summarize_ablation.py <topic> <ablation_root> <output_json>")

    topic = sys.argv[1]
    root = Path(sys.argv[2])
    output_json = Path(sys.argv[3])
    cases = ["baseline", "claim_plan", "verify_review", "full"]
    payload = {"topic": topic, "cases": {}}
    for case in cases:
        payload["cases"][case] = summarize_run(root / case, topic)
    output_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
