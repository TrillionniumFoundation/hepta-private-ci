"""Independent read-only reconstruction of the fixed 32k recorded decisions.

No producer module, model, generator, endpoint evaluator or statistical updater
is imported or executed. The statistics engine is reviewed separately.
"""
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
import gzip,hashlib,json,math,struct,time

B=Path('/tmp/hepta_root_scope_32768_v3/fresh_run_v1')
V=Path('/workspace/scratch/29b55c5f9afd/math_recovered/root_scope_work/v3')
O=Path('/workspace/scratch/29b55c5f9afd/wsp_recovered/root_scope_raw_review_v1')
LABELS=('b17','ball_direct','ball_adam','full_mlp_adam')
LAWS=('learned','independent')
N=32768

def need(x,label):
    if not x:raise ValueError(label)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def wire(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def strict_obj(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,'DUPLICATE_JSON_KEY');d[k]=v
    return d
def parse(raw):
    return json.loads(raw,object_pairs_hook=strict_obj,parse_constant=lambda v:(_ for _ in ()).throw(ValueError('NONFINITE_JSON')))
def file_json(p):return parse(p.read_bytes())
def f64(raw,n):
    need(type(raw) is str and len(raw)==16*n and raw==raw.lower(),'CANONICAL_F64_BYTES')
    bs=bytes.fromhex(raw);need(len(bs)==8*n,'F64_BYTES')
    v=struct.unpack('<'+'d'*n,bs);need(all(math.isfinite(x) for x in v),'FINITE_F64')
    return v

def main():
    start=time.process_time();wall=time.perf_counter()
    need(not (O/'RESULT.public.json').exists(),'NEW_REVIEW_OUTPUT')
    manifest=file_json(B/'OUTPUT_MANIFEST.private.json')
    need(len(manifest['files'])==270,'COMPLETE_SEALED_MANIFEST')
    for path,identity in manifest['files'].items():
        rel=Path(path);need(not rel.is_absolute() and '..' not in rel.parts,'RELATIVE_SEALED_MEMBER')
        need(pin((B/rel).read_bytes())==identity,'SEALED_MEMBER_IDENTITY:'+path)
    frozen_raw=(B/'FROZEN_BINDING.private.json').read_bytes();frozen=parse(frozen_raw)
    need(frozen_raw==(V/'FREEZE.private.json').read_bytes(),'EXACT_EXECUTION_FREEZE')
    reqraw=(V/'FINAL_REQUEST.private.json').read_bytes();request=parse(reqraw)
    need(pin(reqraw)==frozen['request_identity'] and request==frozen['request'],'EXACT_REQUEST')
    identities={}
    def check(path,identity):
        p=Path(path);need(p.is_file() and not p.is_symlink(),'INPUT_REGULAR_FILE')
        observed=pin(p.read_bytes());need(observed==identity,'FROZEN_INPUT:'+str(p));identities[str(p)]=observed
    for name,identity in request['implementation'].items():check(V/name,identity)
    root=Path(request['source_root'])
    for name,identity in request['source_pins'].items():check(root/name,identity)
    assets=file_json(root/'reference/original_ASSETS.json')
    for name,identity in assets['learned_sources'].items():check(root/'reference/assets/learned'/name,identity)
    check(root/'reference/assets/learned/generator.json',assets['generator'])
    for name,identity in assets['evaluation_sources'].items():check(Path(request['evaluation_root'])/name,identity)
    for name,row in request['models'].items():check(row['path'],row['identity'])
    for path,identity in frozen['numeric_profile']['binary_identities'].items():check(path,identity)
    result=file_json(B/'RESULT.public.json');statistics=file_json(B/'STATISTICS.public.json')
    outer=file_json(B.parent/'fresh_process_v1/PROCESS_COST.public.json')
    need(outer['successful_complete_process'] is True and outer['returncode']==0 and not outer['wall_timeout'],'COMPLETE_OUTER_PROCESS')
    need(outer['worker_CPU_including_import_and_exit']<=1800 and outer['wall_seconds']<=3600,'OUTER_RESOURCE_BOUNDS')
    need(outer['worker_result']==pin((B/'RESULT.public.json').read_bytes()),'OUTER_RESULT_IDENTITY')
    need(result['completed'] is True and result['fixed_endpoint_only'] is True and result['pass_latching'] is False,'FIXED_COMPLETE_RESULT')
    need(result['freeze']==pin(frozen_raw) and result['request']==pin(reqraw),'RESULT_FREEZE_REQUEST')
    need(result['candidate_frozen_unix_ns']==frozen['candidate_frozen_unix_ns']<result['holdout_started_unix_ns'],'FREEZE_PRECEDES_EVALUATION')
    need((B/'ACTOR_IDENTITIES_BEFORE.private.json').read_bytes()==(B/'ACTOR_IDENTITIES_AFTER.private.json').read_bytes(),'BEFORE_AFTER_ACTOR_BYTES')
    need(pin((B/'ENTROPY.private.bin').read_bytes())==result['entropy_identity'] and result['entropy_identity']['bytes']==16*N,'RETAINED_ENTROPY_TAPE')
    need(result['new_entropy_acquisitions']==1 and result['new_training']==0 and result['full_PMF_flows']==0,'DECLARED_EXECUTION_SCOPE')
    coords={(x['law'],x['coordinate']):x for x in statistics['coordinates']}
    quality={x['proposal']:x for x in statistics['quality']}
    need(set(coords)=={(law,label) for law in LAWS for label in (*LABELS,'tail')},'TEN_COORDINATES')
    sums={(law,label):F() for law in LAWS for label in (*LABELS,'tail')}
    child_tail={(law,label):F() for law in LAWS for label in LABELS}
    signs={(law,label):Counter(negative=0,positive=0,zero=0) for law in LAWS for label in LABELS}
    calls=Counter();sides_changed=Counter();seen=set();duplicates=0;index=0;total_raw=0;words=0;endpoints=0
    observations=sorted((B/'observations').glob('*.jsonl.gz'));need(len(observations)==128,'ALL_OBSERVATION_CHUNKS')
    initial={'broken':False,'budget':3,'charges':0.,'elapsed':0.,'history':[],'last_reliability':.5,'last_symbol':0,'pending':None,'submitted':None,'terminal':False,'tick':0}
    for chunk,path in enumerate(observations):
        need(path.name==f'{chunk:04d}.jsonl.gz','CHUNK_ORDER')
        raw=gzip.decompress(path.read_bytes());total_raw+=len(raw);lines=raw.splitlines();need(len(lines)==256,'FULL_CHUNK_EXTENT')
        for line in lines:
            row=parse(line);need(row['schema']=='hepta.root-scope.actual-world.v3' and row['index']==index and row['tape_block']==index,'COMPLETE_ORDERED_WORLD')
            public=row['public'];decision=row['decision'];need(decision['state']==initial,'ORIGINAL_INITIAL_STATE')
            need(public['id']==request['namespace']+'/ood/'+str(index),'WORLD_ID')
            schedule=json.dumps({k:v for k,v in public.items() if k not in ('id','packets','packet_sha256')},sort_keys=True,separators=(',',':'))
            signature=hashlib.sha256(schedule.encode()).hexdigest();need(signature==row['signature_sha256'],'SCHEDULE_SIGNATURE')
            duplicate=signature in seen;need(row['duplicate_retained'] is duplicate,'RETAINED_DUPLICATE_IDENTITY');seen.add(signature);duplicates+=duplicate
            need(type(public['read_price']) is list and len(public['read_price'])==6 and all(x in (.01,.18) for x in public['read_price']),'OOD_PRICE_SUPPORT')
            scoped=public['read_price'][0]<.03 or public['read_price'][0]>.12
            need(scoped and decision['scope'] is True,'PUBLIC_SCOPE_ONLY')
            need(decision['legal']==[0,1,2,4,5],'ROOT_LEGAL_ACTIONS')
            records=decision['complete_prediction_f64le_hex'];need('e6' in records,'PARENT_PREDICTION')
            decoded={}
            for label,record in records.items():
                need(label in ('e6',)+LABELS and set(record)=={'q','belief','mass','bank','logit'},'FIFTY_WORD_FIELD_LAYOUT')
                d={k:f64(record[k],n) for k,n in (('q',6),('belief',1),('mass',33),('bank',9),('logit',1))}
                q=d['q'];p,=d['belief'];need(record['q'][:16]=='0000000000000000' and 0<=p<=1,'STOP_ZERO_BELIEF_RANGE')
                need(q[4]==1-2*p and q[5]==2*p-1 and q[4]==-q[5],'TERMINAL_OUTPUT_RELATION')
                if label!='e6':
                    need(record['mass']==records['e6']['mass'] and record['bank']==records['e6']['bank'],'COMMON_PHYSICS_OUTPUT_WORDS')
                    if label!='full_mlp_adam':need(record['q'][16:64]==records['e6']['q'][16:64],'UNCHANGED_CONTINUATION_WORDS')
                decoded[label]=d;calls[label]+=1;words+=50
            parent=min(decision['legal'],key=lambda a:(-decoded['e6']['q'][a],a));need(parent==decision['parent_action'],'ORIGINAL_PARENT_ARGMAX')
            terminal=parent in (4,5)
            need(set(records)==set(('e6',)+LABELS) if terminal else set(records)=={'e6'},'EXACT_CANDIDATE_CALL_SCOPE')
            need(decision['candidate_omission_reason']==(None if terminal else 'scope_false_or_parent_non_SUBMIT'),'EXPLICIT_OMISSION_REASON')
            chosen={}
            for label in LABELS:
                if terminal:
                    q=decoded[label]['q'];a=4 if q[4]>q[5] else 5 if q[5]>q[4] else parent
                else:a=parent
                need(decision['sides'][label]==a,'SIDE_ONLY_SELECTOR');chosen[label]=a;sides_changed[label]+=a!=parent
            for law in LAWS:
                if terminal:
                    probability,=f64(row['endpoint_f64le_hex'][law],1);need(0<=probability<=1,'EVALUATOR_PROBABILITY')
                    probability=F(probability);tail=probability if parent==4 else 1-probability;endpoints+=1
                else:
                    need(row['endpoint_f64le_hex'][law] is None,'NO_ENDPOINT_ON_IDENTITY_PATH');probability=None;tail=F()
                need(F(row['root_tail'][law])==tail,'ROOT_TAIL_RECONSTRUCTION');sums[law,'tail']+=tail
                for label in LABELS:
                    gain=F() if not terminal else (chosen[label]-parent)*(4*probability-2)
                    need(-2<=gain<=2 and gain==F(row['gains'][law][label]),'EXACT_GAIN_RECONSTRUCTION')
                    sums[law,label]+=gain;signs[law,label]['positive' if gain>0 else 'negative' if gain<0 else 'zero']+=1
                    new_tail=tail-gain/2;need(0<=new_tail<=1,'CHILD_TAIL_IDENTITY');child_tail[law,label]+=new_tail
            index+=1
    need(index==N and total_raw==manifest['uncompressed_observation_bytes']==result['uncompressed_observation_bytes'],'ALL_FIXED_OBSERVATIONS_COMPLETE')
    need(duplicates==result['counts']['duplicate_worlds_retained'],'DUPLICATE_COUNT')
    need(endpoints==sum(result['evaluation_counts'][law+'_endpoint_returns'] for law in LAWS),'ENDPOINT_COUNT')
    for label,count in calls.items():need(count==result['Actor_counts'][label+'_predict_returns'],'PREDICT_COUNT')
    for key,total in sums.items():need(total/N==F(coords[key]['empirical_mean']),'EXACT_EMPIRICAL_MEAN')
    for (law,label),count in signs.items():need(dict(count)==quality[label]['sign_counts'][law],'SIGN_COUNTS')
    observations_public={'schema':'hepta.wsp.root-scope-independent-raw-review.v1','status':'passed',
        'complete_sealed_files':270,'complete_observation_chunks':128,'world_records':N,
        'full_saved_prediction_records':sum(calls.values()),'F64_words_decoded':words,
        'saved_endpoint_records':endpoints,'prediction_counts':dict(calls),'side_changes':dict(sides_changed),
        'uncompressed_observation_bytes':total_raw,'duplicates_retained':duplicates,
        'all_ten_exact_empirical_means_recomputed':True,'all_eight_sign_counts_recomputed':True,
        'all_eight_empirical_child_root_tail_means_above_one_tenth':all(x/N>F(1,10) for x in child_tail.values()),
        'empirical_child_root_tail_means':{law:{label:str(child_tail[law,label]/N) for label in LABELS} for law in LAWS},
        'current_bound_source_model_and_binary_files_checked':len(identities),
        'freeze_and_model_identities_unchanged':True,'outer_success_and_budgets_verified':True,
        'input_manifest':pin((B/'OUTPUT_MANIFEST.private.json').read_bytes()),
        'producer_result':pin((B/'RESULT.public.json').read_bytes()),'producer_statistics':pin((B/'STATISTICS.public.json').read_bytes()),
        'review_source':pin(Path(__file__).read_bytes()),'new_Actor_calls':0,'new_endpoint_calls':0,'new_generator_calls':0,'new_entropy':0,
        'new_training_steps':0,'new_native_calls':0,'statistical_recurrence_replayed_here':False,
        'scope':['Reconstructs decisions and exact observables from saved words, without reexecuting predictions or endpoints',
                 'Confirms declared full-run boundaries and current file identities, not hostile-host execution attestation',
                 'Empirical child-tail identity supports empirical risk equality only; population conclusion remains registered risk nonincrease',
                 'External sample independence, all-world implementation validity and real-market quality remain explicit premises'],
        'internal_CPU_seconds':time.process_time()-start,'internal_wall_seconds':time.perf_counter()-wall}
    (O/'INPUT_IDENTITIES.private.json').write_text(json.dumps(identities,sort_keys=True,indent=2)+'\n')
    (O/'RESULT.public.json').write_text(json.dumps(observations_public,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in observations_public.items() if k not in ('empirical_child_root_tail_means','scope')},sort_keys=True))

if __name__=='__main__':main()
