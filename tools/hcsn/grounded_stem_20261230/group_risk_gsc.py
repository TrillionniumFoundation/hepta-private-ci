"""Speech Commands v0.02 validation (Pete Warden, CC BY 4.0), aggregate-only checks."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from scipy.io import wavfile
from scipy.signal import resample_poly
import argparse
import io
import json
import numpy as np

import group_risk as gr

HERE = Path(__file__).resolve().parent
REV = "a751309c0fd613e8a5d30d77900f30e8b42bc2da"
URL = f"https://huggingface.co/datasets/google/speech_commands/resolve/{REV}/v0.02/validation-00000-of-00001.parquet"
SHA = "06683ef0761319a415ee516939c64b9b7a20be0b6bb17ce8d2b6e36abe373a46"
SIZE = 291783181
N = 9982
FAMILY = 2*len(gr.ROUTES)*4


def lock():
    import margin_eval as me
    me.lock()
    manifest = HERE/"group_risk_gsc_frozen.sha256"
    for line in manifest.read_text().splitlines():
        h,name = line.split()
        if sha256((HERE/name).read_bytes()).hexdigest()!=h:
            raise ValueError("changed source "+name)
    return sha256(manifest.read_bytes()).hexdigest()


def data(path):
    import pyarrow.parquet as pq
    h = sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(2**20),b""):
            h.update(block)
    if path.stat().st_size != SIZE or h.hexdigest()!=SHA:
        raise ValueError("unexpected Speech Commands shard")
    pf=pq.ParquetFile(path)
    if pf.metadata.num_rows!=N:
        raise ValueError("unexpected row count")
    return pf


def decode(raw):
    rate,x = wavfile.read(io.BytesIO(raw))
    if rate != 16000 or x.ndim != 1 or x.dtype != np.int16:
        raise ValueError("expected 16 kHz mono PCM16")
    return resample_poly(x.astype("f8"),1,2,window=("kaiser",5.),padtype="constant")


def read_one(raw):
    from margin_cell import audio_one
    return audio_one(decode(raw))


def observe(path,private,workers):
    import margin_eval as me
    pin=lock()
    pf=data(path)
    def stream():
        for batch in pf.iter_batches(batch_size=128,columns=["audio"]):
            # Do not submit path, label, speaker or recording number to the model.
            yield from batch.column("audio").field("bytes").to_pylist()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows=list(pool.map(read_one,stream(),chunksize=20))
    a = np.array([r[0] for r in rows],dtype=int)
    if a.shape!=(N,5):
        raise ValueError("prediction coverage")
    # Confirm the two visual seals and the gate's HIA equivalence without new labels.
    columns={}
    for panel in ("dev","transfer"):
        prev=json.loads(gr.hold(HERE/f"margin_{panel}_results.json"))
        columns[panel] = prev["seal"]
    dummy=np.array([[1,1,900,900],[2,0,500,100]])
    cols=me.cell.columns(dummy,a)
    me.cell.verify_columns(dummy,a,cols)
    digests={k:me.d.digest(cols[k][1].astype("i1").tobytes()) for k in gr.ROUTES}
    meta=dict(freeze=pin,file_sha256=SHA,audio_rows=N,visual_seals=columns,
              new_audio_sha256=digests,invalid_signals=sum(z[1]=="invalid" for z in rows),
              receipt_digest=me.d.seal([z[1] for z in rows]))
    blob=dict(meta=meta,a=a.tolist())
    with private.open("x") as f:
        json.dump(blob,f,sort_keys=True,separators=(",",":"),allow_nan=False)
    print(me.d.seal(blob))


def counts(v, actual, guess):
    """Separate target group, potential conflict group and entirely out-of-vocabulary."""
    n=int(v.sum())
    digit=(actual>=0)
    ix=np.maximum(actual,0)
    col=v.sum(0).copy()
    col[-1]=0
    matched=np.where(digit,v.sum(1)[ix],0)
    released=np.where(digit & (guess>=0),v[ix,guess],0)
    right=np.where(guess==actual,released,0)
    conflicts=np.where(digit,col[guess]-released,0)
    invalid=np.where(digit,0,col[guess])
    denom=np.where(digit,n-matched,0)
    return np.stack([matched,right,released-right,denom,conflicts,invalid],axis=1)


def proportions(rows,who,cap,alpha):
    groups=np.unique(who,return_inverse=True)[1]
    sizes=np.bincount(groups)
    a=np.zeros((len(sizes),6),dtype="i8")
    np.add.at(a,groups,rows)
    same,t,w,_,c,other=a.T
    if (not len(a) or not np.all(same>0) or other.any() or np.any(t+w+c>sizes*cap)):
        raise ArithmeticError("group support")
    d=t+w+c
    e=w+c
    active=int((d>0).sum())
    bad=int((e>0).sum())
    same_active=int((t+w>0).sum())
    coverage=float(((t+w)/same).mean())
    issued=float((d/sizes).sum())
    error=float((e/sizes).sum())
    return dict(n_groups=len(a),active=active,bad=bad,same_active=same_active,
                active_bad_upper=gr.cp_upper(bad,active,alpha),
                positive_active_lower=gr.cp_lower(same_active,len(a),alpha),
                mean_positive_coverage=coverage,
                coverage_lower=gr.coverage_lower(coverage,len(a),alpha),
                speaker_normalized_release_risk=error/issued if issued else None,
                risk_upper=gr.ratio_upper(error,issued,len(a),cap,alpha),
                max_conflicts_in_one_group=int(c.max()),alpha=alpha)


def compute(v,guess,actual,who):
    digit=actual>=0
    z=counts(v,actual,guess)
    m,t,w,c,f,o=map(int,z.sum(0))
    other_tasks=int(v.sum())*int((~digit).sum())
    mat=np.zeros((10,11),int)
    np.add.at(mat,(actual[digit],guess[digit]),1)
    h=mat[:,:10] @ v[:,:10].T
    if (int(h.trace())!=t+w or int(h.sum())!=t+w+f or
            int(mat.diagonal() @ v.diagonal())!=t or
            int(np.bincount(guess[(~digit) & (guess>=0)],minlength=10) @ v[:,:10].sum(0))!=o):
        raise ArithmeticError("cross-product mismatch")
    cap=int(v[:,:10].sum(0).max())
    block=proportions(z[digit],who[digit],cap,.05)
    joint=proportions(z[digit],who[digit],cap,.05/FAMILY)
    return dict(same=m,matched_correct=t,matched_wrong=w,matched_abstain=m-t-w,
                coverage=(t+w)/m,conflicts=c,false_release=f,conflict_rate=f/c,
                unknown_tasks=other_tasks,unknown_false=o,unknown_rate=o/other_tasks,
                all_released=t+w+f+o,all_bad=w+f+o,
                target_digits_supported=np.flatnonzero(mat.diagonal()*v.diagonal()).tolist(),
                digit_coverage_and_conflict_goal=(t>0 and f==0 and w==0),
                joint_goal=(t>0 and f==0 and w==0 and o==0),
                speaker_blocks=block,simultaneous=joint)


def score(path,private,token):
    import margin_eval as me
    blob=json.loads(private.read_bytes())
    meta=blob["meta"]
    if (me.d.seal(blob)!=token or meta["freeze"]!=lock() or meta["file_sha256"]!=SHA):
        raise ValueError("prediction seal")
    a=np.array(blob["a"],dtype=int)
    if a.shape!=(N,5):
        raise ValueError("audio rows")
    dummy=np.array([[1,1,900,900],[2,0,500,100]])
    cols=me.cell.columns(dummy,a)
    pred={k:cols[k][1] for k in gr.ROUTES}
    if any(me.d.digest(z.astype("i1").tobytes())!=meta["new_audio_sha256"][k] for k,z in pred.items()):
        raise ValueError("changed decision")
    # Load label and grouping columns only after all predictions were verified.
    truth=data(path).read(columns=["label","speaker_id"])
    label=np.array(truth.column("label").to_pylist(),dtype=int)
    if label.min()<0 or label.max()>35:
        raise ValueError("label vocabulary")
    actual=np.where((label>=10)&(label<=19),label-10,-1)
    digit=actual>=0
    who=np.array(["" if x is None else str(x).strip()
                  for x in truth.column("speaker_id").to_pylist()])
    if not np.all(np.bincount(actual[digit],minlength=10)) or (who[digit]=="").any():
        raise ValueError("no group or missing digit category")
    out={}
    for tag,p in (("usps","dev"),("uci","transfer")):
        ref=json.loads(gr.hold(HERE/f"margin_{p}_results.json"))
        if ref["seal"]!=meta["visual_seals"][p]:
            raise ValueError("changed visual panel")
        out[tag]={}
        for key in gr.ROUTES:
            v=np.array(ref["routes"][key]["visual"]["true_by_pred_then_reject"],int)
            out[tag][key]=compute(v,pred[key],actual,who)
    speech={}
    for k,p in pred.items():
        mat=me.d.single(actual[digit],p[digit])
        mat["other_accepted"]=int((p[~digit]>=0).sum())
        speech[k]=mat
    return dict(meta=meta,seal=token,n_digits=int(digit.sum()),n_other=int((~digit).sum()),
                digit_histogram=np.bincount(actual[digit]).tolist(),
                digit_groups=int(len(np.unique(who[digit]))),
                audio=speech,panels=out,actual_device_actions=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("predict","score"))
    p.add_argument("shard",type=Path)
    p.add_argument("private",type=Path)
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--seal")
    args=p.parse_args()
    if args.stage=="predict":
        observe(args.shard,args.private,args.workers)
    else:
        print(json.dumps(score(args.shard,args.private,args.seal),indent=1,sort_keys=True,allow_nan=False))
