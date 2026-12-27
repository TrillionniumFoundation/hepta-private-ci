"""Lock current-only, cold and exact incomplete-state decisions without successor labels."""
from collections import Counter
from itertools import permutations
from pathlib import Path
from hashlib import sha256
from struct import unpack
import json
import sys
from time import perf_counter_ns, process_time_ns
import numpy as np

from .policy import FIELDS, snapshot, guarded, check
from .mapping import HERE, digest, decode, h
from ..student_teacher_crossdeadline.actions import GAPS
from ..student_teacher_crossdeadline.pair import seals

REGISTER = HERE/"mapping.json"
PREVIOUS = HERE.parent/"student_teacher_crosscert"/"actions.json"
ORDERS = tuple(permutations(range(3)))


def unpack_pair(stream):
    table = []
    for full in (False,True):
        n = stream.read(1)
        table.append(decode(n+stream.read(n[0]*(2+int(full))),full))
    check(table[0]=={k:v//8 for k,v in table[1].items()})
    return table


def measure(total,tag,begin):
    cpu,wall=h.elapsed(begin)
    total[tag+"_cpu"]+=cpu
    total[tag+"_wall"]+=wall


def collect(packet, sidecar, early, ledger, output):
    notes = json.loads(REGISTER.read_bytes())
    prior = json.loads(PREVIOUS.read_bytes())
    receipt = seals(ledger)
    check(digest(packet)==notes["packet"]==prior["packet"] and digest(sidecar)==notes["archive"])
    check(digest(early)==prior["early"])
    for f,val in notes["files"].items():
        check(digest(HERE/f)==val)
    rank = 0
    seal = sha256()
    timings = Counter()
    stats = []
    with packet.open("rb") as src, sidecar.open("rb") as extra, early.open("rb") as sealed, \
            ledger.open("rb") as controls,output.open("xb") as out:
        check(src.read(4)==b"HED1" and extra.read(4)==b"MKR1" and controls.read(4)==b"DLC1")
        out.write(b"HBR1")
        for item,base in zip(notes["records"],receipt["panels"],strict=True):
            header = extra.read(10)
            check(src.read(10)==header and controls.read(10)==header)
            n,u,jobs = unpack("<IIH",header)
            check((n,u,jobs)==(base["events"],base["states"],468))
            check(src.read(2*n)==controls.read(2*n))
            src.seek(2*n,1)
            benchmark = np.frombuffer(controls.read(63*u),np.uint8).reshape(u,9,7)
            current = np.frombuffer(extra.read(2*u),dtype="<u2").astype(np.int64)
            states,inverse=np.unique(current,return_inverse=True)
            values=np.zeros((u,9,len(FIELDS)),dtype=np.uint16)
            for _ in range(jobs):
                start=h.now()
                small,exact=unpack_pair(extra)
                measure(timings,"mapping",start)
                src.seek(1,1)
                rows=np.frombuffer(src.read(168),np.uint8).reshape(6,4,7)
                req=np.frombuffer(src.read(6*u),np.uint8).reshape(u,6)
                src.seek(u,1)
                a,b,_=ORDERS[rank%6]
                half=rank//6%2
                rank+=1
                for step in (3,5):
                    if step==3:
                        gap=3<<(b*2)
                        final=[2*s+1-half for s in range(3)]
                    else:
                        gap=1<<(2*a+half)
                        final=list(range(6))
                    visible=[i for i in final if not gap>>i&1]
                    known=rows[visible].reshape(-1,7).copy()
                    relation=rows[[i for i in range(6) if gap>>i&1],:,:6].reshape(-1,6).copy()
                    old=np.frombuffer(sealed.read(3*u),np.uint8).reshape(u,3)
                    start=h.now()
                    now,found,candidate=snapshot(known,req,states,inverse,small,exact)
                    measure(timings,"immediate",start)
                    start=h.now()
                    hard,pre=guarded(known,req,states,inverse,relation,small,permission=True)
                    measure(timings,"exact_relation",start)
                    start=h.now()
                    bare,wide=guarded(known,req,states,inverse,None,small,permission=True)
                    measure(timings,"dictionary",start)
                    check(np.array_equal(old,np.column_stack([now[:,0],wide,pre])))
                    check(np.all((bare==2)|(bare==hard)))
                    check(not np.any(bare==1))
                    check(np.all((pre!=1)|(hard==1)))
                    # The early stream never sees late reports, successor labels or listener scores.
                    first=np.column_stack([now,hard,bare,found,candidate]).astype(np.uint8)
                    seal.update(first)
                    start=h.now()
                    late,late_found,late_candidate=snapshot(rows[final].reshape(-1,7),req,states,
                                                            inverse,small,exact)
                    measure(timings,"cold",start)
                    check(np.all((hard==2)|(hard==late[:,1])))
                    check(np.all((pre==2)|(pre==late[:,0])))
                    block=np.column_stack((now,late,now!=late,hard==1,hard==2,pre==1,pre==2,
                                           bare==1,bare==2,wide==2,found,candidate,late_found,late_candidate))
                    values[:,GAPS.index(gap)]+=block
            check(np.all(values<=156))
            for j,name in enumerate(("confirmed","cold","mismatch","prior_bare_delay","prior_delay","prior_hard")):
                field = {"confirmed":"current","cold":"cold_current","mismatch":"mismatch_current"}.get(name,name)
                check(np.array_equal(values[:,:,FIELDS.index(field)],benchmark[:,:,j+1]))
            body=values.astype(np.uint8).tobytes()
            out.write(body)
            stats.append(dict(intent=item["intent"],mode=item["mode"],states=u,events=n,
                              totals=values.sum(axis=(0,1)).tolist(),stamp=sha256(body).hexdigest()))
        check(rank==2808 and not any(file.read(1) for file in (src,extra,controls,sealed)))
    return dict(receipts=dict(registration=digest(REGISTER),ledger=digest(ledger),packet=digest(packet)),
                files={k:digest(HERE/k) for k in ("policy.py","actions.py","test_policy.py")},
                columns=FIELDS,partial=seal.hexdigest(),archive=digest(output),records=stats,
                bytes=output.stat().st_size),timings


if __name__=="__main__":
    check(len(sys.argv)==7)
    cpu,wall=process_time_ns(),perf_counter_ns()
    result,parts=collect(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall],parts=parts),
                         sort_keys=True,indent=2),file=stream)
    print(json.dumps(result,sort_keys=True,indent=2))
