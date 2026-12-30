"""Length-preserving transport from written cues to existing seven-role evidence."""
from functools import lru_cache
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from script_field.parameters import load,VERSION
from action_field import field as parent

LABELS=parent.LABELS
ROLES=parent.ROLES
ARMS=parent.ARMS
_SEPARATOR=frozenset("。，；：、？！,.!?;:\n\r")


@lru_cache(maxsize=1)
def plan():
    w=load()
    # A source-script cue is required, even for lexical forms shared by both scripts.
    marker=frozenset(w["map"])|frozenset("鍾臺幹乾覆")
    return w,str.maketrans(w["map"]),marker


def _span(text,i,j,radius):
    left=i
    right=j
    while left>max(0,i-radius) and text[left-1] not in _SEPARATOR:
        left-=1
    while right<min(len(text),j+radius) and text[right] not in _SEPARATOR:
        right+=1
    return left,right


def _apply(value,original,names):
    w,_,marker=plan()
    rows=w["rules"]
    out=[]
    i=0
    while i<len(value):
        if any(value.startswith(g,i) for g in w["preserve"]):
            k=max(len(g) for g in w["preserve"] if value.startswith(g,i))
            out.append(value[i:i+k])
            i+=k
            continue
        chosen=None
        for n in range(min(4,len(value)-i),1,-1):
            raw=value[i:i+n]
            for kind in names:
                if raw not in rows[kind]:
                    continue
                left,right=_span(original,i,i+n,w["radius"])
                # Spelling disambiguation needs a marker inside the actual spelling.
                signals=original[i:i+n] if kind=="context" else original[left:right]
                if marker.isdisjoint(signals):
                    continue
                if kind=="object" and not any(key in value[left:right] for key in w["scope"]):
                    continue
                chosen=rows[kind][raw]
                break
            if chosen is not None:
                break
        if chosen is None:
            chosen=value[i]
        out.append(chosen)
        i+=len(chosen)
    return "".join(out)


def rewrite(text,level="object",*,selective=True):
    if type(text) is not str or len(text)>16384:
        raise ValueError("expected a string of at most 16384 code points")
    w,table,marker=plan()
    if level not in w["levels"]:
        raise ValueError("unsupported rewrite")
    if marker.isdisjoint(text):
        return text
    if (selective and marker.intersection(text).isdisjoint(w["anchors"])
            and sum(c in marker for c in text)<w["min_markers"]):
        return text
    value=text.translate(table)
    limit=w["levels"][level]
    if limit>=2:
        value=_apply(value,text,("context",))
    if limit>=3:
        value=_apply(value,text,("open",))
    if limit>=4:
        value=_apply(value,text,("object",))
    if len(value)!=len(text):
        raise ArithmeticError("span lost")
    return value


def convert(text):
    """Preserve original code point coordinates and return canonical role spellings."""
    return rewrite(text)


def encode(text):
    """Independent (1..512,7) numeric array on the inherited token grid."""
    return parent.encode(convert(text))


def predict_batch(texts,arm="clock"):
    if isinstance(texts,(str,bytes)):
        raise ValueError("a batch of strings is required")
    return parent.predict_batch((convert(t) for t in texts),arm)
