"""Combine primary fixed-token receipts using explicit source and host identity for every seed."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics as st
import zipfile
import numpy as np

ARMS=("physical","reference","lif","transformer","hybrid","ngram")
SEEDS=(17,41,73)
BASE=Path("/home/qq/hcsn-037661-wikiscale-replication")
OLD=Path("/home/qq/hepta-wikiscale-037661-seed73")


def mean(values):return sum(values)/len(values)


def interval(diff,indices):
    ids=indices//64;unique=np.unique(ids)
    z=np.array([diff[ids==k].sum() for k in unique]);n=np.array([(ids==k).sum() for k in unique])
    rng=np.random.default_rng(119732);out=[]
    for _ in range(20):
        draw=rng.integers(len(unique),size=(1000,len(unique)))
        out.extend((z[draw].sum(1)/n[draw].sum(1)).tolist())
    return {"physical_minus_other_bpb":float(diff.mean()),"conditional_95":np.quantile(out,[.025,.975]).tolist(),
            "source_clusters":len(unique),"source_cluster_width_bytes":4096}


def gather(root,results):
    data={};sources={}
    for arm in ARMS:
        for seed in SEEDS:
            key=f"{arm}-{seed}";name=key+".json";z=root/("original-"+key+".zip")
            original=root/"recovered_original"/name;amd0=OLD/"out"/name;rep=root/"out/primary"/name
            if z.exists():
                with zipfile.ZipFile(z) as packed:
                    names=[n for n in packed.namelist() if Path(n).name==name]
                    assert len(names)==1;raw=packed.read(names[0])
                host,origin="Xeon","original Git artifact"
            elif amd0.exists() and seed==73:
                raw=amd0.read_bytes();host,origin="ai395","first AMD original (seed 73 predeclared fresh host)"
            elif original.exists():
                raw=original.read_bytes();host,origin="Xeon","original Xeon receipt recovered later"
            elif rep.exists():
                raw=rep.read_bytes();host,origin="ai395","new AMD cold reproduction after Xeon became unavailable"
            else:raise FileNotFoundError(key)
            obj=json.loads(raw);assert obj["arm"]==arm and obj["seed"]==seed
            assert obj["marks"]["8M"]["full_test"]["n"]==1289088 and obj["marks"]["8M"]["full_validation"]["n"]==1145536
            data[arm,seed]=obj
            sources[key]={"host":host,"source":origin,"sha256":sha256(raw).hexdigest(),"bytes":len(raw),
                          "full_fit_seconds":obj.get("total_fit_seconds"),"setup_seconds":obj.get("init_seconds"),
                          "cpu_affinity":obj.get("cpu_affinity"),"stored_alternate_AMD_replica":rep.is_file() and origin[:3]!="new"}
            if origin.startswith("new"):
                with zipfile.ZipFile(results/(key+".zip"),"w",zipfile.ZIP_DEFLATED,compresslevel=9) as out:out.writestr(name,raw)
    return data,sources


def main(root,out):
    out.mkdir(exist_ok=True,parents=True);d,src=gather(root,out);table={};pairs={};hostpairs={}
    for tier in ("2M","8M","wall","full8M"):
        step="8M" if tier=="full8M" else tier
        test="full_test" if tier=="full8M" else "test"
        valid="full_validation" if tier=="full8M" else "validation"
        data={};tracks={}
        for arm in ARMS:
            per={}
            if arm=="ngram" and tier=="wall":continue
            for seed in SEEDS:
                p=d[arm,seed]["marks"][step]
                if "unavailable" in p:per[str(seed)]={"unavailable":p["unavailable"],"fit_seconds":p["fit_seconds"]};continue
                assert p[test]["n"]== (1289088 if tier=="full8M" else 65536)
                assert p[valid]["n"]==(1145536 if tier=="full8M" else 65536)
                if tier=="wall":assert p["fit_seconds"]>=180
                else:assert p["train_bytes"]=={"2M":2097152,"8M":8388608}[step]
                for k in (test,valid):
                    assert math.isclose(np.mean(p[k]["chunk_nll"])/math.log(2),p[k]["bpc"],abs_tol=2e-12,rel_tol=0)
                tracks[arm,seed]=np.array(p[test]["chunk_nll"])/math.log(2)
                per[str(seed)]={"targets":p["train_bytes"],"steps":p["updates"],"fit_seconds":p["fit_seconds"],
                                "host":src[f"{arm}-{seed}"]["host"],"provenance":src[f"{arm}-{seed}"]["source"],
                                "dev_bpb":p[valid]["bpc"],"test_bpb":p[test]["bpc"],"test_top1":p[test]["acc"],
                                "eval_dev_targets":p[valid]["n"],"eval_test_targets":p[test]["n"]}
            complete=[v for v in per.values() if "test_bpb" in v]
            data[arm]={"per_seed":per,"n_available":len(complete),"across_seed_test_mean":mean([v["test_bpb"] for v in complete]) if complete else None,
                       "across_seed_validation_mean":mean([v["dev_bpb"] for v in complete]) if complete else None}
        scores={};hp={}
        for arm in ARMS:
            if arm=="physical" or arm not in data:continue
            overlap=[s for s in SEEDS if ("physical",s) in tracks and (arm,s) in tracks]
            same=[s for s in overlap if src[f"physical-{s}"]["host"]==src[f"{arm}-{s}"]["host"]]
            if overlap:
                n=len(tracks[arm,overlap[0]]);nt=1289088//64
                idx=np.arange(nt) if tier=="full8M" else np.rint(np.linspace(0,nt-1,n)).astype(np.int64)
                assert len(idx)==n
                delta=np.array([tracks["physical",s]-tracks[arm,s] for s in overlap])
                scores[arm]={**interval(delta.mean(0),idx),"seed_ids":overlap,"per_seed_delta":delta.mean(1).tolist()}
            hp[arm]=[{"seed":s,"host":src[f"physical-{s}"]["host"],"test_bpb_delta_physical_minus_other":float((tracks["physical",s]-tracks[arm,s]).mean())} for s in same]
        table[tier]=data;pairs[tier]=scores;hostpairs[tier]=hp
    params={a:{"parameters":d[a,17]["params"],"trunk":d[a,17]["block_params"]} for a in ARMS if a!="ngram"}
    result={"primary_metrics":table,"paired_conditional_source_intervals":pairs,"same_host_same_seed_sensitivity":hostpairs,
            "actual_sources":src,"parameters":params,"fit_clock":"wall comparisons mix different CPUs when both sources are pooled; consult individual host and seed labels"}
    (out/"summary.json").write_text(json.dumps(result,allow_nan=False,separators=(",",":"))+"\n")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=BASE);p.add_argument("--out",type=Path,default=BASE/"complete")
    a=p.parse_args();r=main(a.root,a.out);print(json.dumps({tier:{arm:row["across_seed_test_mean"] for arm,row in arms.items()} for tier,arms in r["primary_metrics"].items()}))
