"""Source/serialization controls only. No provider, Torch or real model input.

The two original Runtime244 files and integrated DRAFT science protocol must be
supplied as local, hash-checked source. A successful manufactured record is not
an authenticated provider observation. No previous process test is rerun.
"""
import ast
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import controller as K
import controller_io as C
import job_code as J
import phase_receipts as P

ROOT=Path(__file__).resolve().parent
RUNTIME=Path(os.environ.get('SCALENET_CONTROLLER_RUNTIME_REFERENCE',ROOT/'reference'))
SCIENCE=Path(os.environ.get('SCALENET_CONTROLLER_SCIENCE_ROOT',ROOT.parents[1]/'root/scalenet_owned'))


def original_function(filename,name,expected):
    raw=C.read(RUNTIME/filename,expected,2<<20)
    node=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name==name)
    namespace=dict(json=json)
    exec(compile(ast.Module(body=[node],type_ignores=[]),filename,'exec'),namespace)
    return namespace[name]


def fixture(root):
    source=C.new_dir(root/'fixture_source')
    files={n:C.save_bytes(source/n,b'"""Manufactured source; never executed."""\n')
           for n in ('entry.py','gpu_supervisor.py','parent_admission.py')}
    protocol=dict(status='DRAFT',source_files=files,science_profile=dict(python_executable=C.pin(b'fixture Python')))
    raw=C.canonical(protocol)
    bundle=J.source_bundle(source,raw,root/'SOURCE.zip')
    model=root/'fixture_source.txt'; parent=root/'fixture_parent.bin'
    C.save_bytes(model,b'fixture model text');C.save_bytes(parent,b'not a checkpoint')
    plan=dict(science=dict(protocol_sha256=C.pin(raw)['sha256'],source_closure_sha256=C.pin(C.canonical(files))['sha256']),
        runtime=dict(supervisor_source_sha256=files['gpu_supervisor.py']['sha256']),
        original_model_source=dict(path=str(model),pin=C.pin(model.read_bytes())),
        checkpoints={'full':dict(path=str(parent),pin=C.pin(parent.read_bytes()))},job_keys={'A/full':'fixture-A-full'})
    return J.assemble('A','full',plan,protocol,bundle,root/'submitted'),bundle


