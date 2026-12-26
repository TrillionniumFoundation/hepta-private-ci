"""Map all (prefix histogram, peer count) pairs to an action and calibrated price."""
from pathlib import Path
from struct import Struct
import json
import sys

from ..student_teacher_bit import infer as i

r,g,a,k,p,b,x,m,np,check = i.r,i.g,i.a,i.k,i.p,i.b,i.x,i.m,i.np,i.check
HERE = Path(__file__).parent
N = b.q.c.LIMIT
WORD = Struct("<I")
FILES = ("PLAN.md","__init__.py","pack.py","test_pack.py","../student_teacher_bit/lookup.json",
         "../student_teacher_bit/law.py","../student_teacher_bit/infer.py",
         "../student_teacher_exchange/policies.py","../student_teacher_response/selection.json",
         "../student_teacher_response/policy.py","../student_teacher_stopping/selection.json")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def encode(arm,price):
    check(arm==-1 or (0<=arm<m.K and 0<price<1<<17))
    return 0 if arm==-1 else (arm+1)+8*price


def row(index,lookup,table):
    hist = b.q.c.unpack(index.to_bytes(2,"little"))
    values = k.array([b.q.p.prior.relative(hist)])
    mass = values*(np.asarray(a.BASE,dtype=k.F)/a.D)
    joint = mass*lookup
    weights = b.rounded(joint/joint.sum(axis=1,keepdims=True))
    positions = [keys[index] for keys in table.words]
    fees = [int(prices[id_]) for prices,id_ in zip(table.prices,positions,strict=True)]
    expected = np.stack([raw[j] for raw,j in zip(table.answers,positions,strict=True)])
    weighted = expected.astype(np.int64)*np.asarray(g.a.MARGINS,dtype=np.int64)
    scores = i.u.amounts(weights,np.broadcast_to(weighted,(m.P,m.K,g.a.COUNT)))
    choices = [b.best(v)[0] for v in scores]
    return [encode(arm,fees[arm]) for arm in choices]


def lines(words):
    check(len(words)==m.P and all(0<=v<1<<20 for v in words))
    return tuple((v<<6)+j for j,v in enumerate(words) if j+1==m.P or v!=words[j+1])


def construct(matrix):
    check(matrix.ndim==2 and matrix.shape[1]==m.P)
    positions,entries = [],[]
    known = {}
    segments = high = 0
    for row in matrix.tolist():
        encoded = lines(row)
        segments += len(encoded)
        high = max(high,len(encoded))
        if encoded not in known:
            known[encoded] = len(entries)
            entries.extend(encoded)
        positions.append(known[encoded])
    body = np.asarray(positions+entries,dtype="<u4").tobytes()
    bound = max(entries)>>9
    check(len(entries)<1<<32 and bound<1<<17)
    info = dict(rows=len(positions),unique=len(known),segments=segments,runs=len(entries),
                max_runs=high,max_price=bound,raw=matrix.nbytes,unique_only=4*(len(positions)+m.P*len(known)),
                runs_only=4*(len(positions)+segments),both=len(body),directory=4*len(positions),
                packed=x.digest(body),direct=x.digest(matrix.astype("<u4").tobytes()))
    return body,info


def decode(data,index,count,rows=N):
    check(0<=index<rows and 0<=count<m.P and len(data)%4==0 and len(data)>4*rows)
    cursor = rows+WORD.unpack_from(data,index*4)[0]
    before = -1
    for _ in range(m.P):
        check(4*(cursor+1)<=len(data))
        whole = WORD.unpack_from(data,cursor*4)[0]
        end = whole&63
        check(before<end<m.P)
        ticket = whole>>6
        if end>=count:
            check(ticket==0 or ((ticket&7)>0 and 0<ticket>>3<1<<17))
            return ticket
        cursor += 1
        before = end
    raise ArithmeticError("missing interval")


def run(paths):
    files = identity()
    start = x.source.timestamp()
    model = json.loads((a.HERE/"lookup.json").read_bytes())
    check(model["files"]==a.identity() and model["selected"]==6)
    lookup = a.restore(model["lookup"])
    _,response,(earlier,_,_) = r.sources()
    clocks = {}
    noted = x.source.timestamp()
    with g.a.library() as (fn,cc), b.c.library() as (dll,prior_cc):
        check(cc==response["compiler"] and prior_cc==earlier["compiler"])
        clocks["build"] = p.interval(noted)
        table,metadata,clocks["prepare"] = b.prepare(dll,fn,earlier)
        check(metadata==response["profiles"])
    noted = x.source.timestamp()
    matrix = np.empty((N,m.P),dtype="<u4")
    for j in range(N):
        matrix[j] = row(j,lookup,table)
        if (j+1)%8192==0:
            print(j+1,N,round(p.interval(noted)["wall"]/1e9,3),file=sys.stderr,flush=True)
    clocks["compile"] = p.interval(noted)
    del table
    noted = x.source.timestamp()
    packed,summary = construct(matrix)
    clocks["pack"] = p.interval(noted)
    noted = x.source.timestamp()
    count = 0
    for j in range(N):
        for v in range(m.P):
            check(decode(packed,j,v)==int(matrix[j,v]))
            count += 1
    clocks["verify"] = p.interval(noted)
    check(files==identity() and count==2827440)
    with paths[0].open("xb") as model_file,paths[1].open("xb") as raw:
        model_file.write(packed)
        raw.write(matrix.tobytes())
    clocks["all"] = p.interval(start)
    return dict(files=files,summary=summary,checked=count,actions=np.bincount((matrix&7).ravel(),minlength=8).tolist()),clocks


if __name__=="__main__":
    report,cost = run(tuple(map(Path,sys.argv[2:4])))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(cost,indent=2,sort_keys=True),file=f)
    print(json.dumps(report,indent=2,sort_keys=True))
