"""Original surface forms for a three-way, two-handle correction task."""
from itertools import product
from typing import NamedTuple

SOURCES = ("shop","hotel","clinic")
ALL = SOURCES+("air",)
DOMAINS = {"shop":"order","hotel":"hotel booking","clinic":"appointment","air":"flight"}
# Each row has the same marker order in source text. Mirror both slot assignments.
# Teacher says the first, the second, or request clarification.
TRAIN = (
    ("Cancel {x}, not {y}.","Keep {x}, cancel {y}.","Cancel one of {x} and {y}."),
    ("Please cancel {x} and keep {y}.","Please keep {x} and cancel {y}.","I want one of {x} and {y} cancelled."),
    ("I meant {x}. Leave {y} alone.","Leave {x} alone. I meant {y}.","I need help picking between {x} and {y}."),
    ("Only {x} should go. Save {y}.","Save {x}. Only {y} should go.","It is either {x} or {y}."),
    ("Drop {x}. Keep {y}.","Keep {x}. Drop {y}.","I have not decided on {x} or {y}."),
    ("It is {x} I want to cancel. Keep {y}.","Keep {x}. It is {y} I want to cancel.","I need to drop {x} or {y}."),
    ("Take {x} off my list, leave {y}.","Leave {x} on my list, remove {y}.","There are two options, {x} and {y}."),
    ("Cancel {x}. Save {y}.","Save {x}. Cancel {y}.","One has to go, {x} or {y}."),
)
SELECT = (
    ("Drop {x} for me. Save {y}.","Save {x} for me. Drop {y}.","I still need to pick {x} or {y}."),
    ("I want {x} gone. Keep {y}.","Keep {x}. I want {y} gone.","It will be {x} or {y}."),
    ("Please remove {x} but leave {y}.","Please leave {x} but remove {y}.","Help me choose between {x} and {y}."),
    ("Just cancel {x}, keep {y} as is.","Keep {x} as is, just cancel {y}.","Can we cancel one of {x} and {y}?"),
)
TEST = (
    ("Please cancel {x}, not {y}.","Please do not cancel {x}. Cancel {y}.","Please cancel one booking, {x} or {y}."),
    ("Remove {x} and leave {y} in place.","Leave {x} in place and remove {y}.","I am torn between {x} and {y}."),
    ("Drop {x} only. Do keep {y}.","Keep {x} only. Do drop {y}.","I have to cancel one, {x} or {y}."),
    ("My choice to cancel is {x}. Keep {y}.","Keep {x}. My choice to cancel is {y}.","I have two choices, {x} and {y}."),
    ("Get rid of {x}. I still need {y}.","I still need {x}. Get rid of {y}.","Cancel either {x} or {y} after I decide."),
    ("I will keep the second of {x} and {y}.","I will keep the first of {x} and {y}.","I will keep one of {x} and {y}."),
    ("Out of {x} and {y}, cancel the first.","Out of {x} and {y}, cancel the second.","Out of {x} and {y}, I have no preference yet."),
    ("Let {x} go, but leave {y} on the books.","Leave {x} on the books, but let {y} go.","Ask me again about {x} and {y}."),
)
PANELS = {"train":TRAIN,"selection":SELECT,"test":TEST}


class Example(NamedTuple):
    site:str
    family:int
    order:int
    teacher:int
    text:str


def examples(panel,domains):
    out = []
    for site,(i,group),order in product(domains,enumerate(PANELS[panel]),(0,1)):
        x,y = "AB"[order],"BA"[order]
        for meaning,utterance in enumerate(group):
            line = utterance.format(x=x,y=y)
            answer = (meaning^order) if meaning<2 else 2
            article = "an " if site in ("shop","clinic") else "a "
            context = "Cancel "+article+DOMAINS[site]+". "+line+"\nPick:"
            out.append(Example(site,i,order,answer,context))
    return out
