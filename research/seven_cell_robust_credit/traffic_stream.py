"""Hold back every numerical observation until the order vector has reached the supervisor."""
from collections import Counter
import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys

from sense_prepare import HERE,check,digest,pin
from station_data import START,public
from traffic_policy import OFFER,PLAN,WIRE

SOURCE = "ea702d75cc2258d9d7dd35ca8e5e2539d71f3140"
TREES = {"realTraffic":("09a836b3bf4c640f3c91352b1a9de50415fa480d",7),
         "realAdExchange":("efb5791af65b87f432903128ca07c7c7381e951b",6)}


def sources(mode,repo):
    if mode=="warm":
        rows = public(repo,1)
        for j in (0,6):
            x = [r[j] for r in rows[:2600]]
            for end in (False,True):
                yield dict(label="warm-"+str(j)+("-alt" if end else "")),x[:-2]+[v//2 if end else v for v in x[-2:]]
        return
    tree,count = TREES[mode]
    def git(*args):
        return subprocess.check_output(["git","-C",repo,"--no-lazy-fetch",*args])
    check(git("rev-parse",SOURCE+":data/"+mode).decode().strip()==tree,"directory")
    files = git("ls-tree","-z",tree).split(b"\0")[:-1]
    check(len(files)==count,"file count")
    for entry in files:
        tags,name = entry.split(b"\t")
        perm,kind,oid = tags.split()
        check(perm==b"100644" and kind==b"blob" and name.endswith(b".csv"),"public member")
        blob = git("cat-file","blob",oid)
        check(sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest().encode()==oid,"member")
        step = Counter()
        table = csv.reader(blob.decode("utf-8-sig").splitlines())
        check([v.strip() for v in next(table)]==["timestamp","value"],"schema")
        values = []
        for stamp,value in table:
            date = datetime.fromisoformat(stamp.strip())
            if values:
                step[(date-last).total_seconds()] += 1
            last = date
            values.append(round(Decimal(value.strip())*1000000))
        check(450<=len(values)<=30000 and max(map(abs,values))<=1<<50,"signal")
        notes = dict(equal=step[0],reversed=sum(v for k,v in step.items() if k<0),
                     off_mode=sum(step.values())-max(step.values()),distinct=len(step))
        yield dict(label=name.decode(),oid=oid.decode(),clock=notes),values

def supervise(x,file,paths):
    source = b"".join(OFFER.pack(v) for v in x)
    cmd = [sys.executable,"-B","-E","-s",HERE/"traffic_policy.py",*paths,str(len(x))]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        try:
            child.stdin.write(source[:OFFER.size*START])
            child.stdin.flush()
            with file.open("xb") as sink:
                for t in range(START,len(x)-1):
                    action = child.stdout.read(WIRE.size)
                    check(len(action)==WIRE.size,"move before disclosure")
                    sink.write(action)
                    sink.flush()
                    child.stdin.write(OFFER.pack(x[t]))
                    child.stdin.flush()
            child.stdin.write(OFFER.pack(x[-1]))
            child.stdin.close()
            result = json.loads(child.stdout.read())
            check(child.wait()==0,"child")
        except BaseException:
            child.kill()
            raise
    check(pin(source)==result["source"] and result["issued"]==digest(file),"transcript")
    return result


def run(mode,repo,out,paths):
    check(digest(HERE/"TRAFFIC_PLAN.md")==PLAN,"plan")
    out.mkdir(mode=0o700)
    rows = []
    for i,(metadata,x) in enumerate(sources(mode,repo)):
        trial = supervise(x,out/str(i),paths)
        if mode=="warm" and i%2:
            prev = rows[-1]["trial"]
            check(all(trial[k]==prev[k] for k in ("issued","states","init","parent")) and
                  trial["source"]!=prev["source"] and trial["arms"]!=prev["arms"],"future change")
        rows.append(dict(meta=metadata,trial=trial))
    names = ["traffic_policy.py","traffic_stream.py","traffic_judge.py","station_data.py",
             "station_controller.py","station_validate.py","station_online.py","station_kernel.json",
             "evidence_kernel.json","station_validate.json","station_fit.py","year_data.py","year_kernel.json"]
    return dict(mode=mode,plan=PLAN,code={k:digest(HERE/k) for k in names},rows=rows)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),list(map(Path,sys.argv[4:]))),
                     sort_keys=True,indent=2))
