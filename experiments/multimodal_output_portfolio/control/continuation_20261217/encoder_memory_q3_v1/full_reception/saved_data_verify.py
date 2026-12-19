import hashlib,json,pathlib
R=pathlib.Path('/tmp/hepta_ndu_20261217')
D=R/'q3_encoder_memory_originals_124'
C=[]
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def ck(n,a,b):
    ok=a==b;C.append(dict(name=n,passed=ok,actual=a,expected=b))
    if not ok:raise ValueError(n)
def raw(p):return (D/p).read_bytes()
def doc(p):return json.loads(raw(p))
def pin(n,b,p):
    v=ident(b)
    for k in ('bytes','sha256','git_blob'):
        if k in p:ck(n+':'+k,v[k],p[k])
    return v
F={str(p.relative_to(D)):ident(p.read_bytes()) for p in D.rglob('*') if p.is_file()}
ck('files',len(F),124);ck('total_bytes',sum(v['bytes'] for v in F.values()),28652308)
outer=doc('ARTIFACT_MANIFEST.json')
pin('outer',raw('ARTIFACT_MANIFEST.json'),dict(bytes=17128,sha256='5154238070f4d852691fb9976aed8045073f94b9ba2ea6314a66c92d8dd0bdca',git_blob='62b4b1713c48fec333d6b2676cfb58632d576945'))
ck('outer_namespace',sorted(outer['files']),sorted(set(F)-{'ARTIFACT_MANIFEST.json'}))
for p,v in outer['files'].items():pin('outer:'+p,raw(p),v)
child=doc('calculation/ARTIFACT_MANIFEST.json')
ck('child_count',len(child['files']),118)
ck('child_namespace',sorted(p['name'] for p in child['files']),sorted(p[12:] for p in F if p.startswith('calculation/') and p!='calculation/ARTIFACT_MANIFEST.json'))
for p in child['files']:pin('child:'+p['name'],raw('calculation/'+p['name']),p)
ck('child_total',sum(p['bytes'] for p in child['files']),child['total_before_manifest'])
ck('child_cap',child['output_cap'],96*1024*1024)
ck('child_within_cap',sum(v['bytes'] for p,v in F.items() if p.startswith('calculation/'))<=child['output_cap'],True)
ck('parent_files',sorted(p for p in F if not p.startswith('calculation/')),['ARTIFACT_MANIFEST.json','child.stderr','child.stdout','child_phase.json','parent_receipt.json'])
phase=doc('child_phase.json');parent=doc('parent_receipt.json');ver=doc('calculation/verification.json')
for k,v in dict(complete=True,exit_code=0,timeout=False,group_absent=True,automatic_retries=0,unexpected_group_after_leader=False).items():ck('phase:'+k,phase[k],v)
for k in ('stdout','stderr'):pin('log:'+k,raw('child.'+k),phase['logs'][k])
for k,v in dict(passed=True,child_started=True,group_absent=True,automatic_retries=0,deployment_accepted=False,online_included=False).items():ck('parent:'+k,parent[k],v)
ck('verification_pin',ident(raw('calculation/verification.json'))['sha256'],child['verification_sha256'])
for k,v in dict(completed=True,all_new_canonical_payloads_saved=True,actual_tree_count=16,canonical_tree_head_emissions=1216,canonical_tree_byte_decodes=1216,canonical_tree_payloads_saved=1216,canonical_tree_payload_bundle_files=16,actual_policy_calls=144,actual_advance_calls=128,actual_initial_calls=16,baseline_reexecuted=False,backprop_calls=0,optimizer_calls=0,new_policy_search_calls=0,deployment_accepted=False).items():ck('verification:'+k,ver[k],v)
modes=['text','image','audio','video'];new=[];external=[]
for cohort,reference in [('candidate_train','baseline_train'),('retained_eval','baseline_eval')]:
 for i in range(8):
    name=f'calculation/{cohort}/tree_{i:02d}.json';t=doc(name);s=t['payload_storage'];bname='calculation/'+s['bundle']['name'];b=raw(bname)
    ck(name+':schema',t['schema'],'neural-media-complete-tree-payload-v1')
    ck(name+':route',t['decoder_route'],'text-initial-memory-v1')
    ck(name+':shape',[len(t['payloads']),len(t['policy_nodes']),len(t['leaves']),len(t['first_branches']),len(s['offsets'])],[76,9,73,8,76])
    ck(name+':all_saved',t['payloads_fully_saved'],True);ck(name+':calls',[t['actual_byte_decodes'],t['actual_head_outputs'],t['policy_calls'],t['rng_calls']],[76,76,9,0])
    ck(name+':bundle_name',bname,f'calculation/{cohort}/tree_{i:02d}.payloads.bin');pin(name+':bundle',b,s['bundle'])
    ck(name+':storage', [s['schema'],s['count'],s['deduplicated']],['concatenated-codec-bytes.v1',76,False])
    at=0;counts=dict.fromkeys(modes,0)
    for j,p in enumerate(t['payloads']):
        ck(name+f':offset{j}',s['offsets'][j],at);ck(name+f':payload_bound{j}',type(p['bytes']) is int and 0<=p['bytes']<=32768,True)
        pin(name+f':payload{j}',b[at:at+p['bytes']],p);counts[p['mode']]+=1;at+=p['bytes']
    ck(name+':bundle_end',at,len(b));ck(name+':modes',counts,dict.fromkeys(modes,19))
    ck(name+':counts_total',sum(x['count'] for x in t['leaves'])+t['failure_probability_count'],1024)
    old=doc(f'calculation/reference/{reference}/tree_{i:02d}.json')
    for k in ('video_id','targets_sha256','requested_modalities'):ck(name+':reference_'+k,t[k],old[k])
    for j,l in enumerate(t['leaves']):ck(name+f':leaf_modes{j}',[t['payloads'][pid]['mode'] for pid in l['payload_ids']],modes)
    new.append(dict(tree=name,video_id=t['video_id'],targets_sha256=t['targets_sha256'],bundle=dict(name=bname,**ident(b)),payloads=76))
