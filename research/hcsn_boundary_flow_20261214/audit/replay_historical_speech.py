"""Independent finite cold replay of historical speech weights; never trains."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import numpy as np

HERE=Path(__file__).resolve().parent
SEEDS=(271,577,911)
METHODS=("keep","bp","lm_joint","ridge")

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def require(value,message):
    if not bool(value):
        raise ValueError(message)

def arrays(path):
    with np.load(path,allow_pickle=False) as stored:
        return {k:stored[k] for k in stored.files}

def cell(drive,table):
    values=np.asarray(table["fields"],dtype=np.float64)
    center=np.asarray(table["center"],dtype=np.float64)
    k=float(table["k"])
    n,steps,width=drive.shape
    mass=np.full((n,width),.18)
    previous=np.zeros_like(mass)
    feedback=np.zeros_like(mass)
    observations=[]
    for step in range(steps):
        input_value=np.tanh(drive[:,step]+feedback)
        boundary=np.log1p(k*input_value)
        margin=np.clip(mass+previous-boundary,0.,1.2)
        u=(input_value+1.)*((values.shape[0]-1)/2.)
        x=margin*((values.shape[1]-1)/1.2)
        iu=np.minimum(np.floor(u).astype(np.int64),values.shape[0]-2)
        ix=np.minimum(np.floor(x).astype(np.int64),values.shape[1]-2)
        fu=(u-iu)[...,None]
        fx=(x-ix)[...,None]
        left=values[iu,ix]+fu*(values[iu+1,ix]-values[iu,ix])
        right=values[iu,ix+1]+fu*(values[iu+1,ix+1]-values[iu,ix+1])
        field=left+fx*(right-left)
        require(np.isfinite(field).all(),"nonfinite independent cell")
        observations.append(np.concatenate((boundary[...,None],field[...,:3]),axis=-1))
        mass=field[...,3]
        previous=boundary
        feedback=.15*np.tanh(field[...,:2]-center[:2]).sum(-1)
    return np.stack(observations,axis=1)

def predict(raw,parent,sender,receiver,table,correction=None):
    output=[]
    for begin in range(0,len(raw),128):
        features=np.clip((raw[begin:begin+128].astype(np.float64)-parent["xm"])/parent["xs"],-6.,6.)
        transmitted=(cell(features@sender,table)[...,0]-parent["km"])/parent["ks"]
        hidden=cell(transmitted@receiver,table).reshape(len(features),-1)
        logits=(hidden-parent["hm"])@parent["head"]+parent["bias"]
        if correction is not None:
            features=features.reshape(len(features),-1)
            logits+=((features-correction["mean"])/correction["scale"])@correction["w"]
        require(np.isfinite(logits).all(),"nonfinite independent logits")
        output.append(logits)
    return np.concatenate(output,axis=0)

def speakers(panel,correct):
    identities=np.unique(panel["speaker"])
    return [{"speaker":str(s),"n":int((panel["speaker"]==s).sum()),
             "accuracy":float(correct[panel["speaker"]==s].mean())} for s in identities]

def read_rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream,delimiter="\t"))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    require(not args.output.exists(),"retain previous replay output")
    start=time.perf_counter()
    sources=HERE/"historical_sources/speech"
    seal=json.loads((sources/"SEAL.json").read_text())
    model_root=args.restore/"primary_states"
    data_root=args.restore/"inputs"
    paths={"old":data_root/"prior/old_test.npz",
           **{g:data_root/"fresh"/(g+".npz") for g in ("A","B","C")}}
    for name,digest in seal["candidates"].items():
        require(sha(model_root/name)==digest,"candidate seal mismatch: "+name)
    for name,digest in seal["data"].items():
        require(sha(data_root/"prior"/name)==digest,"prior input seal mismatch: "+name)
    for name,digest in seal["fresh"].items():
        require(sha(data_root/"fresh"/name)==digest,"fresh input seal mismatch: "+name)
    require(sha(data_root/"law.npz")==seal["physical_table"],"physical table identity")
    table=arrays(data_root/"law.npz")
    panels={g:arrays(p) for g,p in paths.items()}
    prior_rows=read_rows(data_root/"prior/sources.tsv")
    fresh_rows=read_rows(data_root/"fresh/waveforms.tsv")
    prior_pcm={r["pcm_sha256"] for r in prior_rows}
    fresh_pcm=[r["pcm_sha256"] for r in fresh_rows]
    require(not prior_pcm.intersection(fresh_pcm),"old/current PCM overlap")
    require(len(fresh_pcm)==len(set(fresh_pcm)),"fresh PCM duplicates")
    cal=arrays(data_root/"prior/new_cal.npz")
    dev=arrays(data_root/"prior/new_dev.npz")
    support_speakers={int(s) for s in np.concatenate((cal["speaker"],dev["speaker"]))}
    panel_speakers={g:{int(s) for s in panels[g]["speaker"]} for g in ("A","B")}
    require(not panel_speakers["A"].intersection(panel_speakers["B"]),"panel speaker overlap")
    require(not (panel_speakers["A"]|panel_speakers["B"]).intersection(support_speakers),"test/support speaker overlap")
    for group,low,high in (("A",12,16),("B",16,20)):
        reps={int(Path(str(s)).stem.split("_")[-1]) for s in panels[group]["record"]}
        require(reps==set(range(low,high)),"repetition split mismatch")
    historical=json.loads((sources/"primary_results/summary.json").read_text())
    historical_map={(r["arch"],r["method"],r["rung"]):r for r in historical}
    output=[]
    weight_changes=[]
    for seed_index,seed in enumerate(SEEDS):
        directory=model_root/("literal_"+str(seed))
        parent=arrays(directory/"parent.npz")
        for method in METHODS:
            sender,receiver=parent["encoder"],parent["W"]
            correction=None
            checkpoint=directory/"parent.npz"
            if method!="keep":
                checkpoint=directory/(method+"_3.npz")
                candidate=arrays(checkpoint)
                if method=="ridge":
                    correction=candidate
                else:
                    sender,receiver=candidate["sender"],candidate["receiver"]
                    weight_changes.append({"seed":seed,"method":method,"sender_rank":int(np.linalg.matrix_rank(sender-parent["encoder"])),
                        "receiver_rank":int(np.linalg.matrix_rank(receiver-parent["W"])),
                        "sender_frobenius":float(np.linalg.norm(sender-parent["encoder"])),
                        "receiver_frobenius":float(np.linalg.norm(receiver-parent["W"])),
                        "writable_scalars":int(sender.size+receiver.size)})
            for group,panel in panels.items():
                logits=predict(panel["x"],parent,sender,receiver,table,correction)
                correct=logits.argmax(-1)==panel["y"]
                clustered=speakers(panel,correct)
                observed=float(np.mean([r["accuracy"] for r in clustered]))
                expected=historical_map[("literal",method,3)]["seed_accuracies"][group][seed_index]
                error=abs(observed-expected)
                require(error<1e-12,"historical cold accuracy mismatch")
                output.append({"seed":seed,"method":method,"panel":group,"sample_count":len(correct),
                    "speaker_count":len(clustered),"speaker_accuracy":observed,"reported_accuracy":expected,
                    "absolute_error":error,"micro_accuracy":float(correct.mean()),"by_speaker":clustered,
                    "logits_sha256":hashlib.sha256(np.asarray(logits,dtype="<f8").tobytes()).hexdigest(),
                    "checkpoint_sha256":sha(checkpoint),"input_sha256":sha(paths[group])})
            print(json.dumps({"completed_seed":seed,"method":method,"panels":len(panels)}),flush=True)
    aggregates=[]
    for method in METHODS:
        rows=[r for r in output if r["method"]==method]
        aggregates.append({"method":method,"speaker_weighted_then_seed_mean":
            {g:float(np.mean([r["speaker_accuracy"] for r in rows if r["panel"]==g])) for g in panels}})
    result={"schema":"hepta-independent-historical-speech-cold-replay-v1","status":"pass",
        "scope":"independent NumPy finite cold inference from sealed weights; no fit, no optimizer step, no retiming of historical training",
        "source_commit":"9db378b9a7d1f6d317eca0ddc2afa2d6abed9aba",
        "restore_path":str(args.restore),"replay_only_wall_seconds":time.perf_counter()-start,
        "runtime":{"python":platform.python_version(),"numpy":np.__version__,"platform":platform.platform(),
            "threads":{k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}},
        "source_sha256":{"script":sha(__file__),"seal":sha(sources/"SEAL.json"),
            "summary":sha(sources/"primary_results/summary.json"),"table":sha(data_root/"law.npz")},
        "checks":{"all_sealed_candidates_verified":len(seal["candidates"]),"all_prior_inputs_verified":len(seal["data"]),
            "all_fresh_inputs_verified":len(seal["fresh"]),"prior_fresh_pcm_overlap":0,
            "A_B_speaker_overlap":0,"fit_development_vs_A_B_speaker_overlap":0,
            "all_finite_inference_comparisons":len(output),"max_accuracy_difference":max(r["absolute_error"] for r in output)},
        "aggregates":aggregates,"weight_changes":weight_changes,"cases":output}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:result[k] for k in ("status","checks","aggregates","replay_only_wall_seconds")},allow_nan=False))

if __name__=="__main__":
    main()

