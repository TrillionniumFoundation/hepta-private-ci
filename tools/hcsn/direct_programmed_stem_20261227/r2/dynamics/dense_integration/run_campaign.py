"""Bounded CPU construction followed by sequential GPU forward evaluations."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from compile_readout import compile_head, sha


def run(parent_root, output_root, source_root, fixture, gpu_python):
    output=Path(output_root);output.mkdir(parents=True,exist_ok=False)
    heads=output/"readouts";results=output/"evaluations"
    records=[]
    manifest=dict(schema="hcsn.dense-budget-campaign.v1",fixture_sha256=sha(fixture),
        campaign_source_sha256=sha(__file__),parent_root=str(Path(parent_root).resolve()),
        execution_profile="original dense FP32",gpu_python=str(gpu_python),
        gpu_subprocess_timeout_seconds=240,parallel_gpu_jobs=1,
        cpu_construction_imported_torch=False,optimizer_steps=0,gpu_weight_optimization_steps=0,
        models=[])
    for size in ("0p1B","0p5B","1B"):
        head=compile_head(Path(parent_root)/size,heads/size,source_root)
        manifest["models"].append(dict(size=size,readout_identity=head["identity"],parent_identity=head["parent_identity"]))
    (output/"CAMPAIGN.json").write_text(json.dumps(manifest,indent=2)+"\n")
    for size in ("0p1B","0p5B","1B"):
        command=[str(gpu_python),str(Path(__file__).with_name("qualify_dense.py")),
            "--parent",str(Path(parent_root)/size),"--readout",str(heads/size),
            "--fixture",str(fixture),"--output",str(results/size),"--source-root",str(source_root)]
        started=time.monotonic()
        try:
            process=subprocess.run(command,capture_output=True,text=True,timeout=240)
            item=dict(size=size,command=command,returncode=process.returncode,stdout=process.stdout,
                stderr=process.stderr,timed_out=False,elapsed_seconds=time.monotonic()-started)
        except subprocess.TimeoutExpired as error:
            item=dict(size=size,command=command,returncode=None,stdout=str(error.stdout or ""),
                stderr=str(error.stderr or ""),timed_out=True,elapsed_seconds=time.monotonic()-started)
        records.append(item)
        (output/"EXECUTION.json").write_text(json.dumps(records,indent=2)+"\n")
        print(json.dumps(item),flush=True)
    good=all(r["returncode"]==0 and not r["timed_out"] for r in records)
    print(json.dumps(dict(completed_models=len(records),all_processes_succeeded=good)),flush=True)
    if not good:raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("parent-root","output-root","source-root","fixture","gpu-python"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args();run(args.parent_root,args.output_root,args.source_root,args.fixture,args.gpu_python)
