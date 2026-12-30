"""Move known reference API arguments across the fixed 0.1B terminal codec.

Nothing in this file calls a service, attempts to choose parameters from text
or receives a real-world request. Raw records are retained only in RAM.
"""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import argparse
import sys
import json
import warnings
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import task_frames as t
import dialogue_fields
import card_temporal as fast
check=t.check


def refused(op):
    try:
        op()
    except ValueError:
        return 1
    raise ValueError("negative control accepted")


def main(kit,corpus,schema,prior):
    sys.path.insert(0,str(kit.resolve()))
    import role_stream as rs
    import edge_precision as ep
    warnings.simplefilter("error",RuntimeWarning)
    rs.verify()
    e=rs.cell.h.CarryNative()
    data=list(dialogue_fields.iter_calls(corpus,schema,prior))
    check(len(data)==2190,"population")
    schedule=[]
    digests=[]
    rows=[]
    for i,record in enumerate(data,1):
        frames=t.frames(i,record)
        digests.append(sha256(t.encode(record)).digest())
        schedule.append(len(frames))
        rows.extend(frames)
    check(len(rows)==6567 and max(schedule)==6,"manifest")
    audit={"exact_gemm_calls":0,"integer_fallbacks":0}
    received=[]
    rolling=sha256()
    total=0
    proof=0
    for k in range(0,len(rows),96):
        batch=rows[k:k+96]
        with fast.exact_large_dots(ep,audit):
            actual,stats=rs.transfer(e,batch)
        check(actual==batch and stats["resumed"]==len(batch),"carrier")
        if k==0:
            x,ctrl=rs.transfer(e,batch[:3])
            check(x==actual[:3],"control")
            proof=len(x)
        received.extend(actual)
        rolling.update(bytes.fromhex(stats["trajectory"]))
        total+=stats["comparisons"]
        if k%960==0:
            print(k,len(received),file=sys.stderr,flush=True)
    by_method=Counter()
    negatives=Counter()
    start=0
    for i,(n,goal,digest) in enumerate(zip(schedule,data,digests,strict=True),1):
        parts=received[start:start+n]
        start+=n
        reconstructed=t.restore(i,parts,digest)
        check(reconstructed==goal,"record mismatch")
        check(t.restore(i,parts[::-1]+parts[:1],digest)==goal,"duplicate or reordering")
        # No values are logged.
        by_method[(goal["service"],goal["method"])]+=1
        bad=parts[0][:]
        bad[9]^=1
        negatives["corruption"]+=refused(lambda:t.restore(i,[bad]+parts[1:],digest))
        negatives["bad_duplicate"]+=refused(lambda:t.restore(i,[bad]+parts,digest))
        negatives["missing"]+=refused(lambda:t.restore(i,parts[:-1],digest))
        negatives["wrong_task"]+=refused(lambda:t.restore(i+1,parts,digest))
        negatives["manifest"]+=refused(lambda:t.restore(i,parts,bytes(32)))
    check(len(received)==start and total==start*336,"complete")
    return dict(input="supplied reference API fields, already scored SGD test",
                observed_calls=len(data),frame_lengths=dict(Counter(schedule)),
                input_bytes=sum(len(t.encode(x)) for x in data),frames=start,symbols=start*56,
                ordered_equal=len(data),retry_equal=len(data),rejected=negatives,
                typed_parameters=True,semantics_inferred=False,devices=0,service_calls=0,
                intermediate_integer_comparisons=total,engine=e.backend,calls=e.calls,
                faster=audit,integer_controls=proof,trajectory=rolling.hexdigest(),
                by_method={".".join(k):v for k,v in by_method.items()},
                kit=sha256((kit/"SHA256SUMS").read_bytes()).hexdigest(),
                source={k:sha256((ROOT/k).read_bytes()).hexdigest() for k in
                        ("task_replay.py","task_frames.py","dialogue_fields.py","card_temporal.py")})


if __name__=="__main__":
    a=argparse.ArgumentParser()
    for name in ("kit","corpus","schema","prior"):
        a.add_argument(name,type=Path)
    v=a.parse_args()
    print(json.dumps(main(v.kit,v.corpus,v.schema,v.prior),indent=2,sort_keys=True))
