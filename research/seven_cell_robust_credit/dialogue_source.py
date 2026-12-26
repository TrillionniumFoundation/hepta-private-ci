"""Derive a conditional method proposal problem from the official Google SGD splits."""
from collections import Counter
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys
from sense_prepare import HERE,check,digest,dump,put

VERSION="e852981ae34990f4358979625854259302feaa78"
TREES={"train":"e51ac0bf13ec1b3f76533ae2816d47f4012dd911","dev":"b6cdf2665e8c2968a4dfe3438d3c5c3dea3a99f7",
       "test":"404e6e003a2dd027bcbdc7c2fa0661323c6eca19"}
PLAN="39aa37958eeba59dff965ea491a455e69ee9626cd5538e6590b923f15e799de7"
SIZES={"train":127,"dev":20,"test":34}


def stream(repo,part):
    cmd=["git","-C",str(repo),"--no-lazy-fetch"]
    def git(*args):
        return subprocess.check_output(cmd+list(args))
    root=git("rev-parse",VERSION+":"+part).strip().decode()
    check(root==TREES[part],"SGD source tree")
    table={r.split()[3]:r.split()[2] for r in git("ls-tree",root).decode().splitlines()}
    files=["schema.json"]+[f"dialogues_{i:03}.json" for i in range(1,SIZES[part]+1)]
    check(sorted(files)==sorted(table),"unexpected members")
    with subprocess.Popen(cmd+["cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        for i,title in enumerate(files):
            oid=table[title].encode()
            child.stdin.write(oid+b"\n")
            child.stdin.flush()
            head=child.stdout.readline().split()
            check(len(head)==3 and head[0]==oid and head[1]==b"blob","unavailable SGD data")
            payload=child.stdout.read(int(head[2]))
            proof=sha1(b"blob "+head[2]+b"\0"+payload).hexdigest()
            check(proof==table[title] and child.stdout.read(1)==b"\n","data")
            yield i,json.loads(payload)
        child.stdin.close()
        check(child.wait()==0,"read")


def unpack(repo,part,out):
    check(digest(HERE/"DIALOGUE_PLAN.md")==PLAN,"plan")
    source=stream(repo,part)
    number,records=next(source)
    check(not number,"schema")
    inventory={}
    for service in records:
        key=service["service_name"]
        index={}
        for choice in service["intents"]:
            name=choice["name"]
            check(name not in index,"repeated intent")
            index[name]=[int(choice["is_transactional"])+1,choice["description"]]
        check(key not in inventory and index,"inventory")
        inventory[key]=index
    out.mkdir(mode=0o700)
    paths=[out/name for name in ("free","memory","judge")]
    for p in paths:
        p.mkdir(mode=0o700)
    free,extras,truth=paths
    put(free/"schema.json",dump(inventory))
    identities=set()
    counts=Counter()
    order=0
    with (free/"turns").open("xb") as public,(extras/"turns").open("xb") as history,(truth/"turns").open("xb") as label:
        for file_index,rows in source:
            for dialogue in rows:
                key=dialogue["dialogue_id"]
                check(key not in identities,"dialogue identity")
                identities.add(key)
                turns=dialogue["turns"]
                check(turns and len(turns)%2==0,"dialogue order")
                for t in range(0,len(turns),2):
                    user=turns[t]
                    check(user["speaker"]=="USER","user")
                    services=sorted(set(f["service"] for f in user["frames"]))
                    check(services and all(s in inventory for s in services),"service availability")
                    visible=[order,file_index,len(identities),t//2,services,user["utterance"]]
                    public.write(dump(visible))
                    context=[v["utterance"] for v in turns[max(0,t-3):t]]
                    history.write(dump([order,context]))
                    system=turns[t+1]
                    check(system["speaker"]=="SYSTEM","system")
                    target=sorted([s["service"],s["service_call"]["method"]] for s in system["frames"]
                                  if "service_call" in s)
                    label.write(dump([order,target]))
                    order+=1
                    counts["has_history"]+=int(t>0)
                    counts["multi_service"]+=int(len(services)>1)
                    if part=="train":
                        counts["calls"]+=int(bool(target))
                        counts["multiple"]+=int(len(target)>1)
                        counts["unavailable"]+=int(any(s not in services or m not in inventory[s] for s,m in target))
                        counts["fit" if file_index<=96 else "A"]+=1
    return dict(plan=PLAN,split=part,subjects=len(identities),turns=order,services=len(inventory),
                counts=dict(counts),commit=VERSION,tree=TREES[part],source=digest(Path(__file__)),
                schema=digest(free/"schema.json"),parts={p.name:digest(p/"turns") for p in paths})


def read(path):
    with path.open("rb") as f:
        for i,line in enumerate(f):
            row=json.loads(line)
            check(row[0]==i,"order")
            yield row


if __name__=="__main__":
    print(json.dumps(unpack(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),sort_keys=True,indent=2))
