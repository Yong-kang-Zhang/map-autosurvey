#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 3 ]; then
  echo "usage: bash scripts/run_ablation.sh <topic> <api_key> <output_root> [extra args...]"
  exit 1
fi

TOPIC="$1"
API_KEY="$2"
OUTPUT_ROOT="$3"
shift 3

run_case() {
  local name="$1"
  shift
  local out_dir="${OUTPUT_ROOT}/${name}"
  mkdir -p "$out_dir"

  python main.py \
    --topic "$TOPIC" \
    --api_key "$API_KEY" \
    --saving_path "$out_dir" \
    "$@"

  python evaluation.py \
    --topic "$TOPIC" \
    --api_key "$API_KEY" \
    --saving_path "$out_dir"
}

run_case baseline "$@"
run_case claim_plan "$@" --enable_research_map --enable_claim_planner
run_case verify_review "$@" --enable_research_map --enable_claim_planner --enable_citation_verifier --enable_defect_review
run_case full "$@" --enable_research_map --enable_claim_planner --enable_citation_verifier --enable_defect_review --enable_targeted_repair

echo "ablation outputs saved under: ${OUTPUT_ROOT}"
