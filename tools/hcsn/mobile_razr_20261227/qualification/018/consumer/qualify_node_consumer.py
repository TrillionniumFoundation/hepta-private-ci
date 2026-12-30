"""Data-only qualification with digest-pinned private inputs supplied by the caller.
No phone, model or input operations are performed. Private JSON bytes are not distributed.
"""
import argparse,copy,hashlib,importlib.util,json,pathlib,sys
sys.dont_write_bytecode=True
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--consumer-dir",type=pathlib.Path,default=pathlib.Path(__file__).resolve().parents[3]/"controller/018")
parser.add_argument("--fixture-dir",type=pathlib.Path,required=True)
parser.add_argument("--out",type=pathlib.Path,required=True)
args=parser.parse_args()
SOURCE=args.consumer_dir.resolve()/"ordinary_hcsn_jd_workflow.py"
sys.path.insert(0,str(SOURCE.parent))
spec=importlib.util.spec_from_file_location("jd018_consumer",SOURCE)
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
fixture_pins={'original-terminal.json': 'b2b2724a0a5fdde3826af292462a71eb6b84a689feb4f7fae21b936408c2daa5', 'original-owner.json': '821625b038890a04c0b1082ed3b6d3c0e4a070d067288dae405dfd6bb5c598d7', 'original-workflow.json': '9f7166290b5c0ef764ae1a6a7293a87851972823216f87e854845541fc3081ec', 'original-proposal.json': '7e7bf291cbea46f55b2d1b2bbf80d6fa8b5870fb68aa01d38635eabe81e49161', 'original-source-observation.json': 'd98748811cf11f0150933917a8a0fbce5cea05d8e1814f206d93a8e40d536614', 'original-failed-observation.json': 'e8581447cfbcf6e4284469550a76263fd95515d7f33684627eac68567ae3d810', 'original-claim.json': 'd58b5e68f072473b18a86da765e8878650007debfc8863162585653494f598f9', 'original-rejected-result.json': '204ee4d928a2353d336febf9e6aa06273b2aa3140d081adcfb7f1c4651313c50'}
private=args.fixture_dir.resolve()
fixture_raws={n:(private/n).read_bytes() for n in fixture_pins}
assert all(hashlib.sha256(fixture_raws[n]).hexdigest()==fixture_pins[n] for n in fixture_pins)
v={n:json.loads(raw) for n,raw in fixture_raws.items()}
source=v["original-source-observation.json"];failed=v["original-failed-observation.json"]
workflow=v["original-workflow.json"];terminal=v["original-terminal.json"]
proposal=v["original-proposal.json"];claim=v["original-claim.json"];result=v["original-rejected-result.json"]
aid=claim["attempt_id"];assert result["attempt_id"]==aid
claim_name="attempt-"+aid+".claim.json";result_name="attempt-"+aid+".result.json"
source_name="observation-"+source["observation_id"]+".json"
failed_name="observation-"+failed["observation_id"]+".json"
proposal_name="hcsn-jd-proposal-"+proposal["model_run_id"]+".json"
names={"original-terminal.json":"RESULT.json","original-owner.json":"task-owner.json",
       "original-workflow.json":"hcsn-jd-query.json","original-proposal.json":proposal_name,
       "original-source-observation.json":source_name,"original-failed-observation.json":failed_name,
       "original-claim.json":claim_name,"original-rejected-result.json":result_name}
assert len(set(names.values()))==len(names)
raws={names[n]:raw for n,raw in fixture_raws.items()}
pins={names[n]:p for n,p in fixture_pins.items()}
values={names[n]:o for n,o in v.items()}
raw_fixture_paths={names[n]:private/n for n in names}
base="files/general-app-v1/"+source["task_id"]+"/"
data={"files":{base+n:{"original_utf8":raw.decode(),"bytes":len(raw),"sha256":pins[n],"value":values[n]}
 for n,raw in raws.items()}}
