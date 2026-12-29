"""P495. Same pinned Rust projection. Only the frozen ordinary contract keys run."""
from pathlib import Path
import hashlib
import json
import runpy
import sys

P=Path(__file__).resolve().parent
def need(cond,tag):
    if not cond:raise ValueError(tag)
def sha(b):return hashlib.sha256(b).hexdigest()
def locate(name,*dirs):
    return next(d/name for d in dirs if (d/name).is_file())
def pinned(file,h):
    b=file.read_bytes()
    need(sha(b)==h,file.name)
    return b

FOLDER=locate('native486.py',P,P.parent/'typed_trace',P.parent/'work486').parent
pinned(FOLDER/'native486.py','1a12881078fdb83a6a4d3a2dd22c41765ef30109a1e614b0474c903ec5ee1ea8')
prior=runpy.run_path(str(FOLDER/'native486.py'))
old,n,u,e,d,A,B,plan,T=[prior[x] for x in ('old','n','u','e','d','A','B','plan','T')]
PRIOR=prior['NEW']|prior['PRIOR']
OTHER=prior['OTHER']
RECEIPT='ce08c388d9703f292751678ca940f77c90a78adaebaa3acc4161a62ac4b720aa'
SUMMARY='bc407553f060e63359e1d77ca851fdf6954107bd2a6e9de2f98e09826c92186c'
CASES={
  "retained": [
    "cell_journal::tests::readback::read_only_handles_reopen_acknowledged_state_and_recheck_the_witness",
    "cell_journal::tests::roles::all_17_bindings_commit_and_replay_distinct_requests_and_measurements",
    "cell_journal::tests::temporal::pending_temporal_admission_recovers_original_output_then_abstains_after_deadline",
    "runtime::tests::export_tests::saturation_summary_is_retained_across_rollover_and_cold_recovery"
  ],
  "alignment": [
    "cell::tests::a_request_valid_receipt_must_still_match_the_entire_frozen_runtime_tuple",
    "cell::tests::inference_control_rejects_receipts_from_a_different_source_or_request",
    "shared_encoder::tests::duplicate_cells_and_bad_output_are_rejected_before_sharing",
    "shared_encoder::tests::stale_driver_request_or_generation_cannot_be_shared"
  ],
  "journal_fields": [
    "cell_journal::tests::transition::changed_receipt_scope_cannot_change_after_cold_recovery",
    "cell_journal::tests::transition::changed_tick_scope_cannot_poison_acknowledged_history",
    "cell_journal::tests::transition::incorrect_checkpoint_after_cannot_poison_acknowledged_history",
    "cell_journal::tests::transition::incorrect_checkpoint_before_cannot_poison_acknowledged_history",
    "cell_journal::tests::transition::incorrect_checkpoint_size_cannot_poison_acknowledged_history",
    "cell_journal::tests::transition::out_of_range_confidence_cannot_poison_acknowledged_history",
    "cell_journal::tests::transition::out_of_range_ood_cannot_poison_acknowledged_history"
  ],
  "model_fields": [
    "continuous_time::tests::coarse_batch_uses_one_real_anchor_and_commits_only_its_final_state",
    "plasticity::real_time_credit::tests::future_payload_is_excluded_but_foreign_boot_cannot_claim_future",
    "population_v2::tests::unframed_v2_checkpoint_requires_explicit_migration",
    "task_head_native::tests::invalid_identity_encodings_and_duplicate_keys_are_not_admitted",
    "temporal_trace_v2::tests::invalid_config_and_out_of_bound_states_fail_before_arithmetic"
  ]
}
FILES={
  "cell_journal_readback_tests.rs": "592d6c61e92e4dfa9b4a16e9b3a62cf6b86d22d7",
  "cell_journal_transition_tests.rs": "22d66a38574cf78a784f7ff666b09ced7a8c817a",
  "cell_role_journal_tests.rs": "4d3017b17cf911f1a7f9893c9f7e1c2668969a7e",
  "cell_temporal_journal_tests.rs": "f05a147e5218ec1b0c7661c3b748f914ef91eac0",
  "cell_tests.rs": "d37d24f5ea99b60cf07cd32aca91870665fc26f1",
  "continuous_time_tests.rs": "6b8ab65535810169df152de2aefefd3f4248702f",
  "plasticity/real_time_credit_tests.rs": "72ab482f87fd8a4add8fc28c82fa5802be77b778",
  "population_v2_tests.rs": "5960103375642bda383ab7ee2033a92722cc861d",
  "runtime_export_tests.rs": "d90e5913acc19a87cef229a826ffbe1f7c349619",
  "shared_encoder_tests.rs": "552ec9130c3202a8ad8b6d531449ddafbd9590f9",
  "task_head_native_tests.rs": "6d244ef0d48c2c3278aa93e6af63625fa8060346",
  "temporal_trace_v2_tests.rs": "68e7397b26e6e17e0ddeeedeffef1d6bcc3ce009"
}
NEW=set().union(*(set(group) for group in CASES.values()))
need(len(PRIOR)==247 and len(OTHER)==6 and len(NEW)==sum(map(len,CASES.values()))==20,'scope')
need(len(FILES)==12 and len(PRIOR|OTHER|NEW)==273,'distinct keys')
DECISION=dict(cases=CASES,reviewed=FILES,roster=old['ROSTER'],source=plan['compiled_source'],commit=plan['commit'],
              previous_receipt=RECEIPT,reference=prior['LABELS'],target_plan=n['PLAN'],previous_plan=prior['IDENTITY'])
IDENTITY=sha(n['canonical'](DECISION))

def select(raw):
    total=prior['select'](raw)
    pool=u['labels'](raw)-PRIOR
    need(total==347 and len(pool)==100 and NEW<=pool,'exact current remainder')
    return total

