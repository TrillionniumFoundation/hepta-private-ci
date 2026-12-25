"""Run the exact actor up to a deliberate dependency stop; no network or model code."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
CHILD = r'''
import ast,json,sys,subprocess
from pathlib import Path
bundle=Path(sys.argv[1]).read_text()
tree=ast.parse(bundle)
assert isinstance(tree.body[-1],ast.Expr) and isinstance(tree.body[-1].value,ast.Call)
assert tree.body[-1].value.func.id=='exec'
namespace={}
exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'bundle_header','exec'),namespace)
case=sys.argv[2]
packets=namespace['INPUTS']['packets']
if case=='extra_top': namespace['INPUTS']['unexpected_field']='forbidden fixture'
if case=='extra_packet': packets[0]['unexpected_field']='forbidden fixture'
if case=='wrong_split': packets[0]['experimental_split']='sealed_test'
if case=='duplicate_index': packets[1]['packet_index']=0
if case=='bad_known_position':
    import hashlib
    packets[0]['damaged_text']='_'+packets[0]['damaged_text'][1:]
    packets[0]['input_sha256']=hashlib.sha256(packets[0]['damaged_text'].encode()).hexdigest()
if case!='valid':
    namespace['SOURCE_ORIGINALS']['INPUTS.json']=json.dumps(namespace['INPUTS'],sort_keys=True)
attempted=[]
def stop(*args,**kwargs):
    attempted.append(args[0])
    raise RuntimeError('INTENTIONAL_LOCAL_DEPENDENCY_STOP_NO_INSTALL')
subprocess.run=stop
try:
    exec(compile(namespace['SOURCE'],'frozen_ndu_constrained_cohort.py','exec'),namespace)
except SystemExit as error:
    assert error.code==1
root=Path('ndu_text_constrained_cohort')
manifest=json.loads((root/'RUN_MANIFEST.json').read_text())
archives=json.loads((root/'ARCHIVE_MANIFEST.json').read_text())
assert manifest['passed'] is False
assert manifest['dispatch_intents']==manifest['synchronized_completed_calls']==manifest['output_retained_calls']==0
assert manifest['uncertain_physical_call_count']==0
assert len(archives['archives'])==8
assert all((root/item['name']).is_file() for item in archives['archives'])
assert (root/'INPUTS.json').read_text()==namespace['SOURCE_ORIGINALS']['INPUTS.json']
assert (root/'PLAN.json').read_text()==namespace['SOURCE_ORIGINALS']['PLAN.json']
assert not (root/'model_cache').exists()
assert 'torch' not in sys.modules and 'transformers' not in sys.modules
print(json.dumps({'case':case,'stage':manifest['failure']['stage'],'dependency_calls':len(attempted),
                  'failure_type':manifest['failure']['type'],'fixed_archives':len(archives['archives']),
                  'dispatch_intents':manifest['dispatch_intents'],'network_calls':0,'model_calls':0}))
'''


class ActorAdmissionTests(unittest.TestCase):
    def test_valid_inputs_stop_before_any_dependency_install_or_model(self):
        self.check_case("valid", "dependencies", 1, "RuntimeError")

    def test_invalid_inputs_stop_before_dependencies(self):
        for case in ("extra_top", "extra_packet", "wrong_split", "duplicate_index", "bad_known_position"):
            with self.subTest(case=case):
                self.check_case(case, "admission", 0, "ConstraintError" if case == "bad_known_position" else "AssertionError")

    def check_case(self, case, stage, dependency_calls, failure_type):
        with tempfile.TemporaryDirectory() as temporary:
            completed = subprocess.run([sys.executable, "-c", CHILD, str(HERE/"cloud_task.py"), case],
                                       cwd=temporary, capture_output=True, text=True, timeout=30)
            self.assertEqual(completed.returncode, 0, completed.stderr+completed.stdout)
            self.assertEqual(json.loads(completed.stdout.splitlines()[-1]), {
                "case": case, "stage": stage, "dependency_calls": dependency_calls,
                "failure_type": failure_type, "fixed_archives": 8, "dispatch_intents": 0,
                "network_calls": 0, "model_calls": 0,
            })


if __name__ == "__main__":
    unittest.main()
