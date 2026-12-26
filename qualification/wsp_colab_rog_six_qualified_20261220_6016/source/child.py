import sys
sys.stderr.write('ROG_SIX_CHILD_ENTRY_BEFORE_STDLIB\n');sys.stderr.flush()
assert sys.version_info[:3]==(3,14,4), 'pinned_python_version_changed'
from pathlib import Path
import hashlib,json,os,resource,sys,time,unittest
from urllib.parse import unquote,urlsplit

ROOT=Path('/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/source/continuation')
ORIGINAL_ROOT=Path('/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/source/original')
OLD_EXECUTION=Path('/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/source/history/old_full_entry')
assert len(sys.argv)==2 and sys.argv[1] in ('group_a','group_b')
GROUP=sys.argv[1]
OUT=Path('/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/execution')/GROUP
FIXTURES=OUT/'fixtures'
FORBIDDEN={'colab_cli','jupyter_kernel_client','requests','google','numpy','scipy'}
sys.dont_write_bytecode=True
assert Path.cwd()==OUT
assert os.environ.get('HEPTA_STAGE_TEST_FIXTURE_PARENT')==str(FIXTURES)
original_home=os.environ.get('HOME')

READ_ROOTS=(ROOT.parent,OUT,Path(sys.base_prefix),Path(sys.prefix))
ANCESTORS={str(p) for root in READ_ROOTS for p in (root,*root.parents)}
def inside(path,roots):
 return any(path==root or root in path.parents for root in roots)
def guard(event,args):
 if event.startswith('socket.') or event in {'subprocess.Popen','os.system','os.fork','os.forkpty','os.exec','os.posix_spawn'}:
  raise RuntimeError('external_effect_forbidden')
 if event=='import' and args[0].split('.')[0] in FORBIDDEN:
  name=args[0];module=sys.modules.get(name)
  if (name in {'colab_cli','colab_cli.auth'} and module is not None
      and getattr(module,'__hepta_offline_fake_only__',False) is True
      and getattr(module,'__file__',None) is None and getattr(module,'__spec__',None) is None):return
  raise RuntimeError('installed_SDK_account_science_import_forbidden')
 if event=='sqlite3.connect' and args[0]!=':memory:':
  database=os.fspath(args[0])
  if database.startswith('file:'):
   parsed=urlsplit(database)
   assert parsed.scheme=='file' and not parsed.netloc, 'nonlocal_SQLite_URI_forbidden'
   database=unquote(parsed.path)
  assert inside(Path(database).absolute(),(FIXTURES,)), 'non_fixture_SQLite_forbidden'
 if event=='open' and isinstance(args[0],(str,bytes)):
  raw=os.fsdecode(args[0]);path=Path(raw)
  flags=args[2] if len(args)>2 and isinstance(args[2],int) else 0
  writing=bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
  if path.is_absolute():
   path=Path(os.path.normpath(raw))
   if writing and not inside(path,(OUT,)):raise RuntimeError('non_fixture_or_receipt_write_forbidden')
   if not writing and not (inside(path,READ_ROOTS) or str(path) in ANCESTORS or str(path)=='/dev/null'):
    raise RuntimeError('outside_pinned_source_fixture_or_stdlib_read_forbidden')
  elif writing and '/' in raw and not inside(Path.cwd()/path,(OUT,)):
   raise RuntimeError('outside_relative_fixture_write_forbidden')
 # Relative openat leaf names are used by the unchanged trusted path guards.
 # This audit hook is supplementary; it is not claimed as an OS sandbox.
sys.addaudithook(guard)

PINS=json.loads((ROOT/'FROZEN_INPUTS.json').read_bytes())
def pins():
 for item in PINS:
  data=Path(item['path']).read_bytes()
  assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256']
sys.stderr.write('ROG_SIX_CHILD_STDLIB_AND_GUARD_READY\n');sys.stderr.flush()
pins()
sys.stderr.write('ROG_SIX_CHILD_SOURCE_PINS_VERIFIED\n');sys.stderr.flush()
limits={k:list(resource.getrlimit(v)) for k,v in [
 ('CPU',resource.RLIMIT_CPU),('AS',resource.RLIMIT_AS),('FSIZE',resource.RLIMIT_FSIZE),
 ('NOFILE',resource.RLIMIT_NOFILE),('CORE',resource.RLIMIT_CORE)]}
assert limits=={'CPU':[5,6],'AS':[268435456,268435456],'FSIZE':[4194304,4194304],'NOFILE':[64,64],'CORE':[0,0]}
assert len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)>=15
with (OUT/'CHILD_PROFILE.json').open('x') as stream:
 json.dump({'limits':limits,'affinity':sorted(os.sched_getaffinity(0)),
  'nice':os.getpriority(os.PRIO_PROCESS,0),'python':sys.version,
  'isolated':sys.flags.isolated,'no_site':sys.flags.no_site,
  'fixture_parent':str(FIXTURES),'HOME_changed':False,'source_pins':PINS},stream,indent=2)
 stream.flush();os.fsync(stream.fileno())
sys.path.insert(0,str(ROOT))
sys.stderr.write('ROG_SIX_CHILD_PROFILE_WRITTEN_BEFORE_TEST_MODULE\n');sys.stderr.flush()
import remaining_tests as selected
sys.stderr.write('ROG_SIX_CHILD_TEST_MODULE_IMPORTED\n');sys.stderr.flush()

def durable(name,value):
 data=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
 path=OUT/name
 with path.open('xb') as stream:
  stream.write(data);stream.flush();os.fsync(stream.fileno())
 fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)

