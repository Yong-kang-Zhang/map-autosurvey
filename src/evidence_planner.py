import json

from src.model import APIModel
from src.prompt import EVIDENCE_PLAN_PROMPT
from src.json_utils import safe_json_loads


class EvidencePlanner:
    def __init__(self, model, api_key, api_url):
        self.api_model = APIModel(model, api_key, api_url)

    def _paper_list_text(self, candidate_papers):
        blocks = []
        for paper in candidate_papers:
            blocks.append(
                f"[ID={paper.get('paper_id', paper.get('id', 'unknown'))}]\n"
                f"Title: {paper.get('title', 'Unknown')}\n"
                f"Abstract: {paper.get('abstract', paper.get('abs', ''))}\n"
            )
        return "\n".join(blocks) if blocks else "None"

    def plan_subsection(self, topic, section_name, subsection_name, description, candidate_papers, candidate_ids=None, expected_claims=4):
        prompt = EVIDENCE_PLAN_PROMPT
        prompt = prompt.replace("[TOPIC]", topic)
        prompt = prompt.replace("[SECTION NAME]", section_name)
        prompt = prompt.replace("[SUBSECTION NAME]", subsection_name)
        prompt = prompt.replace("[DESCRIPTION]", description)
        prompt = prompt.replace("[PAPER LIST]", self._paper_list_text(candidate_papers))
        response = self.api_model.chat(prompt, temperature=0.2)
        parsed = safe_json_loads(response, default={})
        claims = parsed.get("claims", [])
        if not isinstance(claims, list):
            claims = []
        claims = claims[: max(1, expected_claims + 2)]
        return {
            "section": section_name,
            "subsection": subsection_name,
            "description": description,
            "claims": claims,
        }

    def plan_outline(self, topic, parsed_outline, section_reference_ids, title_map, abs_map):
        sections = []
        for i, section_name in enumerate(parsed_outline.get("sections", [])):
            subsection_entries = []
            subsection_titles = parsed_outline.get("subsections", [])[i]
            subsection_descriptions = parsed_outline.get("subsection_descriptions", [])[i]
            for j, subsection_name in enumerate(subsection_titles):
                ids = section_reference_ids[i][j]
                candidate_papers = [
                    {
                        "paper_id": pid,
                        "title": title_map.get(pid, "Unknown"),
                        "abstract": abs_map.get(pid, ""),
                    }
                    for pid in ids
                ]
                subsection_entries.append(
                    self.plan_subsection(
                        topic,
                        section_name,
                        subsection_name,
                        subsection_descriptions[j] if j < len(subsection_descriptions) else subsection_name,
                        candidate_papers,
                        candidate_ids=ids,
                    )
                )
            sections.append({"section": section_name, "subsections": subsection_entries})
        return {"topic": topic, "sections": sections}
