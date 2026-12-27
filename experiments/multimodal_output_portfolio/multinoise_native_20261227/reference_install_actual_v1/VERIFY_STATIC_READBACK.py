from pathlib import Path
import base64,hashlib,json,os,zipfile
P=Path('/workspace/scratch/29c21622cfa1/repo_audit_multinoise_native_source_preparation_v1')
C=Path('/workspace/scratch/29c21622cfa1/runtime_hia_multinoise_native_reference_v1')
REMOTE='/home/qian-qi/work/ndu-multinoise-native-reference-29c21622-20261226-v1'
checks=[];framing=[]
def ck(label,condition,**fields):
 checks.append({'check':label,'passed':bool(condition),**fields})
 if not condition:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def write(name,b):
 q=P/name
 try:
  with q.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 except FileExistsError:
  ck('existing_equal:'+name,q.read_bytes()==b)
 ck('readback:'+name,q.read_bytes()==b)
 return {'name':name,'path':str(q),'bytes':len(b),'sha256':sha(b)}
def jsave(name,d):return write(name,(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2)+chr(10)).encode())
def tool(name):
 o=json.loads((P/name).read_bytes())
 ck('tool_no_error:'+name,o.get('isError',False) is False)
 texts=[x['text'] for x in o['content'] if x['type']=='text']
 ck('single_tool_text:'+name,len(texts)==1)
 return json.loads(texts[0]),texts[0]
def metadata(name,b):
 try:return json.loads(b)
 except json.JSONDecodeError:
  suffix=bytes([92,110])
  ck('known_literal_suffix:'+name,b.endswith(suffix))
  value=json.loads(b[:-2])
  canonical=json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2).encode()
  ck('only_exact_suffix_diff:'+name,b==canonical+suffix)
  framing.append({'name':name,'original_bytes':len(b),'original_sha256':sha(b),'literal_suffix_hex':'5c6e','parsed_value_preserved':True})
  return value
request=json.loads((P/'NORMAL_REQUEST.original.json').read_bytes())
start,stext=tool('NORMAL_START.tool.json')
status,status_text=tool('NORMAL_STATUS.tool.json')
logs,logs_text=tool('NORMAL_LOGS.tool.json')
write('NORMAL_STATUS.original.json',status_text.encode())
write('NORMAL_LOGS.original.json',logs_text.encode())
job='1a2b6f2dead-d253-3ca6a'
ck('job_all_same',start['job']['id']==status['job_id']==logs['job_id']==job)
ck('launch_once',start['reused'] is False and start['launch']['ok'] is True and start['job']['launch_state']=='launched')
for key in ['host','args','executable','cwd','idempotency_key']:
 ck('start_request:'+key,start['job'][key]==request[key])
ck('normal_success',status['state']=='succeeded' and status['exit_code']==0)
for key in ['output_complete','output_durable','terminal_publication_confirmed']:
 ck('normal:'+key,status[key] is True)
for key in ['automatic_retry','cancelled','timed_out']:
 ck('normal:'+key,status[key] is False)
streams={}
for name in ['stdout','stderr']:
 row=logs[name];b=bytes.fromhex(row['bytes_hex']);streams[name]=b
 ck('stream_complete:'+name,row['offset']==0 and row['next_offset']==len(b)==row['size'] and row['eof'] is True)
 ck('stream_text:'+name,b.decode()==row['text'])
 ck('stream_status:'+name,status['log_bytes'][name]['seen']==status['log_bytes'][name]['stored']==len(b) and status['log_errors'][name] is None and status['log_synced'][name] is True and status['log_truncated'][name] is False)
 write('NORMAL_'+name+'.original',b)
ck('expected_stream_lengths',len(streams['stdout'])==657 and len(streams['stderr'])==0)
summary=json.loads(streams['stdout'])
ck('stdout_success_zero_rust',summary['passed'] is True and summary['error'] is None and summary['rustc_calls']==summary['numeric_calls']==0)
chunks=[]
for i in [0,1]:
 d,_=tool('ARCHIVE_CHUNK_%02d.tool.json'%i)
 b=base64.b64decode(d['data_base64'],validate=True)
 ck('archive_chunk_sha:'+str(i),sha(b)==d['chunk_sha256'])
 chunks.append((d,b))
