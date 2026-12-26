"""Exact frozen primary scorer and predeclared strict secondary normalization."""
import re
import unicodedata
from typing import Optional, Sequence, Tuple

TEMPLATES = {                                   # the evaluation wordings; "train" is the one the editor is normally scored on
    "train": ("Input: {x}\nOutput:", "Input: {x}\nOutput: {y}\n\n"),
    "qa": ("Q: {x}\nA:", "Q: {x}\nA: {y}\n\n"),
    "arrow": ("{x} ->", "{x} -> {y}\n"),
    "word_answer": ("word: {x}\nanswer:", "word: {x}\nanswer: {y}\n\n"),
}
FIXED_DEMOS = []
TEMPLATE, DEMO_TEMPLATE = TEMPLATES["train"]

def set_template(name):
    global TEMPLATE, DEMO_TEMPLATE
    TEMPLATE, DEMO_TEMPLATE = TEMPLATES[name]
    return TEMPLATE

def make_prompt(x: str, demos: Optional[Sequence[Tuple[str, str]]] = None) -> str:
    s = ""
    if demos is None and FIXED_DEMOS:
        demos = FIXED_DEMOS
    if demos:
        s = "".join(DEMO_TEMPLATE.format(x=dx, y=dy) for dx, dy in demos)
    return s + TEMPLATE.format(x=x)

def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.strip().lower()
    s = s.split("\n")[0].strip()
    s = re.sub(r"[\.\,\;\:\!\?\"“”‘’]+$", "", s).strip()
    s = s.strip("'\"")
    return s

def is_correct(generation: str, answers: Sequence[str]) -> bool:
    g = normalize(generation)
    if not g:
        return False
    for a in answers:
        a = normalize(a)
        if g == a or g.startswith(a + " ") or g.startswith(a + ","):
            return True
    return False

def full_normalize(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r'[\.\,\;\:\!\?\"“”‘’]+$', "", text.strip().lower()).strip()
    return text.strip("'\"")
