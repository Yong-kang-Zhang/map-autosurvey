#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 6 ]; then
  echo "usage: bash scripts/run_single_topic_with_retries.sh <topic_txt> <saving_path> <db_path> <embedding_model> <api_url> <api_key> [image_api_key] [model] [image_model]"
  exit 1
fi

TOPIC_TXT="$1"
SAVING_PATH="$2"
DB_PATH="$3"
EMBEDDING_MODEL="$4"
API_URL="$5"
API_KEY="$6"
IMAGE_API_KEY="${7:-}"
MODEL="${8:-gpt-4o}"
IMAGE_MODEL="${9:-gpt-image-2-all}"

MAX_TRIES="${MAX_TRIES:-4}"

mkdir -p "$SAVING_PATH"

for attempt in $(seq 1 "$MAX_TRIES"); do
  echo "[try ${attempt}/${MAX_TRIES}] running topic from ${TOPIC_TXT}"
  if HF_ENDPOINT=https://hf-mirror.com python main.py \
    --gpu 0 \
    --topic_txt "$TOPIC_TXT" \
    --saving_path "$SAVING_PATH" \
    --db_path "$DB_PATH" \
    --embedding_model "$EMBEDDING_MODEL" \
    --model "$MODEL" \
    --api_url "$API_URL" \
    --api_key "$API_KEY" \
    --image_model "$IMAGE_MODEL" \
    --image_api_key "$IMAGE_API_KEY" \
    --enable_research_map \
    --enable_claim_planner \
    --enable_citation_verifier \
    --enable_defect_review \
    --enable_targeted_repair; then
    echo "main.py succeeded"
    break
  fi
  sleep $((attempt * 5))
done

TOPIC="$(sed -n '1p' "$TOPIC_TXT")"
if [ -f "${SAVING_PATH}/${TOPIC}.json" ]; then
  python evaluation.py \
    --gpu 0 \
    --saving_path "$SAVING_PATH" \
    --topic "$TOPIC" \
    --model "$MODEL" \
    --api_url "$API_URL" \
    --api_key "$API_KEY" \
    --db_path "$DB_PATH" \
    --embedding_model "$EMBEDDING_MODEL"
else
  echo "final survey json not found after retries: ${SAVING_PATH}/${TOPIC}.json"
  exit 1
fi
