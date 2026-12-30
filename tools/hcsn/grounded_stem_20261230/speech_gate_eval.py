"""One-thread replay and empirical out-of-vocabulary risk. No audio is saved here."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.stats import hypergeom
import pyarrow.parquet as pq

import group_risk_gsc as old
import group_risk as groups
import speech_gate_cell as cell

HERE=Path(__file__).resolve().parent
URL=f"https://huggingface.co/datasets/google/speech_commands/resolve/{old.REV}/v0.02/test-00000-of-00001.parquet"
SHA="6446af16af8ef28423c57aac7ec0faf091905e2580afcaca5e7733188b6ee85a"
SIZE=142673940
N=4890
SEED=20261230
DEV=512


def digest(x):
    return sha256(x).hexdigest()


def seal(blob):
    return digest(json.dumps(blob,sort_keys=True,separators=(",",":"),allow_nan=False).encode())


def lock():
    old.lock()
    pin=HERE/"speech_gate_frozen.sha256"
    for row in pin.read_text().splitlines():
        h,n=row.split()
        if digest((HERE/n).read_bytes())!=h:
            raise ValueError("changed source "+n)
    return digest(pin.read_bytes())


def data(test,path):
    if not test:
        return old.data(path)
    h=sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(2**20),b""):
            h.update(b)
    if h.hexdigest()!=SHA or path.stat().st_size!=SIZE:
        raise ValueError("wrong test source")
    pf=pq.ParquetFile(path)
    if pf.metadata.num_rows!=N:
        raise ValueError("wrong test size")
    return pf


def indices(test):
    return np.arange(N) if test else np.random.default_rng(SEED).choice(old.N,DEV,replace=False)


def predict(test,path,private,previous=None):
    pin=lock()
    pf=data(test,path)
    idx=indices(test)
    table=pf.read(columns=["audio"],use_threads=False).take(idx)
    sample=set(np.linspace(0,len(idx)-1,16,dtype=int).tolist())
    measurements=[]
    for j,row in enumerate(table.column("audio")):
        b=row["bytes"].as_py()
        signal=cell.decode(b)
        r=cell.features(signal)
        if j in sample and cell.mc.audio_one(old.decode(b))[0]!=r[:5]:
            raise ArithmeticError("original HIA check")
        measurements.append(r)
    x=np.array(measurements,dtype="i8")
    if not test:
        prev=json.loads(previous.read_bytes())
        if seal(prev)!=json.loads((HERE/"group_risk_gsc_results.json").read_bytes())["seal"]:
            raise ValueError("development seal")
        if not np.array_equal(x[:,:5],np.array(prev["a"])[idx]):
            raise ArithmeticError("old output drift")
    pred=cell.decisions(x)
    info=dict(freeze=pin,source=SHA if test else old.SHA,stage="test" if test else "dev",
              sample_size=len(x),hia_samples=len(sample),index_sha256=digest(idx.astype("<i8").tobytes()),
              predictions={k:digest(v.astype("i1").tobytes()) for k,v in pred.items()})
    blob=dict(meta=info,rows=x.tolist())
    with private.open("x") as f:
        json.dump(blob,f,sort_keys=True,separators=(",",":"),allow_nan=False)
    print(seal(blob))


def match(truth,base,new):
    accepted=base>=0
    n=int(accepted.sum())
    keep=int((new>=0).sum())
    if keep>n or np.any((new>=0)&(new!=base)):
        raise ArithmeticError("not a pure veto")
    right=int(((truth==base)&accepted).sum())
    ood=int(((truth<0)&accepted).sum())
    expected=lambda k:keep*k/n if n else None
    def interval(k):
        if not n:
            return None
        return [int(t) for t in hypergeom.ppf([.025,.975],n,k,keep)]
    by_label=[0.,0.]
    for k in range(10):
        mask=base==k
        if mask.any():
            amount=int((new==k).sum())
            by_label[0]+=amount*float((truth[mask]==k).mean())
            by_label[1]+=amount*float((truth[mask]<0).mean())
    return dict(reference_issued=n,kept=keep,expected_correct=expected(right),expected_other=expected(ood),
                interval_correct=interval(right),interval_other=interval(ood),
                within_output_correct=by_label[0],within_output_other=by_label[1])


def people(truth,guess,who,seen):
    eligible=(who!="")&(who!="None")
    digit=(truth>=0)
    valid=eligible & digit
    new=eligible & ~np.isin(who,list(seen))
    selected=(guess>=0)
    bad=selected & (guess!=truth)
    def panel(use):
        ids=np.unique(who[use])
        active=np.unique(who[use&selected])
        miss=np.unique(who[use&bad])
        return dict(groups=len(ids),active_groups=len(active),bad_groups=len(miss),
                    bad_among_active_95=groups.cp_upper(len(miss),len(active),.05),
                    n=int(use.sum()),correct=int((use&digit&selected&(guess==truth)).sum()),
                    other_issued=int((use&~digit&selected).sum()), digit_issued=int((use&digit&selected).sum()))
    return dict(with_id=panel(eligible),without_seen_id=panel(new),digits_with_id=panel(valid),
                no_id_rows=int((~eligible).sum()))


def analyze(truth,pred,who,seen):
    mask=truth>=0
    nd=int(mask.sum())
    no=len(truth)-nd
    result={}
    for k,v in pred.items():
        y=truth[mask]
        z=v[mask]
        cm=np.zeros((10,11),int)
        np.add.at(cm,(y,z),1)
        ok=int(cm.trace())
        covered=int((z>=0).sum())
        outside=int((v[~mask]>=0).sum())
        total=covered+outside
        result[k]=dict(correct=ok,wrong=covered-ok,reject=nd-covered,other_issued=outside,
                       all_issued=total,precision=ok/total if total else None,
                       coverage=covered/nd if nd else None,recall=ok/nd if nd else None,
                       unknown_rate=outside/no if no else None,
                       per_digit_confusion=cm.tolist(),groups=people(truth,v,who,seen))
        if k in ("support_only","rival_only","content","strong","main_rival","main_content"):
            base="main" if k.startswith("main_") else "base"
            m=match(truth,pred[base],v)
            result[k]["random_baseline"]=m
            result[k]["selective_improvement"]=bool(nd and no and total and ok/nd>=.05
                and outside<m["expected_other"] and ok>m["expected_correct"])
        result[k]["zero_invalid_and_positive"]=bool(nd and no and ok and outside==0 and covered==ok)
    return dict(n_digits=nd,n_other=no,arms=result)


def paired(v,truth,p):
    n=int(v.sum())
    counts=v.sum(0)
    counts[-1]=0
    known=truth>=0
    accepted=p>=0
    matched=v.sum(1)[truth[known]].sum()
    picked=np.where(accepted&known,v[truth,p],0)
    right=int(picked[p==truth].sum())
    wrong=int(picked.sum())-right
    return dict(same=int(matched),correct=right,wrong=wrong,abstain=int(matched)-right-wrong,
                conflict=int(known.sum()*n-matched),
                conflict_issued=int(counts[p[known]].sum()-picked.sum()),
                other_pairs=int((~known).sum()*n),other_issued=int(counts[p[~known]].sum()))


def score(test,path,private,token,validation):
    blob=json.loads(private.read_bytes())
    meta=blob["meta"]
    if (seal(blob)!=token or meta["freeze"]!=lock() or meta["source"]!=(SHA if test else old.SHA)):
        raise ValueError("changed predictions")
    idx=indices(test)
    pred=cell.decisions(np.array(blob["rows"],dtype="i8"))
    if any(digest(v.astype("i1").tobytes())!=meta["predictions"][k] for k,v in pred.items()):
        raise ValueError("column")
    table=data(test,path).read(columns=["label","speaker_id"],use_threads=False).take(idx)
    label=np.array(table.column("label").to_pylist(),dtype=int)
    if label.min()<0 or label.max()>35:
        raise ValueError("category mapping")
    truth=np.where((label>=10)&(label<=19),label-10,-1)
    who=np.array([str(t or "").strip() for t in table.column("speaker_id").to_pylist()])
    seen=set()
    if test:
        seen={str(t or "").strip() for t in old.data(validation).read(
            columns=["speaker_id"],use_threads=False).column("speaker_id").to_pylist()}
    seen.difference_update({"","None"})
    overlap=seen.intersection(set(who))
    panels={}
    for key,source in (("usps","dev"),("uci","transfer")):
        visual=json.loads(groups.hold(HERE/f"margin_{source}_results.json"))
        panels[key]={}
        for name,head in (("base","base"),("content","base"),("main","main"),("main_content","main")):
            v=np.array(visual["routes"][head]["visual"]["true_by_pred_then_reject"])
            panels[key][name]=paired(v,truth,pred[name])
    return dict(meta=meta,seal=token,validation_record_groups=len(seen) if test else None,
                overlap_with_validation=len(overlap) if test else None,
                histogram=np.bincount(label,minlength=36).tolist(),panels=panels,
                **analyze(truth,pred,who,seen))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=("predict","score"))
    parser.add_argument("split",choices=("dev","test"))
    parser.add_argument("data",type=Path)
    parser.add_argument("private",type=Path)
    parser.add_argument("--previous",type=Path)
    parser.add_argument("--validation",type=Path)
    parser.add_argument("--seal")
    a=parser.parse_args()
    if a.stage=="predict":
        predict(a.split=="test",a.data,a.private,a.previous)
    else:
        print(json.dumps(score(a.split=="test",a.data,a.private,a.seal,a.validation),
                         sort_keys=True,indent=1,allow_nan=False))