info,_=tool('ARCHIVE_INFO.tool.json')
ck('archive_versions',chunks[0][0]['version']==chunks[1][0]['version']==info['version'])
ck('archive_chunk_offsets',chunks[0][0]['offset']==0 and chunks[0][0]['next_offset']==chunks[1][0]['offset']==len(chunks[0][1]) and chunks[1][0]['next_offset']==91284 and chunks[1][0]['eof'] is True)
zbytes=b''.join(b for d,b in chunks)
ck('archive_whole_sha',len(zbytes)==info['size']==summary['archive']['bytes']==91284 and sha(zbytes)==info['sha256']==summary['archive']['sha256']=='ffda5d7d659089c8a2e7e040d2a4eb5043568ca04969cb2c7282a39500b458f5')
zip_id=write('source_install_v1.original.zip',zbytes)
receipt_read,_=tool('RECEIPT_READ.tool.json')
rb=base64.b64decode(receipt_read['data_base64'],validate=True)
ck('receipt_full_chunk',receipt_read['offset']==0 and receipt_read['eof'] is True and receipt_read['next_offset']==receipt_read['size']==len(rb) and sha(rb)==receipt_read['chunk_sha256'])
write('SOURCE_INSTALL_RECEIPT.original.json',rb)
receipt=metadata('SOURCE_INSTALL_RECEIPT.original.json',rb)
jsave('SOURCE_INSTALL_RECEIPT.parsed.json',receipt)
ck('receipt_success',receipt['passed'] is True and receipt['normal_job_id']==job and receipt['error'] is None and receipt['all_member_SHA_CRC_EOF_verified'] is True and receipt['rustc_calls']==receipt['numeric_calls']==0)
ck('receipt_archive',receipt['archive']==summary['archive'])
member_ids=[];values={}
with zipfile.ZipFile(P/'source_install_v1.original.zip') as z:
 ck('archive_unique_names',len(z.namelist())==len(set(z.namelist()))==receipt['members']==28)
 for zi in z.infolist():
  ck('member_path:'+zi.filename,not zi.is_dir() and not zi.filename.startswith('/') and '..' not in Path(zi.filename).parts)
  h=hashlib.sha256();length=0
  with z.open(zi) as f:
   out=[]
   while True:
    b=f.read(1048576)
    if not b:break
    h.update(b);length+=len(b);out.append(b)
  raw=b''.join(out);values[zi.filename]=raw
  ck('member_full_EOF_length:'+zi.filename,length==zi.file_size)
  member_ids.append({'name':zi.filename,'bytes':length,'sha256':h.hexdigest()})
  if zi.filename.startswith('installed/'):
   n=zi.filename[len('installed/'):]
   ck('installed_exact_original:'+n,(C/n).read_bytes()==raw)
  else:
   n=zi.filename[len('preparation/'):]
   if n in ['INSTALLER.original.py','STDIN.original.json']:
    ck('installer_input_exact:'+n,(P/n).read_bytes()==raw)
   else:
    write('REMOTE_'+n,raw)
installed={n[len('installed/'):]:b for n,b in values.items() if n.startswith('installed/')}
ck('installed_19_members',len(installed)==19 and sum(n.startswith(('source/','execution/')) for n in installed)==15)
pre={}
for n,b in values.items():
 if n.startswith('preparation/') and n.endswith('.json') and not n.endswith('STDIN.original.json'):
  pre[n.split('/')[-1]]=metadata(n,b)
mf=pre['FILE_MANIFEST.json']
ck('file_manifest_27',len(mf)==27 and len({r['name'] for r in mf})==27)
for row in mf:
 b=values[row['name']]
 ck('manifest_identity:'+row['name'],len(b)==row['bytes'] and sha(b)==row['sha256'])
expected=pre['INPUT_EXPECTED.json']
ck('expected_all_19',len(expected)==19 and {r['name'] for r in expected}==set(installed))
for r in expected:
 b=installed[r['name']]
 ck('expected_identity:'+r['name'],len(b)==r['bytes'] and sha(b)==r['sha256'])
