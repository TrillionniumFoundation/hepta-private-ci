"""Independent frozen-input/AST review; no original project imports or science."""
from pathlib import Path
import ast,copy,gzip,hashlib,json,math,struct,time
ROOT=Path('/tmp/hepta-challenge128-frozen-endpoint-2a7-v1')
OUT=Path('/tmp/hepta-literature-postcutoff-20261217/challenge128_freeze_review')
PIN='2a4aff85f9baf702b2920dfe7a2ef8601ef498c04867432f1703d91db0cb411b'
LEDGER={}
def read(path):
    path=Path(path);b=path.read_bytes();LEDGER[str(path)]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};return b
def get(path):return json.loads(read(path))
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def check(path,pin,size=None):
    b=read(path);assert hashlib.sha256(b).hexdigest()==pin
    if size is not None:assert len(b)==size
    return b
def decode(raw):
    n=struct.unpack('<Q',raw[:8])[0];h=json.loads(raw[8:8+n]);offset=0;network={}
    shapes=[('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,))]
    assert set(h)=={'network.'+k for k,s in shapes}
    for name,shape in shapes:
        count=math.prod(shape)
        assert h['network.'+name]=={'dtype':'F32','shape':list(shape),'data_offsets':[offset,offset+4*count]}
        v=list(struct.unpack('<'+'f'*count,raw[8+n+offset:8+n+offset+4*count]));assert all(math.isfinite(x) for x in v)
        network[name]=[v[i:i+shape[1]] for i in range(0,count,shape[1])] if len(shape)==2 else v;offset+=4*count
    assert len(raw)==8+n+offset==17592
    return network

def main():
    start=time.perf_counter();OUT.mkdir(exist_ok=False)
    p=json.loads(check(ROOT/'PROTOCOL_FROZEN.json',PIN))
    assert len(p['source_pins'])==13 and len(p['declaration_pins'])==12
    for name,pin in {**p['source_pins'],**p['declaration_pins']}.items():
        b=check(ROOT/name,pin)
        if name.endswith('.py'):ast.parse(b.decode(),filename=name)
    manifest=get(ROOT/'INPUT_MANIFEST.json');assert len(manifest['files'])==len({x['path'] for x in manifest['files']})==27
    for item in manifest['files']:check(ROOT/item['path'],item['sha256'],item['bytes'])
    assert sum(x['bytes'] for x in manifest['files'])==manifest['input_bytes']==2158158
    prep=get(ROOT/'INPUT_PREPARATION.private.json')
    for row in prep['files']:assert check(ROOT/row['path'],row['sha256'],row['bytes'])==read(row['source'])
    strings=[json.loads(x) for x in read(ROOT/'inputs/known_signatures.jsonl').splitlines()]
    assert len(strings)==len(set(strings))==3696
    for x in strings:
        d=json.loads(x);assert canon(d).decode()==x and not {'id','packets','packet_sha256'}&set(d)
    assert read(ROOT/'inputs/known_sha256.bin')==b''.join(hashlib.sha256(s.encode()).digest() for s in strings)
    old={json.loads(x) for x in read(prep['exposure_sources'][0]).splitlines()}
    prior=json.loads(gzip.decompress(read(prep['exposure_sources'][1])));appended={x['signature'] for x in prior}
    assert len(old)==3568 and len(prior)==len(appended)==128 and not old&appended and set(strings)==old|appended
    arms=get(ROOT/'ARMS_PREPARED.json');assert arms['arms']==p['checkpoint_pins'] and not arms['matched_data_edit_vs_training_comparison']
    template=json.loads(gzip.decompress(read(ROOT/'inputs/parent_template.private.json.gz')))
    physical={k:v for k,v in template.items() if k!='network'}
    assert hashlib.sha256(canon(physical)).hexdigest()==arms['nonnetwork_canonical_sha256']
    for name,m in arms['arms'].items():
        model=copy.deepcopy(template);model['network']=decode(check(ROOT/m['path'],m['sha256'],m['bytes']))
        assert hashlib.sha256(canon(model)).hexdigest()==m['canonical_sha256']
    expected=['parent','robust_f32','raw_autograd_f32','reachable_repair_f32'];assert p['arms']==expected and set(arms['arms'])==set(expected)
    assert p['sampling']['entropy_calls']==1 and p['sampling']['entropy_bytes']==131072 and p['sampling']['proposal_slots_per_domain']==4096
    assert p['sampling']['n_iid']==p['sampling']['n_ood']==64 and p['sampling']['seed_bits']==128
    assert p['statistical_status']['new_alpha_allocated']=='0' and not p['statistical_status']['candidate_selection']
    lim=p['limits'];assert lim['actor_calls']==4*lim['total_states']==400000 and lim['value_passes']==1024 and lim['value_state_updates']==800000
    assert lim['science_wall_seconds']==lim['external_wall_seconds']==300 and lim['rss_bytes']==1610612736
    qual=get(ROOT/'QUALIFICATION.json');assert len(qual['checks'])==12 and all(x['passed'] for x in qual['checks'])
    assert qual['actor_calls']==qual['original_proposal_calls']==qual['real_worlds_generated']==qual['entropy_calls']==0
    for name,pin in qual['source_sha256'].items():assert p['source_pins'][name]==pin
    run=read(ROOT/'source/run_fresh128.py').decode();tree=ast.parse(run)
    entropy=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='os' and n.func.attr=='urandom']
    assert len(entropy)==1 and ast.literal_eval(entropy[0].args[0])==131072
    assert run.index('save(out/"ENTROPY_INTENT.json"')<run.index('tape=os.urandom(131072)')<run.index('tid=save_bytes(out/"ENTROPY_TAPE.private.bin"')<run.index('rows,sampling=sample(')
    assert run.index('save(out/"ALL_PUBLIC_WORLDS_BEFORE_EVALUATION.private.json.gz"')<run.index('for row in rows:')<run.index('save(directory/"INPUTS.private.json.gz"')<run.index('pred=actor.predict(public,state)')
    assert 'calls+=1;pred=actor.predict(public,state)' in run and 'if calls>=protocol["limits"]["actor_calls"]' in run
    assert '"original_proposal_calls":sum(' in run and '"accepted_world_slots":128' in run
    supervise=read(ROOT/'source/supervise_local.py').decode();assert supervise.index('input before child import')<supervise.index('subprocess.Popen(')
    profile=get(ROOT/'NUMERIC_PROFILE_FROZEN.json');assert profile['numpy']=='2.3.5' and profile['scipy']=='1.17.0' and profile['active_fegetround']==0
    assert profile['single_thread_not_single_physical_core_claim'] and profile['affinity']==list(range(9))
    assert all(v=='1' for v in profile['thread_env'].values()) and all(t['num_threads']==1 for t in profile['threadpool_images'])
    images=[profile['numpy_core'],profile['python_executable']]+profile['c_runtime_images']+[t['image'] for t in profile['threadpool_images']]
    for image in images:check(image['path'],image['sha256'],image['bytes'])
    resource=get(ROOT/'provenance/FRESH_CHALLENGE_RESOURCE_DECISION.json');cloud=get(ROOT/'transport/UNEXECUTED_KAGGLE_PLAN.json')
    assert resource['this_challenge_plan_calls']==resource['this_challenge_execute_calls']==0
    assert cloud['plan_calls']==cloud['execute_calls']==cloud['collect_calls']==0 and not cloud['executed']
    assert cloud['archive']['bytes']==500920 and cloud['complete_private_input_base64_bytes']==667896>262144
    for name in ['run','SCIENTIFIC_RUN_CLAIM.private.json','LAUNCH_INTENT.private.json','EXECUTION_RECEIPT.json']:
        assert not (ROOT/name).exists(),'science already begun: '+name
    review={'schema':'hepta.challenge128.independent-freeze-review.v1','status':'PASS_CONDITIONAL_STATIC_REVIEW','protocol_sha256':PIN,
        'review_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'source_pins':13,'declaration_pins':12,'inputs':27,
        'source_inputs_byte_copies':len(prep['files']),'historical_signatures':3696,'checkpoint_full_word_decodes':4*4324,
        'qualified_data_free_checks':12,'numeric_images_verified':len(images),'science_not_started_at_review':True,
        'semantics':['Four fixed complete F32 files and physical template; unchanged common FP64 Actor.','All128 public specifications plus immutable physics/source precede every Actor; each complete DAG precedes its own world Actor.','One131072B tape;4096 seed slots/domain; only immutable historical3696 rejected; peer duplicates retained and counted. System randomness is an assumption, not proved by hashes.','Same known finite laws and exact DP for four models; root floor only descriptive, never selects or edits.','Supervisor verifies27 inputs before child imports; all source/input/declaration pins rechecked before entropy and after science.','300s/1.5GiB cooperative and100ms process-group checks; sampled resources are not an instantaneous formal bound.'],
        'boundaries':['Static review is not successful science. CAS and verified remote freeze receipt remain required before launch.','Only supplied3696 history is excluded, not unknown external history.','Create-only original-root records and coordinating owner; not a distributed anti-replay proof.','BP saw33 and repair161: no matched-data training-versus-edit causal conclusion.','F32 storage is not native F32 execution qualification. alpha0, no inference/confidence/admission/deployment.','Initial reviewer source write hit ENOSPC before execution; only a byte-identical own archive duplicate was removed. Current launch still requires protocol free-disk precheck.'],
        'new_actor_calls':0,'new_policy_value_DP':0,'new_worlds':0,'new_entropy':0,'new_solver_calls':0,'new_training_steps':0,'wall_seconds':time.perf_counter()-start}
    (OUT/'REVIEW.json').write_text(json.dumps(review,sort_keys=True,indent=2)+'\n')
    (OUT/'READ_LEDGER.json').write_text(json.dumps(LEDGER,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:review[k] for k in ['status','protocol_sha256','checkpoint_full_word_decodes','historical_signatures','wall_seconds']}))

if __name__=='__main__':main()
