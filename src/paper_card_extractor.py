from src.json_utils import safe_json_loads, ensure_list, ensure_str
from src.paper_card import PaperCard
from src.prompt import PAPER_CARD_EXTRACTION_PROMPT
from src.model import APIModel


class PaperCardExtractor:
    def __init__(self, model, api_key, api_url):
        self.api_model = APIModel(model, api_key, api_url)

    def _year_from_date(self, date_text):
        text = ensure_str(date_text, "")
        if len(text) >= 4 and text[:4].isdigit():
            return int(text[:4])
        return None

    def build_paper_card(self, paper_info):
        paper_info = paper_info or {}
        prompt = PAPER_CARD_EXTRACTION_PROMPT
        prompt = prompt.replace("[TITLE]", ensure_str(paper_info.get("title")))
        prompt = prompt.replace("[AUTHORS]", ", ".join(ensure_list(paper_info.get("authors"))))
        prompt = prompt.replace("[DATE]", ensure_str(paper_info.get("date")))
        prompt = prompt.replace("[CATEGORY]", ensure_str(paper_info.get("cat")))
        prompt = prompt.replace("[URL]", ensure_str(paper_info.get("url")))
        prompt = prompt.replace("[ABSTRACT]", ensure_str(paper_info.get("abs")))
        response = self.api_model.chat(prompt, temperature=0)
        parsed = safe_json_loads(response, default={})

        return PaperCard(
            paper_id=ensure_str(paper_info.get("id")),
            title=ensure_str(paper_info.get("title")),
            authors=ensure_list(paper_info.get("authors")),
            year=self._year_from_date(paper_info.get("date")),
            date=ensure_str(paper_info.get("date")),
            category=ensure_str(paper_info.get("cat")),
            url=ensure_str(paper_info.get("url")),
            abstract=ensure_str(paper_info.get("abs")),
            problem=ensure_str(parsed.get("problem")),
            motivation=ensure_str(parsed.get("motivation")),
            method=ensure_str(parsed.get("method")),
            dataset=[ensure_str(x) for x in ensure_list(parsed.get("dataset")) if ensure_str(x) != "unknown"],
            metric=[ensure_str(x) for x in ensure_list(parsed.get("metric")) if ensure_str(x) != "unknown"],
            result=ensure_str(parsed.get("result")),
            limitation=ensure_str(parsed.get("limitation")),
            future_work=ensure_str(parsed.get("future_work")),
            code_url=parsed.get("code_url"),
            data_url=parsed.get("data_url"),
            model_url=parsed.get("model_url"),
            reproducibility={},
        )

    def build_paper_cards(self, paper_infos):
        return [self.build_paper_card(p).to_dict() for p in paper_infos if p]
