"""Freeze one descriptive challenge. Metadata/qualification must already exist."""
from pathlib import Path
import datetime,hashlib,json
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    if any((ROOT/x).exists() for x in ('run','LAUNCH_INTENT.private.json','SCIENTIFIC_RUN_CLAIM.private.json','PROTOCOL_FROZEN.json')):raise ValueError('freeze only once before science')
    q=json.loads((ROOT/'QUALIFICATION.json').read_bytes())
    if q['actor_calls'] or q['real_worlds_generated'] or q['entropy_calls'] or not all(x['passed'] for x in q['checks']):raise ValueError('data-free qualification')
    if q['source_sha256']!={str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'source').glob('*.py'))}:raise ValueError('qualify final source closure')
    source={str(p.relative_to(ROOT)):sha(p) for sub in ('source','support') for p in sorted((ROOT/sub).glob('*')) if p.is_file()}
    source['transport/safe_unpack_private_input.py']=sha(ROOT/'transport/safe_unpack_private_input.py')
    declared=('ARMS_PREPARED.json','NUMERIC_PROFILE_FROZEN.json','QUALIFICATION.json','INPUT_MANIFEST.json',
        'ALPHA_LEDGER_AUDIT.json','DESIGN_REVIEW_ZH.md','INPUT_PREPARATION.private.json','PAYLOAD_SIZE_ESTIMATE.json',
        'provenance/FRESH_CHALLENGE_RESOURCE_DECISION.json','transport/UNEXECUTED_KAGGLE_PLAN.json',
        'transport/challenge128.inputs.private.tar.xz','README.md')
    declarations={x:sha(ROOT/x) for x in declared}
    arms=json.loads((ROOT/'ARMS_PREPARED.json').read_bytes())
    p={'schema':'fixed-endpoint-prospective-challenge128-protocol-v1','status':'FROZEN_BEFORE_ENTROPY',
        'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'request_id':'wsp2a7-fit53-frozen-endpoint-challenge128-20261217-v1',
        'namespace':'wsp2a7_fit53_fixedendpoint_challenge128_20261217',
        'fixed_root':str(ROOT),'fixed_output_relative':'run',
        'arms':['parent','robust_f32','raw_autograd_f32','reachable_repair_f32'],
        'checkpoint_pins':arms['arms'],'design_exposure':arms['design_exposure'],
        'source_pins':source,'declaration_pins':declarations,
        'input_manifest_sha256':declarations['INPUT_MANIFEST.json'],
        'arms_prepared_sha256':declarations['ARMS_PREPARED.json'],
        'numeric_profile_sha256':declarations['NUMERIC_PROFILE_FROZEN.json'],
        'data_free_qualification_sha256':declarations['QUALIFICATION.json'],
        'thread_keys':['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'],
        'limits':{'science_wall_seconds':300,'external_wall_seconds':300,'process_group_cpu_seconds':300,
            'rss_bytes':1610612736,'states_per_world':25000,'total_states':100000,
            'actor_calls':400000,'value_passes':1024,'value_state_updates':800000,
            'minimum_free_bytes':536870912,'minimum_remaining_free_bytes':536870912,
            'per_world_archive_bytes':31457280,'all_world_archives_bytes':134217728},
        'sampling':{'entropy_calls':1,'entropy_bytes':131072,'proposal_slots_per_domain':4096,
            'seed_bits':128,'seed_byte_order':'big','domain_order':['iid','ood'],'n_iid':64,'n_ood':64,
            'historical_signatures':3696,'representation':'complete canonical semantic strings; full SHA256 binary bijection checked',
            'historical_rejection':'Only immutable full3696 set, determined before any model outcome; every proposal logged.',
            'new_duplicates':'Retained and counted as paired slots, never added to rejection set.',
            'exhaustion':'Abort incomplete; no expanded tape, redraw or replacement after outcomes.',
            'source':'Pinned original single-proposal AST, six unchanged categorical choices.',
            'distribution':'Original generator family conditional on nonmembership in the complete known historical set.',
            'randomness_assumption':'System random tape blocks are independent uniform128; hashing proves identity only.',
            'all_worlds_saved_before_Actor':True,'unknown_external_history_not_verified':True},
        'statistical_status':{'new_alpha_allocated':'0','prior_family_allocated_and_executed':'1/32',
            'larger_family_remaining_not_verified':True,'statistical_tests':False,'confidence_intervals_or_coverage_claim':False,
            'candidate_selection':False,'native_admission_or_deployment':False,'prospective_exploratory':True},
        'support_radius':{'iid':'3553621580972037/1407374883553280','ood':'4292493394837509/1407374883553280'},
        'cost_accounting':'All imports/identity/one entropy+proposals/graphs/four complete original Actor passes/eight exact values/world archives counted. Zero solver/BP/weight edits.',
        'execution':'One local CPU fallback: complete Colab input already exceeds source cap; Kaggle supports private inputs but original controller prelaunch read was unreachable. This challenge has zero cloud plan/execute calls. Prior Colab80 is separate.',
        'evaluation':{'actor':'Unchanged original full Actor, all4 F32 tensors loaded into FP64 arithmetic, legal first-index argmax.',
            'laws':['independent','learned'],'physical_template':'Identical nonnetwork physics/tables/confusion for all arms.',
            'graph':'Complete legal T6 DAG, original binary64 reward/fee/probability words, exact rational row normalization and Bellman values.',
            'no_cached_Actor':'All four forward passes computed in same actually observed local profile.',
            'metrics':'IID/OOD/all root absolute means; all-arm minus-parent and repair-minus-P/R/BP paired mean,variance,descriptive-SE,sign counts,worst differences; exact repair minus max(P,R) root floor; full state harms; uniformly weighted per-world Belief Brier/logloss.'},
        'pairwise_comparisons':[['reachable_repair_f32',x] for x in ('parent','robust_f32','raw_autograd_f32')],
        'comparison_limits':['BP only saw old33; repair saw161, so no matched-data edit-versus-training causal conclusion.',
            'A3 and B3 identical bytes are one arm, not two independent successes.',
            'Root-floor observations do not confer confidence, admission, all-state safety, native F32 arithmetic or deployment.',
            'New batch is never used to select/edit/retrain current candidates or revise limits.'],
        'failure_and_reentry':{'claim':'Original fixed root plus create-only supervisor intent and science claim; no resume/retry.',
            'entropy':'Durable intent before the sole system random call, durable tape before proposals; missing tape after intent never permits redraw.',
            'failure':'Any identity, graph, finite, support or budget error aborts, preserving all partial/exposed data; no skipped/replaced world.',
            'partial':'Only all128 completed is a complete panel; incomplete outcomes never promoted to success.',
            'resource_measurement':'100ms process-group sampling plus cooperative checks; cleanup latency reported, sampled RSS is not an instantaneous formal bound.',
            'cross_host':'No cloud/local duplication; root controller owns original request and reconciles unknown execution.'},
        'fresh_entropy_generated_at_freeze':False,'fresh_worlds_generated_at_freeze':0,'fresh_actor_calls_at_freeze':0}
    b=(json.dumps(p,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    with (ROOT/'PROTOCOL_FROZEN.json').open('xb') as f:f.write(b)
    print(json.dumps({'protocol_sha256':hashlib.sha256(b).hexdigest(),'sources':len(source),'declarations':len(declarations),'Actor':0,'worlds':0,'entropy':0}))
if __name__=='__main__':main()
