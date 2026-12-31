"""Replay retained spans and numbers independently. Print no row-level diagnostics."""
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from collections import Counter
import json
import re
import runpy
import sys
import unicodedata
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from seal import old,approvals,verify,need,ORIGINS,canon,encode


def plain(s):
    return re.sub(r"\s+"," ",unicodedata.normalize("NFKC",s).replace("−","-").replace("⁄","/")).strip()


def independent_value(node):
    # Entire numeric token after math delimiters and word units. Check decimal digits as integers.
    s=plain(node)
    s=re.sub(r"\\(?:quad|qquad|[,! ])", " ",s)
    s=re.sub(r"\\(?:text|mathrm|mbox)\{([^{}]+)\}",r" \1 ",s)
    s=re.sub(r"\\(?:d|t)?frac\s*\{\s*([0-9]+)\s*\}\s*\{\s*([0-9]+)\s*\}",r"\1/\2",s)
    s=s.replace("\\boxed","").replace(r"\(","").replace(r"\)","").replace(r"\[","").replace(r"\]","")
    s=re.sub(r"[{}$£¥€\\]","",s)
    s=re.sub(r"\s*(?:[a-zA-Z]+(?:/[a-zA-Z]+)?|[\u4e00-\u9fff]+)[。.]?\s*$","",s)
    s=s.strip().rstrip("。").rstrip(".").replace(",","").replace(" ","")
    need(re.fullmatch(r"[-+]?(?:[0-9]+(?:[.][0-9]+)?|[.][0-9]+|[0-9]+/[0-9]+)",s) is not None,"alternate grammar")
    if "/" in s:
        n,d=s.split("/")
        return Fraction(int(n),int(d))
    if "." in s:
        a,b=s.split(".")
        return Fraction(int(a+b),10**len(b))
    return Fraction(int(s))


def xml_text(node):
    kind=node.tag.split("}")[-1]
    if kind in ("mspace","newline"):return " "
    parts=[node.text or ""]
    for i,y in enumerate(node):
        if kind in ("mfrac","msup") and i:
            parts.append("/" if kind=="mfrac" else "^")
        if y.tag.endswith("}sup"):parts.append("^")
        u=xml_text(y)
        if kind in ("mfrac","msup"):u=u.strip()
        parts.extend((u,y.tail or ""))
    text="".join(parts)
    if kind in ("problem","answer","solution","para","math","mfrac","msup"):
        return " "+text+" "
    return text


def en_check(node):
    p=node.find("{*}problem")
    a=node.find("{*}answer")
    if a is None:a=node.find("{*}solution")
    need(p is not None and a is not None)
    return plain(xml_text(p)),independent_value(xml_text(a))


def zh_check(row,choice):
    lines=[plain(t) for t in row["question"].split("\n") if t.strip()]
    if choice:
        vals=[]
        for expected,s in zip("ABCD",lines[-4:],strict=True):
            need(s[0]==expected)
            pieces=re.split(r"[.:、]",s,maxsplit=1)
            need(pieces[0].strip()==expected)
            vals.append(independent_value(pieces[1]))
        need(len(set(vals))==4)
        lines=lines[:-4]
        answer=vals[ord(row["answer"][0].strip())-ord("A")]
    else:
        answer=independent_value(row["answer"])
    q=re.split(r"[.、]"," ".join(lines),maxsplit=1)[1].strip()
    return q,answer


def main(work):
    approvals()
    root=work/"quantity_next"/"private"
    panel=json.loads((D/"PANEL.json").read_bytes())
    raw={}
    for lang,items in ORIGINS.items():
        for info in items["blobs"]:
            key=info["sha"]
            data=verify(root/(key+".src"),panel["source_data"][key]["sha256"])
            if lang=="en":
                need(b"<!ENTITY" not in data.upper() and b"<!DOCTYPE" not in data.upper())
                entries=ET.fromstring(data).findall(".//{*}exercise")
            else:
                entries=json.loads(data)["example"]
            need(len(entries)==panel["source_data"][key]["rows"])
            raw[key]=entries
    texts=json.loads(verify(root/"questions.json",panel["projection"]["questions.json"]))
    labels=json.loads(verify(root/"labels.json",panel["projection"]["labels.json"]))
    need(encode(texts)==(root/"questions.json").read_bytes())
    need(texts==sorted(texts,key=lambda q:canon.tie(q,True)))
    locs=set()
    kinds=Counter()
    for q,l in zip(texts,labels,strict=True):
        loc=(l["source"],l["ordinal"])
        need(loc not in locs)
        locs.add(loc)
        item=raw[loc[0]][loc[1]]
        fresh,value=en_check(item) if l["lang"]=="en" else zh_check(item,l["kind"]=="mc_numeric")
        need(fresh==q,"source text changed")
        need(str(value)==l["target"],"different reference")
        need(canon.accept(q,l["lang"]) is None)
        need(bool(l["everyday"])==canon.everyday(q,l["lang"]))
        need(not re.search(r"(\x00|\ufffd|</?\w+>|【答案】|正确答案|answer:|solution:)",q,re.I))
        kinds[l["kind"]]+=1
    need(dict(kinds)==panel["sources"])
    corpus,hist,_=old(work)
    need(hist==panel["history"])
    secondary=runpy.run_path(str(D.parent/"quantity_fresh"/"audit.py"))
    keys=secondary["keys"]
    collisions=secondary["compare"](list(map(keys,texts)),list(map(keys,corpus)))
    return dict(previous_rows=len(corpus), verified_pairs=len(locs), checked_by_type=dict(kinds),
                cross_pairs=len(locs)*len(corpus), internal_pairs=len(locs)*(len(locs)-1)//2,overlap=collisions,
                text_failures=0, numeric_failures=0, post_commit_prediction_access=False)


if __name__=="__main__":
    if not __debug__:raise ValueError
    print(json.dumps(main(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
