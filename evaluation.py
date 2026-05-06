import os
import json
import argparse
import numpy as np
from tqdm import trange,tqdm
import threading
from src.model import APIModel
from src.utils import tokenCounter
from src.database import database
from src.agents.judge import Judge
from tqdm import tqdm
import time

def paras_args():
    parser = argparse.ArgumentParser(description='')
    parser.add_argument('--gpu',default='0', type=str, help='Specify the GPU to use')
    parser.add_argument('--saving_path',default='./output/', type=str, help='Directory containing the output survey')
    parser.add_argument('--model',default='gpt-4o-2024-05-13', type=str, help='Model for evaluation')
    parser.add_argument('--topic',default='', type=str, help='Topic of the survey')
    parser.add_argument('--api_url',default='https://api.openai.com/v1/chat/completions', type=str, help='url for API request')
    parser.add_argument('--api_key',default='', type=str, help='API key for the model')
    parser.add_argument('--db_path',default='./database', type=str, help='Directory of the database.')
    parser.add_argument('--embedding_model',default='nomic-ai/nomic-embed-text-v1', type=str, help='Embedding model for retrieval.')
    args, _ = parser.parse_known_args()

    return args

def read_survey(path, topic):
    with open(f'{path}/{topic}.json', 'r') as f:
        dic = json.loads(f.read())
    return dic['survey'], dic['reference'], dic.get('research_map_outputs', {})


def map_five_to_hundred(score):
    try:
        return float(score) * 20.0
    except Exception:
        return None

def evaluate(args):

    db = database(db_path = args.db_path, embedding_model = args.embedding_model)

    if not os.path.exists(args.saving_path):
        os.mkdir(args.saving_path)

    judge = Judge(args.model, args.api_key, args.api_url, db)

    survey, references, extra_outputs = read_survey(args.saving_path, args.topic)

    criterion = ['Coverage', 'Structure', 'Relevance']

    scores = judge.batch_criteria_based_judging(survey, args.topic, criterion)

    recall, precision = judge.citation_quality(survey, references)

    image_benchmark_summary = ""
    image_benchmark_score = None
    image_benchmark_path = os.path.join(args.saving_path, 'image_benchmark.txt')
    if os.path.exists(image_benchmark_path):
        with open(image_benchmark_path, 'r', encoding='utf-8') as f:
            image_benchmark_summary = f.read().strip()
        try:
            image_benchmark_score = json.loads(image_benchmark_summary).get("summary_score")
        except Exception:
            image_benchmark_score = None

    verification_bundle = extra_outputs.get("verification_bundle") or {}
    defect_bundle = extra_outputs.get("defect_bundle") or {}
    research_map_bundle = extra_outputs.get("research_map_bundle") or {}
    citation_trace = extra_outputs.get("citation_trace") or {}

    verification_stats = {"supported": 0, "weak": 0, "unsupported": 0}
    for section in verification_bundle.get("sections", []):
        for subsection in section.get("subsections", []):
            for check in subsection.get("checks", []):
                status = str(check.get("status", "weak")).lower()
                if status in verification_stats:
                    verification_stats[status] += 1

    defect_summary = defect_bundle.get("summary", {}) if isinstance(defect_bundle, dict) else {}
    gap_map = research_map_bundle.get("gap_map", []) if isinstance(research_map_bundle, dict) else []
    reproducibility_table = research_map_bundle.get("reproducibility_table", []) if isinstance(research_map_bundle, dict) else []

    repro_levels = {}
    for row in reproducibility_table:
        level = row.get("reproducibility", "unknown")
        repro_levels[level] = repro_levels.get(level, 0) + 1

    trace_sentence_count = 0
    for section in citation_trace.get("sections", []):
        for subsection in section.get("subsections", []):
            trace_sentence_count += len(subsection.get("traces", []))

    evaluation_payload = {
        "topic": args.topic,
        "model": args.model,
        "criteria_scores": {},
        "citation_recall": recall,
        "citation_precision": precision,
    }

    with open(f'{args.saving_path}/{args.topic}_evaluation.txt', 'w', encoding='utf-8') as f:
        result = f'Judged by {args.model}:\n'
        for c, s in zip(criterion, scores):
            mapped = map_five_to_hundred(s)
            if mapped is None:
                result += f'{c} = N/A\n'
                evaluation_payload["criteria_scores"][c] = None
            else:
                result += f'{c} = {mapped:.1f} ({float(s):.1f}/5.0)\n'
                evaluation_payload["criteria_scores"][c] = {
                    "score_5pt": float(s),
                    "score_100pt": mapped,
                }
        result += f'Citation Recall = {recall:.4f}\nCitation Precision = {precision:.4f}\n'
        if any(verification_stats.values()):
            result += (
                f'Citation Verification Supported = {verification_stats["supported"]}\n'
                f'Citation Verification Weak = {verification_stats["weak"]}\n'
                f'Citation Verification Unsupported = {verification_stats["unsupported"]}\n'
            )
            evaluation_payload["verification_summary"] = verification_stats
        if defect_summary:
            result += (
                f'High Severity Defects = {defect_summary.get("high_severity_count", 0)}\n'
                f'Medium Severity Defects = {defect_summary.get("medium_severity_count", 0)}\n'
                f'Low Severity Defects = {defect_summary.get("low_severity_count", 0)}\n'
            )
            evaluation_payload["defect_summary"] = defect_summary
        if gap_map:
            result += f'Gap Map Directions = {len(gap_map)}\n'
            evaluation_payload["gap_map_directions"] = len(gap_map)
        if reproducibility_table:
            result += f'Reproducibility Rows = {len(reproducibility_table)}\n'
            result += f'Reproducibility Levels = {json.dumps(repro_levels, ensure_ascii=False)}\n'
            evaluation_payload["reproducibility_rows"] = len(reproducibility_table)
            evaluation_payload["reproducibility_levels"] = repro_levels
        if trace_sentence_count:
            result += f'Citation Trace Sentences = {trace_sentence_count}\n'
            evaluation_payload["citation_trace_sentences"] = trace_sentence_count
        if image_benchmark_score is not None:
            result += f'Image Benchmark Score = {image_benchmark_score:.2f}\n'
            evaluation_payload["image_benchmark_score"] = image_benchmark_score
        if image_benchmark_summary:
            result += f'Image Benchmark = {image_benchmark_summary}\n'
        f.write(result)

    with open(f'{args.saving_path}/{args.topic}_evaluation.json', 'w', encoding='utf-8') as f:
        json.dump(evaluation_payload, f, indent=2, ensure_ascii=False)

if __name__ == '__main__':

    args = paras_args()

    evaluate(args)
