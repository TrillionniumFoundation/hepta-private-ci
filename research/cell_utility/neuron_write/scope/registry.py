"""Use only declared registration fields during sampling and training."""
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata

from .convert import identity,readback,require

HERE = Path(__file__).parent
MANIFEST = "b18bda2b749a8a721c4cad7c6217c82c850274753107b5880778f90c8e700d49"
MARK = "<subject>"


def words(s):
    return tuple(re.findall(r"\w+|[^\w\s]",unicodedata.normalize("NFKC",s).casefold()))


def occurrences(tokens,subject):
    return [i for i in range(len(tokens)-len(subject)+1) if tokens[i:i+len(subject)]==subject]


def mask(template):
    require(template.count("{}")==1)
    a,b = template.split("{}")
    return words(a)+(MARK,)+words(b)


@dataclass(frozen=True)
class Request:
    index: int
    text: str
    template: str
    subject: str
    relation: str
    new: int
    old: int


def scope_table(patterns):
    by_mask = defaultdict(set)
    for text,rels in patterns.items():
        by_mask[mask(text)].update(rels)
    return {t:frozenset(r) for t,r in by_mask.items()}


def unique(cases,seed):
    seen = set()
    def rank(q):
        return identity([seed,"order",q.index]),q.index
    for c in sorted(cases,key=rank):
        name = words(c.subject)
        if name not in seen:
            seen.add(name)
            yield c


def choose(folder,tok,seed):
    require(len(bytes.fromhex(seed))==16)
    data = readback(folder,"registry",MANIFEST)
    table = scope_table(data["patterns"])
    eligible = []
    for row in data["cases"]:
        q = row["requested_rewrite"]
        a,b = (tok(" "+q[k]["str"],add_special_tokens=False)["input_ids"]
               for k in ("target_new","target_true"))
        name,t = q["subject"],q["prompt"]
        if len(a)!=1 or len(b)!=1 or a==b or not words(name) or t.count("{}")!=1:
            continue
        text = t.replace("{}",name)
        if len(occurrences(words(text),words(name)))!=1:
            continue
        eligible.append(Request(row["case_id"],text,t,name,q["relation_id"],a[0],b[0]))
    pool = list(unique(eligible,seed))
    chosen = pool[:256]
    require(len(chosen)==256)
    types = [table.get(mask(c.template),frozenset()) for c in chosen]
    counts = dict(total=len(data["cases"]),eligible=len(eligible),unique=len(pool),drawn=len(chosen),
                  patterns=len(table),relations=len(set(c.relation for c in chosen)),
                  targets=len(set(c.new for c in chosen)),indices=identity([c.index for c in chosen]),
                  template_known=sum(bool(t) for t in types),
                  template_single=sum(t=={c.relation} for t,c in zip(types,chosen,strict=True)))
    return [chosen[i:i+32] for i in range(0,len(chosen),32)],data["patterns"],table,counts


def controls(patterns,table,case,seed):
    a = set(mask(case.template))-{MARK}
    scores = []
    for name in sorted(patterns):
        key = mask(name)
        text = name.replace("{}",case.subject)
        if case.relation in table[key] or words(text)==words(case.text):
            continue
        b = set(key)-{MARK}
        score = len(a&b)/max(1,len(a|b))
        scores.append((-score,identity([seed,"near",case.index,name]),text))
    near = min(scores)[2]
    rest = [(identity([seed,"random",case.index,text]),text) for _,_,text in scores
            if words(text)!=words(near)]
    return near,min(rest)[1]