QUERY=workflow["owner_request"]["query_literal"]
binding={k:proposal[k] for k in ('task_id','owner_sha256','generation','target_sha256','display_id','runtime_generation')}
binding['authorization_sha256']=source['authorization_sha256'];binding['original_work_deadline_elapsed_ms']=711794144
observations={x['observation_id']:x for x in (source,failed)}
state=[.5]*64;winner=proposal['selected_numeric_candidate'];pending=(winner,proposal,pins[proposal_name])
checks=[]
def ok(name):checks.append({'name':name,'pass':True})
def refuse(name,call,why=None):
    try:call()
    except ValueError as e:
        assert str(e).startswith('HCSN_READONLY_PROOF_')
        if why is not None:assert str(e)=='HCSN_READONLY_PROOF_'+why,(name,str(e))
        checks.append({'name':name,'pass':True,'refusal':str(e)});return
    raise AssertionError('unsafe acceptance '+name)

actual,ax=M._policy(data,base,binding,terminal,workflow,QUERY,observations.__getitem__)
assert ax is None and actual['typed_decisions']==1 and actual['accepted_inputs']==0
assert actual['pending_branch_preserved'] and actual['unclaimed_home_discard_count']==0
assert not actual['query_submission_and_fresh_read_verified']
ok('actual013 failure remains pending with zero input and no success')
assert M._home_click_hash(proposal['typed_proposal'])==claim['action_sha256']
ok('actual013 click hash independently matches exact UTF16 ActionDecision encoding')

# This event and the original first-dispatch timestamp are explicit fixtures.
# The 013 producer did not emit this event; its original files remain unchanged.
event={'kind':'unclaimed_home_node_rejection_discarded','model_run_id':winner['model_run_id'],
 'numeric_proposal_sha256':pending[2],'observation_id':source['observation_id'],
 'graph_sha256':source['graph_sha256'],'failed_observation_id':failed['observation_id'],
 'failed_observation_sha256':pins[failed_name],
 'first_dispatch_started_elapsed_ms':711227975,'original_read_deadline_elapsed_ms':711238492,
 'typed_failure':'GENERAL_APP_NODE_REFRESH_STALE','maximum_recoveries':1,'claim_stamp_seen':True,
 'dispatch_gate_unclaimed':True,'live_gate_unchanged':True,'action_attempts':0,'consumed_attempts':0,
 'numeric_state_sha256':M.float_hash(state),'numeric_state_committed':False,'input_replayed':False,
 'serialized_evidence_grants_authority':False,'attempt_id':aid,'claim_sha256':pins[claim_name],
 'result_sha256':pins[result_name],'original_preparation_deadline_elapsed_ms':711243976,
 'original_final_read_deadline_elapsed_ms':711238492}
def recovery(e=None,d=None,obs=None,p=pending,decisions=1,actions=0,commits=0):
    return M._home_node_unclaimed_discard(data if d is None else d,base,binding,p,event if e is None else e,
      observations.__getitem__ if obs is None else obs,state,decisions,actions,commits)
rec=recovery();assert rec['deadline']==711238492 and rec['rejected_attempt_id']==aid
ok('synthetic new event joins exact original claim and result bytes within original proof expiry')
for key,value in {'kind':'unclaimed_home_frame_rejection_discarded','claim_stamp_seen':False,
 'dispatch_gate_unclaimed':False,'live_gate_unchanged':False,'action_attempts':1,'consumed_attempts':1,
 'numeric_state_committed':True,'input_replayed':True,'serialized_evidence_grants_authority':True,
 'typed_failure':'GENERAL_APP_ROOT_REFRESH_STALE','attempt_id':'../escape','numeric_proposal_sha256':'0'*64,
 'failed_observation_sha256':'0'*64,'claim_sha256':'0'*64,'result_sha256':'0'*64,
 'original_read_deadline_elapsed_ms':711238493,'original_final_read_deadline_elapsed_ms':711238493,
 'original_preparation_deadline_elapsed_ms':711243977,'first_dispatch_started_elapsed_ms':711228000}.items():
    v=copy.deepcopy(event);v[key]=value;refuse('synthetic event mutation '+key,lambda v=v:recovery(e=v))
