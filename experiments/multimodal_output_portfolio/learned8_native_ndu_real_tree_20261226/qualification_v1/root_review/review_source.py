"""Independent source/retained-original checks. Never imports candidate modules."""
from pathlib import Path
import ast
import hashlib
import json

W=Path('/workspace/scratch/29c21622cfa1')
P=W/'runtime_hia_learned_ndu_profile_v1'; R=Path(__file__).resolve().parent
checks=[]
def read(p): return json.loads(p.read_bytes())
def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def test(name,value):
    checks.append({'name':name,'passed':bool(value)})
    if not value: raise AssertionError(name)
def tool(p):
    x=read(p)
    test('normal_tool:'+p.name,not x.get('isError',False))
    return x.get('structuredContent') or json.loads('\n'.join(c['text'] for c in x['content'] if c['type']=='text'))
def save(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')

packet=read(P/'SOURCE_PACKET.json'); index=read(P/'PUBLICATION_INDEX.json'); hand=read(P/'READY_HANDOFF.json')
test('packet_identity',pin((P/'SOURCE_PACKET.json').read_bytes())=={k:hand['source_packet'][k] for k in ('bytes','sha256')})
test('core_packet_identity',pin((P/'CORE_REVIEW_PACKET.json').read_bytes())=={k:hand['core_review_packet'][k] for k in ('bytes','sha256')})
source={}
ast_rows=[]
for kind,key in (('source','science_files'),('executor','executor_files')):
    for n,text in packet[key].items():
        raw=(P/kind/n).read_bytes(); name=kind+'/'+n
        test('packet_member:'+name,raw==text.encode())
        source[name]=raw
        if n.endswith('.py'):
            ast.parse(raw,filename=name)
            ast_rows.append({'path':name,**pin(raw)})
test('complete_source_count',len(source)==143 and len(ast_rows)==103)
for kind,name,count in (('source','SOURCE_MANIFEST.json',134),('executor','EXECUTOR_MANIFEST.json',7)):
    mf=read(P/kind/name)['files']
    test(kind+'_manifest_cardinality',len(mf)==count)
    actual={p.relative_to(P/kind).as_posix() for p in (P/kind).rglob('*') if p.is_file()}
    test(kind+'_manifest_complete_members',actual==set(mf)|{name})
    for n,expected in mf.items(): test('manifest_member:'+kind+'/'+n,pin((P/kind/n).read_bytes())==expected)
for row in index['source_files']:
    raw=(P/row['relative_path']).read_bytes()
    git=hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()
    test('publication_source:'+row['relative_path'],pin(raw)=={k:row[k] for k in ('bytes','sha256')} and git==row['git_blob_sha1'])
for row in index['preparation_files']:
    test('preparation_original:'+row['relative_path'],pin((P/row['relative_path']).read_bytes())=={k:row[k] for k in ('bytes','sha256')})
provenance=read(P/'source/SOURCE_PROVENANCE.json')
for group,prefix in (('candidate_ten_originals','candidate'),('qualified_group_five_originals','group'),('prior427_payloads_preserved','prior427')):
    for n,expected in provenance[group].items(): test('inherited:'+prefix+'/'+n,pin((P/'source'/prefix/n).read_bytes())==expected)
old=(P/'source/prior427/vendor_c0/legacy/n4_return_reader.py').read_bytes()
new=(P/'source/research/old428_reader.py').read_bytes()
test('old_reader_alias_only',new==old.replace(b'from n4_return_pack import',b'from old428_pack import'))
test('old_pack_exact',(P/'source/research/old428_pack.py').read_bytes()==(P/'source/prior427/vendor_c0/legacy/n4_return_pack.py').read_bytes())
test('new_actor_excluded',provenance['actor_mass_residual_included'] is False and not provenance['scientific_module_changes'])
protocol=read(P/'source/PROTOCOL.json');count=read(P/'source/COUNT_CONTRACT.json')
test('calls_sum',len(protocol['expected_calls'])==49 and sum(protocol['expected_calls'].values())==2985)
test('snapshot_sum',sum(count['snapshot_terms'].values())==630)
test('capture_cardinality',2*2985-1920+630==4680 and 4680+1922==6602)
test('counts_protocol_equal',count['actual_normal_totals_required']==protocol['recording_counts'] and count['named_calls']==protocol['expected_calls'])
test('exact_native_commands',protocol['native_commands']=={'HELLO':1,'LINEARIZE':100,'VJP':20,'QUIT':1})
test('matrix_6_1_1_2',(protocol['dynamic_trees'],protocol['static_trees'],protocol['physical_pullbacks'])==(6,1,1) and protocol['joint_FD_steps']==[2**-13,2**-14])
test('resources_frozen',protocol['resources']==hand['resources']==read(P/'executor/EXECUTION_PLAN.json')['resources'])
test('new_source_not_executed',packet['new_science_executed'] is False and hand['scientific_execution_authorized'] is False)
test('input_template_not_authorized',read(P/'metadata/INPUT_BINDING_template.json')['execution_authorized'] is False)
direct_names=set()
for path in sorted((R/'direct').glob('source_*.tool-result.json')):
    response=tool(path);test('remote_complete:'+path.name,response['truncated'] is False)
    for row in response['files']:
        name=Path(row['path']).relative_to(hand['remote_owned_root']).as_posix(); raw=row['text'].encode()
        test('remote_source:'+name,row['eof'] is True and raw==source[name] and pin(raw)=={'bytes':row['size'],'sha256':row['sha256']})
        direct_names.add(name)
test('39_direct_originals',len(direct_names)==39)
response=tool(R/'direct/controls.tool-result.json')
test('static_controls_complete',response['truncated'] is False)
for row in response['files']:
    name=Path(row['path']).name;raw=row['text'].encode()
    test('direct_static:'+name,raw==(P/'static_actual'/name).read_bytes() and pin(raw)=={'bytes':row['size'],'sha256':row['sha256']})
static=read(P/'static_actual/STATIC_RESULT.json'); receipt=read(P/'static_actual/STATIC_RECEIPT.json');manifest=read(P/'static_actual/STATIC_FILE_MANIFEST.json')
test('static_no_science',static['status']=='PASSED' and static['AST_count']==103 and static['candidate_imports']==static['fixture_calls']==static['model_calls']==0 and static['error'] is None)
test('static_receipt_complete',receipt['passed'] is True and receipt['error'] is None and receipt['finalization_errors']==[] and receipt['full_member_SHA_CRC_EOF'] is True and not manifest['errors'])
for n,raw in source.items(): test('static_member_manifest:'+n,manifest['files'][n]==pin(raw))
status=tool(R/'direct/normal_status.tool-result.json');logs=tool(R/'direct/normal_logs.tool-result.json')
test('static_normal_success',status['job_id']==logs['job_id']=='1a2b5166182-d253-37711' and status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'] and not status['timed_out'] and not status['automatic_retry'])
for stream,n in [('stdout',613),('stderr',0)]:
    a=logs[stream];raw=bytes.fromhex(a['bytes_hex'])
    test('static_normal_stream:'+stream,len(raw)==n and raw==a['text'].encode() and a['offset']==0 and a['next_offset']==a['size']==n and a['eof'] is True and status['log_bytes'][stream]=={'seen':n,'stored':n} and status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None)
for name,expected in [('archive_info',receipt['archive']),('input_info',{k:hand['actual_input_destination'][k] for k in ('size','sha256')})]:
    value=tool(R/'direct'/f'{name}.tool-result.json')
    test('whole_'+name,value['size']==expected.get('bytes',expected.get('size')) and value['sha256']==expected['sha256'])
study=ast.parse((P/'source/research/learned_study.py').read_bytes());run=next(n for n in study.body if isinstance(n,ast.FunctionDef) and n.name=='run')
calls=[n for n in ast.walk(run) if isinstance(n,ast.Call)]
labels=[n.args[0].value for n in calls if isinstance(n.func,ast.Attribute) and n.func.attr=='call' and n.args and isinstance(n.args[0],ast.Constant)]
for label in ('fixed_continuous_extension','attach_continuous_leaf_bars','single_root_chain','full_direction_pairing'):
    test('one_callsite:'+label,labels.count(label)==1)
test('executor_validator_equal',(P/'executor/learned_success.py').read_bytes()==(P/'source/research/learned_success.py').read_bytes())
save(R/'ROOT_CHECKS.json',{'checks':checks,'AST_parsed':ast_rows,'candidate_imports':0,'science_calls':0})
save(R/'ROOT_SOURCE_REVIEW.json',{
 'schema':'ndu.learned22.root-source-review.v1','status':'SOURCE_AND_STATIC_ACCEPTED_PUBLICATION_AND_ACTUAL_RUN_PENDING',
 'all_root_checks_passed':True,'checks':len(checks),'complete_local_source_members':143,'AST_parsed':103,
 'direct_remote_source_originals':len(direct_names),'complete_local_and_actual_static_manifest_identity_checked':True,
 'source_manifest_sha256':packet['source_manifest_sha256'],'executor_manifest_sha256':packet['executor_manifest_sha256'],
 'actual_static_normal_job':status['job_id'],'actual_static_archive':receipt['archive'],
 'root_downloaded_static_archive_members':False,'producer_full_member_SHA_CRC_EOF_accepted':True,
 'root_source_read_scope':['complete new scientific wrapper, admission, baseline, meter, readback and success gate','complete outer supervisor and preservation code','continuous-extension/fee/direction helper and native scope','protocol, exact counts and fixed resources'],
 'source_review_findings':['one anchor and fixed coefficients across all perturbations','one terminal-bar attachment and one physical reverse','new zero-mix tree compared with inert saved428 tree words; old model not replayed','fixed M static fee translation remains diagnostic','qualified group modules unchanged; metadata and all typed originals required','single joint direction at two steps does not establish the full Jacobian','143-source manifest checked before and after by isolated runner'],
 'no_candidate_imports_or_scientific_replay':True,'quality_gain_or_adoption_claimed':False,
 'remaining':['actual immutable Git publication and create-only root binding','one fixed complete native run and exact terminal verification','new hard-output quality and calibrated tariff','separate actor residual and product integration']})
print(json.dumps({'passed':True,'checks':len(checks),'AST':len(ast_rows),'source_files':len(source),'direct_remote':len(direct_names)}))
