from collections import Counter


class GapAnalyzer:
    def analyze(self, topic, outline_bundle, paper_cards):
        results = []
        sections = outline_bundle.get("sections", [])
        cards = paper_cards or []
        methods = [card.get("method", "unknown") for card in cards if card.get("method") and card.get("method") != "unknown"]
        datasets = [d for card in cards for d in card.get("dataset", []) if d != "unknown"]
        method_counter = Counter(methods)
        dataset_counter = Counter(datasets)

        for section in sections:
            subsection_count = len(section.get("subsections", []))
            density = "low"
            if len(cards) >= 80:
                density = "high"
            elif len(cards) >= 30:
                density = "medium"

            if density == "high" and subsection_count <= 2:
                maturity = "crowded"
                gap_type = "incremental"
                opportunity = "low"
            elif density == "medium":
                maturity = "emerging"
                gap_type = "evaluation gap"
                opportunity = "medium-high"
            else:
                maturity = "underexplored"
                gap_type = "method gap"
                opportunity = "high"

            results.append(
                {
                    "direction": section.get("section", topic),
                    "paper_density": density,
                    "maturity": maturity,
                    "gap_type": gap_type,
                    "opportunity": opportunity,
                    "top_methods": [name for name, _ in method_counter.most_common(5)],
                    "top_datasets": [name for name, _ in dataset_counter.most_common(5)],
                }
            )
        return results
