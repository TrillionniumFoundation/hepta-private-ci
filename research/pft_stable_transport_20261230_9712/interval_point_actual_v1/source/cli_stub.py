"""Synthetic operator contract fixture: does not call a mathematical solver."""
import hashlib
import json
from pathlib import Path
import sys

raw=sys.stdin.buffer.read(65537)
if len(raw)>65536:raise ValueError('synthetic request cap')
request=json.loads(raw)
out=Path(request['output_directory'])
witness=b'{}\n'
if request['request_id']=='cli_artifact_inventory_reject':
    (out/'INTERVAL_WITNESS.private.json').mkdir()
    (out/'OPERATOR_RECEIPT.private.json').mkdir()
    (out/'OPERATOR_COST.public.json').mkdir()
else:
    (out/'INTERVAL_WITNESS.private.json').write_bytes(witness)
result=dict(schema='hepta.interval-point.actual-public.v1',
    status='bounded_all_feasible_kappa_ideal_family',result_valid_for_claim=True,
    synthetic_stub=True,actual_solver_runs=0,
    private_witness=dict(bytes=len(witness),sha256=hashlib.sha256(witness).hexdigest()),
    work=dict(new_solver_calls_attempted=0,new_solver_calls_completed=0),
    output=dict(target_gap_met=False,termination='derivative_uncertain'))
(out/'INTERVAL_RESULTS.public.json').write_text(json.dumps(result,sort_keys=True)+'\n')
print(json.dumps(dict(synthetic_stub=True,actual_solver_runs=0)))