for key,value in {'p':None,'decisions':2,'actions':1,'commits':1}.items():
    refuse('synthetic scope mutation '+key,lambda k=key,v=value:recovery(**{k:v}))
def repack(d,name,v):
    raw=json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()
    d['files'][base+name]={'original_utf8':raw.decode(),'bytes':len(raw),'sha256':M.sha(raw),'value':v}
    return M.sha(raw)
def changed_record(key,value,change_claim=True,nested=False):
    d=copy.deepcopy(data);e=copy.deepcopy(event);r=copy.deepcopy(result);c=copy.deepcopy(claim)
    if nested:r['final_input_read'][key]=value
    else:r[key]=value
    if change_claim and not nested:c[key]=value
    e['claim_sha256']=repack(d,claim_name,c);e['result_sha256']=repack(d,result_name,r)
    return d,e
bad={'dispatch_attempted':True,'accepted':False,'physical_input':True,'requires_human_confirmation':True,
 'confirmation_nonce':'foreign','text_utf8_bytes':1,'text_sha256':'0'*64,'action':'type','node_id':'n1',
 'proposed_node_id':'n1','node_path':'0','action_sha256':'0'*64,'actor_kind':'llm','model_issued':False,
 'model_run_id':'0'*32,'model_receipt_sha256':'0'*64,'hcsn_checkpoint_sha256':'0'*64,'hcsn_edit_epoch':0,
 'task_id':'0'*32,'generation':'0'*32,'owner_sha256':'0'*64,'authorization_sha256':'0'*64,
 'target_sha256':'0'*64,'display_id':0,'window_id':0,'task_id_android':1,'fresh_observation_id':source['observation_id'],
 'graph_sha256':'0'*64,'source_graph_sha256':'0'*64,'source_window_set_sha256':'0'*64,
 'target_continuity':'unchanged_complete_graph'}
for key,value in bad.items():
    d,e=changed_record(key,value);refuse('synthetic internally rehashed claim/result '+key,lambda d=d,e=e:recovery(e=e,d=d))
for key,value in {'error':'GENERAL_APP_ROOT_REFRESH_STALE','replay_allowed':True,'finished_elapsed_ms':711229936}.items():
    d,e=changed_record(key,value,False);refuse('synthetic original rejection '+key,lambda d=d,e=e:recovery(e=e,d=d))
bad={'complete':True,'proof_renewed':True,'graph_reads':2,'input_or_model_replayed':True,
 'complete_graph_equality_required':True,'target_continuity':'unchanged_complete_graph',
 'graph_sha256':source['graph_sha256'],'window_set_sha256':source['window_set_sha256'],
 'expected_graph_sha256':'0'*64,'expected_window_set_sha256':'0'*64,'prepared_node_id':'n1',
 'original_observation_finished_elapsed_ms':0,'started_elapsed_ms':711228776,
 'finished_elapsed_ms':711229938,'original_preparation_deadline_elapsed_ms':711229936,
 'read_deadline_elapsed_ms':711229936,'freshness_ms':5000,'freshness_origin':'extended_by_fixture'}
for key,value in bad.items():
    d,e=changed_record(key,value,False,True)
    refuse('synthetic internally rehashed final read '+key,lambda d=d,e=e:recovery(e=e,d=d))
v=copy.deepcopy(result['final_input_read']['original_window_ownership']);v['task_token_id']='0'*36
d,e=changed_record('original_window_ownership',v,False,True)
refuse('synthetic final read foreign original token',lambda:recovery(e=e,d=d))
d=copy.deepcopy(data);d['files'][base+result_name]['original_utf8']+=' '
refuse('original wrapper byte count tampered',lambda:recovery(d=d))
d=copy.deepcopy(data);d['files'].pop(base+claim_name)
refuse('missing claim bytes cannot imply unclaimed',lambda:recovery(d=d))
for key in ('accepted','confirmation_nonce','text_sha256'):
    d=copy.deepcopy(data);e=copy.deepcopy(event);c=copy.deepcopy(claim);r=copy.deepcopy(result)
    del c[key];del r[key];e['claim_sha256']=repack(d,claim_name,c);e['result_sha256']=repack(d,result_name,r)
    refuse('synthetic missing required null '+key,lambda d=d,e=e:recovery(e=e,d=d))
