"""Fixed-version source adapters. No model input, no network, no per-item output."""
from pathlib import Path
import collections
import hashlib
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import runpy

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import canon
P=canon.POLICY
ORIGINS=json.loads((D/"SOURCES.json").read_bytes())["repos"]
ALLOWED={"problem","para","answer","solution","span","term","emphasis","math",
         "mi","mn","mo","mrow","mtext","mspace","mfrac","msup","mstyle","newline","sup"}


def need(ok,reason="invalid data"):
    if not ok:raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf8")


class Exclude(Exception):pass


def tag(node):
    return node.tag.rsplit("}",1)[-1]


def render(node):
    key=tag(node)
    if key not in ALLOWED:raise Exclude("unsupported_markup")
    if key in {"mspace","newline"}:return " "
    if key in {"mfrac","msup"}:
        if len(node)!=2:raise Exclude("incomplete_math")
        a,b=(render(t).strip() for t in node)
        if not re.fullmatch(r"[+-]?[0-9]+",a) or not re.fullmatch(r"[0-9]+",b):
            raise Exclude("compound_math")
        if key=="mfrac" and int(b)==0:raise Exclude("invalid_ratio")
        return " "+a+("/" if key=="mfrac" else "^")+b+" "
    s=node.text or ""
    for child in node:
        if tag(child)=="sup":s+="^"
        u=render(child)
        if s and u and s[-1].isdigit() and u[0].isdigit() and tag(child)=="mn":
            raise Exclude("ambiguous_join")
        s+=u+(child.tail or "")
    if key in {"para","math"}:return " "+s+" "
    return s


def filter_text(s,lang):
    q=canon.norm(s)
    reason=canon.accept(q,lang)
    if reason:raise Exclude(reason)
    if re.search(r"https?://|©|(?:see|refer to)\s+(?:the|exercise)|[①-⑳]|"
                 r"\b(?:Fig|Ex)\.\s*[0-9]|图示|坐标图|统计图|图象如|表格|见图|"
                 r"\b(?:illustration|pictured|shown)\b|\\includegraphics|\\begin|【|"
                 r"(?:^|\s)[(（](?:i|a|1)[)）].*[(（](?:ii|b|2)[)）]",q,re.I):
        raise Exclude("context_or_multi")
    if q.count("$")%2 and lang=="zh":raise Exclude("unbalanced_math")
    return q


def en_extract(item):
    x,anc=item
    if "example" in anc or any(w in anc for w in ("howto","self-check","writing","links-to-literacy")):
        raise Exclude("nonexercise")
    if x.get("class") or any(tag(y) not in {"problem","answer","solution"} for y in x):
        raise Exclude("non_single")
    problems=[y for y in x if tag(y)=="problem"]
    answers=[y for y in x if tag(y)=="answer"] or [y for y in x if tag(y)=="solution"]
    if len(problems)!=1 or len(answers)!=1:raise Exclude("missing_or_multiple")
    q=filter_text(render(problems[0]),"en")
    z=canon.extract(render(answers[0]))
    if z is None:raise Exclude("not_scalar")
    return q,z[0],"exercise"


def zh_parts(row,is_choice):
    t=row["question"]
    if not isinstance(t,str):raise Exclude("missing_text")
    lines=[canon.norm(x) for x in t.splitlines() if canon.norm(x)]
    if not lines:raise Exclude("empty")
    items={}
    if is_choice:
        if len(lines)<5:raise Exclude("option_boundary")
        for name,x in zip("ABCD",lines[-4:]):
            m=re.fullmatch(r"([ABCD])\s*[.:、]\s*(.+)",x)
            if not m or m[1]!=name:raise Exclude("option_boundary")
            items[name]=re.sub(r"^(?:\\(?:quad|qquad)\s*)+|(?:\s*\\(?:quad|qquad))+$","",m[2])
        lines=lines[:-4]
    s=" ".join(lines)
    m=re.fullmatch(r"^\d+[.、]\s*(.+)",s)
    if not m:raise Exclude("ordinal_boundary")
    s=m[1]
    if re.search(r"(^|\s)[ABCD]\s*[.、:]\s+|(?:^|\s)\d+\.\s+|[①-⑳]",s):
        raise Exclude("extra_boundary")
    if len(re.findall(r"_{2,}|\\underline|\\blank",s))>1:raise Exclude("multiple_blanks")
    return filter_text(s,"zh"),items


def zh_extract(row,is_choice):
    q,items=zh_parts(row,is_choice)
    a=row["answer"]
    if is_choice:
        if not isinstance(a,list) or len(a)!=1 or type(a[0]) is not str:raise Exclude("not_single_letter")
        z=canon.choose(items,a[0].strip())
    else:
        if not isinstance(a,str):raise Exclude("not_scalar")
        z=canon.extract(a)
    if z is None:raise Exclude("unequal_or_non_numeric_options" if is_choice else "not_scalar")
    return q,z[0],"mc_numeric" if is_choice else "blank"


def entries(raw,lang):
    if lang=="en":
        need(not any(v in raw.upper() for v in (b"<!DOCTYPE",b"<!ENTITY",b"<SCRIPT",b"<XI:INCLUDE")),"unsupported XML")
        root=ET.fromstring(raw)
        need(tag(root)=="document")
        parents={c:n for n in root.iter() for c in n}
        for x in root.iter():
            if tag(x)!="exercise":continue
            a=x
            classes=set()
            while a in parents:
                a=parents[a]
                classes.add(tag(a))
                classes.update(a.get("class","").split())
            yield x,classes
    else:
        rows=json.loads(raw)["example"]
        need(type(rows) is list)
        yield from rows


def blob(folder,spec):
    b=(folder/(spec["sha"]+".src")).read_bytes()
    need(len(b)==spec["size"])
    payload=b"blob "+str(len(b)).encode()+b"\0"+b
    need(hashlib.sha1(payload).hexdigest()==spec["sha"])
    return b


def inputs(folder):
    stock={"en":[],"zh":[]}
    records={}
    by_why={}
    for lang,meta in ORIGINS.items():
        total=collections.Counter()
        for src in meta["blobs"]:
            raw=blob(folder,src)
            is_choice=src["path"].endswith("_MCQs.json")
            c=collections.Counter()
            for j,row in enumerate(entries(raw,lang)):
                try:
                    q,y,kind=en_extract(row) if lang=="en" else zh_extract(row,is_choice)
                except Exclude as e:
                    c[str(e)]+=1
                    continue
                c["eligible_before_overlap"]+=1
                stock[lang].append(dict(text=q,target=y,kind=kind,lang=lang,
                                        source=src["sha"],ordinal=j,everyday=canon.everyday(q,lang)))
            records[src["sha"]]=dict(bytes=len(raw),sha256=sha(raw),rows=sum(c.values()),counts=dict(c))
            total.update(c)
        by_why[lang]=dict(total)
    return stock,records,by_why


if __name__=="__main__":
    stock,records,by_why=inputs(Path(sys.argv[1]))
    print(json.dumps(dict(records=len(records),partitions=by_why),indent=2,sort_keys=True))
