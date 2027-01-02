import ast,copy,hashlib,json,re,sys,types,shlex
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;OUT=Path(__file__).resolve().parent
source=ROOT/'calculator030_emergency_continuation_r4.py';s=source.read_bytes()
u=types.ModuleType('qualified_calculator030_continuation_r4');u.__file__=str(source);sys.modules[u.__name__]=u;exec(compile(s,str(source),'exec'),u.__dict__)
checks=[];refusals=[]
def ok(name,fn):fn();checks.append(name)
def no(name,fn):
 try:fn()
 except (RuntimeError,ValueError,AssertionError,KeyError,UnicodeError):checks.append(name);refusals.append(name)
 else:raise AssertionError('expected refusal '+name)
w,o,m,b,state,journal,observed,native=u.load()
checks.append('actual_frozen_r3_failed_lineage_and_all_original_refs')
evidence=u.continuation_history(native,w)
checks.append('old_successful_stage_exactly_reconstructed_from_native_and_argv')
assert evidence['notification']['command_bytes']==39388 and evidence['notification']['existing_limit']==32768
checks.append('actual_failure_only_stage_data_exceeds_original_bound')
oldsrc=(u.ORIGINAL/'calculator030_emergency_r3.py').read_text();oldtree=ast.parse(oldsrc);tree=ast.parse(s.decode())
oldfn={n.name:ast.get_source_segment(oldsrc,n)for n in oldtree.body if isinstance(n,ast.FunctionDef)}
newfn={n.name:ast.get_source_segment(s.decode(),n)for n in tree.body if isinstance(n,ast.FunctionDef)}
changed=[name for name,text in oldfn.items()if newfn[name].replace("ORIGINAL/'build-r2/","ROOT/'build-r2/")!=text]
assert set(changed)=={'load','run','verify_signal_evidence','verify_emergency_recovery030'}
assert all(newfn[n]==oldfn[n]for n in('native_call','pairs','processes'))
checks.append('four_old_functions_changed_native_and_census_paths_preserved')
run=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='run')
assert not any(isinstance(n,ast.Call)and isinstance(n.func,ast.Name)and n.func.id=='stage'for n in ast.walk(run))
assert any(isinstance(n,ast.Call)and isinstance(n.func,ast.Name)and n.func.id=='verify_already_staged'for n in ast.walk(run))
checks.append('runtime_checks_existing_stage_without_upload')
assert u.CANONICAL==u.ORIGINAL/'continuation-r4'and u.ROOT==u.CANONICAL
assert native['binary']['path']==str(u.ORIGINAL/'build-r2/owner')
checks.append('separate_host_once_same_original_native')
ds=Path(b.__file__).read_text()
for n in ast.parse(ds).body:
 if isinstance(n,ast.FunctionDef)and n.name in evidence['unchanged_functions']:
  text=ast.get_source_segment(ds,n);pin=evidence['unchanged_functions'][n.name]
  assert len(text.encode())==pin['bytes']and hashlib.sha256(text.encode()).hexdigest()==pin['sha256']
checks.append('actual_census_and_classifier_byte_unchanged')
actual_failure=u.parse(u.checkref(evidence['failed_result']))
def mutated_failure(change):
 original=u.parse
 def parse(data):
  value=original(data)
  if value==actual_failure:value=copy.deepcopy(value);change(value)
  return value
 u.parse=parse
 try:u.continuation_history(native,w)
 finally:u.parse=original
no('prior_dispatch_refused',lambda:mutated_failure(lambda x:x.update(signal_dispatch_attempted=True)))
no('prior_native_receipt_refused',lambda:mutated_failure(lambda x:x.update(native_receipt={})))
no('different_task_refused',lambda:mutated_failure(lambda x:x.update(task_id='other')))
no('unverified_stage_refused',lambda:mutated_failure(lambda x:x.update(staging_verified=False)))
no('old_failure_changed_to_success_refused',lambda:mutated_failure(lambda x:x.update(passed=True)))
nonce='0123456789abcdef0123456789abcdef'
lines=['HEPTA_STAGED_'+nonce,'65086:1:0:0:700:2:4096','65086:2:0:0:700:1:'+str(native['binary']['bytes']),
 native['binary']['sha256']+'  '+u.PROGRAM,'65086:1:0:0:700:2:4096','65086:2:0:0:700:1:'+str(native['binary']['bytes']),
 'SIGNAL_MARKERS_ABSENT','HEPTA_STAGED_END_'+nonce]
def data(rows):return ('\n'.join(rows)+'\n').encode()
ok('host_fixture_existing_staged_identity',lambda:u.parse_staged_check(data(lines),nonce,native))
def line_change(index,value):
 x=list(lines);x[index]=value;return data(x)
