#!/usr/bin/env python3
"""Protocol/control tests: no real Torch, model, autograd or optimizer call.

The accumulation case uses exact Fraction-valued mock scalar derivatives to
test unequal chunk weights in the real loop. It is not a BP benchmark.
"""
import ast
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext,redirect_stdout
import copy
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import run_bp as b
import bp_kernels as k
PROTOCOL=json.loads((HERE/'PROTOCOL.json').read_text())
GUARD=HERE.parent/'weightcode_optimization/run_candidate.py'


def meta_fixture():
    def profile(rows,scope,size):
        group=[{'storage_group':0,'storage_bytes':size},{'storage_group':0,'storage_bytes':size}]
        total=size;estimate=total+2*size+4*(803975*4)+(1<<30)
        return {'batch_rows':rows,'trainable_scope':scope,'model_parameter_bytes':803975*4,
            'saved_tensors':group,'saved_tensor_count':2,'saved_unique_storage_count':1,
            'saved_unique_storage_bytes':total,'largest_saved_storage_bytes':size,
            'engineering_envelope_bytes':estimate,'headroom_rule_passed':estimate<=6<<30,
            'meta_graph_builds':1,'numerical_forward_calls':0,'backward_calls':0,'optimizer_steps':0,
            'measured_physical_ram_claimed':False}
    value={'schema':'weightcode-scan-bp-meta-resource-precheck-v1',
        'policy':PROTOCOL['resource_policy'],'source_commit':PROTOCOL['source_commit'],
        'source_tree':PROTOCOL['source_tree'],'source_pins_sha256':b.PINS_SHA,
        'source_guard_helper_sha256':b.HELPER_SHA,'numpy':PROTOCOL['numpy'],'torch':PROTOCOL['torch'],
        'spec_sha256':'817c54f5c87ad2fa362c900eb9c8dc4b578e73fd3997ee0655858e478b72b559',
        'model_config':{'vocab_size':17,'seq_len':59,'n_out':7,'pad_id':0,'d_model':128,
                        'n_layers':4,'n_heads':4,'d_mlp':512},
        'torch_threads':4,'meta_graph_builds':3,'numerical_forward_calls':0,'backward_calls':0,
        'optimizer_steps':0,'parent_weights_loaded':False,'scan_labels_loaded':False,
        'test_outputs_accessed':False,
        'profiles':{'experience65_emb_head':profile(65,'embedding_and_head',10<<20),
                    'rulegen4065_all':profile(4065,'all',3<<30),
                    'fallback256_all':profile(256,'all',100<<20)}}
    value['decisions']={m:{'implementation':'official-fullbatch' if m==b.METHODS[0]
                          else 'global-token-mean-accum256-v1',
                          'choice_before_any_numeric_training_or_check':True} for m in b.METHODS}
    return value


def stop_fixture():
    methods={}
    for i,method in enumerate(b.METHODS):
        setting=next(x for x in PROTOCOL['methods'] if x['name']==method)
        methods[method]={'status':'failed','known_stopped':True,'no_active_method_process':True,
            'attempt_count':1,'job_id':'synthetic-protocol-job-'+str(i),'exit_code':2,
            'cpu_max':PROTOCOL['cpu_max'],'memory_max':PROTOCOL['memory_max'],
            'maximum_phase_seconds':setting['maximum_phase_seconds'],
            'stop_basis':'Synthetic protocol control only, not actual H or science evidence.',
            'raw_receipts':[{'path':method+'.json','bytes':2,'sha256':hashlib.sha256(b'{}').hexdigest()}]}
    return {'schema':'weightcode-offline-scan-reviewed-external-terminals-v2',
        'input_lock_sha256':'fixture','method_order':list(b.METHODS),'methods':methods,
        'all_method_processes_authoritatively_observed_stopped':True,'reviewed_before_any_sealed_model_forward':True}


def fit_fixture(method,complete=True):
    return {'schema':'weightcode-offline-scan-fixed-method-fit-v2','method':method,
        'input_lock_sha256':'fixture','execution_complete':complete,'all_frozen_inputs_unchanged':True,
        'failure':None if complete else {'type':'SyntheticFailure','message':'No real training'},
        'cleanup_failures':[],'within_frozen_phase_budget':True,'sealed_model_readouts':0,
        'checkpoint_records':[{'slot':i} for i in range(8 if complete else 2)],
        'checked_candidates':[{'slot':i} for i in range(8 if complete else 0)],'queries_used':8 if complete else 0}


