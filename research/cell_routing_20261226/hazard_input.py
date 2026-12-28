"""Construct the public eighth split independently of the training and scoring code."""
from hashlib import sha256
from pathlib import Path
import sys

from massive_panel import LANG,body,digest,order,read,require,tidy,views

# Hash of sorted (source, action) pairs of each published reserve from two to seven.
PREVIOUS=(
    "1b09b014d92624c726a96591783221d67ec801219e9697bce9d58819b1cae56b",
    "022a37d62f3c9439e8c11cd3138c5e9454f68e53635ad92371a9bc53ac4ab06c",
    "ae15934c287ccedfad125d5315b714a4cda89b3e6c89fb3385de55a7d541f8ec",
    "b00be10027122a65dd59bb869e1b7e6f269c58c85ff5e1bc6966baccaa0f0c03",
    "cd3b3fa7977fc35e43232763279095ff224ca8c968d990355b0580a2f9880c63",
    "d4bb54e9ed487b0651ded82539ebfc36e60d2729a39b4f44b995f02c2cc3223b")
PANEL="9a57c12addfde172fa08c6af60cd93bd0ec8c3b81e1de939b0c8cf0e535d8705"
TEXT="f970f32fbe6d7a0dcd47a4b6f5126c327f4f401f41129417781c612a1aec36c3"


def extract(archive):
    docs=read(archive)
    panel,old=views(docs)
    for value,pin in ((panel,PANEL),(old,TEXT)):
        require(sha256(body(value)+b"\n").hexdigest()==pin,"first material")
    used={i for rows in panel["ids"].values() for i,k in rows}
    groups=[[] for _ in panel["actions"]]
    for i,(part,_,action,_) in docs[LANG[0]].items():
        if part=="test":
            groups[panel["actions"].index(action)].append(i)
    boundaries=[4,8,12,16,24,32,40,48]
    for low,high,pin in zip(boundaries[:-1],boundaries[1:],(*PREVIOUS,None),strict=True):
        rows=[[int(i),k] for k,g in enumerate(groups) for i in sorted(g,key=order)[low:high]]
        require(pin is None or digest(sorted(rows))==pin,"previous split")
        rows.sort(key=lambda r:order(str(r[0])))
        ids={i for i,k in rows}
        require(len(ids)==len(rows)>0 and ids.isdisjoint(used),"separate sources")
        used.update(ids)
        words=[]
        for i,k in rows:
            for lang in LANG:
                part,domain,action,phrase=docs[lang][str(i)]
                require(part=="test" and domain==panel["domains"][panel["owners"][k]]
                        and action==panel["actions"][k],"alignment")
                words.append(phrase)
        if pin:
            old.extend(words)
    seen=set(map(tidy,old))
    meta=dict(history=PREVIOUS,selection=rows,count=len(words),text=digest(words),
              normalized="".join(str(int(tidy(t) in seen)) for t in words))
    return meta,words


if __name__=="__main__":
    meta,words=extract(Path(sys.argv[1]))
    for name,v in (("hazard_eighth.json",meta),("eighth_text.json",words)):
        with (Path(sys.argv[2])/name).open("xb") as f:
            f.write(body(v)+b"\n")
