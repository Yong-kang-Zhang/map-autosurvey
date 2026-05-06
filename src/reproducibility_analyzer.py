from src.json_utils import ensure_str
from src.paper_card import ReproducibilityCard


class ReproducibilityAnalyzer:
    def _detect_flag(self, abstract, keywords):
        text = ensure_str(abstract, "").lower()
        if not text:
            return "unknown"
        for keyword in keywords:
            if keyword in text:
                return "yes"
        return "unknown"

    def analyze_card(self, card_dict):
        abstract = ensure_str(card_dict.get("abstract"))
        code_available = "yes" if card_dict.get("code_url") else self._detect_flag(abstract, ["github", "code available", "source code", "implementation"])
        data_available = "yes" if card_dict.get("data_url") else self._detect_flag(abstract, ["dataset available", "public dataset", "released dataset", "open dataset"])
        model_available = "yes" if card_dict.get("model_url") else self._detect_flag(abstract, ["weights", "checkpoint", "pretrained model"])
        config_available = self._detect_flag(abstract, ["hyperparameter", "configuration", "training details"])

        yes_count = sum(1 for flag in [code_available, data_available, model_available] if flag == "yes")
        if yes_count >= 2:
            level = "high"
        elif yes_count == 1 or config_available == "yes":
            level = "medium"
        else:
            level = "unknown"

        missing = []
        if code_available != "yes":
            missing.append("code")
        if data_available != "yes":
            missing.append("data")
        if model_available != "yes":
            missing.append("model weights")
        if config_available != "yes":
            missing.append("config")

        repro = ReproducibilityCard(
            code_available=code_available,
            data_available=data_available,
            model_available=model_available,
            config_available=config_available,
            reproducibility_level=level,
            missing_assets=missing,
        )
        return repro.to_dict()

    def build_table(self, cards):
        rows = []
        for card in cards:
            repro = self.analyze_card(card)
            row = {
                "paper_id": card.get("paper_id", "unknown"),
                "title": card.get("title", "unknown"),
                "code": repro["code_available"],
                "data": repro["data_available"],
                "model": repro["model_available"],
                "config": repro["config_available"],
                "reproducibility": repro["reproducibility_level"],
                "missing": repro["missing_assets"],
            }
            rows.append(row)
        return rows