class ExactMockCE:
    """An exact linear mock loss, not a model or autograd implementation."""
    def __init__(self):self.gradient=Fraction(0);self.denominators=[];self.chunks=[]
    class Labels:
        def __init__(self,rows):self.rows=rows
        def __getitem__(self,index):return type(self)(self.rows[index])
        def reshape(self,*unused):return self
    class Logits:
        def __init__(self,indices):self.indices=indices;self.shape=(len(indices),3,2)
        def reshape(self,*unused):return self
    class Scalar:
        def __init__(self,value,owner):self.value=value;self.owner=owner
        def __truediv__(self,denominator):
            self.owner.denominators.append(denominator)
            return type(self)(self.value/denominator,self.owner)
        def backward(self):self.owner.gradient+=self.value
        def item(self):return float(self.value)
    def model(self,indices):self.chunks.append(len(indices));return self.Logits(indices)
    def ce(self,logits,labels,*,ignore_index,reduction):
        assert ignore_index==-1 and reduction=='sum'
        value=sum((Fraction(1000 if index==256 else 1)
                   for index,row in zip(logits.indices,labels.rows) for label in row if label!=-1),Fraction(0))
        return self.Scalar(value,self)
    def modules(self):
        torch=types.ModuleType('torch');torch.__path__=[]
        nn=types.ModuleType('torch.nn');nn.__path__=[]
        functional=types.ModuleType('torch.nn.functional');functional.cross_entropy=self.ce
        torch.nn=nn;torch.no_grad=nullcontext;nn.functional=functional
        return {'torch':torch,'torch.nn':nn,'torch.nn.functional':functional}


