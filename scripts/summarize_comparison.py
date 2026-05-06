import json
import sys
from pathlib import Path


def read_text(path):
    return Path(path).read_text(encoding="utf-8") if Path(path).exists() else ""


def read_json(path):
    if not Path(path).exists():
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_summary(run_dir, topic):
    run_dir = Path(run_dir)
    result_json = read_json(run_dir / f"{topic}.json")
    evaluation_text = read_text(run_dir / f"{topic}_evaluation.txt")
    evaluation_json = read_json(run_dir / f"{topic}_evaluation.json")
    package_summary = read_json(run_dir / "reports" / "package_summary.json")
    outputs = result_json.get("research_map_outputs", {})
    return {
        "run_dir": str(run_dir),
        "has_research_map": bool(outputs),
        "reference_count": len(result_json.get("reference", {})),
        "verification_summary": evaluation_json.get("verification_summary", (outputs.get("verification_bundle") or {}).get("summary", {})),
        "defect_summary": evaluation_json.get("defect_summary", (outputs.get("defect_bundle") or {}).get("summary", {})),
        "gap_count": evaluation_json.get("gap_map_directions", len(((outputs.get("research_map_bundle") or {}).get("gap_map") or []))),
        "reproducibility_count": evaluation_json.get("reproducibility_rows", len(((outputs.get("research_map_bundle") or {}).get("reproducibility_table") or []))),
        "citation_trace_sections": len(((outputs.get("citation_trace") or {}).get("sections") or [])),
        "package_summary": package_summary,
        "evaluation_json": evaluation_json,
        "evaluation_text": evaluation_text,
    }


def main():
    if len(sys.argv) != 5:
        raise SystemExit("usage: python scripts/summarize_comparison.py <topic> <baseline_dir> <ours_dir> <output_json>")

    topic, baseline_dir, ours_dir, output_json = sys.argv[1:]
    summary = {
        "topic": topic,
        "baseline": build_summary(baseline_dir, topic),
        "research_map": build_summary(ours_dir, topic),
    }
    Path(output_json).write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