def inner(state,params):
    ws,deps=n['setup'](state,params)
    root=ws/B
    objects={k:d['gitid']('blob',(root/'src'/k).read_bytes()) for k in FILES}
    need(objects==FILES,'source identities')
    state.update(selected_plan=IDENTITY,reviewed=objects)
    image=d['build'](state,ws,B,deps)
    need(state[A]['inputs']==plan['infer_inputs'] and state[B]['inputs']==plan['neuron_inputs']
         and state[B]['image']==old['EXPECTED_IMAGE'],'same builds')
    count=select(d['run'](state,'listing',[str(image),'--list','--format','terse'],12,root))
    state['listing']['count']=count
    need(not d['run'](state,'ignored',[str(image),'--list','--ignored','--format','terse'],12,root),'no ignored')
    state['groups']={}
    for group,keys in CASES.items():
        u['single'](state,root,image,group,keys,count)
    state['final_source']=d['tree'](root/'src')
    need(state['final_source']==state['compiled_source'] and sha(image.read_bytes())==old['EXPECTED_IMAGE'][1],
         'tree and binary after execution')
    state['complete']=all(row['complete'] for row in state['groups'].values())

def previous():
    dirs=(P,FOLDER,T,P.parent/'work492',P.parent/'recap486')
    path=locate('native486.json',*dirs)
    pinned(path,RECEIPT)
    report=prior['verify'](path)
    need(report['plan']==prior['IDENTITY'] and report['combined_unique']==253 and
         report['combined_unique_library']==247 and report['remaining_library']==100 and
         set(report['passed'])==prior['NEW'],'earlier results')
    need(sha((json.dumps(report,sort_keys=True,indent=2)+'\n').encode())==SUMMARY,'P492 summary')
    return json.loads(old['decode'](path))

def archive():
    raw=json.loads(pinned(T.parent/'work431/source431.json',prior['LABELS']))
    keys={(target,h) for _,target,h,_ in raw['passed']}
    library=lambda items:{('library',sha(k.encode())) for k in items}
    earlier=library(PRIOR)|{(k,sha(t.encode())) for k,q in e['REG'].items() for t in q[3]}
    selected=library(NEW)
    need(len(keys)==len(raw['passed'])==366 and len(earlier)==253 and not earlier&selected
        and earlier|selected<=keys,'target and name correspondence')
    left=keys-earlier-selected
    counts={k:sum(t==k for t,_ in left) for k in sorted({t for t,_ in left})}
    need(counts['library']==80 and sum(counts.values())==93,'complement')
    return counts

def schedule():
    previous()
    return dict(**DECISION,plan=IDENTITY,launcher=sha((P/'native495.py').read_bytes()),
                groups={k:len(v) for k,v in CASES.items()},selected=len(NEW),previous_library=len(PRIOR),
                previous_integrations=len(OTHER),previous_overall=253,registered_or_inherited=366,
                if_complete_library=len(PRIOR|NEW),if_complete_remaining=archive())

def verify(path):
    first=previous()
    wire=old['decode'](path)
    state=u['audit'](old['Raw'](wire),P/'native495.py')
    need(state['selected_plan']==IDENTITY and state['reviewed']==FILES and not state['extra'],'P495 scope')
    for k in ('target_commit','target_plan','delta_files','compiled_source','lib_blob','final_source'):
        need(state[k]==first[k],'projection '+k)
    for pkg in (A,B):
        for field in ('inputs','inputs_sha','argv_sha','image'):
            need(state[pkg][field]==first[pkg][field],'identical compiled '+field)
    r=state['listing']
    need((r['count'],r['stdout_sha'],r['stdout_bytes'])==(347,old['ROSTER']['listing_sha'],
         old['ROSTER']['listing_bytes']),'registered roster')
    sizes=u['recount'](state,CASES,347)
    passed={x for entry in state['groups'].values() for x in entry['test']['passed']}
    need(passed==NEW and all(o['test']['limit_s']==65 for o in state['groups'].values()),'names and limits')
    left=archive()
    return dict(commit=state['target_commit'],source=state['final_source'],image=state[B]['image'],plan=IDENTITY,
                prior_receipt=RECEIPT,receipt_sha256=sha(path.read_bytes()),expanded_sha256=sha(wire),
                new_library=len(passed),new_integrations=0,reviewed_files=len(FILES),groups=sizes,passed=sorted(passed),
                combined_unique_library=len(PRIOR|passed),registered_library=347,remaining_library=left['library'],
                combined_unique_integrations=len(OTHER),registered_or_inherited=366,combined_unique=len(PRIOR|OTHER|passed),
                remaining_combined=sum(left.values()),remaining_by_target=left,
                compile_ns={k:state[k]['elapsed_ns'] for k in (A,B)},
                test_ns={k:v['test']['elapsed_ns'] for k,v in state['groups'].items()})

def main(args):
    if args==['--plan']:
        print(json.dumps(schedule(),sort_keys=True,indent=2))
    elif args[:1]==['--verify'] and len(args)==2:
        print(json.dumps(verify(Path(args[1])),sort_keys=True,indent=2))
    elif args==['inner']:
        state={'complete':False}
        try:inner(state,json.load(sys.stdin))
        except Exception as error:e['failed'](state,error)
        print(json.dumps(state,sort_keys=True))
    else:
        need(T==P==FOLDER and len(args)==2,'flat P486 host')
        support=u['SUPPORT']+['native421.py','plan421.json','delta421.gz','native480.py','native486.py','native495.py']
        result=e['outer'](Path(args[0]).resolve(strict=True),Path(args[1]).resolve(strict=True),'native495.py',support)
        print(old['encode'](result).decode('ascii'))
if __name__=='__main__':main(sys.argv[1:])
