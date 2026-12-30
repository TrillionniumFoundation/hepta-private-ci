"""Recreate project document, auxiliary source and machine result queues. Never import artifacts."""
from pathlib import Path
from hashlib import sha256,sha1
import re,json,argparse
from collections import Counter

INDEX="44a3ecfac653b3274fcc44116f5cdb81ae3567c289fe884399bec68d59479eed"
RELEVANT=re.compile(r"the[t]a|parameter.?field|pft|weight.?edit|hepta.?cell|neuron|(?:^|[/._-])rsi|renewal|stem|hepta.?organ|recurrence|transfer|ablat|holdout|wide.?probe|elimination|prior.?failure|baseline",re.I)
SENSITIVE=re.compile(r"(?:^|[/._-])(?:secret|password|credential|auth_token|api_key|private_key|oauth|session_cookie)s?(?:[/._-]|$)",re.I)


def generate(index):
    if sha256(index.read_bytes()).hexdigest()!=INDEX:
        raise ValueError("wrong inventory")
    parts={"text":[],"records":[],"pdf":[],"other":[]}
    for raw in index.open():
        blob,group,origin,tags,aliases=json.loads(raw)
        if group not in ("documents","aux_source","cython","machine_records"):
            continue
        path,tips=min(aliases,key=lambda x:(not RELEVANT.search(x[0]),x[0]))
        item=[path,blob,0,min(tips)]
        if any(SENSITIVE.search(a[0]) for a in aliases):
            cat="other"
        elif group=="machine_records":
            cat="records"
        elif path.lower().endswith(".pdf"):
            cat="pdf"
        else:
            cat="text"
        parts[cat].append(item)
    for rows in parts.values():
        rows.sort(key=lambda x:(not RELEVANT.search(x[0]),x[0],x[1]))
    return parts


def main(index,out):
    for key,rows in generate(index).items():
        data=json.dumps(rows,ensure_ascii=False,separators=(',',':')).encode()+b'\n'
        (out/("pending_hcsn_"+key+".json")).write_bytes(data)
        print(key,len(rows),sha256(data).hexdigest())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("index",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    main(a.index,a.out)
