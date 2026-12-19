"""Recompute paired confidence intervals from independently replayed speakers."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_text())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay",type=Path,default=HERE/"historical_speech_cold_replay.json")
    parser.add_argument("--output",type=Path,default=HERE/"historical_replay_intervals.json")
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain previous interval output")
    source=HERE/"historical_sources/speech"
    replay=read(args.replay)
    cases={(r["seed"],r["method"],r["panel"]):r for r in replay["cases"]}
    summary={(r["arch"],r["method"],r["rung"]):r for r in read(source/"primary_results/summary.json")}
    matched={(r["arch"],r["method"],r["comparator"]):r for r in read(source/"primary_results/matched.json")}
    checks=[];max_error=0.
    for method,comparator in (("lm_joint","keep"),("lm_joint","bp"),("ridge","bp")):
        for panel in ("old","A","B","C"):
            differences=[]
            for seed in (271,577,911):
                a=cases[(seed,method,panel)]["by_speaker"]
                b=cases[(seed,comparator,panel)]["by_speaker"]
                if [x["speaker"] for x in a]!=[x["speaker"] for x in b]:
                    raise ValueError("independent speaker order mismatch")
                differences.append([x["accuracy"]-y["accuracy"] for x,y in zip(a,b)])
            difference=np.asarray(differences).mean(0)
            draws=np.random.default_rng(440334).integers(len(difference),size=(10000,len(difference)),dtype=np.int32)
            observed={"mean":float(difference.mean()),"ci":np.quantile(difference[draws].mean(1),[.025,.975]).tolist()}
            expected=(summary[("literal",method,3)]["contrasts"][panel]["vs_keep"] if comparator=="keep"
                      else matched[("literal",method,comparator)]["paired"][panel])
            error=max(abs(observed["mean"]-expected["mean"]),
                      float(np.max(np.abs(np.array(observed["ci"])-expected["ci"]))))
            max_error=max(max_error,error)
            if error>1e-12:
                raise ValueError("historical paired interval mismatch")
            checks.append({"method":method,"comparator":comparator,"panel":panel,
                           "independent":observed,"reported":expected,"max_error":error})
    seal=read(source/"SEAL.json")
    source_checks=[]
    for name,digest in seal["source"].items():
        path=source/name
        if path.exists():
            if sha(path)!=digest:
                raise ValueError("captured source differs from fitting seal: "+name)
            source_checks.append({"name":name,"sha256":digest})
    result={"schema":"hepta-independent-replay-speaker-intervals-v1","status":"pass",
        "scope":"speaker-cluster paired bootstrap conditional on three fixed parents; no population interval over model initializations",
        "bootstrap":{"seed":440334,"replicates":10000,"average_seeds_before_speaker_resampling":True},
        "script_sha256":sha(__file__),"cold_replay_sha256":sha(args.replay),
        "seal_sha256":sha(source/"SEAL.json"),"checked_source_files":source_checks,
        "paired_intervals":checks,"maximum_interval_error":max_error}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"status":"pass","intervals":len(checks),"maximum_error":max_error,
                      "matching_sealed_source_files":len(source_checks)}))

if __name__=="__main__":
    main()

