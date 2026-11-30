"""Replay separately trained native and compiled models, including every forecast and probes."""
import argparse
import json
from pathlib import Path
from statistics import median
import zipfile

from train import (DTYPE,GOALS,ScalarModel,corpus,torch,np,state_arrays)
from torch.nn import functional as F


def primary_rows(work):
    return {(kind,seed):json.loads((work/f"{kind}_{seed}.json").read_text())
            for seed in (193,397,811) for kind in ("physical","compiled","additive","attention")}


def restore(work,kind,seed,vocab):
    net=ScalarModel(vocab,kind,seed)
    with np.load(work/f"{kind}_{seed}_weights.npz",allow_pickle=False) as de, torch.no_grad():
        net.logit.copy_(torch.from_numpy(de["sender"]))
        net.head.weight.copy_(torch.from_numpy(de["weight"]))
        net.head.bias.copy_(torch.from_numpy(de["bias"]))
    return net


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--data",type=Path,required=True)
    ap.add_argument("--raw",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    x,y,vocab,split=corpus(a.data);qtest=torch.arange(*split["test"])
    rows=primary_rows(a.raw)
    result={}
    for seed in (193,397,811):
        r=rows["physical",seed];c=rows["compiled",seed]
        assert len(set(rows[k,seed]["train_index_sha256"] for k in ["physical","compiled","additive","attention"]))==1
        pnet=restore(a.raw,"physical",seed,vocab);cnet=restore(a.raw,"compiled",seed,vocab)
        decoded=restore(a.raw,"compiled",seed,vocab)
        with torch.no_grad():
            decoded.logit.copy_(pnet.logit);decoded.head.load_state_dict(pnet.head.state_dict())
        maxima={k:0. for k in ("compiled_original","trained_logits","trained_per_target_bits")}
        differing_top1=0;new_correct=[0,0];phase={}
        with np.load(a.raw/f"physical_{seed}_probes.npz") as np0, np.load(a.raw/f"compiled_{seed}_probes.npz") as np1:
            for k in np0:phase[k]=float(abs(np0[k]-np1[k]).max())
        with torch.no_grad():
            for ix in qtest.split(256):
                t=x[ix];actual=y[ix]
                orig,other,decompiled=pnet(t),cnet(t),decoded(t)
                d0=(orig-decompiled).abs().max().item()
                d1=(orig-other).abs().max().item()
                d2=(F.cross_entropy(orig,actual,reduction="none")-F.cross_entropy(other,actual,reduction="none")).abs().max().item()/np.log(2)
                for tag,v in zip(maxima,[d0,d1,d2]):maxima[tag]=max(maxima[tag],v)
                a0,a1=orig.argmax(1),other.argmax(1)
                differing_top1+=int((a0!=a1).sum())
                new_correct[0]+=int((a0==actual).sum());new_correct[1]+=int((a1==actual).sum())
        assert new_correct==[r["test"]["correct"],c["test"]["correct"]]
        assert maxima["compiled_original"]<1e-8 and maxima["trained_logits"]<1e-7
        arr0,arr1=state_arrays(pnet),state_arrays(cnet)
        result[str(seed)]=dict(same_warm_loss_max_diff=max(abs(z["dev"]["bits"]-w["dev"]["bits"])
                   for z,w in zip(r["timeline"],c["timeline"])),
                   max_parameter_difference={k:float(abs(arr0[k]-arr1[k]).max()) for k in arr0},
                   all_test= dict(n=len(qtest),different_top1=differing_top1,native_vs_compiled_correct=new_correct,**maxima),
                   gradient_and_output=phase)
    a.out.mkdir(exist_ok=True,parents=True)
    (a.out/"equivalence.json").write_text(json.dumps(result,indent=2)+"\n")
    clocks=json.loads((a.raw/"processes.json").read_text());tab={}
    for kind in ("physical","compiled","additive","attention"):
        rr=[rows[kind,s] for s in (193,397,811)]
        tab[kind]=dict(parameters=rr[0]["params"],test_bits=[r["test"]["bits"] for r in rr],test_top1=[r["test"]["correct"]/r["test"]["n"] for r in rr],
                       median_fit_wall_s=median(r["optimization_s"] for r in rr),
                       median_fit_cpu_s=median(r["optimization_cpu_s"] for r in rr),
                       median_full_cpu_s=median(r["through_save_cpu_s"] for r in rr),
                       full_wall_s=[next(q["external_wall_s"] for q in clocks if q["seed"]==r["seed"] and q["kind"]==kind) for r in rr],
                       registration={str(g):[r["reached"][str(g)] for r in rr] for g in GOALS})
    summary=dict(results=tab,independent_equivalence=result,
                 train_window_exposures_per_arm=1024*128,
                 raw_sha256=rows["physical",193]["raw_sha256"])
    (a.out/"summary.json").write_text(json.dumps(summary,indent=1)+"\n")
    with zipfile.ZipFile(a.out/"runs.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(a.raw.iterdir()):z.write(f,arcname=f.name)

if __name__=="__main__":main()
