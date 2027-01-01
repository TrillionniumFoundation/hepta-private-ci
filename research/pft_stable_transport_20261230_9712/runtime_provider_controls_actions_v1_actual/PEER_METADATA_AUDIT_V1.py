"""Read saved Provider8 records only. No product import, model, or control call."""
import hashlib, json, pathlib, resource, struct, time, zipfile, zlib
P = pathlib.Path('/tmp/pft971240-provider-controls8-actual-v1')
R = P / 'raw'
D = P / 'delivery'
SRC = pathlib.Path('/tmp/pft971240-runtime-provider-review-v1/source_package')
START, CPU = time.monotonic(), time.process_time()
CHECKS, ERRORS, IDS, PRE = [], [], {}, {}
def stat(p):
    s=p.stat(); return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def ident(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read(p):
    p=pathlib.Path(p)
    if p.name=='PRIVATE_DOWNLOAD_CONFIG.json': raise RuntimeError('EXCLUDED_PRIVATE_CONFIG')
    PRE.setdefault(str(p),stat(p)); raw=p.read_bytes(); IDS[str(p)]=ident(raw); return raw
def js(p): return json.loads(read(p))
def ck(name,ok,detail=None):
    CHECKS.append({'check':name,'passed':bool(ok)})
    if not ok: ERRORS.append({'check':name,'detail':detail})
def pin(obj): return {k:obj[k] for k in ('bytes','sha256')}
def pins(obj): return {k:pin(v) for k,v in obj.items()}
def eq(name,a,b): ck(name,a==b,{'actual':a,'expected':b} if a!=b else None)
def listpins(rows): return {x['id']:pin(x) for x in rows}
refs=js(P/'PEER_FROZEN_REFERENCES_V1.json')
s=js(R/'artifacts/RUN_RECEIPT.json'); o=js(R/'qualification/OWNER_RESULT_V1.json')
c=js(R/'qualification/controls/CONTROLS.json'); xi=js(R/'artifacts/QUALIFICATION_EXEC_INTENT.json')
sealpath=next(D.glob('*.DELIVERY_SEAL.json')); seal=js(sealpath)
meta=js(P/'RUN_METADATA.json'); transfer=js(P/'DOWNLOAD_READBACK.json')
a=js(R/'artifacts/logs/A.stdout'); b=js(R/'artifacts/logs/B.stdout')
installed=js(R/'artifacts/logs/installed.stdout'); acq=js(R/'artifacts/environment/ACQUISITION_MANIFEST.json')
extract=js(R/'artifacts/environment/SOURCE_EXTRACT_MANIFEST.json')
zips=[('PFT_Provider_Controls8_Raw_53134825064.zip',1665585,'0e76074d4c93926ab6f5da8f479a1e8a55700ff91dbc5e5b9b7ff7407886e0f8',33,R),
 ('PFT_Provider_Controls8_Delivery_53134825064.zip',79842,'b31a0cd9d5eb3521882e8629e7e118231e49bb4cf7bd0cb130ad583154eef34b',4,D)]
archive_members={}
for fn,n,sha,count,dest in zips:
    raw=read(P/fn); eq(fn+':pin',ident(raw),{'bytes':n,'sha256':sha})
    with zipfile.ZipFile(P/fn) as z:
        entries=z.infolist(); eq(fn+':members',len(entries),count)
        eq(fn+':unique',len({i.filename for i in entries}),count)
        for i in entries:
            ck(fn+':safe:'+i.filename,not i.is_dir() and not i.filename.startswith('/') and '..' not in pathlib.PurePosixPath(i.filename).parts)
            data=z.read(i); eq(fn+':CRC:'+i.filename,zlib.crc32(data)&0xffffffff,i.CRC)
            eq(fn+':localbytes:'+i.filename,data,read(dest/i.filename))
            archive_members[(fn,i.filename)]=ident(data)
eq('raw_member_roster',sorted(i[1] for i in archive_members if i[0]==zips[0][0]),sorted(x['path'] for x in seal['members']))
eq('seal_member_count',len(seal['members']),33)
eq('seal_regular_count',sum(x['kind']=='file' for x in seal['members']),32)
links=[x for x in seal['members'] if x['kind']=='synthetic_link']
eq('single_synthetic_link',len(links),1)
eq('synthetic_link_path',links[0]['path'],'qualification/controls/link.bin')
ck('link_scope_explicit',links[0]['upload_representation_not_a_link_preservation_claim'] is True)
eq('link_declared_target',links[0]['target'],o['paths']['output']+'/controls/bound.bin')
eq('dereferenced_link_payload',read(R/links[0]['path']),read(R/'qualification/controls/bound.bin'))
for m in seal['members']:
    if m['kind']=='file': eq('seal_file:'+m['path'],ident(read(R/m['path'])),pin(m))
eq('seal_regular_bytes',sum(m['bytes'] for m in seal['members'] if m['kind']=='file'),seal['raw_regular_bytes'])
eq('zip_bytes_include_dereferenced_21',sum(v['bytes'] for (fn,_),v in archive_members.items() if fn==zips[0][0]),seal['raw_regular_bytes']+21)
for rel in ['artifacts/RUN_RECEIPT.json','artifacts/QUALIFICATION_EXEC_INTENT.json','qualification/OWNER_RESULT_V1.json']:
    eq('delivery_duplicate:'+rel,read(R/rel),read(D/('pft971240-runtime-provider-controls8-v1-53134825064/'+rel)))
for k in ('artifact_ready','inventory_complete','reported_qualification_completed','partial_inventory_complete','source_before_supply_after_qualification_unchanged'): ck('seal:'+k,seal[k] is True)
eq('seal_errors',seal['errors'],[]); eq('seal_partial_downloads',seal['partial_downloads'],[])
eq('seal_before_upload_not_overclaimed',seal['retention_complete_before_actual_upload'],False)
fp=refs['freeze']['files']; eq('frozen43',len(fp),43)
for label,v in [('supply_pre',s['source_before']),('supply_post',s['source_after']),('seal_final',seal['final_source_after_qualification'])]: eq(label,pins(v),fp)
provider={k[len('provider/'):]:v for k,v in fp.items() if k.startswith('provider/')};eq('provider35',len(provider),35)
eq('owner35_before',pins(o['source_before']),provider);eq('owner35_after',pins(o['source_after']),provider)
eq('owner35_physical_stat_unchanged',o['source_before'],o['source_after'])
for path,v in provider.items(): eq('local_review_source:'+path,ident(read(SRC/path)),v)
eq('owner_source_prepost',o['owner_source_before'],o['owner_source_after'])
eq('owner_source_frozen',pin(o['owner_source_before']),fp['run_provider_controls_once.py'])
eq('executable_prepost',o['executable_before'],o['executable_after'])
eq('qualified_executable',pin(o['executable_before']),pin(xi['executable']))
eq('control_source_pin',c['control_source_before'],fp['provider/controls/test_pythia_field_boundaries.py']['sha256'])
eq('control_source_unchanged',c['control_source_before'],c['control_source_after'])
expect18={k[len('provider/prepared/workers/weight/'):]:v['sha256'] for k,v in fp.items() if k.startswith('provider/prepared/workers/weight/') and k.endswith('.py')}
eq('python_roster18',len(expect18),18);eq('child18_pre',c['source_before'],expect18);eq('child18_post',c['source_after'],expect18)
eq('profile_environment_read',c['environment_io']['file_bytes_returned'],21824)
expectedenv={'machine':'x86_64','packages':{'numpy':'2.4.6','safetensors':'0.8.0','tokenizers':'0.23.3','torch':'2.14.1+cpu','transformers':'5.24.1'},'python':'3.13.18'}
eq('child_environment',c['environment'],expectedenv);eq('owner_environment_prepost',o['environment_before'],o['environment_after'])
for key,value in expectedenv.items():eq('owner_env:'+key,o['environment_before'][key],value)
eq('torch_threads',c['runtime']['threads'],1);eq('fixture_scope',c['runtime']['fixture_scope'],'TEST_ONLY')
eq('exec_same_PID',xi['pid'],o['owner_runtime']['pid']);eq('preexec_intent_not_returned',[xi['intent_ready'],xi['attempted'],xi['returned']],[True,False,False])
eq('exec_owner_pin',xi['owner'],fp['run_provider_controls_once.py'])
eq('exec_provider_freeze',xi['provider_freeze'],fp['provider/SOURCE_FREEZE_V1.json'])
eq('exec_supply_receipt',xi['supply_receipt'],ident(read(R/'artifacts/RUN_RECEIPT.json')))
eq('owner_dispatch_counts',[o['dispatch']['fork_attempted'],o['dispatch']['fork_returned'],o['dispatch']['one_child_created']],[1,1,True])
eq('supply_phase_roster',[v['name'] for v in s['phases']],['A','B','venv','install','pip_check','installed'])
phase_cost=[]
for ph in s['phases']:
    for key in ['completed','handle_returned','primary_terminal_received','owned_tree_empty','complete_owned_cost_available']:ck(ph['name']+':'+key,ph[key] is True)
    eq(ph['name']+':exit',ph['primary_exit_code'],0);eq(ph['name']+':unknown',ph['terminal_unknown'],False)
    eq(ph['name']+':errors',ph['errors'],[]);eq(ph['name']+':cleanup',ph['cleanup_errors'],[])
    eq(ph['name']+':wait4count',len(ph['wait4']),1);w=ph['wait4'][0]
    eq(ph['name']+':wait4pid',w['pid'],ph['pid']);eq(ph['name']+':wait4exit',w['exit_code'],0)
    ck(ph['name']+':cpu_sum',abs(w['user_seconds']+w['system_seconds']-ph['whole_owned_cpu_seconds'])<1e-12)
    eq(ph['name']+':rss',w['peak_rss_kib'],ph['raw_wait4_peak_rss_max_kib'])
    for stream in ['stdout','stderr']:eq(ph['name']+':log:'+stream,ident(read(R/('artifacts/logs/'+ph['name']+'.'+stream))),pin(ph[stream]))
    if ph.get('worker_file_content_preserved_as_stdout'):eq(ph['name']+':worker_doublecopy',ph['worker_file_identity'],ident(read(R/('artifacts/logs/'+ph['name']+'.stdout'))))
    phase_cost.append({'name':ph['name'],'pid':ph['pid'],'cpu_seconds':ph['whole_owned_cpu_seconds'],'wall_seconds':ph['wall_seconds_through_cleanup'],'maxrss_kib':ph['raw_wait4_peak_rss_max_kib']})
child=o['child']; eq('qualification_terminal',child['terminal_state'],'REAPED')
for k in ['reaped','whole_child_cost_available']:ck('child:'+k,child[k] is True)
for k in ['kill_attempted','wait4_late_for_success']:eq('child:'+k,child[k],False)
eq('child_exit',child['terminal']['exit_code'],0)
ck('child_cpu_sum',abs(child['terminal']['user_cpu_seconds']+child['terminal']['system_cpu_seconds']-child['terminal']['cpu_seconds'])<1e-12)
eq('child_cpu_expected',child['terminal']['cpu_seconds'],4.310407);eq('child_RSS',child['terminal']['maxrss_kib'],442396)
ck('child_wall_limit',child['observed_wall_seconds_through_cleanup']<o['resources']['wall_seconds'])
for name in ['stdout','stderr']:
    st=o['streams'][name];data=read(R/('qualification/'+name+'.raw'))
    eq('childstream_pin:'+name,ident(data),st['identity']);eq('childstream_retained:'+name,len(data),st['bytes_retained']);eq('childstream_returned:'+name,len(data),st['bytes_returned_by_pipe_reads'])
    ck('childstream_complete:'+name,st['complete'] and st['eof_observed'] and not st['truncated'] and st['write_error'] is None)
eq('stdout_exact_filecopy',read(R/'qualification/stdout.raw'),read(R/'qualification/controls/CONTROLS.json'))
eq('owner_control_pin',pin(o['control_json']),ident(read(R/'qualification/controls/CONTROLS.json')))
summary=js(R/'artifacts/logs/qualification-owner.stdout')
for k in ['child','dispatch','errors','source_prepost_complete','status','streams']:eq('owner_stdout_projection:'+k,summary[k],o[k])
eq('owner_stdout_full_report_pin',summary['report'],ident(read(R/'qualification/OWNER_RESULT_V1.json')))
for k in ['control_json','qualification_owner','qualification_exec_intent','supply_receipt','qualification_owner_stdout']:
    rel={'control_json':'qualification/controls/CONTROLS.json','qualification_owner':'qualification/OWNER_RESULT_V1.json','qualification_exec_intent':'artifacts/QUALIFICATION_EXEC_INTENT.json','supply_receipt':'artifacts/RUN_RECEIPT.json','qualification_owner_stdout':'artifacts/logs/qualification-owner.stdout'}[k]
    eq('seal_pin:'+k,pin(seal[k]),ident(read(R/rel)))
obj={v['id']:pin(v) for v in refs['objects']};eq('lock40',len(obj),40)
for label,rows in [('manifest',acq['objects']),('Bpre',b['objects_before']),('Bpost',b['objects_after']),('postinstall',s['supply_after_install'])]:eq('40objects:'+label,listpins(rows),obj)
eq('A40',len(a['objects']),40);eq('A40ids',sorted(v['id'] for v in a['objects']),sorted(obj))
for x in a['objects']:
    eq('Aobjectpin:'+x['id'],{'bytes':x['expected_bytes'],'sha256':x['expected_sha256']},obj[x['id']]);eq('Averified:'+x['id'],x['status'],'verified')
    eq('Abytes:'+x['id'],[x['body_returned'],x['written_returned']],[x['expected_bytes']]*2)
    eq('Ahash:'+x['id'],x['written_prefix_sha256'],x['expected_sha256']);ck('Afsync:'+x['id'],x['fsynced'] and x['promoted'])
eq('downloadbytes',a['http_body_bytes_returned'],sum(v['bytes'] for v in obj.values()))
eq('fixed40HTTP',[a['body_get_attempts'],a['http_open_attempted'],a['redirect_hops']],[40,40,0])
eq('B_no_download',[b['body_get_attempts'],b['http_open_attempted']],[0,0])
for x in [a,b]:
    eq(x['stage']+':lock',x['lock_identity'],refs['full_lock_pin']);eq(x['stage']+':acqpin',x['acquisition_manifest'],ident(read(R/'artifacts/environment/ACQUISITION_MANIFEST.json')))
    ck(x['stage']+':complete',x['completed'] and x['errors']==[] and x['model_loads']==0 and x['model_forwards']==0 and x['array_decodes']==0)
eq('source_extract_pin',b['source_extract_manifest'],ident(read(R/'artifacts/environment/SOURCE_EXTRACT_MANIFEST.json')))
eq('source_extract5275',len(extract['members']),5275);eq('source_extract_roster_unique',len({v['path'] for v in extract['members']}),5275)
eq('source_extract_bytes',sum(v.get('bytes',0) for v in extract['members']),110404898)
eq('source_extract_original_tar',extract['archive'],obj['python_source'])
for key,n in [('metadata_roster_controls',8),('requirement_parser_controls',12),('tag_parser_controls',12)]:
    eq(key+':count',len(b[key]),n)
    for x in b[key]:
        ck(key+':'+x['name'],x['passed'] is True)
        if 'observed_equal' in x:eq(key+':literal:'+x['name'],x['observed_equal'],x['expected_equal'])
        if 'observed_rejection' in x:eq(key+':code:'+x['name'],x['observed_rejection'],x['expected_rejection'])
        if 'observed_selected' in x:eq(key+':selection:'+x['name'],x['observed_selected'],x['expected_selected'])
eq('wheels39',len(b['wheel_checks']),39);eq('installed39',len(installed['distributions']),39)
wc={x['name']:x for x in b['wheel_checks']}
for x in installed['distributions']:
    w=wc[x['name']];ck('wheel_valid:'+x['name'],w['validated'] and w['metadata_path_inventory_complete'])
    eq('installed_version:'+x['name'],x['version'],w['version']);eq('installed_metadata:'+x['name'],x['metadata'],{'bytes':w['metadata_bytes'],'sha256':w['metadata_sha256']})
    eq('rootmeta_unique:'+x['name'],w['root_dist_info_metadata_paths'],[w['selected_metadata_path']]);eq('rootmeta_path:'+x['name'],len(w['selected_metadata_path'].split('/')),2)
eq('bootstrap_pip_root',installed['bootstrap_metadata_selection']['selected_metadata_path'],'pip-26.2.2.dist-info/METADATA')
eq('installed_model_zero',installed['model_loads'],0);eq('installed_imports_zero',installed['package_imports'],0)
eq('installed_versions',installed['original_five_versions'],expectedenv['packages'])
names=['request_budget_identity_types_and_separate_positions','durable_completed_budget_merge_without_model_replay','fixed_read_identity_and_no_symlink','raw_f32_artifact_complete_bytes_and_descriptor','one_body_full_head_candidate_then_parent','partial_forward_and_unexpected_state_restore','strict_copy_unique_head_alias_only','real_session_artifact_evidence_within_request_context']
eq('eight_group_roster',[v['name'] for v in c['groups']],names)
for i,g in enumerate(c['groups']):
    ck('group_pass:'+g['name'],g['passed'] is True)
    for j,z in enumerate(g['observations']):
        if 'expected' in z:eq('rejection:'+str(i)+':'+str(j),z['observed']['code'],z['expected'])
eq('control_completed',c['status'],'completed');eq('owner_completed',o['status'],'completed')
for k in ['pretrained_model_loads','actual_gate_queries','real_checkpoint_reads','tokenization_calls','training_calls']:eq('no_real:'+k,c[k],0)
eq('bodies4',c['synthetic_body_invocations'],4);eq('interface1',c['session_stub_forwards'],1)
g=c['groups'];budget={'attempted':4,'admitted':1,'invoked':1,'returned':1,'validated':1,'positions_reserved':2,'positions_invoked':2,'positions_returned':2,'positions_validated':2}
eq('literal_budget',g[0]['budget'],budget);eq('durable_counts',g[1]['merged']['counts'],budget)
eq('durable_binding',g[1]['merged']['binding_id'],'b'*64)
eq('fixed_read_returned42',g[2]['io']['file_bytes_returned'],42);eq('fixed_read_validated1',g[2]['io']['file_identity_validated'],1)
data=read(R/'qualification/controls/raw_store/8616b7003fae8ba3a44ce10a0776c9a95e5ebf5038540ba45a3f28bc5c3d1139.f32le')
eq('raw_artifact_literal_ones',data,b'\x00\x00\x80\x3f'*50304)
def zerosha(n,inserts=()):
    h=hashlib.sha256();pos=0
    for off,blob in inserts:
        while off-pos>65536:h.update(bytes(65536));pos+=65536
        h.update(bytes(off-pos));h.update(blob);pos=off+len(blob)
    while n-pos>65536:h.update(bytes(65536));pos+=65536
    h.update(bytes(n-pos));return h.hexdigest()
def rec(n,shape,sha):return {'bytes':n,'shape':shape,'dtype':'float32','sha256':sha}
parent={'gpt_neox.embed_in.weight':rec(1536,[3,128],zerosha(1536,[(512,b'\x00\x00\x80\x3f'),(1024,b'\x00\x00\x80\xbf')])), 'lm_head.weight':rec(25755648,[50304,128],zerosha(25755648))}
for i in range(74):parent['aux.'+str(i)]=rec(4,[1],hashlib.sha256(struct.pack('<f',i)).hexdigest())
selected=dict(parent);selected['lm_head.weight']=rec(25755648,[50304,128],zerosha(25755648,[(0,struct.pack('<f',2)),(2502*512,struct.pack('<f',3)),(4797*512,struct.pack('<f',4))]))
traces=g[4]['observations']+g[5]['observations'];eq('four_saved_body_traces',len(traces),4)
for i,t in enumerate(traces):
    eq('body_one:'+str(i),t['body_invocations'],1);ck('restored:'+str(i),t['restore_attempted'] and t['restore_completed'] and t['all_76_restored'] and t['cleanup_errors']==[])
    for state in t['state_observations']:
        expected=parent
        if state['label']=='selected_before_original_head' and t['selected_route']==1:
            expected=dict(selected)
            if i==3:expected['aux.0']=rec(4,[1],hashlib.sha256(struct.pack('<f',1)).hexdigest())
        eq('state76:'+str(i)+':'+state['label'],state['fields'],76)
        eq('state_literal:'+str(i)+':'+state['label'],state['state'],expected)
eq('routes_and_failures',[t['selected_route'] for t in traces],[1,0,None,1])
eq('head_invocations',[t['head_invocations'] for t in traces],[1,1,0,1]);eq('head_returns',[t['head_returns'] for t in traces],[1,1,0,0])
eq('candidate_logits_literal',traces[0]['last_logits'],rec(201216,[50304],zerosha(201216,[(0,struct.pack('<f',2)),(2502*4,struct.pack('<f',3)),(4797*4,struct.pack('<f',4))])))
eq('parent_logits_literal',traces[1]['last_logits'],rec(201216,[50304],zerosha(201216)))
eq('full_shapes',[t['full_head_output_shape'] for t in traces[:2]],[[1,2,50304],[1,1,50304]])
eq('all_synthetic_router_scopes',[t['gate']['scope'] for t in traces if 'gate' in t],['TEST_ONLY']*3)
eq('strict_alias_trace',g[6]['load_trace'],{'strict_load':{'mode':'unique_legacy_head_rename','attempted':1,'returned':1,'validated':1,'tensor_values_modified_before_load':False}})
eq('real_checkpoint_not_admitted',g[6]['real_checkpoint_admission'],False)
eq('session_context_literal',g[7]['holder'],{'active':False,'json_inside':['probe','test-generation'],'entries':1,'exits':1})
eq('session_loader_not_exercised',g[7]['fixed_pythia_loader_exercised'],False);eq('session_example1',g[7]['response']['total_forward_examples'],1)
for label,artifact in [('raw',g[3]['artifact'])]+[(k,g[7]['response'][k]) for k in ('evidence','generation_receipt','outputs')]:
    path=pathlib.Path(artifact['path']);folder='raw_store' if label=='raw' else 'session_store'
    data=read(R/'qualification/controls'/folder/path.name)
    eq('artifact_pin:'+label,ident(data),{'bytes':artifact['byte_length'],'sha256':artifact['sha256']})
    descriptor=js(R/'qualification/controls'/folder/(artifact['artifact_id']+'.ref.json'));eq('artifact_descriptor:'+label,descriptor,artifact)
eq('same_complete_summary',o['validated_control_summary']['groups'],[{'name':v['name'],'passed':v['passed']} for v in c['groups']])
for k in ('actual_gate_queries','pretrained_model_loads','real_checkpoint_reads','session_stub_forwards','synthetic_body_invocations','tokenization_calls','training_calls'):eq('summary_counter:'+k,o['validated_control_summary'][k],c[k])
for p,old in PRE.items():eq('original_stat_unchanged:'+p,stat(pathlib.Path(p)),old)
result={'schema':'pft.provider-controls8.saved-record-peer.v1','status':'all_checks_passed' if not ERRORS else 'findings','run_id':53134825064,'job_id':164539214384,'executions_by_peer':0,'product_imports_by_peer':0,'private_download_config_opened':False,'checks_count':len(CHECKS),'passed':sum(x['passed'] for x in CHECKS),'errors':ERRORS,'checks':CHECKS,'read_identities':IDS,'scope':'Saved bytes/CRC/hash/metadata and independent literal-byte expectations only. No API, control, tensor library, model, gate or supply rerun.','supply_phase_costs':phase_cost,'qualification_child':child,'owner_cost_scope':o['owner_cost_scope'],'supply_owner_cost':s['owner_cost_before_final_receipt'],'audit_cost_before_serialization':{'cpu_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},'limitations':['Real checkpoint/loader and real frozen router queries were not exercised.','Synthetic 76-state restoration is not real checkpoint restoration evidence.','No concurrency, crash-recovery, timeout/no-handle or production adoption test was added.','Wheel/tar source object identities were cross-bound from retained receipts; their unretained bodies were not redownloaded.','Setup-python action/download/upload costs and complete installed-file hashing remain outside the measured qualification-child cost.','The intentional symlink was dereferenced by artifact transport; its original link text is retained, not its inode representation.']}
out=P/'PEER_ACTUAL_REVIEW_V1.json'
with out.open('xb') as f:f.write((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
print(json.dumps({'status':result['status'],'checks':len(CHECKS),'errors':ERRORS,'output':str(out),'identity':ident(out.read_bytes()),'audit_cost':result['audit_cost_before_serialization']},ensure_ascii=False))
