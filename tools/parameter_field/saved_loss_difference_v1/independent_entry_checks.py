"""Small isolated fixtures for the portable runner. No 50k or remote execution.

The fixture has four tokens, one component and two observations. The unchanged
legacy runner deliberately rejects its 50k shape mismatch during execution;
that provides a real bounded failure for exit-code and one-start tests.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import importlib

PACKAGE_NAME=__package__
CORE_NAME='tools.parameter_field.hierarchical_probability_v1'
PACKAGE=Path(importlib.import_module(PACKAGE_NAME).__file__).resolve().parent
CORE=Path(importlib.import_module(CORE_NAME).__file__).resolve().parent
REVIEW=None  # tempfile chooses its default directory unless the entry supplies one
PACKAGE_FILES=('__init__.py','meter.py','bounded_log.py','loss.py','runner.py','portable_runner.py')
CORE_FILES=('__init__.py','arithmetic.py','model.py','statistics.py','saving.py')


def record(path):
    raw=path.read_bytes();return {'bytes':len(raw),'sha256':sha256(raw).hexdigest()}


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')


FIXTURE_SOURCE=r'''
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json
from tools.parameter_field.hierarchical_probability_v1.arithmetic import Budget
from tools.parameter_field.hierarchical_probability_v1.model import Tree,Model
p=Path('tools/parameter_field/hierarchical_probability_v1/scale')
(p/'run_0001').mkdir(parents=True,exist_ok=False)
def dump(name,value):
 (p/name).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
def record(name):
 raw=(p/name).read_bytes();return {'bytes':len(raw),'path':name,'sha256':sha256(raw).hexdigest()}
b=Budget()
children=((1,2,3,4),(),(),(),());deltas=(F(1,64),None,None,None,None);tokens=(None,0,1,2,3)
tree=Tree.build(children,deltas,tokens,b)
parent=Model.build(tree,[[(F(1,4),F(1,2),F(1,8),F(1,8))]],b)
candidate=Model.build(tree,[[(F(1,2),F(1,4),F(1,8),F(1,8))]],b)
dump('tree_input.json',{'children':children,'deltas':[str(x) if x is not None else None for x in deltas],'tokens':tokens})
dump('model_input.json',{'rows':[[[str(v) for v in row] for row in block] for block in parent.rows]})
dump('samples_input.json',{'rows':[[['1'],0,3],[['1'],1,1]],'fixture':True})
dump('scale_profile.json',{'fixture':True,'tokens':4,'components':1,'rows':2})
dump('run_0001/candidate.json',{'parent':parent.identity,'candidate':candidate.identity,'tree':tree.identity,
 'rows':[[[str(v) for v in row] for row in block] for block in candidate.rows],'fixture':True})
files=[record(name) for name in ['tree_input.json','model_input.json','samples_input.json','scale_profile.json']]
dump('frozen_manifest.json',{'schema':'independent-small-fixture','files':files})
candidate_record=record('run_0001/candidate.json');candidate_record['path']='candidate.json'
dump('run_0001/result.json',{'schema':'independent-small-fixture-result','fixture':True,'frozen_files':files,
 'frozen_manifest':record('frozen_manifest.json'),'artifacts':[candidate_record]})
'''


class PortableReview(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='portable_fixture_',dir=REVIEW)
        self.home=Path(self.temp.name)
        self.repo=self.home/'isolated_checkout'
        self.repo.mkdir()
        (self.repo/'tools/parameter_field/saved_loss_difference_v1').mkdir(parents=True)
        for name in PACKAGE_FILES:shutil.copyfile(PACKAGE/name,self.repo/'tools/parameter_field/saved_loss_difference_v1'/name)
        self.core=self.repo/'tools/parameter_field/hierarchical_probability_v1'
        self.core.mkdir(parents=True)
        for name in CORE_FILES:shutil.copyfile(CORE/name,self.core/name)
        self.scale=self.core/'scale'
        self.env=dict(os.environ,PYTHONPATH=str(self.repo),PYTHONDONTWRITEBYTECODE='1')
        r=self.python(FIXTURE_SOURCE)
        self.assertEqual(r.returncode,0,r.stderr)

    def tearDown(self):self.temp.cleanup()

    def python(self,source,*args):
        return subprocess.run([sys.executable,'-B','-c',source,*map(str,args)],cwd=self.repo,
                              env=self.env,capture_output=True,text=True,timeout=15)

    def cli(self,*args):
        return subprocess.run([sys.executable,'-B','-m','tools.parameter_field.saved_loss_difference_v1.portable_runner',*map(str,args)],
                              cwd=self.repo,env=self.env,capture_output=True,text=True,timeout=15)

    def prepare(self,name='request'):
        request=self.repo/name
        r=self.cli('prepare-production','--request',request)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertTrue((request/'portable_ready.json').is_file())
        return request

    def test_inspect_uses_actual_isolated_import(self):
        r=self.cli('inspect');self.assertEqual(r.returncode,0,r.stderr)
        value=json.loads(r.stdout)
        self.assertEqual(Path(value['core']),self.core)
        for name,entry in value['actual_imports'].items():
            self.assertEqual(Path(entry['path']),self.core/name)
            self.assertEqual({k:entry[k] for k in ('bytes','sha256')},record(self.core/name))
        self.assertIn('portable_runner.py',value['frozen_package_files'])

    def test_relocated_checkout_can_prepare_new_request(self):
        relocated=self.home/'relocated_checkout'
        self.repo.rename(relocated);self.repo=relocated
        self.core=self.repo/'tools/parameter_field/hierarchical_probability_v1';self.scale=self.core/'scale'
        self.env['PYTHONPATH']=str(self.repo)
        request=self.prepare()
        protocol=json.loads((request/'protocol.json').read_bytes())
        for name in CORE_FILES:
            self.assertEqual(protocol['sources']['core/'+name]['original'],str(self.core/name))
        self.assertEqual(json.loads((request/'portable_historical_check.json').read_bytes())['status'],'verified')

    def test_explicit_scale_directory(self):
        destination=self.repo/'external_frozen_scale';self.scale.rename(destination)
        r=self.cli('prepare-production','--request',self.repo/'request','--scale-dir',destination)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)

    def test_imported_core_tamper_rejected(self):
        request=self.prepare()
        with (self.core/'arithmetic.py').open('a') as f:f.write('\n# independent fixture mutation\n')
        r=self.cli('execute','--request',request)
        self.assertNotEqual(r.returncode,0)
        self.assertIn('imported core hash mismatch',r.stderr)
        self.assertFalse((request/'portable_started.json').exists())

    def test_frozen_core_snapshot_tamper_rejected(self):
        request=self.prepare()
        with (request/'execution_source/core/arithmetic.py').open('a') as f:f.write('\n# mutation\n')
        r=self.cli('execute','--request',request)
        self.assertNotEqual(r.returncode,0);self.assertIn('frozen core snapshot mismatch',r.stderr)
        self.assertFalse((request/'portable_started.json').exists())

    def test_historical_sample_mutation_rejected_before_prepare(self):
        data=json.loads((self.scale/'samples_input.json').read_bytes());data['rows'][0][1]=1
        write(self.scale/'samples_input.json',data)
        request=self.repo/'request';r=self.cli('prepare-production','--request',request)
        self.assertNotEqual(r.returncode,0);self.assertIn('historical file hash mismatch',r.stderr)
        self.assertFalse(request.exists())

    def test_historical_candidate_mutation_rejected(self):
        data=json.loads((self.scale/'run_0001/candidate.json').read_bytes());data['fixture']='changed'
        write(self.scale/'run_0001/candidate.json',data)
        r=self.cli('prepare-production','--request',self.repo/'request')
        self.assertNotEqual(r.returncode,0);self.assertIn('historical candidate/result hash mismatch',r.stderr)

    def test_historical_manifest_binding_rejected(self):
        data=json.loads((self.scale/'frozen_manifest.json').read_bytes());data['fixture']='changed'
        write(self.scale/'frozen_manifest.json',data)
        r=self.cli('prepare-production','--request',self.repo/'request')
        self.assertNotEqual(r.returncode,0);self.assertIn('historical manifest/result binding mismatch',r.stderr)

    def test_failure_exit_is_nonzero_and_once_marker_persists(self):
        request=self.prepare()
        r=self.cli('execute','--request',request)
        self.assertNotEqual(r.returncode,0,r.stdout+r.stderr)
        result=json.loads((request/'result.json').read_bytes())
        self.assertEqual(result['status'],'budget_or_validity_refusal')
        self.assertIn('frozen model shape',result['failure']['message'])
        self.assertTrue((request/'portable_started.json').is_file())
        first=record(request/'portable_started.json');saved=record(request/'result.json')
        again=self.cli('execute','--request',request)
        self.assertNotEqual(again.returncode,0)
        self.assertEqual(record(request/'portable_started.json'),first)
        self.assertEqual(record(request/'result.json'),saved)

    def test_ocl_exclusive_start_allows_one_concurrent_winner(self):
        request=self.repo/'empty_request';request.mkdir()
        code="from tools.parameter_field.saved_loss_difference_v1.portable_runner import exclusive_start;import sys;exclusive_start(sys.argv[1])"
        with ThreadPoolExecutor(max_workers=6) as pool:
            results=list(pool.map(lambda _:self.python(code,request),range(6)))
        self.assertEqual(sum(r.returncode==0 for r in results),1)
        self.assertEqual(sum('FileExistsError' in r.stderr for r in results),5)
        self.assertTrue((request/'portable_started.json').is_file())

    def test_status_exit_mapping(self):
        code="""from tools.parameter_field.saved_loss_difference_v1.portable_runner import completion_exit_code
import json
names=['production_saved_not_yet_verified','certified_saved_loss_decrease','certified_saved_loss_increase','exact_zero_change','inconclusive_precision','budget_or_validity_refusal','unexpected_failure','identity_failure']
print(json.dumps({n:completion_exit_code({'status':n}) for n in names}))"""
        r=self.python(code);self.assertEqual(r.returncode,0,r.stderr)
        values=json.loads(r.stdout)
        for name,value in values.items():
            self.assertEqual(value,0 if name in ('production_saved_not_yet_verified','certified_saved_loss_decrease') else 1)

    def test_prepared_request_relocation_refuses_absolute_origins(self):
        request=self.prepare()
        relocated=self.home/'moved_after_freeze';self.repo.rename(relocated);self.repo=relocated
        self.core=self.repo/'tools/parameter_field/hierarchical_probability_v1';self.scale=self.core/'scale'
        self.env['PYTHONPATH']=str(self.repo);request=self.repo/'request'
        r=self.cli('execute','--request',request)
        self.assertNotEqual(r.returncode,0)
        self.assertIn('No such file or directory',r.stderr)
        self.assertFalse((request/'portable_started.json').exists())


if __name__=='__main__':unittest.main(verbosity=2)
