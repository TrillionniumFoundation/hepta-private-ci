"""ProPara dev post-seal double score. Python 3.10+, stdlib only."""
import argparse,os,json,hashlib
from pathlib import Path
from propara_grid import jsonb,write,sha,check
from propara_score import validate,score
from propara_recheck import second
from propara_attribution import diagnostic

COMMIT="be9dcd6af00fd26c6702e864d1d1ed195b644757"
PRECOMMIT="8e7d17c338aa79d46c996efe11f61804499ed32f"
SEAL="98d783b5d7430cee704bbcf99672c7d6fb4a42b4c6f080a8c8030010dfd212f5"
PROGRAM="087a51fa3fe56b62b63fa3edd69000e44fa760651de66fd542af5a1576f66720"
INPUT="caefb8ab58aee04406d19df25e7fc63a1b1ac6dca1cd7482796d203d25692c96"
PAIRS="policy/seed policy/short policy/selfedit policy/greedy policy/online policy/host policy/clockoff policy/reverse policy/muted policy/absent policy/unknown policy/name policy/order policy/retrieval policy/blend selfedit/seed selfedit/greedy greedy/seed causal/seed online/seed online/short online/causal short/seed".split()
TRIADS=["policy/selfedit/short"]
ARB={x for pair in PAIRS for x in pair.split("/")}

def run(train,root,private,evidence,out):
    os.umask(0o077)
    rows,arms,meta,seed=validate(root,"dev",private,evidence,SEAL,PROGRAM,INPUT,PAIRS)
    check(len(PAIRS)==23 and set(arms)==ARB,"arms or pairs")
    check("comparisons" not in meta or meta["comparisons"]==PAIRS,"comparison order")
    check(len(rows)==32,"paragraphs")
    print("verified",len(rows),len(arms),len(PAIRS))
    out.mkdir(exist_ok=False, mode=0o700)
    a=out/"propara_dev_primary.json"
    b=out/"propara_dev_second.json"
    c=out/"propara_dev_attribution.json"
    r=score(root,"dev",private,evidence,SEAL,PROGRAM,INPUT,PAIRS)
    print(a.name,write(a,jsonb(r)))
    q=second(root,evidence,SEAL,PROGRAM,INPUT,json.loads(a.read_bytes()))
    print(b.name,write(b,jsonb(q)))
    z=diagnostic(train,root,"dev",private,evidence,SEAL,PROGRAM,INPUT,a,b,TRIADS)
    print(c.name,write(c,jsonb(z)))
    print(q)
    return r,q,z

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("train","root","private","evidence","out"):p.add_argument(k,type=Path)
    args=p.parse_args()
    run(**vars(args))
