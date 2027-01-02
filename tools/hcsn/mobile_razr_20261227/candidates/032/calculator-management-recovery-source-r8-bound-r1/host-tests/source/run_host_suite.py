"""HOST-only harness. No external process, socket or phone effects are permitted."""
import hashlib,json,runpy,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent
cases={'baseline':'offline_regression_r8_bound.py','targeted':'targeted_replay_regression_r8_bound.py'}
if len(sys.argv)!=2 or sys.argv[1]not in cases:raise SystemExit('baseline or targeted required')
case=sys.argv[1];script=root/cases[case];candidate=root/'calculator032_emergency_candidate.py'
before=hashlib.sha256(candidate.read_bytes()).hexdigest()
assert before=='3639cf0b7b8cb0d32ba213f7b32d80a29540aa1813e78f4a2c2d7c6d80090e14'
forbidden=[]
def audit(event,args):
 if event in{'subprocess.Popen','os.system','os.posix_spawn','os.posix_spawnp','os.exec','os.fork','os.forkpty','socket.connect','socket.connect_ex','socket.bind','socket.getaddrinfo'}:
  forbidden.append(event);raise RuntimeError('HOST_TEST_FORBIDDEN_EFFECT:'+event)
sys.addaudithook(audit)
started=time.time_ns()
runpy.run_path(str(script),run_name='__host_only_fixture_suite__')
after=hashlib.sha256(candidate.read_bytes()).hexdigest()
assert before==after and not forbidden
report={'schema':'hepta.calculator032.host-suite-containment.v1','case':case,'passed':True,'python_executable':sys.executable,'python_version':sys.version,'candidate_sha256':after,'source_unchanged':True,'script':str(script),'script_sha256':hashlib.sha256(script.read_bytes()).hexdigest(),'started_unix_ns':started,'finished_unix_ns':time.time_ns(),'forbidden_effect_attempts':forbidden,'phone_calls':0,'h_calls':0,'native_executed':False,'getter_executed':False}
out=root/('CONTAINMENT-'+case+'.json')
with out.open('x')as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps(report))