after=pre['SOURCE_AFTER.json']
ck('source_after_complete',len(after)==19 and {r['name'] for r in after}==set(installed))
for r in after:
 b=installed[r['name']]
 ck('source_after_identity:'+r['name'],r['path']==REMOTE+'/'+r['name'] and r['bytes']==len(b) and r['sha256']==sha(b))
before=pre['SOURCE_BEFORE.json']
ck('source_before_complete',len(before)==19 and {r['name'] for r in before}==set(installed))
ck('all_19_new_create_only',all(r['status']=='ABSENT' for r in before))
result=pre['RESULT.json'];process=pre['PROCESS.json'];environment=pre['ENVIRONMENT_BEFORE.json']
ck('result_exact_counts',result['passed'] is True and result['normal_job_id']==job and result['source_members']==15 and result['template_members']==4 and set(result['created'])==set(installed) and result['existing_exact_untouched']==[])
ck('result_only_one_AST',result['python_checks']==[{'name':'execution/COMPILE_ONLY.py','ast_passed':True,'compile_only_passed':True,'executed':False}])
ck('result_no_candidate_work',result['rust_compiler_calls']==result['Rust_product_executions']==result['candidate_imports']==result['numeric_or_target_calls']==0)
ck('process_success',process['status']=='PASSED' and process['error'] is None and process['rustc_calls']==process['numeric_calls']==0)
ck('environment_job',environment['normal_job_id']==job and environment['rustc_calls']==environment['candidate_imports']==environment['numeric_calls']==0)
ck('exact_stdin_hash',sha(values['preparation/STDIN.original.json'])==request['args'][-2]=='476200f29973925fa40520d7a85d21be303bffee76f1e24b614d16577b7cbd64')
ck('exact_installer_hash',sha(values['preparation/INSTALLER.original.py'])==request['args'][-1]=='5de5d7a014380473fd091ffeb0a25be7cb19d70706de99633e871efb7f9add4b')
for n in ['RESULT.json','PROCESS.json','ENVIRONMENT_BEFORE.json','SOURCE_BEFORE.json','SOURCE_AFTER.json','INPUT_EXPECTED.json','FILE_MANIFEST.json']:
 jsave('PARSED_'+n,pre[n])
note={'schema':'repo-audit.static-installer-metadata-framing-note.v1','affected_originals':framing,'originals_unchanged':True,'issue':'Installer metadata JSON files append literal bytes 5c 6e instead of LF. Original bytes are retained. Parsed projections remove only this exact known suffix after requiring canonical JSON prefix equality. Installed source/template bytes and normal stdout are unaffected. No installation rerun or source patch.','candidate_source_modified':False,'normal_still_exit0':True}
jsave('METADATA_FRAMING_NOTE.json',note)
review={'schema':'repo-audit.multinoise-native-source-preparation-readback.v1','passed':True,'normal_job_id':job,'normal_stdout_bytes':657,'normal_stderr_bytes':0,'normal_complete_durable':True,'checks':checks,'check_count':len(checks),'installed_source_members':15,'installed_template_members':4,'source_after':after,'archive':zip_id,'archive_member_identities':member_ids,'receipt_original':{'bytes':len(rb),'sha256':sha(rb)},'metadata_framing_issue':note,'candidate_imports':0,'rustc_calls':0,'numeric_calls':0,'actual_python_AST_compile_only_checks':1}
jsave('STATIC_READBACK.json',review)
controls={'schema':'repo-audit.multinoise-native-source-install-normal-controls.v1','normal_job_id':job,'request_original_text':(P/'NORMAL_REQUEST.original.json').read_text(),'start_original_text':stext,'status_original_text':status_text,'logs_original_text':logs_text,'source_install_readback':{'checks':len(checks),'source_members':15,'templates':4,'archive_sha256':sha(zbytes),'metadata_literal_suffix_is_reported':True}}
ctrl=jsave('NORMAL_CONTROLS.original.json',controls)
print(json.dumps({'passed':True,'check_count':review['check_count'],'member_count':len(member_ids),'all_sources_created':len(result['created']),'process':process,'literal_suffix_original_count':len(framing),'normal_controls':ctrl,'archive':zip_id,'result_path':str(P/'STATIC_READBACK.json')},ensure_ascii=False))
