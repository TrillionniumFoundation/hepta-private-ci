"""Recompute only the one saved base/dense witness, with no fitting or new inputs."""
from pathlib import Path
import argparse
import hashlib
import json
import math

from tools.hcsn.numeric_belief_20261231.model import Belief, RUNTIME_ID


def run(models, input_file, output):
    if RUNTIME_ID != "e13a6d1c8fb72e215a20316be9d20d89736a461086083794975e61a9c026b2ee":
        raise ValueError("the pinned original numeric runtime is required")
    row=json.loads(Path(input_file).read_text())
    if row["input_sha256"]!="5707658363d49ebb833cf2310c8c2ab57599741b387a9cd044b43d01b90ee19c":
        raise ValueError("this reproducer is limited to the declared actual witness")
    selected={k:row[k] for k in ("family","pair","seed","mirror","label","observations")}
    encoded=json.dumps(selected,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    assert hashlib.sha256(encoded).hexdigest()==row["input_sha256"]
    values={};calls=0
    for name in ("base","dense64"):
        raw=(Path(models)/(name+".npz")).read_bytes();model=Belief.loads(raw)
        assert model.identity==row["model_ids"][name]
        state=model.initial();nll=0.
        for sign in row["observations"]:
            state,evidence=model.step(1 if sign=="+" else -1,state)
            nll-=math.log(evidence);calls+=1
        o=model.outputs(state);score=float(o[0]-o[1])
        assert abs(score-row["scores"][name])<=1e-12
        assert abs(nll-row["prequential_log_loss"][name])<=1e-10
        values[name]=dict(model_id=model.identity,npz_sha256=hashlib.sha256(raw).hexdigest(),
            score=score,nll=nll,log_joint=state.log_joint.tolist())
    result=dict(schema="hepta.forced-switch-single-witness-replay.v1",posthoc=True,
        diagnostic_numeric_forward_calls=calls,new_independent_samples=0,
        new_candidate_scores=0,native_calls=0,input_sha256=row["input_sha256"],
        runtime_id=RUNTIME_ID,actors=values,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    Path(output).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="actors"},sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("models","input","output"):parser.add_argument("--"+name,required=True)
    args=parser.parse_args();run(args.models,args.input,args.output)
