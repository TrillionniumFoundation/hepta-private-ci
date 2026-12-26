"""Replay every compressed budget knot and independently recover the support value envelopes."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns
import zlib

HERE=Path(__file__).parent
LABELS=("flags","agree","partition","ordered")
PRICE=(2,3,5,5)
MODES=("safe","strict","strict_sum","common","visible")


def check(v):
    if not v:
        raise AssertionError("invalid budget witness")


def unpack(cursor):
    body=zlib.decompress(b64decode(cursor["zlib_b64"],validate=True))
    check(sha256(body).hexdigest()==cursor["sha256"])
    return json.loads(body)


def check_list(entries,mode,endpoint):
    check(len({v[0] for v in entries})==len(entries))
    check(all(1<=v[1]<=8 and len(v)==6 for v in entries))
    changes=[sum(v[2:]) for v in entries]
    check(all(v>0 for v in changes) and changes==sorted(changes,reverse=True))
    if mode!="common":
        check(all(min(v[2:])>=0 for v in entries))
    if mode!="strict_sum":
        receipt=endpoint["methods"][mode]
        check(len(changes)==receipt["changed_codes"])
        check([sum(v[j] for v in entries) for j in range(2,6)]==receipt["gain"])
        raw=b"AG01"+bytes([LABELS.index(endpoint["name"]),("safe","strict","common").index(mode)])
        raw+=len(entries).to_bytes(4,"little")
        raw+=b"".join(bytes.fromhex(v[0])+bytes([v[1]]) for v in sorted(entries))
        check(sha256(raw).hexdigest()==receipt["digest"])


def envelope(frontier,cap,mode):
    score=[]
    for i,k in enumerate(LABELS):
        room=(cap-10)//PRICE[i]
        seq=frontier[k][mode]
        if mode=="visible":
            add=[sum(d[:room]) for d in seq]
            used=min(room,max(map(len,seq)))
        else:
            add=[sum(row[j] for row in seq[:room]) for j in range(2,6)]
            used=min(room,len(seq))
        score.append([sum(add),10+used*PRICE[i],k,add])
    return min(score,key=lambda v:(-v[0],v[1],LABELS.index(v[2])))


def verify():
    path=(HERE/"bounds.json").read_bytes()
    data=json.loads(path)
    for name,digest in data["files"].items():
        check(sha256((HERE/name).read_bytes()).hexdigest()==digest)
    board=unpack(data["profiles"])
    nodes=unpack(data["changes"])
    check(data["first"]==nodes["34"])
    check(sorted(map(int,nodes))==data["knots"])
    check(nodes[str(data["knots"][-1])]==data["full"])
    source=json.loads((HERE.parent/"student_teacher_crossguard"/"models.json").read_bytes())
    stop=0
    for tag,items in board.items():
        for j,item in enumerate(LABELS):
            anchor=dict(source["placement"][tag]["table"][item],name=item)
            chart=items[item]
            check([sum(row) for row in chart["visible"]]==anchor["fully_labeled"])
            check(all(c==sorted(c,reverse=True) for c in chart["visible"]))
            for mode in MODES[:-1]:
                check_list(chart[mode],mode,anchor)
            stop=max(stop,10+PRICE[j]*max(len(row) for row in
                     [*chart["visible"],*(chart[m] for m in MODES[:-1])]))
    last=None
    evidence={}
    switches=0
    for cap in range(10,stop+1):
        item=nodes.get(str(cap),last)
        if item!=last:
            switches+=1
        last=item
        for mode in MODES:
            witness={tag:envelope(rows,cap,mode) for tag,rows in board.items()}
            check(witness["012"]==item[mode]["anchor"])
            for depth,record in item[mode]["groups"].items():
                group={k:v for k,v in witness.items() if len(set(k))==int(depth)}
                check(sum(v[0] for v in group.values())==record["total"])
                best=min(group,key=lambda k:(-group[k][0],group[k][1],k))
                check(best==record["best"] and group[best]==record["witness"])
            evidence.setdefault(mode,[]).append(witness["012"][0])
    check(all(values==sorted(values) for values in evidence.values()))
    return dict(source=sha256(path).hexdigest(),through=stop,checked=stop-9,
                menu_changes=switches,profiles=len(board)*len(MODES)*len(LABELS))


if __name__=="__main__":
    check(len(sys.argv)==2)
    a,b=process_time_ns(),perf_counter_ns()
    result=verify()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(dict(total=[process_time_ns()-a,perf_counter_ns()-b]),indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
