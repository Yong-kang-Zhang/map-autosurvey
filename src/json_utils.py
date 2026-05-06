import json
import re


def strip_code_fences(text):
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def safe_json_loads(text, default=None):
    if default is None:
        default = {}
    cleaned = strip_code_fences(text)
    if not cleaned:
        return default
    try:
        return json.loads(cleaned)
    except Exception:
        pass

    match = re.search(r"(\{.*\}|\[.*\])", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except Exception:
            pass
    return default


def ensure_list(value):
    if isinstance(value, list):
        return value
    if value in (None, "", "unknown"):
        return []
    return [value]


def ensure_str(value, default="unknown"):
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default
