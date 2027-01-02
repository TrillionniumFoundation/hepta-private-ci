"""Exactly one native Pythia 24-forward validation, no head mutation or fitting."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import resource
import sys
import time
import traceback
import numpy as np
import data_model_r17 as adapter
from fixed_cell import FixedCell, sha
from recording import Recorder, write_json
from sequence_driver import drive, matching_prefix


ROOT = Path(__file__).resolve().parent


def check_frozen():
    manifest = json.loads((ROOT/'FROZEN_AR.json').read_text())
    for item in manifest['files']:
        path = ROOT/item['file']
        if (path.is_symlink() or not path.is_file() or path.stat().st_size != item['bytes']
                or sha(path) != item['sha256']):
            raise ValueError('frozen source/input changed: '+item['file'])
    for module in (adapter,sys.modules[FixedCell.__module__],sys.modules[Recorder.__module__],sys.modules[drive.__module__]):
        if Path(module.__file__).resolve().parent != ROOT:
            raise ValueError('actual imported source outside frozen bundle')
    return sha(ROOT/'FROZEN_AR.json')


def run(model_directory, output):
    started, cpu_started = time.perf_counter(), time.process_time()
    output = Path(output)
    output.mkdir(parents=True,exist_ok=False)
    report = {'schema':'hepta.pythia-fixed-cell-autoregressive.result.v1','status':'admission_started',
              'phases':{},'completed_rows':0,'scope':'one fixed requested sequence, 24 full-model calls, no training'}
    native = None
    def event(record):
        with (output/'events.jsonl').open('a') as stream:
            stream.write(json.dumps(record,sort_keys=True,allow_nan=False)+'\n')
    try:
        frozen = check_frozen()
        protocol = json.loads((ROOT/'PROTOCOL.json').read_text())
        provenance = json.loads((ROOT/'COMPACT_PROVENANCE.json').read_text())
        if (provenance['head_result_sha256'] != 'efc7283fabdb0ab121cf1328c1a4c0c0f7a1f6a7ec790244d3f165b88406cd82'
                or provenance['saved_f32_manifest_sha256'] != '6d5a7f1a2424390b0b002c9902c82815d6d3c0132706facb09d0f1561cb733e8'):
            raise ValueError('actual fixed first candidate provenance')
        cell = FixedCell(ROOT/'input/saved_f32',provenance)
        compact = ROOT/provenance['compact']['file']
        if sha(compact) != provenance['compact']['sha256']:
            raise ValueError('compact original observations identity')
        with np.load(compact,allow_pickle=False) as data:
            prompt,solution,old_hidden = data['prompt'].copy(),data['solution'].copy(),data['target_hidden'].copy()
        if solution.tolist() != protocol['data']['solution'] or old_hidden.shape != (8,128):
            raise ValueError('fixed target data contract')
        if sha(Path(adapter.__file__)) != protocol['adapter']['sha256']:
            raise ValueError('original R17 adapter identity')
        identities = {name:adapter.checked_file(Path(model_directory)/name,pin,protocol['model']['maximum_file_bytes'])
                      for name,pin in protocol['model']['files'].items()}
        lock = json.loads((ROOT/'SETUP_LOCK.json').read_text())
        versions = {name:importlib.metadata.version(name) for name in lock['runtime_versions']}
        if versions != lock['runtime_versions'] or list(sys.version_info[:2]) != lock['python_major_minor']:
            raise ValueError('runtime differs from explicit pre-forward package lock')
        bound = {'frozen_ar_sha256':frozen,'protocol_sha256':sha(ROOT/'PROTOCOL.json'),
                 'compact_provenance_sha256':sha(ROOT/'COMPACT_PROVENANCE.json'),
                 'model_files':identities,'runtime_versions':versions,'python':sys.version,
                 'setup_lock_sha256':sha(ROOT/'SETUP_LOCK.json')}
        write_json(output/'BOUND_INPUTS.json',bound)
        with (output/'AR_SCIENCE_STARTED.json').open('x') as stream:
            json.dump({'bound_inputs_sha256':sha(output/'BOUND_INPUTS.json'),'candidate_count':1,
                       'planned_forward_calls':24},stream,sort_keys=True)
        adapter_protocol = {'model':protocol['model'],'runtime':{'cpu_threads':2,'interop_threads':1}}
        load_start = time.perf_counter()
        native = adapter.FrozenNativeModel(model_directory,adapter_protocol,event)
        report.update(status='running',input_binding=bound,model_load_seconds=time.perf_counter()-load_start,
                      full_state_before=native.before,backbone_before=native.backbone_before)
        for phase in ('teacher_forced','parent_greedy','candidate_greedy'):
            (output/phase).mkdir()
            report['phases'][phase] = {'rows':[]}
        def call(phase,step,prefix,apply_residual):
            if time.perf_counter()-started > protocol['runtime']['max_wall_seconds']:
                raise TimeoutError('predeclared wall budget before next forward')
            parent,hidden,parent_choice,receipt = native._native_call(prefix,phase,step,phase)
            candidate = parent.copy()
            residual_cost = {'kernel_wall_seconds':0.0,'residual_matmul_wall_seconds':0.0}
            add_wall = 0.0
            if apply_residual:
                delta,residual_cost = cell.evaluate(hidden[None,:])
                add_start = time.perf_counter()
                candidate[cell.columns] += delta[0]
                add_wall = time.perf_counter()-add_start
            if candidate.dtype != np.dtype('<f4') or not np.isfinite(candidate).all():
                raise ValueError('finite actual F32 endpoint')
            return {'chosen_token':int(np.argmax(candidate)),'parent_choice':parent_choice,
                    'parent':parent,'candidate':candidate,'hidden':hidden,'receipt':receipt,
                    'residual_cost':residual_cost,'addition_wall_seconds':add_wall}
        sequences = drive(prompt,solution,call,Recorder(output,report,solution,old_hidden,native))
        for phase,tokens in sequences.items():
            report['phases'][phase].update(tokens=tokens,exact_requested_sequence=tokens==solution.tolist(),
                matching_requested_prefix=matching_prefix(tokens,solution),decoded=native.tokenizer.decode(tokens,skip_special_tokens=False))
        report['requested_decoded'] = native.tokenizer.decode(solution.tolist(),skip_special_tokens=False)
        expected = {'full_model_calls':24,'backbone_calls':24,'head_module_calls':24,'head_module_rows':1620,
                    'backbone_input_tokens':1620,'head_parameter_copies':0,'backward_calls':0}
        if any(native.counts[name] != value for name,value in expected.items()):
            raise ValueError('actual hook counters differ from frozen forward budget')
        check_frozen()
        report['status'] = 'completed'
    except BaseException as exc:
        report.update(status='failed',error=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        raise
    finally:
        if native is not None:
            failed = getattr(native,'last_failed_native',{})
            failed_files = {}
            for name,shape in (('hidden',(128,)),('native_logits',(50304,)),('head_logits',(50304,))):
                value = failed.get(name)
                if isinstance(value,np.ndarray) and value.shape == shape:
                    path = output/('failed_call_'+name+'.npy')
                    np.save(path,value,allow_pickle=False)
                    failed_files[name] = {'file':path.name,'sha256':sha(path),'bytes':path.stat().st_size}
            if failed_files:
                report['partial_failed_call_files'] = failed_files
            try:
                report['head_after'] = native._check_frozen_state()
                report['full_state_after'] = native.state_digest()
                report['backbone_after'] = native.state_digest(exclude=(native.head_parameter_name,))
                report['parent_state_unchanged'] = report['full_state_after'] == native.before
                if not report['parent_state_unchanged']:
                    report['status'] = 'failed'
            except BaseException as exc:
                report.update(status='failed',frozen_state_error=str(exc))
            report['actual_counts'] = dict(native.counts)
            native.close()
        report['cost'] = {'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu_started,
                         'peak_rss_linux_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                         'scope':'local admission/model load/24 forwards/raw saves/metrics; setup and transport excluded'}
        write_json(output/'result.json',report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-directory',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=Path.cwd()/'autoregressive_first_run')
    args = parser.parse_args()
    result = run(args.model_directory,args.output)
    print(json.dumps({'status':result['status'],'completed_rows':result['completed_rows']}))
    if result['status'] != 'completed':
        raise SystemExit(1)
