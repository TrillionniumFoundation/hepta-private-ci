"""Train matched HIA count learners across languages. Content only, no end hazard."""
from collections import defaultdict
from hashlib import sha256
from math import fsum, isfinite, log2
from pathlib import Path
from struct import pack

from hazard_replay import inputs
from massive_panel import LANG, digest, order, read, require, tidy, views
from utf8_content import IMAGE, Kernel, SIZE, encode, frame, train
from utf8_guard import Head, score

STAGES=(0,1,2,4,6)
ORDER=("fallback","base","same1","same2","same4","same","new1","new2","new4","new","pool","omit")
LIMIT=1.e-8


def panel(archive):
    docs=read(archive)
    meta,_=views(docs)
    base,_=inputs(archive)
    english=docs[LANG[0]]
    by=defaultdict(list)
    for i,(part,zone,label,word) in english.items():
        by[part,label].append(i)

    def pick(part,start,stop=None):
        ids=[i for label in meta["actions"] for i in sorted(by[part,label],key=order)[start:stop]]
        return sorted(ids,key=order)

    def aligned(i,j):
        r=docs[LANG[j]][i]
        require(r[:3]==english[i][:3] and r[3].strip(),"aligned content")
        return r[-1]

    source=pick("train",32)[:1068]
    require(len(source)==1068 and len(base)==712,"training sizes")
    cells=[base]
    plan=[dict(count=712,text=digest(base))]
    for start in (0,4):
        for index in range(6):
            j=index%4 if start==0 else index+4
            ids=source[index::6]
            data=[aligned(i,j) for i in ids]
            require(len(ids)==178,"cell quota")
            plan.append(dict(count=len(ids),lang=LANG[j],ids=digest(ids),text=digest(data)))
            cells.append(data)
    prior=pick("train",0)+pick("test",0,64)+pick("dev",0,2)
    history={tidy(docs[lang][i][-1]) for lang in LANG for i in prior}
    require(set(tidy(w) for w in sum(cells,[]))<=history,"history")
    known=set(prior)
    tests={}
    for name,start,stop in (("test",64,80),("dev",2,10)):
        ids=pick(name,start,stop)
        require(len(set(ids)-known)==len(ids)>0,"held out")
        known.update(ids)
        strings=[aligned(i,j) for i in ids for j in range(len(LANG))]
        flags=[tidy(w) not in history for w in strings]
        tests[name]=dict(ids=list(map(int,ids)),classes=len({english[i][2] for i in ids}),
                         words=strings,keep=flags,text=digest(strings))
    return cells,plan,tests


def train_one(job):
    library,phrases=job
    symbol=encode(phrases)
    require(0<len(symbol)<=65536,"kernel input")
    rc,out=Kernel(library).invoke(frame(symbol,[]),SIZE,SIZE)
    oracle=train(symbol)
    require(rc==0 and oracle.raw()==out,"native table")
    return oracle,dict(events=len(symbol),sha256=sha256(out).hexdigest())


def mixture(base,extra):
    """Stable evaluation of the exact mixture, including very unlikely strings."""
    require(all(isfinite(x) and x>=0 for x in (base,*extra)),"finite code")
    m=len(extra)
    if not m:
        return base
    floor=min(base,*extra)
    total=fsum([4*2**(floor-base),*(2**(floor-x) for x in extra)])
    reduced=floor+log2((4+m)/total)
    require(reduced<=base+log2(1+m/4)+LIMIT and
            reduced<=min(extra)+log2(4+m)+LIMIT,"per-sequence regret")
    return reduced


