from src.evidence_planner import EvidencePlanner
from src.citation_verifier import CitationVerifier
from src.defect_reviewer import DefectReviewer
from src.research_map import ResearchMapBuilder
import json
import os


class AgentOrchestrator:
    def __init__(
        self,
        model,
        api_key,
        api_url,
        database,
        enable_research_map=False,
        enable_claim_planner=False,
        enable_citation_verifier=False,
        enable_defect_review=False,
        enable_targeted_repair=False,
        max_revision_rounds=1,
        expected_claims_per_subsection=4,
    ):
        self.database = database
        self.enable_research_map = enable_research_map
        self.enable_claim_planner = enable_claim_planner
        self.enable_citation_verifier = enable_citation_verifier
        self.enable_defect_review = enable_defect_review
        self.enable_targeted_repair = enable_targeted_repair
        self.max_revision_rounds = max_revision_rounds
        self.expected_claims_per_subsection = expected_claims_per_subsection
        self.evidence_planner = EvidencePlanner(model, api_key, api_url)
        self.citation_verifier = CitationVerifier(model, api_key, api_url)
        self.defect_reviewer = DefectReviewer(model, api_key, api_url)
        self.research_map_builder = ResearchMapBuilder(model, api_key, api_url)

    def _parse_outline(self, outline_text):
        result = {
            "title": "",
            "sections": [],
            "section_descriptions": [],
            "subsections": [],
            "subsection_descriptions": [],
        }
        lines = outline_text.split("\n")
        for i, line in enumerate(lines):
            if line.startswith("# "):
                result["title"] = line[2:].strip()
            elif line.startswith("## "):
                result["sections"].append(line[3:].strip())
                result["subsections"].append([])
                result["subsection_descriptions"].append([])
                if i + 1 < len(lines) and lines[i + 1].startswith("Description:"):
                    result["section_descriptions"].append(lines[i + 1].split("Description:", 1)[1].strip())
                else:
                    result["section_descriptions"].append("")
            elif line.startswith("### "):
                if result["subsections"]:
                    result["subsections"][-1].append(line[4:].strip())
                    if i + 1 < len(lines) and lines[i + 1].startswith("Description:"):
                        result["subsection_descriptions"][-1].append(lines[i + 1].split("Description:", 1)[1].strip())
                    else:
                        result["subsection_descriptions"][-1].append("")
        return result

    def prepare(self, topic, outline_text, rag_context, saving_path):
        parsed_outline = self._parse_outline(outline_text)
        selected_ids = list(getattr(rag_context, "selected_ids", []) or [])
        paper_infos = self.database.get_paper_info_from_ids(selected_ids)
        outline_bundle = {
            "title": parsed_outline["title"],
            "sections": [
                {
                    "section": section,
                    "description": parsed_outline["section_descriptions"][idx] if idx < len(parsed_outline["section_descriptions"]) else "",
                    "subsections": [
                        {
                            "subsection": subsection,
                            "description": parsed_outline["subsection_descriptions"][idx][j] if idx < len(parsed_outline["subsection_descriptions"]) and j < len(parsed_outline["subsection_descriptions"][idx]) else "",
                        }
                        for j, subsection in enumerate(parsed_outline["subsections"][idx])
                    ],
                }
                for idx, section in enumerate(parsed_outline["sections"])
            ],
        }

        claim_plan_bundle = None
        if self.enable_claim_planner:
            section_reference_ids = []
            for idx, _ in enumerate(parsed_outline["sections"]):
                subsection_ids = []
                for desc in parsed_outline["subsection_descriptions"][idx]:
                    subsection_ids.append(self.database.rank_papers_by_query(desc, selected_ids, num=min(len(selected_ids), 42)))
                section_reference_ids.append(subsection_ids)
            title_map = {p["id"]: p.get("title", "Unknown") for p in paper_infos}
            abs_map = {p["id"]: p.get("abs", "") for p in paper_infos}
            claim_plan_bundle = self.evidence_planner.plan_outline(topic, parsed_outline, section_reference_ids, title_map, abs_map)

        research_map_bundle = None
        if self.enable_research_map:
            research_map_bundle = self.research_map_builder.build(
                topic,
                outline_bundle,
                paper_infos,
                claim_plan_bundle=claim_plan_bundle,
            )
            self.research_map_builder.save(research_map_bundle, saving_path)

        return {
            "enable_targeted_repair": self.enable_targeted_repair,
            "enable_citation_verifier": self.enable_citation_verifier,
            "enable_defect_review": self.enable_defect_review,
            "claim_plan_bundle": claim_plan_bundle,
            "research_map_bundle": research_map_bundle,
            "outline_bundle": outline_bundle,
            "parsed_outline": parsed_outline,
            "paper_infos": paper_infos,
            "final_editor": self.enable_targeted_repair or self.enable_defect_review,
        }

    def build_claim_plan_from_reference_plan(self, topic, parsed_outline, section_reference_ids, title_map, abs_map):
        if not self.enable_claim_planner:
            return None
        return self.evidence_planner.plan_outline(topic, parsed_outline, section_reference_ids, title_map, abs_map)

    def postprocess(self, topic, parsed_outline, section_content, section_reference_ids, title_map, abs_map, references=None, orchestration_bundle=None):
        orchestration_bundle = orchestration_bundle or {}
        result = {
            "claim_plan_bundle": orchestration_bundle.get("claim_plan_bundle"),
            "research_map_bundle": orchestration_bundle.get("research_map_bundle"),
        }
        verification_bundle = None
        if self.enable_citation_verifier:
            verification_bundle = self.citation_verifier.verify_survey(
                topic,
                parsed_outline,
                section_content,
                section_reference_ids,
                title_map,
                abs_map,
                claim_plan_bundle=orchestration_bundle.get("claim_plan_bundle"),
            )
            result["verification_bundle"] = verification_bundle

        defect_bundle = None
        if self.enable_defect_review:
            survey_text = self._render_survey_text(parsed_outline, section_content)
            research_map_bundle = orchestration_bundle.get("research_map_bundle") or {}
            defect_bundle = self.defect_reviewer.review_survey(
                topic,
                orchestration_bundle.get("outline_bundle") or {},
                survey_text,
                references=references,
                claim_plan_bundle=orchestration_bundle.get("claim_plan_bundle"),
                verification_bundle=verification_bundle,
                paper_cards=research_map_bundle.get("paper_cards"),
                image_benchmark=None,
                reproducibility_table=research_map_bundle.get("reproducibility_table"),
            )
            result["defect_bundle"] = defect_bundle
        return result

    def _render_survey_text(self, parsed_outline, section_content):
        lines = [f"# {parsed_outline.get('title', '')}"]
        for i, section in enumerate(parsed_outline.get("sections", [])):
            lines.append(f"## {section}")
            for j, subsection in enumerate(parsed_outline.get("subsections", [])[i]):
                lines.append(f"### {subsection}")
                if i < len(section_content) and j < len(section_content[i]):
                    lines.append(section_content[i][j])
        return "\n\n".join(lines).strip() + "\n"

    def save_outputs(self, extra_outputs, saving_path):
        research_map_bundle = extra_outputs.get("research_map_bundle")
        if research_map_bundle:
            self.research_map_builder.save(research_map_bundle, saving_path)
        reports_dir = os.path.join(saving_path, "reports")
        os.makedirs(reports_dir, exist_ok=True)
        for key in [
            "reference_plan",
            "claim_plan_bundle",
            "verification_bundle",
            "defect_bundle",
            "citation_trace",
            "repair_delta",
        ]:
            value = extra_outputs.get(key)
            if value is None:
                continue
            with open(os.path.join(reports_dir, f"{key}.json"), "w", encoding="utf-8") as f:
                json.dump(value, f, indent=2, ensure_ascii=False)
        package_summary = self.build_package_summary(extra_outputs)
        with open(os.path.join(reports_dir, "package_summary.json"), "w", encoding="utf-8") as f:
            json.dump(package_summary, f, indent=2, ensure_ascii=False)

    def build_package_summary(self, extra_outputs):
        verification_summary = (extra_outputs.get("verification_bundle") or {}).get("summary", {})
        defect_summary = (extra_outputs.get("defect_bundle") or {}).get("summary", {})
        research_map_bundle = extra_outputs.get("research_map_bundle") or {}
        citation_trace = extra_outputs.get("citation_trace") or {}

        trace_count = 0
        for section in citation_trace.get("sections", []):
            for subsection in section.get("subsections", []):
                trace_count += len(subsection.get("traces", []))

        return {
            "has_reference_plan": "reference_plan" in extra_outputs,
            "has_claim_plan": "claim_plan_bundle" in extra_outputs,
            "has_verification": "verification_bundle" in extra_outputs,
            "has_defect_report": "defect_bundle" in extra_outputs,
            "has_citation_trace": "citation_trace" in extra_outputs,
            "has_repair_delta": "repair_delta" in extra_outputs,
            "paper_card_count": len(research_map_bundle.get("paper_cards", []) or []),
            "gap_direction_count": len(research_map_bundle.get("gap_map", []) or []),
            "reproducibility_row_count": len(research_map_bundle.get("reproducibility_table", []) or []),
            "verification_summary": verification_summary,
            "defect_summary": defect_summary,
            "citation_trace_sentence_count": trace_count,
        }
