"""Fresh-process deserialize, continue, and save the complete new-schema state."""
from pathlib import Path
import argparse
import json
import hashlib

from .model import RenewalBelief,RUNTIME_ID


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("weights","state","observations","output"):p.add_argument("--"+key,required=True)
    a=p.parse_args();model=RenewalBelief.loads(Path(a.weights).read_bytes())
    state=model.restore(Path(a.state).read_bytes())
    for sign in a.observations:
        if sign not in "+-":raise ValueError("binary suffix required")
        state,_=model.step(1 if sign=="+" else -1,state)
    raw=model.checkpoint(state);Path(a.output).write_bytes(raw)
    print(json.dumps(dict(model_id=model.identity,runtime_id=RUNTIME_ID,cursor=state.cursor,
        complete_state_sha256=hashlib.sha256(raw).hexdigest(),outputs=model.outputs(state).tolist(),
        base_outputs=model.base_outputs(state).tolist(),forecast_plus=model.forecast_plus(state))))
