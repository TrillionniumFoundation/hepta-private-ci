"""Compiler-only revision checks; never load a library or execute a model."""
import resource
import time

START_WALL=time.perf_counter()
START_CPU=time.process_time()
START_CHILD=resource.getrusage(resource.RUSAGE_CHILDREN)

import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

HERE=Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ast_sha(node):
    return hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest()


def identities():
    preserved=HERE/'validation_v1_sources'
    identity=json.loads((preserved/'IDENTITY.json').read_text())
    protocol=json.loads((HERE/'COMPILER_RECEIPT_REVISION_PROTOCOL.json').read_text())
    for role,entry in identity['source_roles'].items():
        assert sha(HERE/entry['preserved_file'])==entry['sha256'],role
        if role!='fused_bridge.py':assert sha(HERE/role)==entry['sha256'],role
    assert sha(HERE/'RESULTS.json')==identity['original_result_sha256']
    assert sha(preserved/'IDENTITY.json')==protocol['preserved_identity_sha256']
    assert sha(HERE/'fused_bridge.py')==protocol['revision_source_sha256']['fused_bridge.py']
    old_text=(preserved/'fused_bridge.py').read_text()
    new_text=(HERE/'fused_bridge.py').read_text()
    old=ast.parse(old_text);new=ast.parse(new_text)
    old_compile=next(n for n in old.body if isinstance(n,ast.FunctionDef) and n.name=='compile_library')
    new_compile=next(n for n in new.body if isinstance(n,ast.FunctionDef) and n.name=='compile_library')
    old_other=ast.Module(body=[n for n in old.body if n is not old_compile],type_ignores=[])
    new_other=ast.Module(body=[n for n in new.body if n is not new_compile],type_ignores=[])
    assert ast_sha(old_other)==ast_sha(new_other)
    old_methods={};new_methods={}
    for text,tree,mapping in ((old_text,old,old_methods),(new_text,new,new_methods)):
        for node in tree.body:
            if isinstance(node,ast.FunctionDef) and node.name!='compile_library':
                mapping[node.name]={'ast_sha256':ast_sha(node),
                    'source_sha256':hashlib.sha256(ast.get_source_segment(text,node).encode()).hexdigest()}
            if isinstance(node,ast.ClassDef):
                for method in node.body:
                    if isinstance(method,ast.FunctionDef):
                        mapping[node.name+'.'+method.name]={'ast_sha256':ast_sha(method),
                            'source_sha256':hashlib.sha256(ast.get_source_segment(text,method).encode()).hexdigest()}
    assert old_methods==new_methods
    command_identity={}
    for name in ('flags','command'):
        nodes=[]
        for function in (old_compile,new_compile):
            nodes.append(next(n for n in function.body if isinstance(n,ast.Assign)
                and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)))
        assert ast_sha(nodes[0])==ast_sha(nodes[1])
        command_identity[name+'_assignment_ast_sha256']=ast_sha(nodes[0])
    original_protocol=json.loads((HERE/'PROTOCOL.json').read_text())
    included=HERE.parent/'population_acceleration/kernels.c'
    assert sha(included)==original_protocol['reference']['three_helper_kernels.c']
    return {'all_noncompiler_ast_sha256':ast_sha(old_other),'unchanged_functions':old_methods,
        'compiler_function_old_ast_sha256':ast_sha(old_compile),
        'compiler_function_new_ast_sha256':ast_sha(new_compile),
        'command_identity':command_identity,
        'unchanged_C_sha256':{'step_kernels.c':sha(HERE/'step_kernels.c'),
            '../population_acceleration/kernels.c':sha(included)},
        'preserved_identity_sha256':sha(preserved/'IDENTITY.json'),
        'original_results_sha256':sha(HERE/'RESULTS.json')}