for cohort in ['baseline_train','seed_train','baseline_eval']:
 for i in range(8):
    n=f'calculation/reference/{cohort}/tree_{i:02d}.json';t=doc(n);p=t['payload_storage']['bundle'];ck(n+':external','calculation/'+p['name'] in F,False)
    external.append(dict(tree=n,bundle=p,received_bundle_in_Q3=False))
ck('exact_bundle_set',sorted(p for p in F if p.endswith('.payloads.bin')),sorted(p['bundle']['name'] for p in new))
ck('payload_bytes',sum(p['bundle']['bytes'] for p in new),ver['canonical_tree_payload_bytes'])
CP={}
for role,sha in [('accepted','ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2'),('seed','95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2'),('proposed','95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2')]:
 b=raw('calculation/checkpoints/'+role+'.f32le');layout=doc('calculation/checkpoints/'+role+'.layout.json');CP[role]=pin('checkpoint:'+role,b,dict(bytes=3308492,sha256=sha));ck('layout:'+role,layout['sha256'],sha)
 pin('phi:'+role,b[57088:57548],dict(bytes=460,sha256='dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d'))
ck('seed_proposed_same',raw('calculation/checkpoints/seed.f32le')==raw('calculation/checkpoints/proposed.f32le'),True)
dec=doc('calculation/decision.json');fm=doc('calculation/functional_models.json')
ck('decision_commit',dec['committed'],True);ck('no_eval_selection',dec['selection_used_evaluation_targets'],False);ck('retained_model',fm['retained'],fm['candidate'])
for role,key in [('accepted','old_functional_model'),('candidate','proposed_functional_model'),('retained','retained_functional_model')]:ck('model:'+role,dec[key],fm[role])
ck('retained_identity',fm['retained']['identity_sha256'],'6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664')
reps=doc('calculation/representatives.json');ck('representatives',len(reps),8)
for i,r in enumerate(reps):
 t=doc(f'calculation/retained_eval/tree_{i:02d}.json');leaf=t['leaves'][r['leaf_index']]
 ck(f'rep{i}:target_selection',r['selection_uses_target'],False);ck(f'rep{i}:count',r['count'],leaf['count'])
 for p,pid in zip(r['files'],leaf['payload_ids']):pin('representative:'+p['name'],raw('calculation/'+p['name']),p);ck('rep_payload:'+p['name'],p['sha256'],t['payloads'][pid]['sha256'])
report=dict(schema='hepta.audit.q3-saved-originals-reception.v1',complete=True,directory=str(D),files=124,bytes=28652308,outer_manifest_entries=123,child_files_including_manifest=119,child_manifest_entries=118,new_tree_records=16,new_payload_bundles=16,new_payload_segments=1216,new_payload_bytes=sum(p['bundle']['bytes'] for p in new),cached_tree_records_with_external_Q1_bundle=24,cached_baseline_trees=16,cached_seed_trees=8,new_trees=new,external_metadata_only=external,checkpoints=CP,reported_child_completed=ver['completed'],reported_child_exit=phase['exit_code'],reported_committed=dec['committed'],retained_functional_identity=fm['retained']['identity_sha256'],data_checks=len(C),all_checks_passed=True,candidate_execution=False,codec_decode_or_rescoring=False,interval_or_actor_recomputation=False,native_resource_measurements_recomputed=False)
(R/'Q3_SAVED_ORIGINALS_DATA_CHECKS.json').write_text(json.dumps(dict(count=len(C),passed=True,checks=C),ensure_ascii=False,indent=2)+'\n')
(R/'Q3_SAVED_ORIGINALS_RECEPTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['new_trees','external_metadata_only']},ensure_ascii=False))
