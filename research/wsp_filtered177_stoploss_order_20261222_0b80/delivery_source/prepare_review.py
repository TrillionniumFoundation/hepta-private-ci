"""Only parse source AST, copy metadata identities, and write a non-executable draft."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REMOTE = '/home/qian-qi/wsp0b80-filter177-stoploss-order-v1'
NAMES = ('run_once.py','saved_io.py','exact_math.py','stop_loss_core.py','qualify_tiny.py','bindings.py')


def pin(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write(name,value):
    (ROOT/name).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')


sources = {}
asts = {}
for name in NAMES:
    raw = (ROOT/name).read_bytes()
    asts[name] = ast.parse(raw,filename=name)
    sources[name] = pin(ROOT/name)
assign = next(node for node in asts['run_once.py'].body if isinstance(node,ast.Assign)
              and any(isinstance(x,ast.Name) and x.id=='RESOURCES' for x in node.targets))
assert isinstance(assign.value,ast.Call) and isinstance(assign.value.func,ast.Name)
assert assign.value.func.id=='dict' and not assign.value.args
resources = {item.arg:ast.literal_eval(item.value) for item in assign.value.keywords}
fixed = json.loads((ROOT/'FIXED_INPUTS.json').read_bytes())
assert fixed['payload_files']==177 and fixed['payload_bytes']==6922514
protocol = dict(schema='hepta.saved-stoploss.protocol.v1',
    event='wsp0b80-filter177-all-parent-stoploss-once-v1',
    status='DRAFT_SOURCE_REVIEW_ONLY',execution_authorized=False,
    remote_root=REMOTE,resources=resources,sources=sources,
    fixed_inputs=dict(path=REMOTE+'/FIXED_INPUTS.json',**pin(ROOT/'FIXED_INPUTS.json')),
    theory=pin(ROOT/'FINITE_PARENT_THRESHOLDS_ZH.md'),
    work=dict(worlds=177,roles=fixed['selected_roles'],states_source_identity_only=76984,
        maximum_atoms_per_distribution=54,maximum_decoded_atoms=76464,
        maximum_candidate_threshold_checks=66906,tiny_qualification_cases=12,
        tiny_arithmetic_operation_cap=20000,tiny_CPU_reserve=5,tiny_wall_reserve=8,
        actual_arithmetic_operation_cap=4000000,read_only_original_PMF_files=177,
        model=0,DP=0,PMF_generation=0,fit=0,new_worlds=0),
    input_contract=dict(canonical_exact_Fraction=True,positive_unique_ascending_loss=True,
        probability_sum_exactly_one=True,loss_is_negative_total_payoff=True,
        no_renormalization=True,zero_or_duplicate_atoms='REJECT current producer format',
        parent_thresholds_only=True,all_seven_arms_frozen=True,
        old_unfiltered_roles_not_numerically_used=True,pooled_interval_records_not_used=True,
        original_durable_H_required=True,original_metadata_bytes=1144232,
        original_PMF_bytes=6922514,maximum_PMF_file_bytes=137600),
    outcomes=dict(PASS='all parent thresholds completed; every exact difference <= 0',
        VIOLATION='at least one retained exact positive difference witness',
        UNKNOWN='unvisited or unsupported exact scalar or incomplete checks',
        global_error='preserve partial counts/witnesses; exit1; no retry or relaxed limits',
        complete_analysis_requires='177 iterations plus post-fsync resources plus original durable H exit0',
        full_distribution_equality='canonical atom-wise exact equality, never rounded summaries'),
    guarantees=dict(conditional_on_each_world_PASS=[
        'all real stop-loss thresholds','all beta in (0,1] loss CVaR',
        'nonincreasing mean loss','arbitrary identical mixture of these 177 worlds',
        'whole-episode random mixture of separately qualified controllers'],
        excluded=['new law','unseen worlds','64 or 1024 cohorts','arbitrary per-step switching',
                  'calls or completion or external price or global NDU acceptance']),
    I_O_scope=dict(source_loading='six verified byte strings, isolated no-site stdlib',
        source_bootstrap_counted=True,manifest_and_terminal_counted=True,
        aggregate_output_write_precharged=True,
        raw_certificate_serialization_cap_checked_after_serialization=True,
        failure_finalization_has_one_MiB_reserved=True,
        normal_interpreter_teardown_requires_external_durable_exit=True),
    route=dict(planned='rog isolated single CPU operator; no provider allocation in preparation',
        final_route_review_pending=True,
        reason='all exact PMFs already immutable on ROG; formal cloud input/output limits must be checked before execution',
        previous_fee_UNKNOWN_not_reused=True),
    reviews=[],scientific_execution_performed_during_preparation=False)
write('PROTOCOL_DRAFT.json',protocol)
draft_pin=pin(ROOT/'PROTOCOL_DRAFT.json')
request=dict(host='rog',executable='/usr/bin/nice',
    args=['-n','15','/usr/bin/python3','-I','-S','-B',REMOTE+'/run_once.py',
          REMOTE+'/PROTOCOL_FROZEN.json',draft_pin['sha256']],
    cwd=REMOTE,env={'PYTHONDONTWRITEBYTECODE':'1'},cpu_quota_percent=100,
    memory_max_bytes=536870912,timeout_seconds=90,
    idempotency_key=protocol['event'])
write('PREPARED_LAUNCH_DRAFT.json',dict(executable_now=False,
    instruction='replace protocol SHA only after exact parent review and freeze; do not dispatch draft',
    request=request))
write('STATIC_SOURCE_CHECK.json',dict(all_six_AST_parse=True,module_imports=0,
    actual_PMF_Fraction_parses=0,tiny_checks_executed=0,hinge_evaluations=0,
    source_pins=sources,source_lines={n:len((ROOT/n).read_bytes().splitlines()) for n in NAMES},
    exact_math_unchanged_from_prior_producer=sources['exact_math.py']['sha256']==
      '7cfb97e00d4cd84a0ed0ff9c7eef3fe332ad11fd22b6879b055899ad08f149cb'))
index_names=(*NAMES,'PROTOCOL_DRAFT.json','FIXED_INPUTS.json','PREPARED_LAUNCH_DRAFT.json',
    'STATIC_SOURCE_CHECK.json','FINITE_PARENT_THRESHOLDS_ZH.md','MATHEMATICAL_AND_EXECUTION_REVIEW_ZH.md')
write('REVIEW_INDEX.json',dict(state='source_and_metadata_only',
    files={name:pin(ROOT/name) for name in index_names},
    six_source_bytes=sum(x['bytes'] for x in sources.values()),protocol=draft_pin,
    mathematical_modules_executed=0,original_PMF_sources_recomputed=0))
print(json.dumps(dict(protocol=draft_pin,sources=sources,source_review_ready=True)))
