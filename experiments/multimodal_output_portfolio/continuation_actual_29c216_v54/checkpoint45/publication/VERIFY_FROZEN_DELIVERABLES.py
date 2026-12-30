"""Metadata-only full-byte qualification of this append-only publication."""
from pathlib import Path
import ast,hashlib,io,json,zipfile
R=Path(__file__).resolve().parent;B=R.parent
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def js(p):return json.loads(p.read_bytes())
def archive(p,expected):
    raw=p.read_bytes();assert pin(raw)==expected,(str(p),pin(raw))
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        ns=z.namelist();assert len(ns)==len(set(ns)) and z.testzip() is None
        body={n:z.read(n) for n in ns}
    assert raw[-22:-18]==b'PK\x05\x06' and raw[-2:]==b'\0\0'
    return body,{'path':str(p.relative_to(B)),**pin(raw),'members':len(body),'full_CRC_SHA_EOF':True}
out={'schema':'ndu.cp45.frozen-deliverables-full-byte-review.v1','source_packages':{},'whole_archives':{},'actual_admissions':{},'mathematical_functions_invoked':0}
specs=[
('implicit','ndu_theory/finite_state_implicit_desktop_fallback_v1/source_package','ndu_theory/finite_state_implicit_desktop_fallback_v1_delivery/SOURCE_ORIGINALS.zip',6794,'ebd65033322428840ea4910409d4661a01bf715b529abab0b1500f0e0b53419c',104634,'0b8ad5911525d6c6c4d91104ce562ff92a673f7dac40a6cd46d0600299a88d60'),
('gradient','ndu_theory/ndu_joint_encoder_actor_gradient_v1','ndu_theory/ndu_joint_encoder_actor_gradient_v1_delivery/SOURCE_ORIGINALS.zip',5541,'8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486',89902,'4cf21af1dce9f6d24724811d8080b3168101b7596ccc7992a439bbec4432a5ff'),
('actor','repo_audit/ndu_shared_actor_improvement_v1','repo_audit/ndu_shared_actor_improvement_v1/_delivery/SOURCE_ORIGINALS.zip',5895,'e9059ed9c834e88e6dc26178f4b39146c3bbb1c44eb64266f219fd440dc22d9d',87150,'d223eec5b2ad922dd03b8e92c6b4201e24589dd1ee6e6fe988fea4a1a933a89d')]
for key,root,zpath,mb,msha,zb,zsha in specs:
    root=B/root;mfraw=(root/'SOURCE_MANIFEST.json').read_bytes();assert pin(mfraw)=={'bytes':mb,'sha256':msha}
    # The exact archive SHA for the implicit package is taken from its original frozen handoff.
    if key=='implicit':
        handoff=js(B/'ndu_theory/finite_state_implicit_desktop_fallback_v1_delivery/HANDOFF.json')
        exact={k:v for k,v in handoff['source_zip'].items() if k in ('bytes','sha256')}
        assert exact=={'bytes':zb,'sha256':zsha}
    bodies,record=archive(B/zpath,{'bytes':zb,'sha256':zsha})
    mf=json.loads(mfraw);rows=mf['files'];rows={x['path']:{k:x[k] for k in ('bytes','sha256')} for x in rows} if isinstance(rows,list) else rows
    assert set(bodies)==set(rows)|{'SOURCE_MANIFEST.json'} and bodies['SOURCE_MANIFEST.json']==mfraw
    count=0
    for name,p in rows.items():
        assert bodies[name]==(root/name).read_bytes() and pin(bodies[name])=={k:p[k] for k in ('bytes','sha256')},name
        if name.endswith('.py'):ast.parse(bodies[name],filename=name);count+=1
    out['source_packages'][key]={'manifest':pin(mfraw),'archive':record,'payloads':len(rows),'AST_only_files':count,'functions_executed':0}