for key in ('graph_sha256','window_set_sha256'):
    d=copy.deepcopy(data);e=copy.deepcopy(event);r=copy.deepcopy(result);del r['final_input_read'][key]
    e['result_sha256']=repack(d,result_name,r)
    refuse('synthetic missing incomplete graph null '+key,lambda d=d,e=e:recovery(e=e,d=d))
d=copy.deepcopy(data);e=copy.deepcopy(event);r=copy.deepcopy(result);r['unknown_dispatch_outcome']=True
e['result_sha256']=repack(d,result_name,r)
refuse('synthetic extra unknown dispatch outcome',lambda:recovery(e=e,d=d))
for key in ('display_id','task_id','parent_task_id','user_id','user_serial','full_uid','task_token_id'):
    ax=copy.deepcopy(failed);v=ax['window_after'][key];ax['window_after'][key]=v+1 if type(v) is int else 'foreign'
    obs=dict(observations);obs[failed['observation_id']]=ax
    refuse('synthetic original owner mutation '+key,lambda obs=obs:recovery(obs=obs.__getitem__))

def fresh(index=1):
    ax=copy.deepcopy(source);ax['observation_id']=format(index,'032x')
    ax['started_elapsed_ms']=result['finished_elapsed_ms']+index*10
    ax['finished_elapsed_ms']=ax['started_elapsed_ms']+1
    return ax
def read_event(ax):
    return {'kind':'fresh_home_frame_read','sample':1,'observation_id':ax['observation_id'],
      'graph_sha256':ax['graph_sha256'],'original_read_deadline_elapsed_ms':event['original_read_deadline_elapsed_ms'],
      'numeric_state_committed':False,'input_replayed':False,'home_ready':True,'loading_only':False}
def read(rec,ax):M._home_recovery_read(rec,read_event(ax),lambda oid:ax,workflow['owner_request'])
home=fresh();rec=recovery();read(rec,home)
assert rec['reads']==1 and rec['ready']['observation_id']==home['observation_id']
ok('synthetic fresh complete home target after final rejection retains exact subtree')
for name,mutation in [('before_final_rejection',lambda a:a.update(started_elapsed_ms=result['finished_elapsed_ms']-1)),
 ('at_original_proof_expiry',lambda a:a.update(finished_elapsed_ms=event['original_read_deadline_elapsed_ms'])),
 ('source_read_reused',lambda a:a.update(observation_id=source['observation_id'])),
 ('failed_read_reused',lambda a:a.update(observation_id=failed['observation_id'])),
 ('changed_window',lambda a:a.update(window_id=0)),
 ('changed_window_set',lambda a:a.update(window_set_sha256='0'*64))]:
    ax=fresh();mutation(ax);refuse('synthetic new read '+name,lambda ax=ax:read(recovery(),ax))
ax=fresh();target=next(n for n in ax['nodes'] if n['id']==winner['node_id']);target['bounds'][0]+=1
refuse('synthetic target geometry changed',lambda:read(recovery(),ax))
refuse('synthetic second read after ready',lambda:read(rec,fresh(2)))

