"""Export every held per-window probability, observed outcome, and per-trial diagnostic."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import expit

import firstpass as fp


def write(archive,results,table,summary):
    trials=fp.get_data(archive)
    trace_summaries={}
    with table.open("wb") as raw:
        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0,compresslevel=6) as out:
            out.write(("stimulus\trepeat\tfirst_sample\ttime_ms\tspike_binary\t"+"\t".join(fp.MODELS)+"\n").encode())
            for stim in fp.STIM:
                trace_summaries[stim]=[]
                for t in trials[stim]:
                    w=t["windows"]; keep=w["valid"]; event=w["hit"][keep]
                    logs={m:fp.forecast(t,m,results["folds"][stim]["models"][m]["fit"])[keep] for m in fp.MODELS}
                    ps={m:expit(l) for m,l in logs.items()}
                    counts={}
                    for model,logit in logs.items():
                        s=fp.binary(logit,event)
                        counts[model]={k:s[k] for k in ["n","hits","nll","brier","forecast","observed"]}
                    samples=w["t"][keep]
                    examples=[]
                    for i,sample in enumerate(samples):
                        vals=[f"{ps[m][i]:.10g}" for m in fp.MODELS]
                        row=[stim,str(t["repeat"]),str(sample),f"{.2*sample:.1f}",str(int(event[i])),*vals]
                        out.write(("\t".join(row)+"\n").encode())
                        if i<3:
                            examples.append({"first_sample":int(sample),"time_ms":float(sample*.2),"event":int(event[i]),
                                             "p":{m:float(ps[m][i]) for m in fp.MODELS}})
                    trace_summaries[stim].append({"repeat":t["repeat"],"models":counts,"first_three":examples})
    sha=hashlib.sha256(table.read_bytes()).hexdigest()
    summary.write_text(json.dumps({"forecast_rows":100800,"gzip_sha256":sha,"traces":trace_summaries},
                                  indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive");p.add_argument("results");p.add_argument("table",type=Path);p.add_argument("summary",type=Path)
    a=p.parse_args();write(a.archive,json.loads(Path(a.results).read_text()),a.table,a.summary)
