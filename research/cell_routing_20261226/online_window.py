"""Reserve later source ids and derive a six-language stream of public characters."""
from collections import defaultdict
from pathlib import Path
import sys

from block_sources import normalized
from massive_panel import PIN,body,digest,keyset,order,read,require

LANGS=("en-US","de-DE","es-ES","fr-FR","pt-PT","tr-TR")
WINDOW=(144,176)


def reserve(docs):
    src=docs["en-US"]
    _,labels,_,_=keyset(src)
    history=set()
    groups=defaultdict(list)
    for key,row in src.items():
        require(all(docs[lang][key][:3]==row[:3] for lang in LANGS),"parallel labels")
        if row[0]=="test":
            groups[row[2]].append(key)
        else:
            history.add(key)
    keys=[]
    for label in labels:
        z=sorted(groups[label],key=order)
        history.update(z[:WINDOW[0]])
        keys.extend(z[slice(*WINDOW)])
    keys.sort(key=order)
    require(keys and len(set(keys))==len(keys) and set(keys).isdisjoint(history),"window")
    prior={normalized(docs[lang][k][3]) for k in history for lang in LANGS}
    data={}
    details={}
    for lang in LANGS:
        rows=[]
        seen=set()
        skip=dict(prior=0,empty=0,repeat=0)
        for k in keys:
            s=normalized(docs[lang][k][3])
            if not s:
                skip["empty"]+=1
            elif s in prior:
                skip["prior"]+=1
            elif s in seen:
                skip["repeat"]+=1
            else:
                seen.add(s)
                rows.append((k,s))
        require(len(rows)+sum(skip.values())==len(keys),"accounting")
        data[lang]=[s for k,s in rows]
        details[lang]=dict(rows=len(rows),events=sum(len(s)+1 for k,s in rows),
                           starts=sum(len(s)>=7 for k,s in rows),omissions=skip,
                           kept=digest(rows),texts=digest(data[lang]))
    manifest=dict(source=PIN,sources=len(keys),ids=digest(keys),window=list(WINDOW),aligned=details,
                  history=digest(sorted(history,key=order)))
    return manifest,data


if __name__=="__main__":
    manifest,data=reserve(read(Path(sys.argv[1])))
    with Path(sys.argv[2]).open("xb") as out:
        out.write(body(data))
    sys.stdout.buffer.write(body(manifest)+b"\n")
