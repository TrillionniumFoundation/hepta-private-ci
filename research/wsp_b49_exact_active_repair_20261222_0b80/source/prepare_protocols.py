"""Build review metadata from source bytes only; no target import or data decode."""
from pathlib import Path
import ast,hashlib,json

ROOT=Path(__file__).absolute().parent
OUTPUT=ROOT/'protocol_prepared_v2'
REMOTE='/home/qian-qi/wsp0b80-b49-shared-head-exact-active-repair-v1'
REAL_KEY='wsp0b80-b49-shared-head-exact-active-real-once-v1'
SYNTHETIC_KEY='wsp0b80-b49-shared-head-exact-active-synthetic-once-v1'


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def save(path,value):
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as stream:stream.write(raw)
    return pin(raw)


def resources():
    limits=dict(repair=(30,31,45,8<<20,8<<20,2000000),
        actual=(15,16,25,4<<20,4<<20,1000000),synthetic=(15,16,20,4<<20,4<<20,1000000))
    return dict(phases={k:dict(cpu_soft=v[0],cpu_hard=v[1],wall=v[2],output=v[3],research_reads=v[4],
        guarded_fraction_calls=v[5]) for k,v in limits.items()},
        controller_cpu_soft=5,controller_cpu_hard=6,controller_wall=80,
        total_cpu_soft=50,total_cpu_hard_sum=53,external_timeout=90,H_timeout=105,
        AS_bytes=768<<20,H_memory_bytes=960<<20,total_output_bytes=24<<20,
        single_cpu=True,nice=15,file_cap=8<<20,child_log_cap=64<<10,
        controller_output_cap=8<<20,controller_read_cap=64<<20,
        per_numeric_phase_runtime_hash_read_cap=256<<20,expansion_cap=0,
        fraction_value_bits=16384,fraction_preoperation_bits=32770,
        synthetic_external_timeout=25,synthetic_H_timeout=35,synthetic_H_memory_bytes=832<<20,
        parent_prefork_cpu_soft=5,parent_prefork_cpu_hard=31,parent_prefork_SIGXCPU_default_fatal=True)


def main():
    OUTPUT.mkdir(mode=0o700,exist_ok=True)
    tree=ast.parse((ROOT/'run_real_once.py').read_bytes())
    assignments=[node for node in tree.body if isinstance(node,ast.Assign) and
        any(isinstance(target,ast.Name) and target.id=='NAMES' for target in node.targets)]
    if len(assignments)!=1:raise ValueError('one explicit source closure')
    names=ast.literal_eval(assignments[0].value)
    if type(names) is not set or len(names)!=20:raise ValueError('complete20 source names')
    sources={}
    for name in sorted(names):
        raw=(ROOT/name).read_bytes()
        if name.endswith('.py'):ast.parse(raw,filename=name)
        sources[name]=pin(raw)
    profile=pin((ROOT/'metadata/ORIGINAL_NUMERIC_PROFILE.json').read_bytes())
    index=pin((ROOT/'INPUT_INDEX_FROZEN.json').read_bytes())
    docs={name:pin((ROOT/name).read_bytes()) for name in
        ('MATHEMATICS_AND_SINGLE_CANDIDATE_ZH.md','COST_AND_PHASE_CONTRACT_ZH.md','REUSED_SOURCE_PINS.json')}
    base=dict(schema='hepta.b49-exact-active-once-protocol.v1',status='DRAFT_REVIEW_REQUIRED',
        execution_authorized=False,root=REMOTE,source_files=sources,resources=resources(),
        original_numeric_profile=dict(path=REMOTE+'/metadata/ORIGINAL_NUMERIC_PROFILE.json',**profile),
        automatic_retry=False,every_failed_or_unknown_event_retained=True,
        source_only_preparation=True,documents=docs)
    synthetic=dict(base,mode='synthetic',event_key=SYNTHETIC_KEY,phases=['synthetic'],
        input_index=None,actual_payload_reads=0,QP_calls=0,head_calls=0,
        expected_schema='hepta.b49.exact-active.synthetic.v1',
        execution_command=['/bin/bash',REMOTE+'/run_synthetic_once.sh','FROZEN_PROTOCOL_SHA'])
    real=dict(base,mode='real',event_key=REAL_KEY,phases=['repair','actual'],
        input_index=dict(path=REMOTE+'/INPUT_INDEX_FROZEN.json',**index),synthetic_qualification=None,
        teacher='filtered_direct_belief49',worlds=177,original_states=76984,support_states=1236,
        original_inequalities=1977,original_active_rows=23,
        mutable_parameter_words=49,protected_parameter_words=147,
        original_rho_squared='7473634191514381335401/18889465931478580854784',
        strict_margin='1/1099511627776',generation_guard='2*sum_j(2^-53*(abs(parent_j)+1)+2^-1075)',
        original_acceptance_bounds_changed=False,guard_is_not_a_complete_BLAS_error_bound=True,
        max_exact_linear_repairs=1,max_serializations=1,max_QP_calls=0,max_parent_head=1236,max_candidate_head=1236,
        exact_generation_and_serialized_gates_precede_producer=True,teacher_PMF_only_after_complete_actual_match=True,
        forbidden=['new_teacher','new_active_set','new_QP','new_LP','candidate_grid','radial_rescale','ULP_search',
            'margin_retuning','independent_law','64_or_1024_worlds','new_BFS','encoder','DP','PMF','old_event_replay'],
        execution_command=['/bin/bash',REMOTE+'/run_real_once.sh','FROZEN_PROTOCOL_SHA'])
    sp=save(OUTPUT/'SYNTHETIC_PROTOCOL_DRAFT.json',synthetic)
    rp=save(OUTPUT/'REAL_PROTOCOL_DRAFT.json',real)
    review=dict(status='SOURCE_AND_METADATA_ONLY',sources=sources,source_bytes=sum(v['bytes'] for v in sources.values()),
        source_files=20,documents=docs,input_index=index,synthetic_protocol=sp,real_protocol=rp,
        original_failed_event='wsp0b80-b49-shared-head-real-once-v1',
        target_imports=0,qualifications=0,real_array_reads=0,exact_repairs=0,model_calls=0)
    identity=save(OUTPUT/'REVIEW_INDEX.json',review)
    print(json.dumps(dict(index=identity,synthetic=sp,real=rp,source_bytes=review['source_bytes'],
                         target_imports=0,scientific_execution=0),sort_keys=True))


if __name__=='__main__':main()