w=copy.deepcopy(workflow);w['events'].append(copy.deepcopy(event));w['numeric_branch_pending']=False
audit,ax=M._policy(data,base,binding,terminal,w,QUERY,observations.__getitem__)
assert ax is None and audit['typed_decisions']==1 and audit['accepted_inputs']==0
assert not audit['pending_branch_preserved'] and audit['unclaimed_home_discard_count']==1
assert not audit['query_submission_and_fresh_read_verified']
ok('synthetic discard retires pending proposal without state commit input or business success')
again=copy.deepcopy(w);again['events'].append(copy.deepcopy(event))
refuse('synthetic second discard shares one original budget',lambda:M._policy(data,base,binding,terminal,again,QUERY,observations.__getitem__))
again=copy.deepcopy(w);again['events'].extend(copy.deepcopy(workflow['events']))
refuse('synthetic new model prohibited before fresh complete read',lambda:M._policy(data,base,binding,terminal,again,QUERY,observations.__getitem__))
again=copy.deepcopy(w);again['events'].append(read_event(home));obs=dict(observations);obs[home['observation_id']]=home
audit,ax=M._policy(data,base,binding,terminal,again,QUERY,obs.__getitem__)
assert ax is None and audit['home_recovery_reads']==1 and audit['accepted_inputs']==0
ok('synthetic recovery observation alone cannot become accepted input')
t=copy.deepcopy(terminal);t['hcsn_jd_query_workflow']=copy.deepcopy(w)
paths=M.paths_for(t,source['task_id'],data)
assert base+claim_name in paths and base+result_name in paths
assert all(M._domain(p,source['task_id'],terminal['model_cleanup']['generation']) for p in paths)
ok('new event discovers exact original UUID claim and result in closed task domain')
t['hcsn_jd_query_workflow']['events'][-1]['attempt_id']='../outside'
refuse('synthetic attempt path traversal',lambda:M.paths_for(t,source['task_id'],data))

# Test the one-use guard after an explicitly injected validated-return boundary.
# This is not original accepted evidence and does not run full validation.
syn_data=copy.deepcopy(data);syn_w=copy.deepcopy(w);syn_term=copy.deepcopy(terminal)
syn_term['model_rounds']=2;syn_w['typed_numeric_decisions']=2;syn_w['numeric_branch_pending']=True
second=copy.deepcopy(workflow['events']);mid='1'*32
for event2 in second:
    event2.update(model_run_id=mid,observation_id=home['observation_id'],graph_sha256=home['graph_sha256'],
      original_deadline_elapsed_ms=home['finished_elapsed_ms']+1000)
p=copy.deepcopy(proposal);p.update(model_run_id=mid,observation_id=home['observation_id'],
  graph_sha256=home['graph_sha256'],numeric_candidates=second,selected_numeric_candidate=second[0])
p['typed_proposal']['observation_id']=home['observation_id'];repack(syn_data,'hcsn-jd-proposal-'+mid+'.json',p)
syn_w['events'] += [read_event(home)]+second+[{'kind':'original_dispatch_returned'}]
receipt={'attempt_id':aid,'finished_elapsed_ms':home['finished_elapsed_ms']+30,
 'final_input_read':{'started_elapsed_ms':home['finished_elapsed_ms']+10,'finished_elapsed_ms':home['finished_elapsed_ms']+20}}
original_returned=M._returned
try:
    M._returned=lambda *args:(home,receipt,'0'*64)
    refuse('synthetic validated-return boundary cannot reuse rejected attempt UUID',
      lambda:M._policy(syn_data,base,binding,syn_term,syn_w,QUERY,obs.__getitem__),'JD_NO_INPUT_REPLAY')
finally:M._returned=original_returned

assert all(raw_fixture_paths[name].read_bytes()==raw for name,raw in raws.items())
report={'schema':'hepta.jd014.original-node-consumer-qualification.v1','pass':True,
 'check_count':len(checks),'checks':checks,'source_pins':pins,
 'candidate_sha256':M.sha(SOURCE.read_bytes()),
 'producer_execution_qualified':False,'phone_calls':0,'new_gpu_calls':0,
 'new_recovery_event_first_dispatch_time_and_new_reads_are_explicit_fixtures':True,
 'replay_test_uses_explicit_validated_return_boundary_injection':True,
 'original013_bytes_unchanged':True,'original013_failure_not_promoted':True,'business_success_claimed':False}
out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
(out/'NODE-CONSUMER.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'pass':True,'checks':len(checks),'candidate_sha256':report['candidate_sha256']}))
