"""Out-of-source transfer. Train the two-way text model on the original 600 labels only."""
from hashlib import sha256
from pathlib import Path
import json,os,resource,sys,time
from reg123_pair import fixed,timing,PRIOR
from reg118_provider import MODEL,PIN,live
from reg123_model import predict
from lineage_source import wire,digest,check

FRAME="8f9df18e3706b0c40ffd4a5cef6c2da9add4bfc12a2dd744bb05c38573bc2bf8"
COUNT=10626
SHARD=1200


def masked(before,new):
    check(digest(before)==PRIOR and digest(new)==FRAME)
    test=new["tasks"]
    check(len(test)==COUNT and all(len(r)==2 for r in test))
    keys=[k for k,t in test]
    check(sorted(set(keys))==keys)
    return dict(train=before["train"],tasks=[["cornell",key,text] for key,text in test])


def main(old,source,server,dest,tag):
    start=timing()
    combined=masked(json.loads(old.read_bytes()),json.loads(source.read_bytes()))
    dest.mkdir(exist_ok=True)
    decisions=dest/"decisions.jsonl"
    done=dest/"frozen.json"
    rows=[]
    if decisions.exists():
        for line in decisions.read_bytes().splitlines(keepends=True):
            r=json.loads(line)
            check(line==wire(r))
            rows.append(r)
    begin=len(rows)
    check(begin<COUNT and not done.exists())
    meta0=timing()
    pred,params=fixed(combined)
    meta1=timing()
    for i,r in enumerate(rows):
        check(r[:4]==[i,combined["tasks"][i][1],*pred[i]] and len(r)==9 and r[-1]==1)
    with live(server,dest/(tag+".server")) as port,decisions.open("ab",buffering=0) as log:
        opened=timing()
        for i in range(begin,COUNT):
            _,uid,text=combined["tasks"][i]
            row=[i,uid,*pred[i],*predict(port,text)]
            body=wire(row)
            check(log.write(body)==len(body))
            rows.append(row)
            if (i+1)%100==0:
                os.fsync(log.fileno())
                print("sealed",i+1,flush=True)
        os.fsync(log.fileno())
        closed=timing()
    pieces=[]
    for j in range(0,COUNT,SHARD):
        part=[r[2:] for r in rows[j:j+SHARD]]
        name="reg124_data"+str(j//SHARD)+".json"
        with (dest/name).open("xb") as out:
            out.write(wire(part))
        pieces.append([name,len(part),digest(part)])
    index=dict(frame=FRAME,prior=PRIOR,model=MODEL,pin=PIN,fixed=params,parts=pieces,
               orders=digest([r[1] for r in rows]),journal=sha256(decisions.read_bytes()).hexdigest())
    with done.open("xb") as out:
        out.write(wire(index))
    stop=timing()
    cost=dict(begin=begin,end=len(rows),clock=[start,meta0,meta1,opened,closed,stop],
              model_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
              host_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,frozen=digest(index))
    with (dest/(tag+".cost")).open("xb") as out:
        out.write(wire(cost))
    print("complete",begin,len(rows),digest(index),flush=True)


if __name__=="__main__":
    os.umask(0o077)
    main(*map(Path,sys.argv[1:5]),sys.argv[5])