all_names={name for name in dir(selected.original.FullEntryTests) if name.startswith('test_')}
pending=[name for group in selected.GROUPS.values() for name in group]
assert len(pending)==6 and len(set(pending))==6
assert set(pending)==all_names-set(selected.PRIOR_COMPLETED)
names=selected.GROUPS[GROUP]
assert len(names)==3 and not set(names).intersection(selected.PRIOR_COMPLETED)
prior=json.loads((ROOT/'PREVIOUS_RUN_BINDING.json').read_bytes())
durable('SETUP_STARTED.json',{'schema':'wsp-colab-entry-continuation-setup-v1',
 'group':GROUP,'monotonic':time.monotonic(),'process_CPU':time.process_time(),
 'old_run_receipt_sha256':prior['receipt_sha256'],'new_functional_continuation':True,
 'prior_completed_cases_not_repeated':list(selected.PRIOR_COMPLETED),
 'selected_cases':list(names)})
setup_wall,setup_cpu=time.monotonic(),time.process_time()
try:
 fixture_facts=selected.prepare_shared()
except BaseException as exc:
 durable('SETUP_RAISED.json',{'group':GROUP,'error_module':type(exc).__module__,
  'error_class':type(exc).__name__,'scientific_execution':0})
 raise
setup_cpu_elapsed=time.process_time()-setup_cpu
setup_wall_elapsed=time.monotonic()-setup_wall
durable('SETUP_COMPLETED.json',fixture_facts|{'group':GROUP,
 'wall_seconds':setup_wall_elapsed,'CPU_seconds':setup_cpu_elapsed})

class DurableResult(unittest.TextTestResult):
 def startTest(self,test):
  self.current_name=test._testMethodName
  self.ordinal=names.index(self.current_name)+1
  self.outcome='UNKNOWN';self.error_types=[]
  self.started_cpu,self.started_wall=time.process_time(),time.monotonic()
  durable('cases/%02d_STARTED.json'%self.ordinal,{
   'schema':'wsp-colab-entry-continuation-case-v1','group':GROUP,'method':self.current_name,
   'phase':'STARTED','new_functional_invocation':True,
   'previous_run_status':'STARTED_UNKNOWN' if self.current_name==prior['started_unknown'] else 'NOT_STARTED',
   'old_run_receipt_sha256':prior['receipt_sha256'],
   'original_test_source_sha256':'78b142b43900ff982effa4f213f820ae9b7a84aa59e7c5ffc5a9f593051bd0d7',
   'monotonic':self.started_wall,'process_CPU':self.started_cpu})
  super().startTest(test)
 def addSuccess(self,test):
  self.outcome='OK';super().addSuccess(test)
 def addFailure(self,test,error):
  self.outcome='FAILURE';self.error_types.append(error[0].__name__);super().addFailure(test,error)
 def addError(self,test,error):
  self.outcome='ERROR';self.error_types.append(error[0].__name__);super().addError(test,error)
 def addSkip(self,test,reason):
  self.outcome='SKIPPED';super().addSkip(test,reason)
 def stopTest(self,test):
  super().stopTest(test)
  evidence=[item for item in selected.original.EVIDENCE if item.get('case')==self.current_name]
  if self.outcome=='OK':assert len(evidence)==1
  durable('cases/%02d_COMPLETED.json'%self.ordinal,{
   'schema':'wsp-colab-entry-continuation-case-v1','group':GROUP,'method':self.current_name,
   'phase':'COMPLETED_CALLBACK','outcome':self.outcome,'error_types':self.error_types,
   'CPU_seconds':time.process_time()-self.started_cpu,
   'wall_seconds':time.monotonic()-self.started_wall,'evidence':evidence,
   'fixture_reset_before_case':selected.RESETS[-1] if selected.RESETS and
      selected.RESETS[-1]['before_case']==self.current_name else None,
   'source_test_body_unchanged':True,'scientific_execution':0})

suite=unittest.TestSuite(selected.RemainingEntryTests(name) for name in names)
assert suite.countTestCases()==3
started_cpu,started_wall=time.process_time(),time.monotonic()
result=unittest.TextTestRunner(verbosity=2,stream=sys.stderr,failfast=True,
                             resultclass=DurableResult).run(suite)
qualified=result.wasSuccessful() and result.testsRun==3 and not result.skipped
final_fixture=None
if qualified:
 final_fixture=selected.finish_shared()
 durable('FINAL_FIXTURE_BASELINE.json',final_fixture)
pins()
assert os.environ.get('HOME')==original_home
loaded=sorted(name for name in sys.modules if name.split('.')[0] in FORBIDDEN)
assert not loaded
durable('ENTRY_OBSERVATIONS.json',selected.original.EVIDENCE)
answer={'schema':'wsp-colab-entry-continuation-group-result-v1','group':GROUP,
 'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
 'skipped':len(result.skipped),'qualified':qualified,'source_pins_rechecked_after':True,
 'test_CPU_seconds':time.process_time()-started_cpu,'test_wall_seconds':time.monotonic()-started_wall,
 'setup_CPU_seconds':setup_cpu_elapsed,'setup_wall_seconds':setup_wall_elapsed,
 'final_fixture':final_fixture,
 'old_run_status_unchanged':True,'prior_two_completed_tests_reexecuted':0,
 'loaded_forbidden_modules_after':loaded,'HOME_changed':False,
 'live_SDK_account_cloud_original_ledger_operations':0,'science_executions':0,
 'production_registry_installed':False,'automatic_retry':False}
durable('TEST_RESULT.json',answer)
print(json.dumps(answer,sort_keys=True))
raise SystemExit(0 if qualified else 1)