for name,p,n,h in [
('implicit_peer','runtime_hia/finite_state_implicit_desktop_fallback_peer_v1_delivery/COMPLETE_REVIEW.zip',920581,'cb2674f709f0e262ce5bbe753b61fe1867065673acfac41d0ff03ecebe2f4d40'),
('gradient_peer','runtime_hia/ndu_joint_encoder_actor_gradient_peer_v1_delivery/COMPLETE_REVIEW.zip',382487,'2d564d8b11c4f5ce43791ee7e7f5d144e65c4cc83e079ff20888193956cb442c'),
('main_incremental','runtime_hia/main_9733_to_2d7c_incremental_audit_v1_delivery/COMPLETE_AUDIT.zip',6252812,'6d76ba21feb77168c702f5d90cd0d768c9785e0a37e2c25e63f767dc90386b65'),
('launch_map','runtime_hia/dynamic_share_launch_review_map_v1/MAP_ONLY.zip',77115,'22a09f07ed112be83b2ea29016a824a720345cb2787fb5a220f215e676e53d9d'),
('implicit_producer_actual','root_implicit_desktop_execution_v1/producer/ORIGINALS.zip',470242,'236589300cc1dee34069ff7e360d4c94785ca8c4068157a0c6ad214fe251c4ca'),
('implicit_saved_actual','root_implicit_desktop_execution_v1/saved/ORIGINALS.zip',705662,'7a143e8cb2a4f0011deaed3ae84cdbebcfae5114cbb95b08295c7ee09c566f58'),
('dynamic_draft_actual','root_dynamic_share_execution_v1/metadata_producer_draft/ORIGINALS.zip',4253317,'0722a5764d1ef3209a3f220f045e777ee5012ea109ba0907b17145cfe2a8a41e'),
('dynamic_final_actual','root_dynamic_share_execution_v1/metadata_producer_final/ORIGINALS.zip',4257868,'aaa6b92da567e260aa1f64e18084b9fe780eada6951a95427764121a7db13d46')]:
    if name=='implicit_peer':
        d=js(B/'runtime_hia/finite_state_implicit_desktop_fallback_peer_v1_delivery/HANDOFF.json')
        exact=d['complete_peer'];assert exact['sha256']==h and exact['bytes']==n
    _,out['whole_archives'][name]=archive(B/p,{'bytes':n,'sha256':h})
for name in ['root_implicit_desktop_execution_v1/ROOT_FROZEN_SOURCE_ADMISSION.json','root_implicit_desktop_execution_v1/ROOT_PEER_ADMISSION.json','root_implicit_desktop_execution_v1/producer/ROOT_COMPLETE_COLLECTION_ADMISSION.json','root_implicit_desktop_execution_v1/saved/ROOT_COMPLETE_SAVED_ADMISSION.json','root_dynamic_share_execution_v1/ROOT_SOURCE_ADMISSION.json','root_dynamic_share_execution_v1/ROOT_COMPLETE_INSTALL_ADMISSION.json','root_dynamic_share_execution_v1/private_copy/ROOT_COMPLETE_COPY_ADMISSION.json','root_dynamic_share_execution_v1/current_observer/ROOT_COMPLETE_OBSERVATION_ADMISSION.json','root_dynamic_share_execution_v1/metadata_producer_draft/ROOT_COMPLETE_DRAFT_ADMISSION.json','root_dynamic_share_execution_v1/metadata_producer_final/ROOT_COMPLETE_FINAL_METADATA_ADMISSION.json']:
    p=B/name;v=js(p)
    if name.endswith('/ROOT_FROZEN_SOURCE_ADMISSION.json'):
        assert v['source_installation_authorized'] is True and v['root_new_host_and_four_control_modules_fully_read'] is True and v['whole_members_read_SHA_CRC_EOF']==41
        assert v['scientific_execution_authorized'] is False and v['peer_review_pending'] is True
    else:assert v['passed'] is True,name
    out['actual_admissions'][name]=pin(p.read_bytes())
saved=js(B/'root_implicit_desktop_execution_v1/saved/ROOT_COMPLETE_SAVED_ADMISSION.json')
assert (saved['continuous_values_precision_passed'],saved['independent_relations'],saved['negative_cases_rejected'])==(10,38820,8)
assert saved['producer_job_id']!=saved['saved_reader_job_id'] and saved['old_16_HOLD_unchanged'] and saved['old_cloud_UNKNOWN_unchanged']
out['implicit_actual']={k:saved[k] for k in ('continuous_values_precision_passed','independent_relations','negative_cases_rejected','producer_job_id','saved_reader_job_id','old_16_HOLD_unchanged','old_cloud_UNKNOWN_unchanged')}
out['source_only_scope']={'gradient_prototype':True,'actor_interval_gate':True,'physical_clock_paper':True,'new_training_claimed':False,'complete_repository_semantic_audit_claimed':False}
(R/'ROOT_DELIVERABLES_METADATA_ADMISSION.json').write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
print(json.dumps({'source_packages':len(out['source_packages']),'complete_archives':len(out['whole_archives']),'actual_admissions':len(out['actual_admissions']),'passed':True},sort_keys=True))
