import hashlib,json,pathlib,re,xml.etree.ElementTree as ET,zipfile
ROOT=pathlib.Path('/tmp/hepta_ndu_20261217')
DIR=ROOT/'affine_yz_ndu_50522088206_originals'
ARCHIVE=ROOT/'affine_yz_ndu_50522088206.zip'
CHECKS=[]
def identity(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def check(label,actual,expected):
    okay=actual==expected
    CHECKS.append({'name':label,'passed':okay,'actual':actual,'expected':expected})
    if not okay: raise ValueError(label)
def pin(label,body,expected):
    obs=identity(body)
    for k in ('bytes','sha256','git_blob'):
        if k in expected: check(label+':'+k,obs[k],expected[k])
    return obs
def read(path):return (DIR/path).read_bytes()
def doc(path):return json.loads(read(path))
archive_pin=pin('archive',ARCHIVE.read_bytes(),{'bytes':2234098,'sha256':'39330b6e3cf45135af8dc925ce54e84a1c094f2659ac73627f6478c029ddb20e','git_blob':'9b1dbc797f2fead92aab8ef14d7a4754961c2545'})
with zipfile.ZipFile(ARCHIVE) as z:
    names=z.namelist()
    check('archive_member_count',len(names),620)
    check('archive_names_unique',len(set(names)),620)
    check('archive_expanded',sum(x.file_size for x in z.infolist()),8755465)
    for info in z.infolist():
        pp=pathlib.PurePosixPath(info.filename)
        check('canonical:'+info.filename,not pp.is_absolute() and pp.as_posix()==info.filename and '..' not in pp.parts and '\\' not in info.filename and not info.is_dir(),True)
        check('archive_local:'+info.filename,identity(z.read(info)),identity(read(info.filename)))
manifest=doc('gate/artifact_manifest.json')
check('manifest_entries',len(manifest['files']),614)
check('manifest_exact_namespace',sorted(manifest['files']),sorted(n[5:] for n in names if n.startswith('gate/') and n!='gate/artifact_manifest.json'))
for path,p in manifest['files'].items():pin('manifest:'+path,read('gate/'+path),p)
prefix='gate/engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/affine_yz_ndu_actions_v3/'
run_raw=read(prefix+'RUN_ACTIONS.json')
pin('RUN',run_raw,{'bytes':39516,'sha256':'6d36ebfb53d655f2acb8e425f247be73c54d7deaf02e1e9fdaa5b80891463c25','git_blob':'ac79c17a0dc3ab897a7d9b04ebc67616fea04848'})
run=json.loads(run_raw); receipt=doc('gate/execution_receipt.json')
source='8dc51c187491cdb2c154389ac04361c04db5a2d4';tree='ed7ad570ecce057e78f918a2880f5d89c860c831'
base='bc7ebc950fca2f5078a646975758d7dfb5c17eee';event='47a3bc4692cbfb5b8693bb1f83620d0963d62ba6'
for d,label in [(run,'RUN'),(receipt,'receipt')]:
    check(label+':source',d['source_commit'],source);check(label+':tree',d['source_tree'],tree)
check('RUN:base',run['base_commit'],base)
check('RUN:history',run['history_base_commit'],base)
check('receipt:event',receipt['engineering_event_sha'],event)
check('receipt:format',receipt['format_base'],base);check('receipt:history',receipt['history_base'],base)
check('source_pin_count',len(run['pins']),74)
check('source_pin_unique',len({p['path'] for p in run['pins']}),74)
check('source_bytes',sum(p['bytes'] for p in run['pins']),1105112)
source_bytes={}
for p in run['pins']:
    raw=read('gate/source/'+p['path']);source_bytes[p['path']]=raw
    pin('source:'+p['path'],raw,p)
for p in run['engineering_sources']:pin('engineering:'+p['path'],read('gate/engineering/'+p['path']),p)
check('engineering_count',len(run['engineering_sources']),2)
expected_verified=[dict(p,scope='source') for p in run['pins']]+[dict(p,scope='engineering') for p in run['engineering_sources']]
check('verified_pin_count',len(receipt['verified_pins']),76)
check('verified_pin_records',sorted(receipt['verified_pins'],key=lambda p:(p['scope'],p['path'])),sorted(expected_verified,key=lambda p:(p['scope'],p['path'])))
check('packages',run['packages'],['codex-hepta-ndu'])
def protected(raw):
    return [line.strip() for line in raw.decode('utf-8').splitlines() if 'DENY_ALL' in line or 'grants_any' in line or line.lstrip().startswith(('#[cfg(', '#[cfg_attr('))]
check('write_allowlist',sorted(run['changed_rust']),sorted(['codex-rs/hepta-ndu/src/affine_yz_step_shadow.rs','codex-rs/hepta-ndu/src/affine_yz_step_shadow_tests.rs','codex-rs/hepta-ndu/src/lib.rs']))
target='codex-rs/hepta-ndu/src/affine_yz_step_shadow_tests.rs'
stages=['before_test','after_test','after_fix','after_fmt','final']
stage_summary={}
for stage in stages:
    pre='gate/stages/'+stage+'/'
    snap=doc(pre+'snapshot.json');check(stage+':receipt_snapshot',snap,receipt['snapshots'][stage])
    check(stage+':all_pin_paths',sorted(snap['files']),sorted(source_bytes))
    actual_changed=[]; protected_count=0
    for path,raw in source_bytes.items():
        got=read(pre+'files/'+path)
        pin(stage+':before:'+path,raw,snap['files'][path]['before'])
        pin(stage+':after:'+path,got,snap['files'][path]['after'])
        if got!=raw:actual_changed.append(path)
        if path in run['changed_rust']:
            check(stage+':protected:'+path,protected(got),protected(raw));protected_count+=1
            check(stage+':protected_claim:'+path,snap['files'][path]['protected_lines_unchanged'],True)
    expected_changed=[target] if stage in ['after_fmt','final'] else []
    check(stage+':actual_changed',actual_changed,expected_changed)
    check(stage+':tracked_changed',snap['tracked_changed'],actual_changed)
    check(stage+':untracked',snap['untracked'],[])
    check(stage+':allowed',snap['allowed_fix_scope'],True)
    check(stage+':clean',snap['worktree_clean'],not expected_changed)
    check(stage+':unchanged',snap['pinned_bytes_unchanged'],not expected_changed)
    check(stage+':protected_count',protected_count,3)
    check(stage+':archives_absent',snap['archived_paths_absent'],True)
    for path in run['archived_rust']:check(stage+':archive_not_materialized:'+path,(DIR/pre/'files'/path).exists(),False)
    pp=read(pre+'source.patch');pin(stage+':patch',pp,snap['patch'])
    check(stage+':patch_length',len(pp),858 if expected_changed else 0)
    stage_summary[stage]={'changed':actual_changed,'protected':True,'patch':identity(pp)}
commands=receipt['commands'];check('commands_count',len(commands),50)
check('commands_unique_labels',len({c['label'] for c in commands}),50)
for n,c in enumerate(commands):
    label=c['label'];pref='gate/logs/'+f'{n:02d}_'+label
    check('command_record:'+label,doc(pref+'.json'),c)
    check('command_completed:'+label,c['state'],'completed')
    check('command_exit:'+label,c['exit_code'],0)
    check('command_reaped_group:'+label,c['group_absent'],True)
    for stream in ['stdout','stderr']:
        check('command_path:'+label+':'+stream,c[stream]['path'],f'logs/{n:02d}_{label}.{stream}')
        pin('stream:'+label+':'+stream,read(pref+'.'+stream),c[stream])
phase_expected={'just_test':(['test','--locked','-p','codex-hepta-ndu'],1200),'just_fix':(['fix','-p','codex-hepta-ndu'],600),'just_fmt':(['fmt','--base',base],120)}
for name,(argv,limit) in phase_expected.items():
    p=receipt['phases'][name]
    check('phase_record:'+name,p,next(c for c in commands if c['label']==name))
    check('phase_argv:'+name,p['argv'][1:],argv);check('phase_budget:'+name,p['timeout_seconds'],limit)
check('phase_order',[c['label'] for c in commands if c['label'] in phase_expected],['just_test','just_fix','just_fmt'])
check('limits',receipt['limits'],{'cleanup':2,'command_deadline':2040,'final_capture':90,'fix':600,'fmt':120,'short':30,'test':1200})
check('replays',receipt['gate_command_replays'],0)
xmlraw=read('gate/junit.xml');xml=ET.fromstring(xmlraw);cases=list(xml.iter('testcase'))
check('xml_cases',len(cases),177)
check('xml_unique',len({(c.get('classname'),c.get('name')) for c in cases}),177)
for tag in ['failure','error','skipped']:check('xml_'+tag,len(list(xml.iter(tag))),0)
for k in ['bytes','sha256','git_blob']:check('receipt_junit:'+k,receipt['junit'][k],identity(xmlraw)[k])
check('receipt_junit_count',receipt['junit']['observed_testcases'],177)
check('required_count',len(run['required_tests']),38)
check('required_unique',len(set(run['required_tests'])),38)
check('receipt_required_keys',sorted(receipt['junit']['required_tests']),sorted(run['required_tests']))
required_rows=[]
for req in run['required_tests']:
    matching=[c for c in cases if c.get('name')==req or c.get('name','').endswith('::'+req)]
    check('required_unique_match:'+req,len(matching),1)
    c=matching[0];check('required_no_failure:'+req,[x.tag for x in c if x.tag in ['failure','error','skipped']],[])
    check('required_receipt:'+req,receipt['junit']['required_tests'][req],{'attributes':c.attrib,'child_tags':[x.tag for x in c]})
    binding=next(x for x in run['required_test_source_bindings'] if x['test']==req)
    check('required_source_git:'+req,identity(source_bytes[binding['path']])['git_blob'],binding['source_git'])
    count=len(re.findall(r'\bfn\s+'+re.escape(req.rsplit('::',1)[-1])+r'\s*\(',source_bytes[binding['path']].decode()))
    check('required_definition:'+req,count,1);check('required_definition_claim:'+req,binding['definition_occurrences'],count)
    required_rows.append({'key':req,'xml':c.attrib,'source':binding})
stderr=read('gate/'+receipt['phases']['just_test']['stderr']['path']).decode()
summary=[x.strip() for x in stderr.splitlines() if 'Summary [' in x]
check('nextest_summary_count',len(summary),1)
check('nextest_no_skip','177 tests run: 177 passed, 0 skipped' in summary[0],True)
context=doc('workflow_context.json')
check('context',context,{'sha':event,'run_id':'50522088206','run_attempt':'1','source_commit':source,'format_base':base,'history_base':base})
steps=doc('workflow_steps.json')
for name,row in steps.items():check('workflow_success:'+name,[row['outcome'],row['conclusion']],['success','success'])
check('workflow_source',steps['source']['outputs']['commit'],source)
check('workflow_engineering',steps['engineering']['outputs']['commit'],event)
ml=read('workflow_metadata.sha256').decode().splitlines();check('workflow_metadata_count',len(ml),2)
for line in ml:
    sha,path=line.split(None,1);name=pathlib.PurePosixPath(path.strip()).name
    check('workflow_meta:'+name,hashlib.sha256(read(name)).hexdigest(),sha)
for key in ['gate_passed','tests_passed','fix_exit_zero','fmt_exit_zero','allowed_fix_scope','final_capture_complete','test_source_unchanged','junit_original_complete']:check('result:'+key,receipt[key],True)
for key in ['final_worktree_clean','postprocessed_content_tested','scientific_trial','physical_memory_or_aggregate_cpu_limit_claimed']:check('result:'+key,receipt[key],False)
check('patch_review_required',receipt['patch_requires_review'],True)
before=source_bytes[target];after=read('gate/stages/final/files/'+target)
old=b'        right_fee: InformationCostObservationV1::Measured(FixedQ32::from_raw(/*raw*/ 268_435_456)),\n'
new=b'        right_fee: InformationCostObservationV1::Measured(FixedQ32::from_raw(\n            /*raw*/ 268_435_456,\n        )),\n'
check('format_old_occurrence',before.count(old),1);check('format_new_occurrence',after.count(new),1)
check('format_forward',identity(before.replace(old,new,1)),identity(after))
check('format_reverse',identity(after.replace(new,old,1)),identity(before))
patch=read('gate/stages/final/source.patch').decode()
check('patch_one_file',patch.count('diff --git '),1)
check('patch_one_hunk',len(re.findall(r'^@@ ',patch,re.M)),1)
check('patch_source_pin','index d46dbf15278330df6e77e51725106a6a51cc8109..e245bddc92e7eaf5532705b95228c933dacb581d 100644' in patch,True)
minus=''.join(line[1:]+'\n' for line in patch.splitlines() if line.startswith('-') and not line.startswith('---'))
plus=''.join(line[1:]+'\n' for line in patch.splitlines() if line.startswith('+') and not line.startswith('+++'))
check('patch_removed_text',minus,old.decode());check('patch_added_text',plus,new.decode())
check('format_all_numeric_arguments_unchanged',re.findall(r'\b\d[\d_]*\b',before.decode()),re.findall(r'\b\d[\d_]*\b',after.decode()))
report={'schema':'hepta.audit.affine-v3-actual-gate.v1','complete':True,'run_id':50522088206,'job_id':155889493249,'event':event,'source_commit':source,'source_tree':tree,'format_base':base,'archive':archive_pin,'archive_members':620,'expanded_bytes':8755465,'manifest_entries':614,'source_pins':74,'engineering_pins':2,'commands':50,'testcases':177,'xml_failures':0,'xml_errors':0,'xml_skipped':0,'nextest_summary':summary[0],'required_tests':38,'gate_passed':True,'test_source_unchanged':True,'postprocessed_content_tested':False,'source_tested_postimage_not_tested':True,'final_patch':identity(patch.encode()),'changed_path':target,'before':identity(before),'after':identity(after),'change_classification':'one formatting-only line wrap and optional trailing comma in an existing FixedQ32::from_raw call; numerical literal, Measured constructor, raw comment, assertions and call count unchanged','snapshots':stage_summary,'required_records':required_rows,'limits':receipt['limits'],'candidate_execution':False,'checks':len(CHECKS),'all_checks_passed':True}
(ROOT/'AFFINE_V3_ACTUAL_CHECKS.json').write_text(json.dumps({'schema':'hepta.audit.pure-data-checks.v1','checks':CHECKS,'count':len(CHECKS),'passed':True},ensure_ascii=False,indent=2)+'\n')
(ROOT/'AFFINE_V3_ACTUAL_REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['required_records','snapshots']},ensure_ascii=False))
