"""Fit once, then obtain both decisions before any feedback can arrive."""
from hashlib import sha256
import json,os,resource,sys,time
from pathlib import Path
from lineage_source import check,digest,wire
from reg118_provider import live,MODEL,PIN
from reg123_model import predict

from reg121_freeze import FROZEN,read,sets,DOMAINS

FRAME="feb65e1f29862dcaf75400ff824d8b60ab823c6aeece8db670b49dc466ffb625"
PRIOR="0dfbae3fca51bd7d685773396ec3b2ffc86ed4f185012e36481c5fa431c9638a"


def timing():
    who=resource.getrusage(resource.RUSAGE_SELF)
    model=resource.getrusage(resource.RUSAGE_CHILDREN)
    return [time.monotonic_ns(),round(1e6*(who.ru_utime+who.ru_stime)),round(1e6*(model.ru_utime+model.ru_stime))]


def fixed(frame):
    import numpy,scipy,sklearn
    from sklearn.linear_model import LogisticRegression
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import make_union
    versions=[numpy.__version__,scipy.__version__,sklearn.__version__]
    check(versions==["2.3.5","1.17.0","1.8.0"])
    vectorizer=make_union(TfidfVectorizer(ngram_range=(1,2)),TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5)))
    classify=LogisticRegression(C=2,solver="liblinear",max_iter=2000,random_state=121)
    x=vectorizer.fit_transform([r[2] for r in frame["train"]])
    classify.fit(x,[r[3] for r in frame["train"]])
    check(max(classify.n_iter_)<2000)
    target=vectorizer.transform([r[2] for r in frame["tasks"]])
    return list(zip(map(int,classify.predict(target)),
                    (min(16_000_000,round(1e6*abs(float(v)))) for v in classify.decision_function(target)),
                    strict=True)),dict(features=x.shape[1],iterations=int(max(classify.n_iter_)),
                                                         versions=versions)


def combine(prev,frame):
    check(digest(prev)==PRIOR and digest(frame)==FRAME and prev["train"]==frame["train"])
    f=read("frozen")
    check(digest(f)==FROZEN)
    groups=sets(f["results"])
    ids=[i for d in DOMAINS for m in groups[d]["slots"] for i in m["a"]+m["b"]]
    check(len(ids)==len(set(ids))==192)
    old=[prev["tasks"][i] for i in ids]
    fresh=frame["tasks"]
    check(len(fresh)==1064 and len({r[1] for r in old+fresh})==1256)
    check(all(len(r)==3 and r[0] in DOMAINS for r in old+fresh))
    check([sum(r[0]==d for r in fresh) for d in DOMAINS]==[343,361,360])
    return dict(train=frame["train"],tasks=old+fresh),ids


def run(before,data,model,dest,tag):
    start=timing()
    doc,ids=combine(json.loads(before.read_bytes()),json.loads(data.read_bytes()))
    dest.mkdir(exist_ok=True)
    rows=[]
    journal=dest/"decisions.jsonl"
    if journal.is_file():
        for line in journal.read_bytes().splitlines(keepends=True):
            obj=json.loads(line)
            check(line==wire(obj))
            rows.append(obj)
    begin=len(rows)
    done=dest/"frozen.json"
    check(begin<1256 and not done.exists())
    meta0=timing()
    baseline,params=fixed(doc)
    meta1=timing()
    for i,r in enumerate(rows):
        check(r[:4]==[i,doc["tasks"][i][1],*baseline[i]] and len(r)==9 and r[-1]==1)
    with live(model,dest/(tag+".server")) as port,journal.open("ab",buffering=0) as log:
        opened=timing()
        for i in range(begin,len(baseline)):
            domain,key,text=doc["tasks"][i]
            row=[i,key,*baseline[i],*predict(port,text)]
            payload=wire(row)
            check(log.write(payload)==len(payload))
            rows.append(row)
            if (i+1)%32==0:
                os.fsync(log.fileno())
                print("sealed",i+1,flush=True)
        os.fsync(log.fileno())
        closed=timing()
    end=timing()
    result=dict(frame=FRAME,prior=PRIOR,model=MODEL,pin=PIN,fixed=params,ab=digest(ids),
                orders=digest([x[1] for x in rows]),results=[r[2:] for r in rows],
                journal=sha256(journal.read_bytes()).hexdigest())
    with done.open("xb") as out:
        out.write(wire(result))
    cost=dict(begin=begin,end=len(rows),clock=[start,meta0,meta1,opened,closed,end],
              model_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
              host_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              frozen=digest(result))
    with (dest/(tag+".cost")).open("xb") as out:
        out.write(wire(cost))
    print("complete",begin,len(rows),digest(result),flush=True)


if __name__=="__main__":
    os.umask(0o077)
    run(*map(Path,sys.argv[1:5]),sys.argv[5])