no('signal_marker_present_refused',lambda:u.parse_staged_check(line_change(6,'SIGNAL_INTENT_PRESENT'),nonce,native))
no('wrong_nonce_refused',lambda:u.parse_staged_check(data(lines),'f'*32,native))
no('wrong_hash_refused',lambda:u.parse_staged_check(line_change(3,'0'*64+'  '+u.PROGRAM),nonce,native))
no('changed_inode_refused',lambda:u.parse_staged_check(line_change(5,'65086:3:0:0:700:1:'+str(native['binary']['bytes'])),nonce,native))
no('wrong_uid_refused',lambda:u.parse_staged_check(data([x.replace('65086:2:0:0:','65086:2:10481:0:')for x in lines]),nonce,native))
no('hardlink_refused',lambda:u.parse_staged_check(data([x.replace(':700:1:',':700:2:')for x in lines]),nonce,native))
no('wrong_size_refused',lambda:u.parse_staged_check(data([x.replace(':29256',':29257')for x in lines]),nonce,native))
no('unframed_tail_refused',lambda:u.parse_staged_check(data(lines)+b'extra\n',nonce,native))
script=u.existing_stage_script(nonce)
assert 'signal.intent.json signal.receipt.json'in script and'! -e'in script and'! -L'in script
assert not any(x in script for x in('mkdir ','base64','chmod ',' kill ','--signal-original','--archive-original','rm ','mv '))
assert len(script.encode())<32768
checks.append('short_readonly_existing_stage_command_no_upload_signal_or_cleanup')
proc=u.FAILED_OUT/'complete-process-census-0008';wire=(proc/'proc-wire.txt').read_bytes();ps=(proc/'original-ps.txt').read_bytes()
oldnonce=re.match(rb'B_([0-9a-f]{32})_BOOT_A\n',wire).group(1).decode()
actual_cmd=u.parse((u.FAILED_OUT/'commands/0009-before-ps-complete-proc.json').read_bytes())
cmd=shlex.split(actual_cmd['argv'][-1][len(w.GUARD_PREFIX+'exec '):])
memory={};counts={'locks':0,'commands':0}
class MemPath:
 def __init__(self,x):self.x=x
 def __truediv__(self,x):return MemPath(self.x+'/'+x)
 def mkdir(self,**kw):pass
 def __str__(self):return self.x
class Phone:
 n=8;out=MemPath('HOST_MEMORY_FIXTURE');scripts=set();state=state
 def lock_check(self):counts['locks']+=1
 def command(self,c,label,timeout=20):
  assert c==cmd and label=='before-ps-complete-proc'and 0<timeout<=20
  counts['commands']+=1;return 0,wire
ns=dict(b.__dict__);ns['time']=types.SimpleNamespace(monotonic=lambda:0.0);ns['uuid']=types.SimpleNamespace(uuid4=lambda:types.SimpleNamespace(hex=oldnonce))
ns['put']=lambda p,x:memory.__setitem__(str(p),x)
ns['reference']=lambda p:{'path':str(p),'bytes':len(memory[str(p)]),'sha256':hashlib.sha256(memory[str(p)]).hexdigest()}
full=next(ast.get_source_segment(ds,n)for n in ast.parse(ds).body if isinstance(n,ast.FunctionDef)and n.name=='complete_process_census')
exec(compile(full,'frozen_complete_process_census','exec'),ns)
try:ns['complete_process_census'](Phone(),ps,'before-ps',10.0)
except RuntimeError as ex:assert str(ex)=='actual complete typed notification fields and tail'
else:raise AssertionError('old long notification was improperly admitted')
assert counts=={'locks':1,'commands':1}
checks.append('actual_failed_NUL_wire_still_refused_by_original_census');refusals.append(checks[-1])
assert not any((ROOT/n).exists()for n in('SIGNAL-INTENT.json','SIGNAL-RESULT.json','ARCHIVE-INTENT.json','ARCHIVE-RESULT.json'))
assert u.sha(u.raw(u.ORIGINAL/'SIGNAL-RESULT.json'))=='d6dec3541a1821a26412b5dd6b57dbc706d112c47a20f88d3763493924488cf1'
assert u.sha(u.raw(u.ORIGINAL/'SIGNAL-INTENT.json'))=='f890fbd5847cd15bc4793b74618c39ff1e0d8481a20c36a9ae2c30801efeac86'
checks.append('no_new_execution_old_once_and_failure_unchanged')
result={'schema':'hepta.calculator030.staged-continuation-host-qualification.v1','passed':True,
 'source':u.ref(source),'original_failed_evidence':u.ref(ROOT/'FAILED-R3-EVIDENCE.json'),'native_build':u.ref(u.ORIGINAL/'build-r2/NATIVE-BUILD.json'),
 'check_names':checks,'refusals':refusals,'checks':len(checks),'expected_refusals':len(refusals),'changed_existing_functions':changed,
 'phone_commands':0,'phone_signals':0,'phone_uploads':0,'phone_execution_attempted':False,'original_parser_limits_changed':False,
 'synthetic_staged_identity_only_host_fixture':True,'actual_old_failure_remains_failed':True,'actual_emergency_completed':False}
u.putnew(OUT/'RESULT.json',u.encoded(result))
print(json.dumps({'qualification':u.ref(OUT/'RESULT.json'),'checks':len(checks),'expected_refusals':len(refusals),'phone_executed':False}),flush=True)
