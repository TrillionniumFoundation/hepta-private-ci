"""Fit once, then obtain both decisions before any feedback can arrive."""
from hashlib import sha256
import json,os,resource,sys,time
from pathlib import Path
from lineage_source import check,digest,wire
from reg118_provider import live,MODEL,PIN
from reg121_model import predict

FRAME="0dfbae3fca51bd7d685773396ec3b2ffc86ed4f185012e36481c5fa431c9638a"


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
    return list(map(int,classify.predict(target))),dict(features=x.shape[1],iterations=int(max(classify.n_iter_)),
                                                         versions=versions)


def run(data,model,dest,tag):
    start=timing()
    raw=data.read_bytes()
    check(sha256(raw).hexdigest()==FRAME)
    doc=json.loads(raw)
    check(len(doc["tasks"])==1296 and len(doc["train"])==600 and all(len(v)==3 for v in doc["tasks"]))
    dest.mkdir(exist_ok=True)
    rows=[]
    previous=dest/"decisions.jsonl"
    if previous.is_file():
        for line in previous.read_bytes().splitlines(keepends=True):
            row=json.loads(line)
            check(wire(row)==line)
            rows.append(row)
    begin=len(rows)
    done=dest/"frozen.json"
    check(begin<1296 and not done.exists())
    meta0=timing()
    baseline,params=fixed(doc)
    meta1=timing()
    for i,r in enumerate(rows):
        check(r[0]==i and r[1]==doc["tasks"][i][1] and r[2]==baseline[i] and r[3] in (0,1) and r[5]==1)
    with live(model,dest/(tag+".server")) as port,previous.open("ab",buffering=0) as log:
        opened=timing()
        for i in range(begin,len(baseline)):
            domain,uid,text=doc["tasks"][i]
            bit,total,count=predict(port,text)
            row=[i,uid,baseline[i],bit,total,count]
            record=wire(row)
            check(log.write(record)==len(record))
            rows.append(row)
            if (i+1)%36==0:
                os.fsync(log.fileno())
                print("sealed",i+1,flush=True)
        closed=timing()
    end=timing()
    result=dict(frame=FRAME,model=MODEL,pin=PIN,fixed=params,orders=digest([x[1] for x in rows]),
                results=[[p,q,nt,k] for i,uid,p,q,nt,k in rows],journal=sha256(previous.read_bytes()).hexdigest())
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
    run(*map(Path,sys.argv[1:4]),sys.argv[4])