def simulated_failure(bridge,work,kind):
    target=work/kind/'fused.so'
    partial=b'SYNTHETIC PARTIAL OUTPUT; NOT A NATIVE LIBRARY\n'
    compile_out=b'synthetic compile output\n';compile_err=b'synthetic compile diagnostic\n'
    version_out=b'synthetic version output\n';version_err=b'synthetic version diagnostic\n'
    expected=None
    if kind=='compile_timeout':
        expected=subprocess.TimeoutExpired(['synthetic-cc'],60,output=compile_out,stderr=compile_err)
    elif kind=='version_nonzero':
        expected=subprocess.CalledProcessError(23,['synthetic-cc','--version'],output=version_out,stderr=version_err)
    elif kind=='version_timeout':
        expected=subprocess.TimeoutExpired(['synthetic-cc','--version'],15,output=version_out,stderr=version_err)

    def fake_run(command,**kwargs):
        if '--version' in command:
            assert kwargs['timeout']==15 and kwargs['check'] is True
            if kind in ('version_nonzero','version_timeout'):raise expected
            return subprocess.CompletedProcess(command,0,'synthetic cc 1.0\n','')
        assert kwargs['timeout']==60 and kwargs['check'] is False
        Path(command[-1]).write_bytes(partial)
        if kind=='compile_timeout':raise expected
        return subprocess.CompletedProcess(command,19 if kind=='compile_nonzero' else 0,
            compile_out.decode(),compile_err.decode())

    observed=None
    with patch.object(bridge.subprocess,'run',side_effect=fake_run) as runner:
        try:bridge.compile_library(target)
        except BaseException as exc:observed=exc
        calls=runner.call_count
    assert observed is not None
    if expected is not None:assert observed is expected
    else:assert isinstance(observed,RuntimeError)
    record=json.loads((target.parent/'COMPILATION.json').read_text())
    expected_phase=('compile' if kind=='compile_timeout' else
        'compile_exit' if kind=='compile_nonzero' else 'compiler_version')
    assert record['success'] is False and record['failure_phase']==expected_phase
    assert record['exception_type']==type(observed).__name__
    assert record['returncode']==(None if kind=='compile_timeout' else 19 if kind=='compile_nonzero' else 0)
    assert 'library_sha256' not in record and 'library_bytes' not in record
    assert target.read_bytes()==partial
    assert record['native_output_sha256']==hashlib.sha256(partial).hexdigest()
    streams={'compiler_stdout.txt':compile_out,'compiler_stderr.txt':compile_err,
        'compiler_version_stdout.txt':(b'' if kind=='compile_timeout' else
            b'synthetic cc 1.0\n' if kind=='compile_nonzero' else version_out),
        'compiler_version_stderr.txt':b'' if kind in ('compile_timeout','compile_nonzero') else version_err}
    for name,data in streams.items():
        assert (target.parent/name).read_bytes()==data
        assert record['stream_sha256'][name]==hashlib.sha256(data).hexdigest()
    for name in ('parent_compile_cpu','compile_wall','compiler_child_cpu',
                 'parent_compiler_version_cpu','compiler_version_wall','compiler_version_child_cpu'):
        assert 0.0<=record[name]<60.0
    assert calls==(1 if kind=='compile_timeout' else 2)
    return {'passed':True,'simulated_subprocess_calls':calls,
        'original_exception_propagated':True,'receipt':record,
        'receipt_sha256':sha(target.parent/'COMPILATION.json')}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError('New revision receipt required.')
    args.work.mkdir(parents=True,exist_ok=False)
    report={'scope':'Compiler-only targeted checks, no model execution or replacement of original numerical measurements.',
        'source_sha256':{name:sha(HERE/name) for name in
            ('fused_bridge.py','verify_compiler_receipts.py','COMPILER_RECEIPT_REVISION_PROTOCOL.json')},
        'identity':identities()}
    spec=importlib.util.spec_from_file_location('fullstep_compiler_receipts_only',HERE/'fused_bridge.py')
    bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
    with patch.object(bridge.ctypes,'CDLL',side_effect=AssertionError('No native load permitted.')) as native_load:
        report['synthetic_failures']={kind:simulated_failure(bridge,args.work,kind) for kind in
            ('compile_timeout','compile_nonzero','version_nonzero','version_timeout')}
        report['single_actual_compile']=bridge.compile_library(args.work/'actual_fresh_compile'/'fused.so')
        expected=json.loads((HERE/'COMPILER_RECEIPT_REVISION_PROTOCOL.json').read_text())['optional_actual_compile']
        assert report['single_actual_compile']['success'] is True
        assert report['single_actual_compile']['library_sha256']==expected['expected_original_library_sha256']
        report['same_binary_as_first_successful_compile']=True
        report['native_load_calls']=native_load.call_count
        assert native_load.call_count==0
    assert report['identity']==identities()
    final_child=resource.getrusage(resource.RUSAGE_CHILDREN)
    child=final_child.ru_utime+final_child.ru_stime-START_CHILD.ru_utime-START_CHILD.ru_stime
    parent=time.process_time()-START_CPU
    report['full_utility_clock']={'scope':'From early script clocks through imports, identity checks, simulations and one actual compile/version query; final JSON serialization and interpreter startup are excluded.',
        'parent_cpu':parent,'child_cpu':child,'total_cpu':parent+child,'wall':time.perf_counter()-START_WALL}
    report['actual_compile_count']=1;report['model_calls']=0;report['all_checks_passed']=True
    args.output.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'all_checks_passed':True,'output_sha256':sha(args.output),
        'same_binary':report['same_binary_as_first_successful_compile'],'clock':report['full_utility_clock']}))


if __name__=='__main__':main()