class SourceControls(unittest.TestCase):
    def test_actual_source_admission_reaches_complete_manifest_gate(self):
        # These FROZEN/smoke values are a manufactured source-control fixture,
        # not a real execution plan or evidence of provider authentication.
        protocol=C.strict_json(C.read(SCIENCE/'PROTOCOL.json',cap=1<<20))
        runtime=dict(profile_sha256='0'*64,runner_source_sha256=K.RUNNER,
            adapter_source_sha256=K.ADAPTER,
            supervisor_source_sha256=protocol['source_files']['gpu_supervisor.py']['sha256'])
        installed=[dict(path=str(RUNTIME/n),pin=C.pin((RUNTIME/n).read_bytes())) for n in
            ('hepta_colab.py','remote_runner.py','whole_inputs.py','account_launcher.py')]
        protocol.update(status='FROZEN',all_source_and_control_readback_complete=True,
            science_profile={'manufactured_no_GPU_observation':True},
            external_runtime_qualification=dict(actual_smokes_completed=True,
                owner_runtime_contract=runtime,owned_supervisor_source_sha256=runtime['supervisor_source_sha256'],
                whole_input_smoke_sha256='1'*64,gpu_environment_smoke_sha256='2'*64,
                runtime_source_manifest_sha256=C.pin(C.canonical(installed))['sha256']))
        raw=C.canonical(protocol)
        plan=dict(schema='hepta-scalenet-private-controller-plan-v1',status='FROZEN',runtime=runtime,
            science_root=str(SCIENCE),controller_sources={n:C.pin((ROOT/n).read_bytes()) for n in
                ('controller.py','controller_io.py','job_code.py','phase_receipts.py')},
            account=dict(installed_sources=installed),
            science=dict(protocol_sha256=C.pin(raw)['sha256'],
                source_closure_sha256=C.pin(C.canonical(protocol['source_files']))['sha256'],
                science_profile_sha256=C.pin(C.canonical(protocol['science_profile']))['sha256']),
            job_keys={k:'manufactured-'+k.replace('/','-') for k in K.ORDER})
        names=('controller_io','parent_admission','gpu_supervisor','owned_io','selection','phase_receipts','job_code')
        with mock.patch.dict(sys.modules),mock.patch('subprocess.run',side_effect=AssertionError('no provider')):
            for name in names: sys.modules.pop(name,None)
            actual,_,helpers,_,_=K.admit_sources(plan,raw)
            self.assertEqual(actual,protocol)
            self.assertEqual(set(helpers),{'parent_admission','gpu_supervisor','owned_io','selection'})
            self.assertEqual(helpers['parent_admission'].__file__,str(SCIENCE/'parent_admission.py'))

    def test_current_draft_rejects_before_helper_or_provider(self):
        raw=C.read(SCIENCE/'PROTOCOL.json',cap=1<<20)
        self.assertEqual(json.loads(raw)['status'],'DRAFT')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            plan=C.canonical(dict(schema='hepta-scalenet-private-controller-plan-v1',status='FROZEN',
                protocol=dict(path=str(SCIENCE/'PROTOCOL.json'),pin=C.pin(raw))))
            path=root/'PLAN.json';path.write_bytes(plan)
            error=io.StringIO()
            with mock.patch.object(K,'load_verified',side_effect=AssertionError('no helper')), \
                    mock.patch('subprocess.run',side_effect=AssertionError('no provider')), \
                    contextlib.redirect_stderr(error):
                code=K.main([str(path),str(len(plan)),C.pin(plan)['sha256'],str(root/'output')])
            self.assertEqual(code,1)
            record=json.loads(error.getvalue())
            self.assertEqual(record['status'],'STOPPED')
            self.assertGreaterEqual(record['controller_self_cpu_prefix'],0)
            self.assertFalse(record['remote_cost_complete'])
            self.assertFalse((root/'output').exists())

    def test_actual_bootstrap_preserves_config_and_B_flag(self):
        class InterceptExec(Exception): pass
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);job,bundle=fixture(root)
            work=C.new_dir(root/'work');inputs=C.new_dir(work/'inputs')
            shutil.copyfile(bundle['path'],inputs/'SCIENCE_SOURCE.zip')
            previous=Path.cwd(); output=io.StringIO()
            try:
                os.chdir(work)
                with mock.patch.dict(os.environ,{},clear=False), \
                        mock.patch('os.execv',side_effect=InterceptExec) as execute, \
                        contextlib.redirect_stdout(output):
                    with self.assertRaises(InterceptExec):
                        exec(compile(job['code'],'manufactured-bootstrap','exec'),{})
                argv=execute.call_args.args[1]
                self.assertEqual(argv[:4],[sys.executable,'-B','-u','source/gpu_supervisor.py'])
                self.assertEqual(argv[4], 'OWNER_REQUEST.json')
                request=C.strict_json((work/'OWNER_REQUEST.json').read_bytes())
                config=(work/'CONFIG.json').read_bytes()
                self.assertEqual(request['config']['pin'],C.pin(config))
                self.assertEqual(request['entry']['pin'],C.pin((work/'source/entry.py').read_bytes()))
                self.assertEqual(request['limits']['provider_wall_seconds'],3600)
                self.assertEqual(json.loads(output.getvalue())['model_calls'],0)
            finally:
                os.chdir(previous)

    def test_runtime244_actual_payload_validator(self):
        validate=original_function('remote_runner.py','_hepta_validate_resources',
            dict(bytes=16121,sha256=K.RUNNER))
        canonical=original_function('hepta_colab.py','canonical',dict(bytes=51625,sha256=K.ADAPTER))
        with tempfile.TemporaryDirectory() as temporary:
            job,_=fixture(Path(temporary))
            self.assertEqual(len(job['inputs']),3)
            self.assertEqual(len(job['artifacts']),6)
            self.assertNotIn('INPUT_RECEIPT.json',job['artifacts'])
            request=dict(profile_hash='0'*64,code=job['code'],artifacts=sorted(job['artifacts']+['INPUT_RECEIPT.json']),
                wall_seconds=3600,runner_sha256=K.RUNNER,adapter_schema=2,inputs=job['inputs'])
            self.assertEqual(P.official_canonical(request),canonical(request))
            payload=dict(request,payload_sha256=C.pin(canonical(request))['sha256'],
                inputs_sha256=C.pin(canonical(job['inputs']))['sha256'],max_artifact_bytes=128<<20,max_output_bytes=8<<20)
            validate(payload)
            broken=copy.deepcopy(payload);broken['inputs'][0]['sha256']='f'*64
            with self.assertRaisesRegex(ValueError,'input_manifest_identity'):
                validate(broken)

    def test_exact_manifest_encoding_and_outer_failure(self):
        canonical=original_function('hepta_colab.py','canonical',dict(bytes=51625,sha256=K.ADAPTER))
        identity=dict(job_id='manufactured',payload_sha256='a'*64,endpoint='fixture-\u03b1',kernel_id='k',session_id='s')
        entries={n:dict(remote_path='fixture/'+n,size=0,sha256=C.pin(b'')['sha256']) for n in P.ALL}
        raw=canonical(dict(identity,entries=entries,errors=[]))
        cloud=dict(identity,state='succeeded',exit_code=0,cloud_execution_stopped=True,cloud_process_group_alive=False,
            artifact_manifest_size=len(raw),artifact_manifest_sha256=C.pin(raw)['sha256'])
        status=dict(identity,state='succeeded',code_sha256='b'*64,submit_attempts=1,local_only_cancel=False,
            cloud_receipt=cloud,cloud_execution_stopped=True,cloud_observation='fresh',refresh_error=None,artifacts=entries)
        self.assertEqual(P.manifest_bytes(status),raw)
        P.successful_status(status,dict(identity,code_sha256='b'*64))
        changed=copy.deepcopy(status);changed['cloud_receipt']['exit_code']=1
        with self.assertRaisesRegex(ValueError,'terminal'):
            P.successful_status(changed,dict(identity,code_sha256='b'*64))
        changed=copy.deepcopy(status);changed['cloud_receipt']['artifact_manifest_size']+=1
        with self.assertRaisesRegex(ValueError,'canonical artifact manifest'):
            P.manifest_bytes(changed)


if __name__=='__main__':
    unittest.main(verbosity=2)