def readout(heads,word,j):
    obs=[score(h,word)["loss"] for h in heads]
    untrained=obs[0]["untrained"]
    require(all(z["untrained"]==untrained for z in obs),"identical fallback")
    base,*rest=[z["mix"] for z in obs]
    matched,new,pooled=rest[:6],rest[6:12],rest[12]
    prefix=[mixture(base,g[:m]) for g in (matched,new) for m in STAGES[1:]]
    # For the six newly introduced languages only, withhold the matching Cell.
    left=mixture(base,[x for i,x in enumerate(new) if i+4!=j])
    values=(untrained,base,*prefix,pooled,left)
    require(len(values)==len(ORDER) and max(values)<=untrained+1+LIMIT,"bounds")
    require(j>=4 or left==prefix[-1],"unchanged baseline group")
    return len(word.encode()),values,tuple(z["mix"] for z in obs[7:13])


def score_slice(job):
    models,words=job
    require(len(words)%10==0,"grouped translations")
    heads=list(map(Head,models))
    return [readout(heads,w,j%10) for j,w in enumerate(words)]


def reduce_group(rows):
    size=sum(z[0] for z in rows)
    require(size>0,"coverage")
    series=dict(zip(ORDER,zip(*(z[1] for z in rows),strict=True),strict=True))
    rate={k:fsum(v)/size for k,v in series.items()}
    pairs={}
    for a,b in [("new","base"),("new","same"),("new","fallback"),("new","pool"),
                ("omit","base"),("omit","fallback")]:
        d=[y-x for x,y in zip(series[a],series[b],strict=True)]
        pairs[a+"-"+b]=[sum(v>LIMIT for v in d),sum(v< -LIMIT for v in d)]
    return dict(n=len(rows),bytes=size,rate=rate,pairs=pairs)


def summarize(record,rows):
    groups=defaultdict(list)
    for i,(keep,row) in enumerate(zip(record["keep"],rows,strict=True)):
        j=i%10
        for k in (LANG[j],"old" if j<4 else "added"):
            groups[k].append(row)
            if keep:
                groups["clean/"+k].append(row)
    require(len(groups)==24,"group count")
    scores={k:reduce_group(v) for k,v in groups.items()}
    failure=defaultdict(list)
    for p in ("","clean/"):
        for j,lang in enumerate(LANG):
            item=scores[p+lang]
            for pair,(w,l) in item["pairs"].items():
                a,b=pair.split("-")
                if j<4:
                    if a=="new" and b in ("base","same") and (item["rate"][a]>item["rate"][b] or w<l):
                        failure["old"].append(p+lang+"/"+pair)
                elif item["rate"][a]>=item["rate"][b] or w<=l:
                    failure[pair].append(p+lang)
        for method in ("new","same"):
            v=scores[p+"added"]["rate"]
            path=[v[x] for x in ("base",method+"1",method+"2",method+"4",method)]
            if any(y>=x for x,y in zip(path,path[1:])):
                failure["growth"].append(p+method)
    return scores,dict(failure)


def run(library,archive,pool,raw=None):
    cells,plan,tests=panel(archive)
    models,attrs=zip(*pool.map(train_one,[(library,data) for data in cells]),strict=True)
    for z,a in zip(plan,attrs,strict=True):
        z.update(a)
    merged=models[0]
    for m in models[7:]:
        merged=merged.merge(m)
    require(merged.raw()==train(encode(cells[0]+sum(cells[7:],[]))).raw(),"pool conservation")
    models=(*models,merged)
    results={}
    for name,p in tests.items():
        words=p.pop("words")
        batches=[(models,words[j:j+200]) for j in range(0,len(words),200)]
        rows=sum(pool.map(score_slice,batches),[])
        scores,failed=summarize(p,rows)
        buf=b"".join(pack("<II18d",int(keep),n,*v,*extras)
                     for keep,(n,v,extras) in zip(p["keep"],rows,strict=True))
        if raw is not None:
            with (Path(raw)/(name+".rows")).open("xb") as fp:
                fp.write(buf)
        p["keep"]=digest(p["keep"])
        results[name]=dict(**p,rates=scores,failed=failed,
            raw=sha256(buf).hexdigest(),count=len(rows))
    return dict(kernel=IMAGE,cells=plan,pooled=sha256(merged.raw()).hexdigest(),panels=results)
