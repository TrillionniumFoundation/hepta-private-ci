"""Second pass over retained rows. Verify answer routing and detect any lexical overlap."""
from collections import Counter
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys
import unicodedata

D=Path(__file__).resolve().parent
L=json.loads((D/"LOCK.json").read_bytes())


def need(ok):
    if not ok:
        raise ValueError("projection audit failed")


def read(path,digest):
    data=path.read_bytes()
    need(hashlib.sha256(data).hexdigest()==digest)
    return data


def val(s):
    # Independent exact conversion, using the source selected by the supplied answer letter.
    token=unicodedata.normalize("NFKC",s).replace("−","-").replace(",","").strip().lower()
    token=re.sub(r"^(rs[.]?|[$£₹])\s*","",token)
    token=re.sub(r"\s*[a-z/]+$","",token)
    if "/" in token:
        a,b=token.split("/")
        return Fraction(int(a),int(b))
    return Fraction(Decimal(token))


def keys(s):
    z=unicodedata.normalize("NFKC",s).casefold()
    z=re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", z)
    token=r"[0-9]+(?:[.][0-9]+)?|[.][0-9]+"
    nums=tuple(Decimal(m[0]) for m in re.finditer(token,z))
    a="".join(filter(str.isalnum,z))
    b="".join(c for c in re.sub(token,"#",z) if c=="#" or c.isalnum())
    return a,b,nums if len(nums)>=4 and len(set(nums))>=3 else ()


def grams(z):
    return set(zip(z,z[1:],z[2:]))


def compare(left,right):
    # Use a different pair-counting route from prepare.py; retain no matched text or row index.
    out={}
    for i,name in enumerate(("text","template","number_order")):
        corpus={x[i] for x in right if x[i]}
        collisions=0
        prior=set()
        for x in left:
            if x[i] and (x[i] in prior or x[i] in corpus):
                collisions+=1
            prior.add(x[i])
        need(not collisions)
        out[name+"_hits"]=collisions
        if i==2:
            continue
        sets=[grams(x[i]) for x in right+left]
        max_ratio=Fraction()
        near=0
        cross=0
        for j,u in enumerate(sets[len(right):],len(right)):
            m=len(u)
            for k in range(j):
                v=sets[k]
                n=len(v)
                if min(m,n)*5<max(m,n)*3:
                    continue
                p=len(u&v)
                q=m+n-p
                if q and p*5>=q*3:
                    if p*5>=q*4:
                        raise ValueError("duplicate in independent pass")
                    near+=1
                    cross+=int(k<len(right))
                    max_ratio=max(max_ratio,Fraction(p,q))
        out[name+"_pairs_at_least_0_60"]=near
        out[name+"_versus_old_at_least_0_60"]=cross
        out[name+"_maximum_if_at_least_0_60"]=str(max_ratio) if near else None
    return out


def audit(root,folder):
    src={path:[json.loads(line) for line in read(folder/path,meta["sha256"]).splitlines()]
         for path,meta in L["traces"].items()}
    questions=json.loads(read(folder/"questions.json",L["projection"]["questions.json"]))
    labels=json.loads(read(folder/"labels.json",L["projection"]["labels.json"]))
    counts=Counter()
    checked=set()
    for question,r in zip(questions,labels,strict=True):
        tag=r["source"],r["index"]
        need(tag not in checked)
        checked.add(tag)
        item=src[tag[0]][tag[1]]
        if r["lang"]=="en":
            need(question==item["question"])
            raw=item["options"][ord(item["correct"])-65]
            answer=val(re.split(r"[).:]",raw,maxsplit=1)[1])
        else:
            need(question==item["input"] and r["lang"]=="zh")
            answer=val(item["golden"])
        need(answer==Fraction(r["target"]))
        counts[r["lang"]]+=1
    need(dict(counts)==L["counts"])
    # Baseline source extraction is shared. Normalisation and every pair check are recomputed locally.
    old=runpy.run_path(str(D/"prepare.py"))["old"]
    prior, corpus=old(root)
    need(prior==L["old"])
    matches=compare(list(map(keys,questions)),list(map(keys,corpus)))
    return dict(checked_projection=len(checked), source_answers=dict(counts), old_rows=len(corpus),
                new_vs_old_pairs=len(corpus)*len(checked),new_internal_pairs=len(checked)*(len(checked)-1)//2,
                collision_scan=matches)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