class ProtocolTests(unittest.TestCase):
    def test_import_is_numeric_library_free(self):
        program="import sys;sys.path.insert(0,sys.argv[1]);import run_bp,bp_kernels;assert 'torch' not in sys.modules and 'numpy' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',program,str(HERE)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_unequal_chunks_use_global_token_denominator(self):
        mock=ExactMockCE();x=list(range(257));y=mock.Labels([[-1,0,1]]*256+[[-1,0,-1]])
        with patch.dict(sys.modules,mock.modules()):k.accumulated_backward(mock.model,x,y,513)
        self.assertEqual(mock.chunks,[256,1]);self.assertEqual(mock.denominators,[513,513])
        self.assertEqual(mock.gradient,Fraction(1512,513))
        self.assertNotEqual(mock.gradient,Fraction(1,2)*(1+1000))

    def test_checkpoint_loss_uses_same_global_token_denominator(self):
        mock=ExactMockCE();x=list(range(257));y=mock.Labels([[-1,0,1]]*256+[[-1,0,-1]])
        with patch.dict(sys.modules,mock.modules()):observed=k.accumulated_loss(mock.model,x,y,513)
        self.assertEqual(mock.chunks,[256,1]);self.assertEqual(mock.gradient,0)
        self.assertEqual(observed,float(Fraction(1512,513)))

    def test_optimizer_step_is_once_after_micro_loop(self):
        module=ast.parse((HERE/'bp_kernels.py').read_text())
        backward=next(x for x in module.body if isinstance(x,ast.FunctionDef) and x.name=='accumulated_backward')
        generation=next(x for x in module.body if isinstance(x,ast.FunctionDef) and x.name=='accumulated_generation')
        calls=[x for x in ast.walk(generation) if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute)
               and isinstance(x.func.value,ast.Name) and x.func.value.id=='optimizer' and x.func.attr=='step']
        self.assertEqual(len(calls),1)
        self.assertFalse(any(isinstance(x,ast.Attribute) and x.attr=='step' for x in ast.walk(backward)))
        step_loop=next(x for x in ast.walk(generation) if isinstance(x,ast.For)
                       and isinstance(x.target,ast.Name) and x.target.id=='step')
        direct=[x.value for x in step_loop.body if isinstance(x,ast.Expr)]
        self.assertIn(calls[0],direct)

    def test_meta_choice_uses_unique_storage_and_fixed_headroom(self):
        value=meta_fixture();b.validate_meta(value,PROTOCOL)
        self.assertEqual(value['decisions'][b.METHODS[0]]['implementation'],'official-fullbatch')
        self.assertEqual(value['decisions'][b.METHODS[1]]['implementation'],'global-token-mean-accum256-v1')

    def test_meta_wrong_branch_is_rejected(self):
        value=meta_fixture();value['decisions'][b.METHODS[1]]['implementation']='official-fullbatch'
        with self.assertRaisesRegex(ValueError,'decision'):b.validate_meta(value,PROTOCOL)

    def test_meta_shared_storage_inconsistent_extent_is_rejected(self):
        value=meta_fixture();value['profiles']['rulegen4065_all']['saved_tensors'][1]['storage_bytes']+=4
        with self.assertRaisesRegex(ValueError,'shared storage'):b.validate_meta(value,PROTOCOL)

    def test_meta_numeric_probe_cannot_authorize_branch(self):
        value=meta_fixture();value['profiles']['fallback256_all']['backward_calls']=1
        with self.assertRaisesRegex(ValueError,'No numeric work'):b.validate_meta(value,PROTOCOL)

    def test_fixed_grid_is_original_official_grid(self):
        raw=(HERE.parent/'weightcode-source/weightcode/baselines/fit/grad.py').read_text()
        nodes=ast.parse(raw).body;found={}
        for node in nodes:
            if isinstance(node,ast.Assign):names=[x.id for x in node.targets if isinstance(x,ast.Name)]
            elif isinstance(node,ast.AnnAssign) and isinstance(node.target,ast.Name):names=[node.target.id]
            else:continue
            for name in names:
                if name in ('LEARNING_RATES','STEP_CHECKPOINTS'):found[name]=ast.literal_eval(node.value)
        self.assertEqual(list(found['LEARNING_RATES']),PROTOCOL['learning_rates'])
        self.assertEqual(list(found['STEP_CHECKPOINTS']),PROTOCOL['checkpoints'])

    def test_original_joint_rule_and_strict_filter_keep_base_tie(self):
        raw=(HERE.parent/'weightcode-source/weightcode/evalkit/metrics.py').read_text()
        nodes=ast.parse(raw).body;chosen=[]
        for node in nodes:
            if isinstance(node,(ast.ClassDef,ast.FunctionDef)) and node.name in ('Candidate','choose_final'):chosen.append(node)
            if isinstance(node,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='BASE_CANDIDATE' for x in node.targets):chosen.append(node)
            if isinstance(node,ast.AnnAssign) and isinstance(node.target,ast.Name) and node.target.id=='BASE_CANDIDATE':chosen.append(node)
        namespace={};exec('from dataclasses import dataclass\nfrom typing import Sequence',namespace)
        exec(compile(ast.Module(body=chosen,type_ignores=[]),'exact_official_selection_rule','exec'),namespace)
        C=namespace['Candidate'];choose=namespace['choose_final']
        log=[{'candidate':C('q0',10,20,0),'broken_old':1},
             {'candidate':C('q1',9,10,1),'broken_old':0},
             {'candidate':C('q2',9,10,2),'broken_old':0}]
        self.assertEqual(choose([x['candidate'] for x in log]).patch_id,'q0')
        self.assertEqual(choose([x['candidate'] for x in log if x['broken_old']==0]).patch_id,'q1')
        self.assertIsNone(choose([C('zero',0,1,0)]).patch_id)

    def test_phase_fence_allows_one_claim_and_retains_it(self):
        guard=b.load_guard(GUARD)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            def claim(i):
                try:return b.once_reserve(guard,root,'FIT.once.json',{'slot':i})
                except FileExistsError:return None
            with ThreadPoolExecutor(max_workers=2) as executor:results=list(executor.map(claim,(1,2)))
            winners=[x for x in results if x is not None];self.assertEqual(len(winners),1)
            self.assertEqual(hashlib.sha256((root/'FIT.once.json').read_bytes()).hexdigest(),winners[0]['sha256'])
            with self.assertRaises(FileExistsError):b.once_reserve(guard,root,'FIT.once.json',{'new_attempt':True})

    def test_post_success_input_failure_clears_completion(self):
        record={'execution_complete':True,'cleanup_failures':[]}
        with patch.object(b,'checked_inputs',side_effect=ValueError('deliberate source mismatch')):
            b.post_guard(record,Path('/unused'),'unused')
        self.assertFalse(record['execution_complete']);self.assertFalse(record['all_frozen_inputs_unchanged'])
        self.assertEqual(record['cleanup_failures'][0]['step'],'input_integrity')

    def test_wrong_physical_resource_contract_refused(self):
        guard=types.SimpleNamespace(cgroup_snapshot=lambda:{'cpu.max':'200000 100000','memory.max':'8589934592'})
        with self.assertRaisesRegex(ValueError,'four-CPU'):b.resources(guard,PROTOCOL)

    def test_fit_default_is_zero_call_preflight(self):
        args=types.SimpleNamespace(root=Path('/unused'),expected_lock_sha256='unused',method=b.METHODS[0],execute=False)
        with patch.object(b,'checked_inputs',return_value=(None,{},PROTOCOL,meta_fixture())),\
             patch.object(b,'import_official',side_effect=AssertionError('numeric import forbidden')),redirect_stdout(io.StringIO()):
            self.assertEqual(b.fit(args),0)

    def test_missing_terminal_freeze_blocks_readout_before_any_numeric_import(self):
        guard=b.load_guard(GUARD)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);d=root/'fits'/b.METHODS[0];d.mkdir(parents=True)
            (d/'FIT_RESULT.json').write_text(json.dumps({'schema':'weightcode-offline-scan-fixed-method-fit-v1',
                'method':b.METHODS[0],'input_lock_sha256':'fixture','execution_complete':False}))
            args=types.SimpleNamespace(root=root,expected_lock_sha256='fixture',execute=True,
                                       expected_terminal_manifest_sha256='0'*64)
            with patch.object(b,'checked_inputs',return_value=(guard,{},PROTOCOL,meta_fixture())),\
                 patch.object(b,'import_official',side_effect=AssertionError('numeric import forbidden')):
                with self.assertRaises(FileNotFoundError):b.readout(args)
            self.assertFalse((root/'SEALED_READOUT.once.json').exists())

    def test_unknown_external_stop_is_not_terminal(self):
        stops=stop_fixture();stops['methods'][b.METHODS[1]]['status']='unknown'
        with self.assertRaisesRegex(ValueError,'Unknown/running'):b.validate_stops(stops,PROTOCOL,'fixture')

    def test_failed_method_cannot_select_saved_partial_grid(self):
        method=b.METHODS[0];stop=stop_fixture()['methods'][method]
        result=b.classify_terminal(fit_fixture(method,False),stop,method,'fixture')
        self.assertEqual(result['state'],'failed');self.assertFalse(result['sealed_eligible'])
        self.assertFalse(result['partial_grid_selected'])

    def test_claimed_success_with_partial_grid_is_rejected(self):
        method=b.METHODS[0];stop=stop_fixture()['methods'][method];stop.update(status='succeeded',exit_code=0)
        fit=fit_fixture(method);fit['checkpoint_records']=fit['checkpoint_records'][:2]
        with self.assertRaisesRegex(ValueError,'eight-candidate'):b.classify_terminal(fit,stop,method,'fixture')

    def test_failed_method_input_integrity_blocks_all(self):
        method=b.METHODS[1];fit=fit_fixture(method,False);fit['all_frozen_inputs_unchanged']=False
        with self.assertRaisesRegex(ValueError,'Shared input-integrity'):
            b.classify_terminal(fit,stop_fixture()['methods'][method],method,'fixture')

    def test_timeout_missing_graceful_record_is_failed_not_success(self):
        method=b.METHODS[2];stop=stop_fixture()['methods'][method];stop.update(status='timed_out',exit_code=None)
        result=b.classify_terminal(None,stop,method,'fixture')
        self.assertEqual(result['state'],'failed');self.assertFalse(result['sealed_eligible'])

    def terminal_fixture(self,folder,one_success):
        guard=b.load_guard(GUARD);parent=Path(folder).resolve();root=parent/'prepared';root.mkdir()
        external=parent/'external';external.mkdir();stops=stop_fixture()
        for method in b.METHODS:(external/(method+'.json')).write_bytes(b'{}')
        if one_success:
            method=b.METHODS[0];stops['methods'][method].update(status='succeeded',exit_code=0)
            out=root/'fits'/method;out.mkdir(parents=True)
            choice={'no_sealed_outputs_read':True,'strict_filter':'broken_old == 0','method':method}
            guard.write_json(out/'SELECTION.json',choice)
            fit=fit_fixture(method)
            fit['selection']=choice;fit['selection_file_sha256']=hashlib.sha256((out/'SELECTION.json').read_bytes()).hexdigest()
            fit['output_files_before_final_result']=b.inventory(guard,out,('checkpoints','patches'),('SELECTION.json',))
            fit['reservation']=b.once_reserve(guard,root,'FIT_'+method+'.once.json',{'input_lock_sha256':'fixture','method':method})
            guard.write_json(out/'FIT_RESULT.json',fit)
        path=external/'STOPS.json';path.write_text(json.dumps(stops))
        args=types.SimpleNamespace(root=root,expected_lock_sha256='fixture',stops=path,
                                  expected_stops_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        with patch.object(b,'checked_inputs',return_value=(guard,{},PROTOCOL,meta_fixture())),redirect_stdout(io.StringIO()):
            self.assertEqual(b.freeze_terminals(args),0)
        identity=hashlib.sha256((root/'TERMINAL_MANIFEST.json').read_bytes()).hexdigest()
        return guard,root,identity

    def test_all_failed_freezes_zero_call_summary_without_sealed_marker(self):
        with tempfile.TemporaryDirectory() as folder:
            guard,root,identity=self.terminal_fixture(folder,False)
            args=types.SimpleNamespace(root=root,expected_lock_sha256='fixture',execute=True,
                expected_terminal_manifest_sha256=identity)
            with patch.object(b,'checked_inputs',return_value=(guard,{},PROTOCOL,meta_fixture())),\
                 patch.object(b,'import_official',side_effect=AssertionError('numeric import forbidden')),redirect_stdout(io.StringIO()):
                self.assertEqual(b.readout(args),0)
                with self.assertRaisesRegex(ValueError,'No fitting after'):
                    b.fit(types.SimpleNamespace(root=root,expected_lock_sha256='fixture',execute=True,method=b.METHODS[0]))
            value=json.loads((root/'ALL_METHODS_FAILED_ZERO_CALL.json').read_text())
            self.assertFalse(value['usable_bp_result']);self.assertFalse(value['execution_complete'])
            self.assertEqual(value['sealed_readout_calls'],0);self.assertFalse((root/'SEALED_READOUT.once.json').exists())

    def test_one_complete_two_failed_remain_evaluable_and_failed_writes_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            guard,root,identity=self.terminal_fixture(folder,True)
            terminal,methods,pins=b.load_terminals(guard,root,'fixture',identity,PROTOCOL)
            self.assertEqual(list(methods),[b.METHODS[0]])
            self.assertEqual(terminal['failed_methods'],list(b.METHODS[1:]))
            args=types.SimpleNamespace(root=root,expected_lock_sha256='fixture',execute=False,
                expected_terminal_manifest_sha256=identity)
            with patch.object(b,'checked_inputs',return_value=(guard,{},PROTOCOL,meta_fixture())),\
                 patch.object(b,'import_official',side_effect=AssertionError('numeric import forbidden')),redirect_stdout(io.StringIO()):
                self.assertEqual(b.readout(args),0)
            changed=root/'fits'/b.METHODS[1];changed.mkdir();(changed/'late-write.txt').write_text('changed after observed stop')
            with self.assertRaisesRegex(ValueError,'evidence unchanged'):
                b.load_terminals(guard,root,'fixture',identity,PROTOCOL)


    def test_post_freeze_method_reservation_mutation_blocks_readout(self):
        with tempfile.TemporaryDirectory() as folder:
            guard,root,identity=self.terminal_fixture(folder,True)
            marker=root/('FIT_'+b.METHODS[0]+'.once.json')
            marker.write_text(marker.read_text()+' ')
            with self.assertRaisesRegex(ValueError,'reservation remains unchanged'):
                b.load_terminals(guard,root,'fixture',identity,PROTOCOL)


if __name__=='__main__':unittest.main(verbosity=2)
