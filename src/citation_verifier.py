import re

from src.model import APIModel
from src.prompt import CLAIM_SUPPORT_VERIFICATION_PROMPT
from src.json_utils import safe_json_loads


class CitationVerifier:
    def __init__(self, model, api_key, api_url):
        self.api_model = APIModel(model, api_key, api_url)

    def _evidence_text(self, candidate_papers):
        blocks = []
        for paper in candidate_papers or []:
            blocks.append(
                f"Title: {paper.get('title', 'Unknown')}\n"
                f"Paper ID: {paper.get('paper_id', paper.get('id', 'unknown'))}\n"
                f"Abstract: {paper.get('abstract', paper.get('abs', ''))}\n"
            )
        return "\n".join(blocks) if blocks else "None"

    def _sentence_claims(self, subsection_text):
        raw = re.split(r"(?<=[.!?])\s+", subsection_text or "")
        return [s.strip() for s in raw if "[" in s and "]" in s and s.strip()]

    def _normalize(self, text):
        text = (text or "").lower()
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _extract_citation_titles(self, sentence):
        titles = []
        for match in re.finditer(r"\[([^\]]+)\]", sentence or ""):
            for title in match.group(1).split(";"):
                cleaned = title.strip()
                if cleaned and cleaned not in titles:
                    titles.append(cleaned)
        return titles

    def _match_cited_papers(self, sentence, candidate_papers):
        cited_titles = self._extract_citation_titles(sentence)
        matched = []
        for title in cited_titles:
            norm_title = self._normalize(title)
            for paper in candidate_papers or []:
                paper_title = paper.get("title", "Unknown")
                if self._normalize(paper_title) == norm_title:
                    matched.append(paper)
                    break
        return matched

    def _lexical_overlap(self, sentence, paper):
        sent_tokens = {
            token for token in self._normalize(re.sub(r"\[[^\]]+\]", "", sentence)).split()
            if len(token) >= 4
        }
        paper_tokens = {
            token for token in self._normalize((paper.get("title", "") + " " + paper.get("abstract", ""))).split()
            if len(token) >= 4
        }
        if not sent_tokens or not paper_tokens:
            return 0.0
        return len(sent_tokens & paper_tokens) / max(1, len(sent_tokens))

    def _rule_verdict(self, sentence, candidate_papers):
        matched = self._match_cited_papers(sentence, candidate_papers)
        if not matched:
            return {
                "status": "unsupported",
                "repair_action": "replace_citation",
                "rationale": "No cited titles could be matched to the candidate evidence pool.",
                "matched_papers": [],
                "support_score": 0.0,
            }

        best_overlap = 0.0
        for paper in matched:
            best_overlap = max(best_overlap, self._lexical_overlap(sentence, paper))
        if best_overlap >= 0.28:
            status = "supported"
            action = "none"
        elif best_overlap >= 0.12:
            status = "weak"
            action = "retrieve_stronger_evidence"
        else:
            status = "unsupported"
            action = "weaken_claim"
        return {
            "status": status,
            "repair_action": action,
            "rationale": f"Rule-based lexical support score = {best_overlap:.2f}.",
            "matched_papers": matched,
            "support_score": round(best_overlap, 4),
        }

    def verify_subsection(self, topic, section_name, subsection_name, subsection_text, references_map=None, claim_plan=None, candidate_papers=None):
        checks = []
        for sentence in self._sentence_claims(subsection_text):
            rule_verdict = self._rule_verdict(sentence, candidate_papers)
            prompt = CLAIM_SUPPORT_VERIFICATION_PROMPT
            prompt = prompt.replace("[TOPIC]", topic)
            prompt = prompt.replace("[SECTION NAME]", section_name)
            prompt = prompt.replace("[SUBSECTION NAME]", subsection_name)
            prompt = prompt.replace("[CLAIM]", sentence)
            prompt = prompt.replace("[EVIDENCE]", self._evidence_text(rule_verdict["matched_papers"] or candidate_papers))
            response = self.api_model.chat(prompt, temperature=0)
            verdict = safe_json_loads(response, default={})
            llm_status = str(verdict.get("status", "")).lower()
            if llm_status not in {"supported", "weak", "unsupported"}:
                llm_status = rule_verdict["status"]
            final_status = llm_status
            if rule_verdict["status"] == "unsupported" and llm_status == "supported":
                final_status = "weak"
            verdict["status"] = final_status
            verdict.setdefault("repair_action", rule_verdict["repair_action"])
            verdict.setdefault("rationale", rule_verdict["rationale"])
            verdict["claim_sentence"] = sentence
            verdict["rule_support_score"] = rule_verdict["support_score"]
            verdict["matched_paper_ids"] = [p.get("paper_id", p.get("id")) for p in rule_verdict["matched_papers"]]
            checks.append(verdict)
        summary = {"supported": 0, "weak": 0, "unsupported": 0}
        for check in checks:
            status = check.get("status", "weak")
            if status in summary:
                summary[status] += 1
        return {
            "section": section_name,
            "subsection": subsection_name,
            "claim_plan": claim_plan,
            "checks": checks,
            "summary": summary,
        }

    def verify_survey(self, topic, parsed_outline, section_content, section_reference_ids, title_map, abs_map, claim_plan_bundle=None):
        sections = []
        for i, section_name in enumerate(parsed_outline.get("sections", [])):
            subsection_entries = []
            subsection_titles = parsed_outline.get("subsections", [])[i]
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
                claim_plan = None
                if claim_plan_bundle:
                    for section in claim_plan_bundle.get("sections", []):
                        if section.get("section") != section_name:
                            continue
                        for subsection in section.get("subsections", []):
                            if subsection.get("subsection") == subsection_name:
                                claim_plan = subsection
                                break
                subsection_entries.append(
                    self.verify_subsection(
                        topic,
                        section_name,
                        subsection_name,
                        section_content[i][j],
                        claim_plan=claim_plan,
                        candidate_papers=candidate_papers,
                    )
                )
            sections.append({"section": section_name, "subsections": subsection_entries})
        aggregate = {"supported": 0, "weak": 0, "unsupported": 0}
        for section in sections:
            for subsection in section["subsections"]:
                for key, value in subsection.get("summary", {}).items():
                    if key in aggregate:
                        aggregate[key] += value
        return {"topic": topic, "sections": sections, "summary": aggregate}
