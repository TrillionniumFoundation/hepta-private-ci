"""Pinned official extraction with explicit math-verify exceptions."""
import re
def answer_text(text):
    """The text the extraction reads: a stray reasoning block cut off (up to the last '</think>')."""
    if "</think>" in text:
        text = text.split("</think>")[-1].strip()
    return text


_BOX_FORMS = re.compile(r"\\boxed|\\fbox")


def _box_at(text, idx):
    """the content of the box that starts at text[idx] ('\\boxed' or '\\fbox'), or None."""
    key = "\\boxed" if text.startswith("\\boxed", idx) else "\\fbox"
    rest = text[idx + len(key):]
    r = rest.lstrip()
    if r.startswith("{"):   # brace matched, as last_boxed_only_string
        depth = 0
        for k, ch in enumerate(r):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    out = r[1:k].strip()
                    return out or None
        return None          # not closed (e.g. a response cut inside the box)
    if key == "\\boxed" and rest.startswith(" "):   # '\\boxed 5': up to the next '$' or line end (Qwen's reading)
        out = rest.strip().split("$")[0].split("\n")[0].strip()
        return out or None
    return None


def last_boxed(text):
    """The content of the last box of a text, or None: hendrycks last_boxed_only_string + remove_boxed (the last
    '\\boxed', else the last '\\fbox'; brace matched; an unclosed last box = None), extended to '\\fbox{..}',
    '\\boxed {..}' and '\\boxed 5' (no braces: read up to the next '$' or line end, as Qwen's evaluation reads it).
    An empty box = None."""
    idx = text.rfind("\\boxed")
    if idx < 0:
        idx = text.rfind("\\fbox")
        if idx < 0:
            return None
    return _box_at(text, idx)


def boxed_values(text):
    """the distinct contents of every box in a text."""
    return {b for b in (_box_at(text, m.start()) for m in _BOX_FORMS.finditer(text)) if b is not None}


def extract(text):
    """(answer or None, number of boxes in the text)."""
    t = answer_text(text)
    return last_boxed(t), len(_BOX_FORMS.findall(t))



def grade(text, gold):
    import math_verify as mv
    prediction, boxes = extract(text)
    result = {"extracted": prediction, "boxes": boxes, "correct": False, "grader_error": None}
    if prediction is None:
        return result
    try:
        g = mv.parse("\\boxed{" + str(gold) + "}", parsing_timeout=5)
        p = mv.parse("\\boxed{" + prediction + "}", parsing_timeout=5)
        result["gold_parsed"] = bool(g)
        result["prediction_parsed"] = bool(p)
        result["correct"] = bool(g and p and mv.verify(g, p, timeout_seconds=5))
    except Exception as exc:
        result["grader_error"] = type(exc).__name__ + ": " + str(exc)
    return result

