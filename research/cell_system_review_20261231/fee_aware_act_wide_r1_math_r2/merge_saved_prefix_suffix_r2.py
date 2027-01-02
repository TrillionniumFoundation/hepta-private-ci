"""Independent byte-preserving prefix/suffix merge; no candidate imports/calls."""
import hashlib,io,json,os,resource,signal,stat,time,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(15,20));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(30)
CHECKS=0
def need(ok,msg):
 global CHECKS
 CHECKS+=1
 if type(ok) is not bool or not ok:raise AssertionError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def strict(b):
 def pairs(items):
  d={}
  for k,v in items:need(k not in d,'duplicate JSON key');d[k]=v
  return d
 def bad(s):raise ValueError(s)
 return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def read(p,cap=20971520):
 st=p.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=cap,'bounded ordinary original')
 with p.open('rb') as f:b=f.read(cap+1)
 need(len(b)==st.st_size<=cap,'complete original bytes');return b
def pin(p,identity):
 b=read(p);need((len(b),sha(b))==(identity['bytes'],identity['sha256']),'frozen input identity');return b
def js(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def put(p,b):
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def run():
 inp=ROOT/'inputs';out=inp/'attempt_r0';protocol_raw=read(inp/'PROTOCOL.json',65536);protocol=strict(protocol_raw)
 terminal=strict(read(ROOT/'ORIGINAL_EXEC_TERMINAL_R2.private.json',65536))
 need(terminal['exit_code']==0 and 'session_id' not in terminal,'actual suffix terminal 0')
 stderr=read(ROOT/'CONTROL_STDERR_R2.private.txt',1048576);need(stderr==b'','original suffix stderr empty')
 stdout=strict(read(ROOT/'CONTROL_STDOUT_R2.private.txt',65536))
 need(stdout['status']=='complete' and stdout['cases']==197 and stdout['prefix_rows']==8436,'original suffix stdout')
 need(not (out/'FAILURE.json').exists(),'no suffix failure')
 rawzip=read(out/'EXPECTED_SUFFIX_RAW.zip',34<<20)
 need((len(rawzip),sha(rawzip))==(stdout['archive']['bytes'],stdout['archive']['sha256']),'whole suffix original archive')
 with zipfile.ZipFile(io.BytesIO(rawzip)) as z:
  names=z.namelist();need(len(names)==len(set(names))==stdout['archive']['members'] and z.testzip() is None,'suffix CRC and exact names')
  closed=strict(z.read('CLOSED.json'));rows=closed['files']
  need(len(rows)==len({r['path'] for r in rows}) and set(names)=={r['path'] for r in rows}|{'CLOSED.json'},'complete suffix closure')
  for row in rows:
   b=z.read(row['path']);need((len(b),sha(b))==(row['bytes'],row['sha256']),'all suffix manifest hashes')
   need(b==read(out/row['path']),'actual suffix local original equals archive')
  result=strict(z.read('RESULT.json'));before=strict(z.read('INPUT_BEFORE.private.json'));after=strict(z.read('INPUT_AFTER.private.json'))
  need(before==after and before['protocol_sha256']==sha(protocol_raw),'all new source guards')
  env0=strict(z.read('ENVIRONMENT_BEFORE.private.json'));env1=strict(z.read('ENVIRONMENT_AFTER.private.json'))
  for key in ['python','runtime_files','mapped_files','affinity']:need(env0[key]==env1[key],'complete suffix environment '+key)
  need(len(env0['runtime_files'])==83 and len(env0['mapped_files'])==20,'same observed environment')
  prefix_binding=strict(z.read('ORIGINAL_PREFIX_BINDING.private.json'))
  suffix_expected=z.read('EXPECTED_CASES.jsonl');suffix_certificates=z.read('INDEPENDENT_CERTIFICATES.jsonl')
 for name,identity in protocol['files'].items():pin(inp/name,identity)
 prefix_expected=pin(inp/'prefix/EXPECTED_CASES_R0.jsonl',protocol['files']['prefix/EXPECTED_CASES_R0.jsonl'])
 prefix_certificates=pin(inp/'prefix/INDEPENDENT_CERTIFICATES_R0.jsonl',protocol['files']['prefix/INDEPENDENT_CERTIFICATES_R0.jsonl'])
 old_failure=strict(pin(inp/'prefix/FAILURE_R0.json',protocol['files']['prefix/FAILURE_R0.json']))
 old_terminal=strict(pin(inp/'prefix/ORIGINAL_EXEC_TERMINAL_R0.private.json',protocol['files']['prefix/ORIGINAL_EXEC_TERMINAL_R0.private.json']))
 need(old_terminal['exit_code']==1 and old_failure['message']=='frozen preparation signal: 14','original failure remains actual')
 need(prefix_binding['original_terminal_exit_code']==1 and prefix_binding['prefix_reference_reexecutions']==0 and prefix_binding['rows']==8436,'prefix scope')
 need((len(prefix_expected),sha(prefix_expected))==(prefix_binding['expected_bytes'],prefix_binding['expected_sha256']),'entire prefix expected binding')
 need((len(prefix_certificates),sha(prefix_certificates))==(prefix_binding['certificate_bytes'],prefix_binding['certificate_sha256']),'entire prefix certificate binding')
 need(result['status']=='complete' and result['case_count']==197 and result['suffix_ordinal_range']==[8436,8633] and result['retained_original_exit_code']==1,'only new suffix complete')
 calls=result['calls'];need(calls==stdout['calls'],'suffix count sources exact')
 for name in ['bigint_evaluate_entered','bigint_evaluate_completed','limb_evaluate_entered','limb_evaluate_completed']:need(calls[name]==194,'194 new reference calls '+name)
 for name,value in {'numeric_certificates':155,'core_refusals':39,'abi_only_rows':3,'internal_component_checks':0,'candidate_compiler_calls':0,'VM_calls':0,'native_calls':0,'fit_calls':0,'new_samples':0,'owner_calls':0}.items():need(calls[name]==value,'new ledger '+name)
 need(result['independent_counts']['saved_actions_equal']==89 and result['original_forecast_successes']==15,'all remaining original rows')
 for b in [prefix_expected,prefix_certificates,suffix_expected,suffix_certificates]:need(b.endswith(b'\n'),'complete final line')
 need(len(prefix_expected.splitlines())==len(prefix_certificates.splitlines())==8436,'old complete prefix count')
 need(len(suffix_expected.splitlines())==len(suffix_certificates.splitlines())==197,'new suffix count')
 merged_expected=prefix_expected+suffix_expected;merged_certificates=prefix_certificates+suffix_certificates
 need(merged_expected[:len(prefix_expected)]==prefix_expected and merged_expected[len(prefix_expected):]==suffix_expected,'literal byte-preserving expected concatenation')
 need(merged_certificates[:len(prefix_certificates)]==prefix_certificates and merged_certificates[len(prefix_certificates):]==suffix_certificates,'literal byte-preserving certificate concatenation')
 expected_lines=merged_expected.splitlines();certificate_lines=merged_certificates.splitlines()
 need(len(expected_lines)==len(certificate_lines)==8633,'complete independently merged count')
 groups={};codes={};modes={};uncertain=[];seen=set()
 for ordinal,(a,b) in enumerate(zip(expected_lines,certificate_lines)):
  need(len(a)+1<=1536 and len(b)+1<=768,'full per-case line bounds')
  case,certificate=strict(a),strict(b)
  need(type(case['ordinal']) is type(certificate['ordinal']) is int and case['ordinal']==certificate['ordinal']==ordinal and ordinal not in seen,'unique continuous original ordinal')
  seen.add(ordinal);group=case['group'];groups[group]=groups.get(group,0)+1
  code=case['expected_return_code'];codes[str(code)]=codes.get(str(code),0)+1
  need(type(code) is int and certificate['return_code']==code,'per-row expected/certificate code')
  ob=bytes.fromhex(case['output_before_hex']);oa=bytes.fromhex(case['output_after_hex']);source=bytes.fromhex(case['source_hex'])
  need(case['workspace_before_hex']==case['workspace_after_hex'],'every mutable workspace retained')
  if code==96:
   need(len(oa)==96 and oa[:8]==b'FEEOUTR1' and int.from_bytes(oa[8:16],'little')==1 and oa[16:32]==source[16:32],'complete actual request/output identity')
   left,right,chosen=(int.from_bytes(oa[i:i+8],'little')-65536 for i in (32,40,48));mode=int.from_bytes(oa[56:64],'little')
   need((left,right,chosen,mode)==(certificate['left'],certificate['right'],certificate['chosen'],certificate['mode']),'all bracket/action/mode bytes')
   fine=tuple(int(x) for x in certificate['independent_gain_q128']);coarse=tuple(int(x) for x in certificate['candidate_gain_q128'])
   need(coarse[0]<=fine[0]<=fine[1]<=coarse[1] and tuple(int.from_bytes(oa[p:p+16],'little',signed=True) for p in (64,80))==coarse,'every Q128 enclosure bound')
   if left==right:need(chosen==left and mode in (0,1) and fine==coarse==(0,0),'exact optimum/deadzone')
   elif mode==2:need(right==left+1 and chosen==left and coarse[1]<0,'strict left')
   else:need(right==left+1 and chosen==right and mode==3 and coarse[0]>0,'strict right')
   modes[str(mode)]=modes.get(str(mode),0)+1
   if group=='saved_rational':need(chosen==certificate['stored_action']==case['origin']['stored_action'],'all 8525 original actions')
  else:
   need(code in (1<<32,4<<32,0xffffffff,0xfffffffd) and oa==ob,'all refusals retain output')
   if code in (1<<32,4<<32):
    abi_status=1 if group=='abi_extent' else 4
    need(group in ('abi_extent','abi_alias') and code==abi_status<<32
         and certificate['abi_status']==abi_status and certificate['core_entered'] is False
         and certificate['native_return_u64_hex']==format(code,'016x'),'exact official packed ABI refusal')
    if group=='abi_alias':
     shared=bytes.fromhex(case['origin']['shared_before_hex'])
     need(case['origin']['source_offset']==0 and case['origin']['output_offset']==8
          and case['origin']['shared_allocation_bytes']==len(shared)==104
          and shared[:32]==source and shared[8:104]==ob,'realizable shared before allocation')
   if code==0xfffffffd:
    need(case['requirement']=='numeric' and group not in ('saved_rational','original_forecast'),'only declared optional uncertainty')
    fine=tuple(int(x) for x in certificate['independent_gain_q128']);coarse=tuple(int(x) for x in certificate['candidate_gain_q128'])
    need(coarse[0]<=fine[0]<=fine[1]<=coarse[1] and coarse[0]<=0<=coarse[1],'all original uncertainty intervals')
    uncertain.append(ordinal)
 need(groups=={'saved_rational':8525,'original_forecast':15,'domain_neighbors':30,'deadzone_neighbors':19,'signed_brackets':12,'bad_probability':14,'bad_fee':5,'bad_header':3,'core_length':7,'abi_extent':2,'abi_alias':1},'entire original fixed panel')
 need(codes.get(str(1<<32),0)==2 and codes.get(str(4<<32),0)==1
      and codes.get(str(0xffffffff),0)==39 and len(uncertain)<=51,'all exact packed rejection classifications')
 cumulative={k:old_failure['calls'][k]+calls[k] for k in calls}
 need(cumulative['bigint_evaluate_entered']==cumulative['bigint_evaluate_completed']==8631 and cumulative['limb_evaluate_entered']==8631 and cumulative['limb_evaluate_completed']==8630,'extra interrupted-case costs retained')
 need(cumulative['numeric_certificates']==8591 and cumulative['internal_component_checks']==32,'all records distinct from actual cost')
 destination=ROOT/'merged_custody_r2';destination.mkdir(mode=0o700)
 report={'schema':'fee-act.expected-prefix-suffix-merge.r2','status':'complete_expected_bytes_from_two_original_stages','checks':CHECKS,'original_R0_exit_code':1,'new_suffix_R2_exit_code':0,'not_a_single_green_attempt':True,'prefix_rows':8436,'suffix_rows':197,'complete_rows':8633,'groups':groups,'return_classifications':codes,'successful_modes':modes,'uncertain_ordinals':uncertain,'actual_cumulative_reference_calls':cumulative,'original_independent_counts':old_failure['independent_counts'],'new_independent_counts':result['independent_counts'],'future_native_calls_planned':8633,'native_calls':0,'candidate_calls_this_merge':0,'prefix_original_runtime_after_record_present':False,'prefix_original_input_custody_after_present':True,'original_suffix_archive':stdout['archive'],'merged_expected':{'bytes':len(merged_expected),'sha256':sha(merged_expected)},'merged_certificates':{'bytes':len(merged_certificates),'sha256':sha(merged_certificates)},'scope':'Complete fixed expected bytes; independent exact-byte merge and certificate binding, no new arithmetic or native qualification.'}
 payload={'MERGED_EXPECTED_CASES_R2.jsonl':merged_expected,'MERGED_INDEPENDENT_CERTIFICATES_R2.jsonl':merged_certificates,'MERGE_REVIEW_RESULT_R2.json':js(report)}
 for name,b in payload.items():put(destination/name,b)
 manifest=js({'files':[{'path':name,'bytes':len(b),'sha256':sha(b)} for name,b in sorted(payload.items())],'native_calls':0})
 path=destination/'MERGED_EXPECTATIONS_R2.zip'
 with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name,b in payload.items():z.writestr(name,b)
  z.writestr('MANIFEST.json',manifest)
 with path.open('rb') as f:os.fsync(f.fileno())
 raw=read(path,34<<20)
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  need(len(z.namelist())==4 and set(z.namelist())==set(payload)|{'MANIFEST.json'} and z.testzip() is None,'complete merged ZIP CRC')
  for name,b in payload.items():need(z.read(name)==b,'merged ZIP exact original bytes')
  need(z.read('MANIFEST.json')==manifest,'merged manifest bytes')
 fd=os.open(destination,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
 need(time.monotonic()-START<30,'separate read-only merge bound')
 print(json.dumps({'status':'complete_expected_bytes_from_two_original_stages','checks':CHECKS,'archive_bytes':len(raw),'archive_sha256':sha(raw),'rows':8633,'original_exit_code':1,'suffix_exit_code':0,'native_calls':0},sort_keys=True),flush=True)
if __name__=='__main__':run()
