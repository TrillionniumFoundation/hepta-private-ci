"""Root independent read-only validation of the completed Fraction qualifier."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import hashlib,json,zipfile,zlib
R=Path(__file__).resolve().parent;A=R.parent/'ndu_quotient_fraction_qualification_20261226_v1/actual_v1';O=A/'originals';S=A.parent/'source';checks=[]
def read(p):return json.loads(p.read_bytes())
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(n,x):
 checks.append({'name':n,'passed':bool(x)})
 if not x:raise AssertionError(n)
def tool(p):
 x=read(p);check('tool:'+p.name,not x.get('isError',False));return x.get('structuredContent') or json.loads('\n'.join(c['text'] for c in x['content'] if c['type']=='text'))
for x in tool(R/'ROOT_ACTUAL_READBACK_0.tool-result.json')['files']:
 b=x['text'].encode();check('remote:'+Path(x['path']).name,x['eof'] and ident(b)=={'bytes':x['size'],'sha256':x['sha256']} and b==(O/Path(x['path']).name).read_bytes())
archive=A/'first_qualification_q1.original.zip';info=tool(R/'ROOT_ACTUAL_READBACK_1.tool-result.json');check('whole_zip',ident(archive.read_bytes())=={'bytes':info['size'],'sha256':info['sha256']})
mf=read(O/'FILE_MANIFEST.json');expected={x['path']:x for x in mf['files']}
check('six_payloads',len(expected)==6)
with zipfile.ZipFile(archive) as z:
 check('seven_unique_zip_members',len(z.infolist())==len(z.namelist())==len(set(z.namelist()))==7 and set(z.namelist())==set(expected)|{'FILE_MANIFEST.json'})
 for zi in z.infolist():
  b=z.read(zi);check('zip_original:'+zi.filename,b==(O/zi.filename).read_bytes() and len(b)==zi.file_size and zlib.crc32(b)&0xffffffff==zi.CRC)
  if zi.filename in expected:
   p=expected[zi.filename];check('zip_manifest:'+zi.filename,ident(b)=={'bytes':p['bytes'],'sha256':p['sha256']})
normal=tool(R/'OBSERVATION_01_STATUS.tool-result.json');logs=tool(R/'OBSERVATION_01_LOGS.tool-result.json');start=read(R/'OPERATOR_START.original.json');request=read(R/'OPERATOR_REQUEST.original.json')
check('normal_job',normal['job_id']==logs['job_id']==start['job']['id']=='1a2b50537d4-d253-3738a')
check('first_key',start['reused'] is False and start['job']['idempotency_key']==request['idempotency_key'])
check('normal_terminal',normal['state']=='succeeded' and normal['exit_code']==0 and normal['output_complete'] and normal['output_durable'] and not normal['timed_out'] and not normal['cancelled'])
for name,n in [('stdout',213),('stderr',0)]:
 x=logs[name];b=bytes.fromhex(x['bytes_hex']);check('normal_stream:'+name,x['offset']==0 and x['eof'] and x['size']==x['next_offset']==len(b)==n and b==x['text'].encode() and normal['log_bytes'][name]=={'seen':n,'stored':n} and normal['log_synced'][name] and not normal['log_truncated'][name] and normal['log_errors'][name] is None)
check('normal_archive',json.loads(bytes.fromhex(logs['stdout']['bytes_hex']))['archive_sha256']==info['sha256'])
orig=read(O/'SOURCE_ORIGINALS.json');manifest=read(S/'SOURCE_MANIFEST.json');pub=read(R/'ROOT_ACTUAL_PUBLICATION.json');sr=read(O/'REQUEST.original.json')
check('source_manifest',orig['manifest']==manifest and (O/'SOURCE_AFTER.json').read_bytes()==(S/'SOURCE_MANIFEST.json').read_bytes())
check('publication',orig['publication_original'].encode()==(R/'ROOT_ACTUAL_PUBLICATION.json').read_bytes() and pub['commit']==sr['commit']=='1254fda40afc5ffceab9281a6b32e033e7b7a161' and pub['source_full_readback_passed'] is True)
check('interpreter_and_limits',orig['python_sha256']=='52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41' and sr['as_bytes']==268435456 and sr['cpu_soft_hard']==[10,12] and sr['wall_cooperative_seconds']==15)
for x in manifest['files']:
 n=x['path'];b=orig['files'][n].encode();check('source_original:'+n,b==(S/n).read_bytes() and ident(b)=={'bytes':x['bytes'],'sha256':x['sha256']})
result=read(O/'RESULT.json');process=read(O/'PROCESS.json');plan=read(A.parent/'PLAN.json');check('fixed_counts',result['status']=='PASSED' and result['counts']==plan['expected'])
check('complete_process',process['qualification_phase_status']=='PASSED' and process['intended_exit_code']==0 and process['close_errors']==[] and process['whole_return_readback']==result['journal'])
raw=(O/'RETURNS.jsonl').read_bytes();lines=raw.splitlines(keepends=True);rows=[json.loads(x) for x in lines]
check('whole_journal',ident(raw)=={'bytes':result['journal']['bytes'],'sha256':result['journal']['sha256']} and len(rows)==92 and raw.endswith(b'\n'))
previous='0'*64;requests={};outcomes={};ev=Counter();evidence={};case_returns=[]
for i,(line,x) in enumerate(zip(lines,rows),1):
 check('journal_line:'+str(i),x['seq']==i and x['previous_sha256']==previous and (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()==line)
 previous=hashlib.sha256(line).hexdigest();kind=x['event'];p=x['payload'];ev[kind]+=1
 if kind=='REQUEST':check('request_unique:'+str(p['call_id']),p['call_id'] not in requests);requests[p['call_id']]=x
 elif kind in ('RETURN','EXCEPTION'):
  k=p['call_id'];check('paired_outcome:'+str(k),k in requests and k not in outcomes and requests[k]['payload']['case']==p['case'] and requests[k]['payload']['label']==p['label'] and requests[k]['seq']<x['seq']);outcomes[k]=x
 elif kind=='CASE_EVIDENCE':evidence[p['case']]=x
 elif kind=='CASE_RESULT':check('case_result:'+p['case'],p['passed'] is True and p['case'] in evidence and evidence[p['case']]['seq']<x['seq']);case_returns.append(p['case'])
check('journal_tail_events',previous==result['journal']['tail_sha256'] and dict(ev)==result['journal']['events'])
check('all_cases_and_requests',case_returns==result['cases']['items']==process['completed_cases'] and len(evidence)==16 and set(requests)==set(outcomes)==set(range(1,22)))
def decoded(v):
 if isinstance(v,list):return [decoded(x) for x in v]
 if not isinstance(v,dict):return v
 if v.get('kind')=='Fraction':return Fraction(int(v['numerator_hex'],16),int(v['denominator_hex'],16))
 if v.get('kind')=='tuple':return tuple(decoded(x) for x in v['items'])
 return {k:decoded(x) for k,x in v.items()}
for case,x in evidence.items():check('saved_case_checks:'+case,all(flag is True for _,flag in decoded(x['payload']['value']['checks'])))
arith=read(A/'EXACT_SAVED_ARITHMETIC.json');check('fifty_saved_identities',len(arith['rows'])==50)
for x in arith['rows']:check('saved_fraction:'+x['case']+':'+x['name'],decoded(x['saved'])==decoded(x['independent']))
h=decoded(evidence['H01']['payload']['value']['independent_reference']);check('H01_closed_value',h['conditional_upper']==Fraction(10139,14000) and h['whole_box_margins']==(Fraction(133,40),Fraction(53,40)) and h['z_upper']==Fraction(27,16))
peer=read(A/'INDEPENDENT_ACTUAL_REVIEW.json');check('peer_review',peer['passed'] and peer['read_only_checks']==len(peer['checks'])==310 and all(x['passed'] for x in peer['checks']))
check('no_extra_science',result['exp_log_calls']==result['model_native_codec_targets_fd_vjp']==result['old_qualification_runs']==0)
review={'schema':'ndu.quotient-pure16.root-actual-review.v1','status':'ACCEPTED_FIXED_FRACTION_PROFILE','normal_job':normal['job_id'],'source_commit':pub['commit'],'actual_counts':result['counts'],'normal_complete_durable':True,'stdout_stderr_bytes':[213,0],'root_original_checks':len(checks),'all_root_checks_passed':True,'all7_ZIP_members_SHA_CRC_EOF_independently_read':True,'all92_original_journal_lines_and_pairs_checked':True,'all7_source_payloads_exact':True,'saved_fraction_identities_checked':50,'six_reference_outputs_inside16evidence_records':True,'archive':ident(archive.read_bytes()),'result':ident((O/'RESULT.json').read_bytes()),'scope':'Finite Fraction qualifier. No natural-state sufficiency, complete learned8 NDU, actual hard-quality or deployment conclusion.','new_qualifier_or_reference_or_model_calls':0}
(R/'ROOT_CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n');(R/'ROOT_REVIEW.json').write_text(json.dumps(review,indent=2)+'\n');print(json.dumps(review))
