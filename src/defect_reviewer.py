import json
import re

from src.model import APIModel
from src.prompt import DEFECT_REVIEW_PROMPT
from src.json_utils import safe_json_loads


class DefectReviewer:
    def __init__(self, model, api_key, api_url):
        self.api_model = APIModel(model, api_key, api_url)

    def _append_rule_defects(self, defects, verification_bundle=None, reproducibility_table=None):
        verification_bundle = verification_bundle or {}
        reproducibility_table = reproducibility_table or []

        for section in verification_bundle.get("sections", []):
            section_name = section.get("section", "Unknown")
            for subsection in section.get("subsections", []):
                subsection_name = subsection.get("subsection", "Unknown")
                for check in subsection.get("checks", []):
                    status = check.get("status", "weak")
                    if status == "unsupported":
                        defects.append(
                            {
                                "defect_type": "unsupported_claim",
                                "severity": "high",
                                "location": f"Section {section_name}, Subsection {subsection_name}",
                                "description": check.get("claim_sentence", ""),
                                "repair_agent": "RetrieverAgent",
                                "repair_action": check.get("repair_action", "retrieve stronger evidence or weaken the claim"),
                            }
                        )
                    elif status == "weak":
                        defects.append(
                            {
                                "defect_type": "citation_mismatch",
                                "severity": "medium",
                                "location": f"Section {section_name}, Subsection {subsection_name}",
                                "description": check.get("claim_sentence", ""),
                                "repair_agent": "VerifierAgent",
                                "repair_action": check.get("repair_action", "replace citation or weaken claim"),
                            }
                        )

        unknown_count = 0
        for row in reproducibility_table:
            if row.get("reproducibility", "unknown") == "unknown":
                unknown_count += 1
        if reproducibility_table and unknown_count >= max(3, len(reproducibility_table) // 2):
            defects.append(
                {
                    "defect_type": "reproducibility_missing",
                    "severity": "medium",
                    "location": "Survey-level",
                    "description": "A large fraction of referenced papers have unknown reproducibility status.",
                    "repair_agent": "ReviewerAgent",
                    "repair_action": "add a reproducibility limitation discussion instead of overclaiming reproducibility",
                }
            )

    def _deduplicate_defects(self, defects):
        deduped = []
        seen = set()
        for defect in defects:
            key = (
                defect.get("defect_type"),
                defect.get("severity"),
                defect.get("location"),
                defect.get("description"),
            )
            if key in seen:
                continue
            seen.add(key)
            deduped.append(defect)
        return deduped

    def review_survey(self, topic, outline_bundle, survey_text, references=None, claim_plan_bundle=None, verification_bundle=None, paper_cards=None, image_benchmark=None, reproducibility_table=None):
        auxiliary = {
            "reference_count": len(references or {}),
            "paper_card_count": len(paper_cards or []),
            "image_benchmark": image_benchmark,
            "reproducibility_table_count": len(reproducibility_table or []),
        }
        prompt = DEFECT_REVIEW_PROMPT
        prompt = prompt.replace("[TOPIC]", topic)
        prompt = prompt.replace("[OUTLINE]", json.dumps(outline_bundle, indent=2, ensure_ascii=False))
        prompt = prompt.replace("[SURVEY]", survey_text)
        prompt = prompt.replace("[CLAIM PLANS]", json.dumps(claim_plan_bundle or {}, indent=2, ensure_ascii=False))
        prompt = prompt.replace("[VERIFICATION]", json.dumps(verification_bundle or {}, indent=2, ensure_ascii=False))
        prompt = prompt.replace("[AUXILIARY]", json.dumps(auxiliary, indent=2, ensure_ascii=False))
        response = self.api_model.chat(prompt, temperature=0.1)
        parsed = safe_json_loads(response, default={})
        defects = parsed.get("defects", [])
        if not isinstance(defects, list):
            defects = []
        self._append_rule_defects(defects, verification_bundle=verification_bundle, reproducibility_table=reproducibility_table)
        defects = self._deduplicate_defects(defects)
        summary = parsed.get("summary", {})
        if not isinstance(summary, dict):
            summary = {}
        severity_counts = {"high": 0, "medium": 0, "low": 0}
        for defect in defects:
            severity = defect.get("severity", "low")
            if severity in severity_counts:
                severity_counts[severity] += 1
        summary.setdefault("high_severity_count", severity_counts["high"])
        summary.setdefault("medium_severity_count", severity_counts["medium"])
        summary.setdefault("low_severity_count", severity_counts["low"])
        return {"defects": defects, "summary": summary}
