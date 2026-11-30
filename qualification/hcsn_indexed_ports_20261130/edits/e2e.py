"""Per-candidate fresh-process deployment and replay latency for handwriting edits."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from cpu_replay import EYE, SEEDS, WIDTH, bias, channels, joint, mnist, optical, pulse, ridge
from quadratic import fit_stats, moments, square_transport, usps

CLOCK=time.perf_counter_ns
METHODS=("q_boundary","q_arithmetic","bp_soft","bp_hard")


def predict(net, pixels, method):
    def block(images):
        x=bias((images-net["mean"])/net["scale"])
        if method.startswith("bp"):
            return channels(x,net["bank"],"prices")@net["head"]
        linear=x@net["linear"]
        z=x@net["directions"]
        if method=="q_boundary":
            out=pulse(linear)-pulse(-linear)
            sq=square_transport(z)
        else:
            out=linear
            sq=z*z
        for k in range(10):
            out[:,k]+=.5*np.sum(sq[:,net["owners"]==k],axis=1)
        return out
    return np.concatenate([block(p) for p in np.array_split(pixels,max(1,len(pixels)//400))])


def single(name,method,seed,reverse):
    begin=CLOCK()
    stages={}
    last=begin
    def mark(k):
        nonlocal last
        now=CLOCK()
        stages[k]=(now-last)/1e6
        last=now
    tr,te={"mnist":mnist,"optdigits":optical,"usps":usps}[name]()
    x,y=tr; xt,yt=te
    mark("archive_hash_decode_pixels_ms")
    old=np.arange(5)+(5 if reverse else 0)
    new=np.setdiff1d(np.arange(10),old)
    rng=np.random.default_rng(seed)
    ids=np.arange(len(x))
    def sample(labels,n,avail):
        return np.concatenate([rng.choice(avail[y[avail]==c],min(n,np.sum(y[avail]==c)),False) for c in labels])
    base=sample(old,400,ids)
    inc=sample(new,16,ids)
    anc=sample(old,8,base)
    mu=x[base].mean(0)
    scale=np.sqrt(((x[base]-mu)**2).mean())
    norm=lambda data:bias((data-mu)/scale)
    bank=rng.normal(size=(65,WIDTH))/8
    mark("choose_rows_and_normalization_ms")
    w0=ridge(channels(norm(x[base]),bank,"prices"),EYE[y[base]])
    mark("parent_fit_ms")
    xa=norm(x[anc]); xn=norm(x[inc])
    inp=np.vstack((xn,xa))
    target=np.vstack((EYE[y[inc]],channels(xa,bank,"prices")@w0))
    labels=target.argmax(1)
    mark("edit_inputs_and_parent_labels_ms")
    net={"mean":mu,"scale":np.array(scale)}
    converged=None
    if method.startswith("q_"):
        model=fit_stats(moments(inp[:,:-1],labels),.5)
        mark("fit_ms")
        w,b,means,ds=model
        net["linear"]=np.vstack((w,b))
        net["directions"]=np.column_stack([np.column_stack((d,-d@means[c])).T for c,d in enumerate(ds)])
        net["owners"]=np.repeat(np.arange(10,dtype=np.int16),[len(d) for d in ds])
    else:
        used=EYE[labels] if method=="bp_hard" else target
        b,w,converged=joint(inp,used,bank,w0,"prices")
        mark("fit_ms")
        net.update(bank=b,head=w)
    mark("compile_deployment_arrays_ms")
    before=predict(net,xt,method)
    mark("in_memory_full_test_inference_ms")
    with tempfile.TemporaryDirectory(prefix="hcsn-edit-artifact-") as directory:
        path=Path(directory)/"model.npz"
        with path.open("wb") as stream:
            np.savez(stream,**net);stream.flush();os.fsync(stream.fileno())
        mark("write_fsync_ms")
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        with np.load(path,allow_pickle=False) as data:
            restored={key:data[key] for key in data.files}
        mark("hash_and_reload_ms")
        after=predict(restored,xt,method)
        mark("reloaded_full_test_inference_ms")
        assert np.array_equal(after,before)
        ok=after.argmax(1)==yt
        mask=np.isin(yt,old)
        accuracy={k:float(np.mean(ok[a])) for k,a in [("old",mask),("new",~mask)]}
        raw_size=path.stat().st_size
        mark("verify_predictions_and_score_ms")
    return dict(method=method,seed=seed,reverse=reverse,stages=stages,scores=accuracy,
                inclusive_child_ms=(CLOCK()-begin)/1e6,serialized_bytes=raw_size,artifact_sha256=digest,
                edit_input_sha256=hashlib.sha256(inp.tobytes()).hexdigest(),
                hard_label_sha256=hashlib.sha256(labels.tobytes()).hexdigest(),
                restored_predictions_sha256=hashlib.sha256(np.packbits(ok,bitorder="little").tobytes()).hexdigest(),
                n_test=len(yt),joint_converged=converged)


def driver(data):
    records=[]
    out=Path("e2e_"+data+".json")
    for seed in SEEDS:
        for rev in (0,1):
            rng=np.random.default_rng(seed+101*rev)
            batch=[]
            for method in rng.permutation(METHODS):
                begin=CLOCK()
                proc=subprocess.run([sys.executable,__file__,data,"--single",str(seed),str(rev),method],
                                    check=True,capture_output=True,text=True)
                elapsed=(CLOCK()-begin)/1e6
                row=json.loads(proc.stdout)
                row["fresh_process_ms"]=elapsed
                batch.append(row)
            assert len({r["edit_input_sha256"] for r in batch})==1
            assert len({r["hard_label_sha256"] for r in batch})==1
            qr=[r for r in batch if r["method"].startswith("q_")]
            assert qr[0]["restored_predictions_sha256"]==qr[1]["restored_predictions_sha256"]
            records+=batch
        print(data,seed,len(records),flush=True)
        out.write_text(json.dumps(records,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("data",choices=("mnist","usps","optdigits"))
    parser.add_argument("--single",nargs=3,default=None)
    args=parser.parse_args()
    if args.single:
        seed,rev,method=args.single
        assert method in METHODS
        print(json.dumps(single(args.data,method,int(seed),int(rev)),allow_nan=False))
    else:
        driver(args.data)
