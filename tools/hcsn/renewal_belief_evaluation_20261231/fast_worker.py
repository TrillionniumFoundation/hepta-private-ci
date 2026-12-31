"""Direct original HCSN-fast only; isolated imports and one immutable model load."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def run(source, inputs, output, receipt):
    source=Path(source).resolve(strict=True)
    manifest=json.loads((source/"BASELINE_FILES.json").read_text())
    if manifest["commit"] != "589c5815f21d8612d0dcc931cd27a98addd58649" or len(manifest["files"]) != 102:
        raise ValueError("historical manifest mismatch")
    for name,digest in manifest["files"].items():
        if hashlib.sha256((source/name).read_bytes()).hexdigest() != digest:raise ValueError("historical dependency changed")
    for name in ("tools/__init__.py","tools/hcsn/__init__.py"):
        if (source/name).read_bytes() != b"":raise ValueError("undeclared import marker")
    sys.path.insert(0,str(source))
    from tools.hcsn.leased_stem_20261230.model import Stem
    from tools.hcsn.clock_organ_20261230.model import margin, probability, log_likelihood
    artifact=source/"tools/hcsn/evidence_cell_20261230/results/evidence_fast.npz"
    raw=artifact.read_bytes()
    artifact_sha=hashlib.sha256(raw).hexdigest()
    if artifact_sha != "2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187":
        raise ValueError("original fast artifact changed")
    cell=Stem.loads(raw)
    adapter_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    runtime=hashlib.sha256(canonical(dict(adapter_sha=adapter_sha,baseline_manifest=manifest,
        stem_runtime=cell.runtime,python=platform.python_version(),numpy=np.__version__))).hexdigest()
    start=time.monotonic()
    calls,count=0,0
    zero=np.zeros(32)
    with gzip.open(output,"xt",encoding="utf-8") as stream:
        for line in Path(inputs).read_text().splitlines():
            row=json.loads(line)
            observations=row["observations"]
            if not isinstance(observations,str) or not observations or set(observations)-{"+","-"}:
                raise ValueError("binary observation string required")
            state,old_margin,loss=cell.initial(),0.,0.
            event=np.zeros(32)
            for sign in observations:
                observation=1 if sign == "+" else -1
                loss -= float(log_likelihood(probability(old_margin),observation))
                event[0]=observation
                values,state,_=cell.step(event,state,elapsed=1.)
                old_margin=margin(values)
                calls += 1
            values,state,_=cell.step(zero,state,elapsed=1.)
            calls += 1
            selected={k:row[k] for k in ("family","pair","seed","mirror","label","observations")}
            result=dict(input_sha256=hashlib.sha256(canonical(selected)).hexdigest(),
                observation_sha256=hashlib.sha256(observations.encode()).hexdigest(),
                score=margin(values),prequential_log_loss=loss,fast_core_calls=len(observations)+1,
                model_id=cell.identity,core_id=cell.core_id,stem_runtime=cell.runtime,adapter_runtime=runtime)
            stream.write(json.dumps(result,sort_keys=True,allow_nan=False)+"\n")
            stream.flush()
            count += 1
    for name,digest in manifest["files"].items():
        if hashlib.sha256((source/name).read_bytes()).hexdigest() != digest:raise ValueError("historical dependency changed during run")
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != adapter_sha:raise ValueError("adapter source changed during run")
    record=dict(schema="hepta.direct-fast-adapter-execution.v1",records=count,fast_core_calls=calls,
        model_loads=1,full_clock_organ_calls=0,elapsed_seconds=time.monotonic()-start,
        adapter_source_sha256=adapter_sha,adapter_runtime=runtime,model_id=cell.identity,
        stem_runtime=cell.runtime,artifact_sha256=artifact_sha,
        input_file_sha256=hashlib.sha256(Path(inputs).read_bytes()).hexdigest(),
        output_sha256=hashlib.sha256(Path(output).read_bytes()).hexdigest(),
        python=platform.python_version(),numpy=np.__version__)
    with Path(receipt).open("x") as stream:json.dump(record,stream,sort_keys=True,indent=2);stream.write("\n")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    for argument in ("source","inputs","output","receipt"):parser.add_argument("--"+argument,required=True)
    args=parser.parse_args()
    run(args.source,args.inputs,args.output,args.receipt)
