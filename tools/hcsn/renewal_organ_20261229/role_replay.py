"""Recompute the frozen dual roles through the compressed 0.1B carrier.

Invoke with python -I. This is transport parity on the already evaluated
test partition. No labels are needed. This script reads the text only.
"""
from pathlib import Path
from hashlib import sha256
import argparse
import sys
import json

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import sgd_protocol as schema
import card_temporal as proof
import dialogue_release as release
check=schema.require


def run(folder,corpus,mode,start,stop):
    sys.path.insert(0,str(folder.resolve()))
    import role_stream as rs
    import edge_precision as ep
    check(not rs.ints.__file__.startswith(str(ROOT)) and
          (folder/"role_stream.py").read_bytes()==(ROOT/"role_stream.py").read_bytes(),"package")
    rs.verify()
    import warnings
    warnings.simplefilter("error",RuntimeWarning)
    listing=schema.metadata()[1]
    seal=release.recover(ROOT/"results/sgd")
    check(seal["sha256"]=="62eaf94b1f58346038806dd2b77c1a5df7604c74a82bd778c243b20a56135d21","reference")
    records={}
    for path in sorted((ROOT/"results/sgd").glob("block_*.json")):
        records.update(json.loads(path.read_text()))
    e=rs.cell.h.CarryNative()
    proof_stats={"exact_gemm_calls":0,"integer_fallbacks":0}
    rolls=[]
    queries=[]
    words=[]
    count=0
    trajectory=sha256()
    recovered=sha256()
    outputs=sha256()
    def batch(rows):
        nonlocal count
        texts=[t for t,_ in rows]
        frames,_,order=rs.project(e,texts)
        with proof.exact_large_dots(ep,proof_stats):
            latent,stats=rs.transfer(e,frames)
        check(len(frames)==len(rows)==stats["resumed"] and frames==latent,"whole frames")
        if count==0:
            full,detail=rs.transfer(e,frames[:2])
            check(full==latent[:2],"integer crosscheck")
        pred=rs.read(e,latent,order)
        for (ask,a),(line,ref) in zip(pred,rows,strict=True):
            check([a[j] for j in (0,2,3,4,6,7,8)]==[ref[j] for j in (0,2,3,4,6,7,8)],
                  "decision mismatch at row "+str(count))
            truth=ref[4] if (ref[4],ref[6]) in ((0,2),(59,61),(52,53)) else ref[6]
            check(a[9]==truth and ask==int(rs.temporal.request(line)),"protected decision")
            outputs.update(bytes([a[j] for j in (0,2,3,4,6,7,8,9)]+[ask]))
            count+=1
        trajectory.update(bytes.fromhex(stats["trajectory"]))
        recovered.update(bytes.fromhex(stats["latent_symbols"]))
        check(stats["comparisons"]==336*len(rows) and stats["symbols"]==56*len(rows),"width")
    for j,entry in enumerate(schema.plan(listing),1):
        if not start<=j<=stop:
            continue
        pred=records["%03d"%j]
        reference=bytes.fromhex(pred['rows'])
        source=list(schema.input_stream((corpus/entry[0]).read_bytes(),entry,listing))
        check(len(source)*9==len(reference) and
              sha256(''.join(k for k,_,_ in source).encode()).hexdigest()==pred['uids'],"alignment")
        for pos,(_,first,s) in enumerate(source):
            if (mode=="first")!=first:
                continue
            queries.append((s,reference[9*pos:9*pos+9]))
            if len(queries)==96:
                batch(queries)
                queries.clear()
        print(j,count,len(queries),file=sys.stderr,flush=True)
    if queries:
        batch(queries)
    return dict(mode=mode,start=start,stop=stop,rows=count,symbols=count*56,intermediate=count*336,
                field_differences=0,input_mismatches=0,reference=seal["sha256"],native_calls=e.calls,
                audit=proof_stats,manifest=sha256((folder/"SHA256SUMS").read_bytes()).hexdigest(),
                output_digest=outputs.hexdigest(),recovered=recovered.hexdigest(),state=trajectory.hexdigest(),
                service_actions=0,training=False,coverage="seven, wide, masks, slot, veto and request flag")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("kit",type=Path)
    ap.add_argument("corpus",type=Path)
    ap.add_argument("--mode",choices=("first","later"),default="first")
    ap.add_argument("--start",type=int,default=1)
    ap.add_argument("--stop",type=int,default=34)
    a=ap.parse_args()
    print(json.dumps(run(a.kit,a.corpus,a.mode,a.start,a.stop),sort_keys=True,indent=2))
