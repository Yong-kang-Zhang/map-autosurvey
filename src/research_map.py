import json
import os

from src.paper_card_extractor import PaperCardExtractor
from src.reproducibility_analyzer import ReproducibilityAnalyzer
from src.gap_analyzer import GapAnalyzer


class ResearchMapBuilder:
    def __init__(self, model, api_key, api_url):
        self.paper_card_extractor = PaperCardExtractor(model, api_key, api_url)
        self.repro_analyzer = ReproducibilityAnalyzer()
        self.gap_analyzer = GapAnalyzer()

    def build(self, topic, outline_bundle, paper_infos, claim_plan_bundle=None):
        paper_cards = self.paper_card_extractor.build_paper_cards(paper_infos)
        reproducibility_table = self.repro_analyzer.build_table(paper_cards)
        for card, repro in zip(paper_cards, reproducibility_table):
            card["reproducibility"] = {
                "code_available": repro["code"],
                "data_available": repro["data"],
                "model_available": repro["model"],
                "config_available": repro["config"],
                "reproducibility_level": repro["reproducibility"],
                "missing_assets": repro["missing"],
            }
        gap_map = self.gap_analyzer.analyze(topic, outline_bundle, paper_cards)
        return {
            "topic": topic,
            "outline_bundle": outline_bundle,
            "paper_cards": paper_cards,
            "claim_plan_bundle": claim_plan_bundle,
            "gap_map": gap_map,
            "reproducibility_table": reproducibility_table,
        }

    def save(self, bundle, saving_path):
        root = os.path.join(saving_path, "research_map")
        os.makedirs(root, exist_ok=True)
        for name in ["outline_bundle", "paper_cards", "claim_plan_bundle", "gap_map", "reproducibility_table"]:
            value = bundle.get(name)
            if value is None:
                continue
            path = os.path.join(root, f"{name}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(value, f, indent=2, ensure_ascii=False)
