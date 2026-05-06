#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 3 ]; then
  echo "usage: bash scripts/run_method_comparison.sh <topic> <api_key> <output_root> [extra args...]"
  exit 1
fi

TOPIC="$1"
API_KEY="$2"
OUTPUT_ROOT="$3"
shift 3

BASELINE_DIR="${OUTPUT_ROOT}/baseline"
OURS_DIR="${OUTPUT_ROOT}/research_map"

mkdir -p "$BASELINE_DIR" "$OURS_DIR"

python main.py \
  --topic "$TOPIC" \
  --api_key "$API_KEY" \
  --saving_path "$BASELINE_DIR" \
  "$@"

python evaluation.py \
  --topic "$TOPIC" \
  --api_key "$API_KEY" \
  --saving_path "$BASELINE_DIR"

python main.py \
  --topic "$TOPIC" \
  --api_key "$API_KEY" \
  --saving_path "$OURS_DIR" \
  --enable_research_map \
  --enable_claim_planner \
  --enable_citation_verifier \
  --enable_defect_review \
  --enable_targeted_repair \
  "$@"

python evaluation.py \
  --topic "$TOPIC" \
  --api_key "$API_KEY" \
  --saving_path "$OURS_DIR"

echo "baseline outputs: $BASELINE_DIR"
echo "research-map outputs: $OURS_DIR"
