"""Split only the pinned dialogue data into free, history and scoring channels."""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys

from sense_prepare import HERE,check,digest,dump,put,pin

REV="fe0c8e65cfcd8462bd33c86e35f21addc84ca82b"
DIR="data/MultiWOZ_2.2/"
TREES={"train":"5a2a9be02b502f1aa8ddee1a593cec7ad6b19cbf","dev":"54ced820025827cc3b9445c07e2c17c453fca508",
       "test":"c002d5a5eac976e8c056d026de799e8f424e3a15"}
PLAN="e825f320162f2559c4c1ebd821099721856685b0af2abfe3832a71cfb14f68d4"


def stream(repo,part):
    cmd=["git","-C",repo,"--no-lazy-fetch"]
    def git(*args):
        return subprocess.check_output(cmd+list(args))
    tree=git("rev-parse",REV+":"+DIR+part).strip().decode()
    check(tree==TREES[part],"dialogue split")
    for i,row in enumerate(git("ls-tree",tree).decode().splitlines(),1):
        mode,kind,oid,name=row.split()
        check((mode,kind,name)==("100644","blob",f"dialogues_{i:03}.json"),"members")
        blob=git("cat-file","blob",oid)
        check(sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest()==oid,"source object")
        for d in json.loads(blob):
            yield i,d


def collect(repo,part,dest):
    check(digest(HERE/"TRACE_PLAN.md")==PLAN,"protocol")
    dest.mkdir(mode=0o700)
    ids=set()
    stat=Counter()
    count=0
    files=Counter()
    with ExitStack() as opened:
        ports={}
        for name in ["free","memory","judge"]:
            d=dest/name
            d.mkdir(mode=0o700)
            ports[name]=opened.enter_context((d/"turns").open("xb"))
        for key,d in stream(repo,part):
            ref=d["dialogue_id"]
            check(ref not in ids,"unique dialogue")
            ids.add(ref)
            seq=[]
            age=0
            for turn in d["turns"]:
                check(turn["speaker"]==("USER" if len(seq)%2==0 else "SYSTEM"),"chronology")
                s=turn["utterance"]
                check(type(s) is str,"text")
                if turn["speaker"]=="USER":
                    acts=sorted({r["state"]["active_intent"] for r in turn["frames"]}-{"NONE"})
                    check(all(type(value) is str and value for value in acts),"labels")
                    ports["free"].write(dump([count,key,len(ids),age,[],s]))
                    ports["memory"].write(dump([count,seq[-3:]]))
                    ports["judge"].write(dump([count,acts]))
                    if part=="train":
                        stat["fit" if key<=12 else "A"]+=1
                        stat["many"]+=int(len(acts)>1)
                    files[key]+=1
                    count+=1
                    age+=1
                seq.append(s)
    check(count and sum(files.values())==count,"nonempty")
    return dict(part=part,source=digest(Path(__file__)),protocol=PLAN,commit=REV,split=TREES[part],
                turns=count,subjects=len(ids),files=dict(files),stats=dict(stat),
                parts={key:digest(dest/key/"turns") for key in ports},identities=pin(dump(sorted(ids))))


def rows(file):
    with file.open("rb") as f:
        for i,line in enumerate(f):
            item=json.loads(line)
            check(item[0]==i,"order")
            yield item


if __name__=="__main__":
    print(json.dumps(collect(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),sort_keys=True,indent=2))
