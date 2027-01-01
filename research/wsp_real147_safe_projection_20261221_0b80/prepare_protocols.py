"""Create review drafts from source bytes only; never import target modules."""
from pathlib import Path
import ast,hashlib,json,os

root=Path(__file__).resolve().parent
for path in root.glob('*.py'):
    ast.parse(path.read_bytes(),filename=str(path))
names=sorted([p.name for p in root.glob('*.py')]+['MATHEMATICS_ZH.md','ORIGINAL_NUMERIC_PROFILE.json','SOURCE_COPY_IDENTITIES.json'])
sources={n:dict(bytes=len((root/n).read_bytes()),sha256=hashlib.sha256((root/n).read_bytes()).hexdigest()) for n in names}
threads={n:'1' for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')}
synthetic=dict(schema='hepta.real147.synthetic-qualification-protocol.v1',
    event='wsp0b80-real147-synthetic-once-v1',status='DRAFT_SOURCE_REVIEW_NO_EXECUTION',sources=sources,
    limits=dict(CPU_soft_hard=[15,16],AS_bytes=512*1024**2,single_CPU=True,inner_alarm_seconds=20,
                outer_timeout_KILL_seconds=25,output_total_bytes=4*1024**2,terminal_reserve_bytes=65536),
    environment=threads,actual_model_inputs=0,actual_model_forwards=0,new_neural_training_steps=0,
    qualification='Independent Fraction words/add/sub/mul/dot, exact dense oracle/dual, closed-form projection, original AST synthetic head',
    failure='Retain original unique outcome; no automatic rerun')
real=dict(schema='hepta.real147.actual-projection-protocol.v1',
    event='wsp0b80-real147-projection-once-v1',status='DRAFT_PENDING_RUNNER_REVIEW_AND_SYNTHETIC_RESULT',
    sources=sources,synthetic_result=None,root='/home/qian-qi/wsp0b80-real147-safe-projection-v1-20261221',
    export_root='/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1/export_once',
    export_manifest=dict(bytes=96498,sha256='7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26'),
    export_result=dict(bytes=8051,sha256='3f51c31b49d9242ff909bb2f4da7852e864df72c673d8548ac04a5a34d1bc2d6'),
    input_axis=dict(worlds=177,states=76984,all_rows=179890,nonzero_rows=69270,zero_rows_retained=110620,
                    all_previously_exposed=True,independent_payloads=0),
    geometry=dict(mutable_words=147,protected_words=49,
        rho_squared='7473634191514381335401/18889465931478580854784',
        reference='Fixed prior direct_q147 actual reference body minus actual E6 parent body; exact word differences',
        alpha_axis_hex=[x.hex() for x in (1.,1.-2.**-40,.5,0.)],zero_axis_reuses_all_parent_bytes=True,
        selection='All fixed axis bodies exact-qualified first; exact objective/axis order; first actual all-state-safe candidate; parent fallback explicit'),
    limits=dict(CPU_soft_hard=[180,181],AS_bytes=768*1024**2,NOFILE=128,FSIZE_bytes=4*1024**2,
        single_CPU=True,nice_min=15,inner_alarm_seconds=220,outer_timeout_KILL_seconds=240,
        H_timeout_seconds=270,H_memory_max_bytes=1024**3,H_cpu_quota_percent=100,
        whole_output_precharge_bytes=64*1024**2,terminal_reserve_bytes=1024**2,
        exact_operations=160000000,exact_bits=8192,policy_rational_operations=4000000,policy_rational_bits=32768,
        primal_tolerance_proposal_only=1e-11,queries_max=256,updates_max=1024,active_rows_max=147,
        new_actual_cached_head_calls_max=307936,new_whole_Actor_calls=0,new_hidden_reconstruction=0,
        new_optimal_DP_solutions=0,new_policy_occupancy_evaluations_max=177),
    environment=threads,
    ordering=['Exact original numeric profile metadata/library byte match','All76984 original parent Q6 word/first-legal checks',
        'One bounded sparse active-set proposal','All fixed alpha actual-word checks including zero rows and true radius',
        'Seal exact outputs and all body bytes','Original cached-head actual action check in fixed exact-objective order',
        'Selected own occupancy evaluation only if complete action axis changes'],
    unchanged_actions='Reuse exact parent return; record zero gain and zero new occupancy evaluations',
    actual_source='Original joint_deploy.predict AST; only already-saved tanh48 substituted; sigmoid and entire Q return preserved',
    cost_scope='Python own CPU through fsync/terminal flush includes library/source hashing, imports, parsing, all baseline/candidate heads and exact arithmetic; wrapper/supervisor CPU excluded. Original H durable state required.',
    route='Existing private ROG export28.9MB exceeds observed formal private Colab8MiB input contract; bounded saved-state CPU work. No current cloud unavailability claim or UNKNOWN resource reused.',
    production_or_broker_changes=0,
    failure='Retain original unique outcome; no automatic repeated projection, source change or budget increase')
for name,value in [('SYNTHETIC_PROTOCOL_DRAFT.json',synthetic),('REAL_PROTOCOL_DRAFT.json',real)]:
    with (root/name).open('x') as stream:
        stream.write(json.dumps(value,indent=2,sort_keys=True)+'\n')
print(json.dumps(dict(sources=len(sources),source_bytes=sum(x['bytes'] for x in sources.values()),
    python_runtime=os.environ.get('CODEX_PRIMARY_RUNTIME_PYTHON'),
    files=[dict(name=n,bytes=len((root/n).read_bytes()),sha256=hashlib.sha256((root/n).read_bytes()).hexdigest())
           for n in ('SYNTHETIC_PROTOCOL_DRAFT.json','REAL_PROTOCOL_DRAFT.json')]),indent=2))
