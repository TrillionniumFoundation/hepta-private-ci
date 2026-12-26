"""Eight finite import-interface tests only; no framework/tokenizer/package import."""
import resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(2,3))
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(256*1024,256*1024))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(5)
import ast,hashlib,importlib.abc,importlib.machinery,importlib.util,json,os,sys,tempfile,time,types,unittest
from pathlib import Path
START=time.monotonic();CPU=time.process_time()
HERE=Path(__file__).resolve().parent
SOURCE=HERE/'source/tokenizer_only_worker.py'
EXPECTED='bc95df54c11cbd5951b5eb5027f0d9aff99fb8094b1f1fa1310f23d6927e188b'
BLOCKED=('torch','tensorflow','jax','flax','accelerate')
raw=SOURCE.read_bytes();assert len(raw)==6293 and hashlib.sha256(raw).hexdigest()==EXPECTED
tree=ast.parse(raw)
class_node=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='NoTargetFrameworks')
fake_sys=types.SimpleNamespace(modules={})
namespace={'importlib':importlib,'sys':fake_sys}
exec(compile(ast.Module(body=[class_node],type_ignores=[]),'<exact-frozen-import-guard-class>','exec'),namespace)
Guard=namespace['NoTargetFrameworks']
checks={}
for n in ast.walk(tree):
 if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='need' and len(n.args)==2 and isinstance(n.args[1],ast.Constant):
  if n.args[1].value in ('no framework preloaded','no target framework loaded'):
   checks[n.args[1].value]=compile(ast.Expression(n.args[0]),'<exact-frozen-framework-predicate>','eval')
assert set(checks)=={'no framework preloaded','no target framework loaded'}
assert not any(n.split('.')[0] in BLOCKED for n in sys.modules)
OUT=HERE/'guard_finite_qualification_r2';OUT.mkdir(mode=0o700)
def save(name,value):
 b=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode();assert len(b)<=256*1024
 with (OUT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
save('INTENT.json',{'schema':'new32-import-guard-finite-once-intent-v1','source_sha256':EXPECTED,
 'source_bytes':len(raw),'test_count':8,'target_framework_imports':0,'tokenizer_calls':0,
 'only_inert_python_files_created':True,'full_qualification_not_executed':True})

class Cases(unittest.TestCase):
 def setUp(self):
  fake_sys.modules={};self.guard=Guard();self.temp=tempfile.TemporaryDirectory(prefix='wsp-new32-guard-')
  self.directory=Path(self.temp.name)
 def tearDown(self):
  fake_sys.modules={};self.temp.cleanup()
 def with_lookup_path(self,body):
  paths,meta=sys.path[:],sys.meta_path[:]
  try:
   importlib.invalidate_caches()
   sys.path[:]=[str(self.directory)];sys.meta_path[:]=[self.guard]+meta
   body()
  finally:
   sys.path[:]=paths;sys.meta_path[:]=meta;importlib.invalidate_caches()
 def test_01_absent_framework_availability_is_false(self):
  def body():
   for name in BLOCKED:
    self.assertIsNone(importlib.util.find_spec(name),name)
  self.with_lookup_path(body)
 def test_02_actual_filesystem_framework_is_rejected(self):
  for name in BLOCKED:(self.directory/(name+'.py')).write_text("raise RuntimeError('INERT_PROBE_MUST_NOT_EXECUTE')\n")
  def body():
   for name in BLOCKED:
    with self.assertRaisesRegex(ImportError,'present but forbidden'):
     importlib.util.find_spec(name)
    self.assertNotIn(name,sys.modules)
  self.with_lookup_path(body)
 def test_03_nested_framework_names_are_rejected(self):
  for name in BLOCKED:
   with self.assertRaisesRegex(ImportError,'nested name forbidden'):
    self.guard.find_spec(name+'.probe',[str(self.directory)])
 def test_04_already_loaded_roots_are_rejected(self):
  for name in BLOCKED:
   fake_sys.modules={name:object()}
   with self.assertRaisesRegex(ImportError,'already loaded'):
    self.guard.find_spec(name,[str(self.directory)])
 def test_05_already_loaded_submodules_are_rejected(self):
  for name in BLOCKED:
   fake_sys.modules={name+'.probe':object()}
   with self.assertRaisesRegex(ImportError,'already loaded'):
    self.guard.find_spec(name,[str(self.directory)])
 def predicate_cases(self,label):
  predicate=checks[label];fake_sys.modules={}
  self.assertTrue(eval(predicate,{'sys':fake_sys}))
  for name in BLOCKED:
   for full in (name,name+'.probe'):
    fake_sys.modules={full:object()}
    self.assertFalse(eval(predicate,{'sys':fake_sys}),full)
 def test_06_original_preloaded_gate_still_denies_all_frameworks(self):
  self.predicate_cases('no framework preloaded')
 def test_07_original_postloaded_gate_still_denies_all_frameworks(self):
  self.predicate_cases('no target framework loaded')
 def test_08_unprotected_module_discovery_is_unchanged(self):
  (self.directory/'wsp_inert_allowed_probe.py').write_text("raise RuntimeError('INERT_PROBE_MUST_NOT_EXECUTE')\n")
  self.assertIsNone(self.guard.find_spec('wsp_inert_allowed_probe',[str(self.directory)]))
  def body():
   self.assertIsNotNone(importlib.util.find_spec('wsp_inert_allowed_probe'))
   self.assertNotIn('wsp_inert_allowed_probe',sys.modules)
  self.with_lookup_path(body)

result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
after=SOURCE.read_bytes();assert after==raw
assert not any(n.split('.')[0] in BLOCKED for n in sys.modules)
success=result.wasSuccessful() and result.testsRun==8
o={'schema':'new32-import-guard-finite-once-result-v1','completed':success,'tests_run':result.testsRun,
 'failures':len(result.failures),'errors':len(result.errors),'source_unchanged':True,'source_sha256':EXPECTED,
 'source_bytes_read_total':len(raw)+len(after),'real_framework_imports':0,'tokenizer_or_model_or_network_calls':0,
 'inert_fixture_files_do_not_execute':True,'fake_already_loaded_maps_never_enter_real_sys_modules':True,
 'CPU_seconds_before_result':time.process_time()-CPU,'wall_seconds_before_result':time.monotonic()-START,
 'does_not_qualify_whole_transformers_install_or_new32_tokenization':True}
rp=save('RESULT.json',o)
assert time.process_time()-CPU<2 and time.monotonic()-START<5
print(json.dumps({'completed':success,'result':rp,'tests':result.testsRun,
 'CPU_seconds_through_fsync':time.process_time()-CPU,'wall_seconds_through_fsync':time.monotonic()-START},sort_keys=True))
raise SystemExit(0 if success else 2)
