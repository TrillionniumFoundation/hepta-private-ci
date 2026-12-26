import sys,unittest,pathlib,json,hashlib,platform
source=pathlib.Path('/workspace/scratch/dcd208d0bfcd/hia-main-review-source')
out=pathlib.Path('/workspace/scratch/dcd208d0bfcd/hepta-audit/qualification/hia_source_scope_20261206_dcd2/cloud_main_fixed')
sys.path.insert(0,str(source))
from hepta.hia_program_native import CORE_SCHEMAS
future=1+max(int(schema.rsplit('.v',1)[1]) for schema in CORE_SCHEMAS)
if future!=9:raise RuntimeError('main supported schema changed')
suite=unittest.defaultTestLoader.loadTestsFromName('tests.test_hia_program_native_review.DirectNativeProfileReview')
result=unittest.TextTestRunner(verbosity=2).run(suite)
imports={}
for name,module in sorted(sys.modules.items()):
 p=getattr(module,'__file__',None)
 if p and name.split('.')[0] in {'hepta','tools','tests'}:
  path=pathlib.Path(p).resolve();path.relative_to(source)
  imports[name]={'path':str(path.relative_to(source)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
summary={'testsRun':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'successful':result.wasSuccessful(),'supported_schemas':sorted(CORE_SCHEMAS),'derived_future_version':future,'python':sys.version,'platform':platform.platform(),'imports':imports}
(out/'test-result.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k!='imports'}),flush=True)
sys.exit(0 if result.wasSuccessful() else 1)
