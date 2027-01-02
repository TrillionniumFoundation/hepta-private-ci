"""One historical HCSN-fast witness trace; this is an explicitly counted replay."""
from pathlib import Path
import argparse
import hashlib
import json
import sys

import numpy as np


def run(source, input_path, output):
    source=Path(source).resolve(strict=True)
    manifest=json.loads((source/"BASELINE_FILES.json").read_text())
    for name,digest in manifest["files"].items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest()==digest
    sys.path.insert(0,str(source))
    from tools.hcsn.leased_stem_20261230.model import Stem, affine_coefficients
    from tools.hcsn.clock_organ_20261230.model import margin, probability, log_likelihood
    artifact=source/"tools/hcsn/evidence_cell_20261230/results/evidence_fast.npz"
    assert hashlib.sha256(artifact.read_bytes()).hexdigest()=="2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187"
    cell=Stem.loads(artifact.read_bytes())
    row=json.loads(Path(input_path).read_text())
    observations=row["observations"]
    assert len(observations)==64 and set(observations)<={"+","-"}
    state=cell.initial();old_margin=0.;loss=0.;trace=[]
    for index,sign in enumerate(observations+"0"):
        event=np.zeros(32);event[0]=1 if sign=="+" else -1 if sign=="-" else 0
        before_probability=probability(old_margin)
        if sign!="0":loss-=float(log_likelihood(before_probability,int(event[0])))
        values,state,features=cell.step(event,state,elapsed=1.)
        old_margin=margin(values)
        trace.append(dict(cursor=state.cursor,observation=sign,terminal_query=sign=="0",
            predicted_observation_plus_before=before_probability,cumulative_nll=loss,
            margin=old_margin,boundary=state.boundary.tolist(),ready=state.ready.tolist(),
            memory=state.memory.tolist(),features=features.tolist()))
    assert abs(old_margin-row["scores"]["hcsn_fast"])<=1e-12
    assert abs(loss-row["prequential_log_loss"]["hcsn_fast"])<=1e-10
    event_coefficients={}
    for sign in (-1,0,1):
        event=np.zeros(32);event[0]=sign
        hidden=cell.core["input_projection.weight"]@event+cell.core["input_projection.bias"]
        u=hidden/np.sqrt(np.mean(hidden*hidden)+cell.config.rms_eps)
        drive=cell.core["blocks.0.drive.weight"]@u+cell.core["blocks.0.drive.bias"]
        times=cell.core["blocks.0.time.weight"]@u+cell.core["blocks.0.time.bias"]
        coeff=affine_coefficients(drive,times,cell.config.dt_min,cell.config.dt_max)
        event_coefficients[str(sign)]={k:v.tolist() for k,v in coeff.items()}
        event_coefficients[str(sign)]["drive"]=drive.tolist()
    for name,digest in manifest["files"].items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest()==digest
    result=dict(schema="hepta.forced-switch-fast-posthoc-trace.v1",posthoc=True,
        new_independent_samples=0,diagnostic_fast_core_calls=len(trace),native_calls=0,
        full_clock_organ_calls=0,model_loads=1,model_id=cell.identity,core_id=cell.core_id,
        runtime=cell.runtime,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        input_sha256=row["input_sha256"],input=row,trace=trace,
        event_coefficients=event_coefficients,core={k:v.tolist() for k,v in cell.core.items()},
        readout=cell.readout.tolist(),config=cell.config_json,
        final_score_error=abs(old_margin-row["scores"]["hcsn_fast"]),
        cumulative_nll_error=abs(loss-row["prequential_log_loss"]["hcsn_fast"]))
    Path(output).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:result[k] for k in ("schema","diagnostic_fast_core_calls","new_independent_samples","final_score_error","cumulative_nll_error","model_id")}))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("source","input","output"):parser.add_argument("--"+name,required=True)
    args=parser.parse_args();run(args.source,args.input,args.output)
