"""AST/source metadata preparation only; target science is not imported."""
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path(__file__).resolve().parent
NAMES=['MATHEMATICS_ZH.md','exact_math.py','loss_core.py','directed_mixture.py',
       'common_threshold.py','qualification.py','run_synthetic_once.py','prepare_synthetic_protocol.py']
sources={}
for name in NAMES:
    raw=(ROOT/name).read_bytes()
    if name.endswith('.py'):
        ast.parse(raw,filename=name)
    sources[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
protocol=dict(schema='hepta.global-hinge-action-gate-synthetic.v1',
    event='wsp0b80-global-hinge-action-gate-synthetic-once-v1',status='DRAFT_NOT_FOR_EXECUTION',
    sources=sources,scope='independent all-breakpoint and finite-path synthetic qualification only',
    actual_model_inputs=0,actual_graph_inputs=0,model_forwards=0,gradient_steps=0,
    fixed_axes=dict(breakpoint_cases=540,world_fixtures=2,deterministic_policy_cases=480,
        performance_identities=960,global_utility_lower_bound_checks=1920,
        invalid_core_inputs=8,unresolved_eta_rejection=1),
    resources=dict(CPU_soft_hard_seconds=[12,13],AS_bytes=256<<20,NOFILE=64,
        single_CPU=True,nice_min=15,alarm_seconds=20,outer_timeout_KILL_seconds=25,
        arithmetic_operation_cap=2000000,arithmetic_CPU_seconds=10,arithmetic_wall_seconds=17,
        rational_bits=16384,preoperation_bits=32770,total_output_including_lock=4<<20,
        single_output_max=2<<20,terminal_reserve=256<<10),
    accounting='CPU includes independent reference arithmetic; operation counter includes explicit budgeted core operations only. Pre-execution source/protocol reads and outer tool logs are separate from closed data-domain output accounting.',
    failure='retain original unique event and partial results; no automatic retry or changed limits')
raw=(json.dumps(protocol,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
with (ROOT/'SYNTHETIC_PROTOCOL_DRAFT.json').open('xb') as f:
    f.write(raw)
print(json.dumps(dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                     source_files=len(sources),target_imports=0,actual_inputs=0)))
