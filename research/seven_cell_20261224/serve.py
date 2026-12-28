"""Replay the two development epochs, cold-load each chosen policy, then pay for actual reads.

The single-view audit is a follow-up on known cases, not another independent sample.
Each policy comparison runs in a new, isolated simulator, without external effects.
"""
import argparse
import ctypes as ct
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from live_roles import HERE, Roles, read, recover
from writers import Exemplars, FULL, PRICE, TRA, VIEWS, ensure, identity, load_data

BAD = 1 << 26


def serve(args):
    root = args.root
    expected = json.loads((HERE/"live_roles.json").read_bytes())["cases"][args.case]
    key = expected["cold_files"]["epoch2.json"]
    proof = recover(root,key)
    state = read(root/"epoch2.json",key)
    ensure(proof["case"]==args.case and proof["feedback"]==expected["feedback"],"replay")
    policy = np.array(state["current"] if args.profile=="retained" else state["control"])
    ensure(identity(policy)==(proof["final"] if args.profile=="retained" else
                              expected["updates"][0]["previous"]),"version")
    role = Roles(args.libs)
    ensure(role.digest==state["libraries"],"changed modules")
    lib = (args.libs/"serve_claim.so").resolve(strict=True)
    claim = ct.CDLL(str(lib)).serve_claim
    claim.argtypes=[ct.c_uint64]*4
    claim.restype=ct.c_uint64
    ensure(claim(0,0,59,0)==BAD and claim(0,0,0,0)==8192,"hard cap")
    ensure(all(claim(0,0,bad,751)==BAD for bad in [4,61,60,2**64-1]),"logging word")
    ensure(claim(0,1,0,751)==BAD and claim(0,0,0,4097)==BAD,"index or cap")
    rng=np.random.default_rng(134215)
    ids=rng.permutation(3823)[3072:]
    views=rng.integers(0,4,3823)[3072:]
    votes=np.zeros((751,10),dtype=np.int64)
    if args.case=="writers":
        data=args.dataset.read_bytes()
        ensure(sha256(data).hexdigest()==TRA,"changed data")
        raw=np.loadtxt(io.BytesIO(data),delimiter=",",dtype=np.int64)
        clf=Exemplars(*load_data())
        for v,mask in enumerate(VIEWS):
            take=views==v
            votes[take]=clf.predict(raw[ids[take],:64],mask)
    else:
        votes[:,0]=7
    first=role.perceive(votes)
    requests=role.controller(policy,views,first>>30)
    cursor=state["cursor"]
    starting,observed=divmod(cursor,8192)
    ensure((starting,observed)==(3072,expected["paid"]),"prefix")
    flags=[]
    for ordinal,command in enumerate(requests,starting):
        nxt=claim(cursor,ordinal,int(command),observed+751)
        ensure(nxt!=BAD and nxt>>13==ordinal+1,"read claim")
        flags.append((nxt&8191)-(cursor&8191))
        ensure(claim(nxt,ordinal,int(command),observed+751)==BAD,"duplicate acquired")
        cursor=nxt
    paid=np.asarray(flags,dtype=np.int64)
    ensure(np.array_equal(paid,requests&1),"charged action")
    chosen=paid.astype(bool)
    # Only the purchased ids reach the 64-pixel classifier.
    out=first.copy()
    if args.case=="writers":
        if chosen.any():
            acquired=clf.predict(raw[ids[chosen],:64],FULL)
            out[chosen]=role.perceive(acquired)
        truth=raw[ids,64]
    else:
        truth=np.full(751,int(args.case=="correctable"),dtype=np.int64)
        if chosen.any():
            out[chosen]=role.perceive(7*np.eye(10,dtype=np.int64)[truth[chosen]])
    scores=role.score(out,truth)
    ledger=np.column_stack((ids,views,first,requests,paid*PRICE,out,scores))
    return {"policy":identity(policy),"effect_log":identity(ledger),"read_count":int(paid.sum()),
            "score_units":int(scores.sum()),"price_units":PRICE*int(paid.sum()),
            "paid_loss":float((scores+PRICE*paid).mean()/98),"duplicate_rejects":751,
            "prefix_paid":observed,"new_cursor":cursor,"serve_library":sha256(lib.read_bytes()).hexdigest()}


def run(libs,dataset):
    saved=json.loads((HERE/"live_roles.json").read_bytes())
    out={}
    for case in saved["cases"]:
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            args=["--root",root,"--dataset",dataset,"--case",case,"--libs",libs]
            prior="initial"
            for i in (1,2):
                prior=subprocess.check_output([sys.executable,"-B",HERE/"live_roles.py",*args,
                                     "--stage",str(i),"--prior",prior],text=True,timeout=60).strip()
            def manifest():
                return {p.name:sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}
            before=manifest()
            ensure(before==saved["cases"][case]["cold_files"],"source replay")
            records={}
            for profile in ("parent","retained","rollback"):
                data=subprocess.check_output([sys.executable,"-B",__file__,*args,"--profile",profile],timeout=45)
                records[profile]=json.loads(data)
                ensure(before==manifest(),"changed source records")
            ensure(records["parent"]==records["rollback"],"rollback changed output")
            if case=="correctable":
                ensure(records["parent"]["read_count"]==0 and records["retained"]["read_count"]==751,
                       "adopted policy not used")
            else:
                ensure(records["retained"]==records["parent"],"hold changed output")
            out[case]=records
    return {"case_results":out,"new_examples_per_case_per_profile":751,
            "design":"one fixed view per existing held example, separate simulators and owner reloads"}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--libs",type=Path,required=True)
    parser.add_argument("--dataset",type=Path,required=True)
    parser.add_argument("--case")
    parser.add_argument("--root",type=Path)
    parser.add_argument("--profile",choices=["parent","retained","rollback"])
    args=parser.parse_args()
    result=serve(args) if args.profile else run(args.libs,args.dataset)
    print(json.dumps(result,sort_keys=True,indent=2))
