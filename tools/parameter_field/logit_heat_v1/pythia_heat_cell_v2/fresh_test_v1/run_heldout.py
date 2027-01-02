"""Bound candidates, then select once and score shared native hidden rows."""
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
from fixed_cell import FixedCell,sha
from select_panel import SelectionFailure,select_panel,save_roster
from score_endpoints import score

ROOT = Path(__file__).resolve().parent
PROTOCOL_NAME = 'PROTOCOL_TRAIN_HELDOUT_V2.json'


def write_json(path,value):
    Path(path).write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')


def admit_candidates():
    # This final source freeze is deliberately absent until risk training and
    # saved-byte gates close. Its absence blocks all corpus access.
    freeze = json.loads((ROOT/'FROZEN_HELDOUT.json').read_text())
    for item in freeze['files']:
        path = ROOT/item['file']
        if (path.is_symlink() or not path.is_file() or path.stat().st_size!=item['bytes']
                or sha(path)!=item['sha256']):
            raise ValueError('held-out frozen source/input identity')
    binding = json.loads((ROOT/'CANDIDATE_BINDINGS.json').read_text())
    if binding['protocol_sha256']!=sha(ROOT/PROTOCOL_NAME):
        raise ValueError('held-out protocol binding')
    for field in ('root_risk_protocol','risk_gate_receipt','completed_ar_receipt'):
        item = binding[field]
        if sha(ROOT/item['file'])!=item['sha256']:
            raise ValueError('pre-acquisition training/gate/AR receipt identity')
    ar = json.loads((ROOT/binding['completed_ar_receipt']['file']).read_text())
    if ar.get('status')!='completed' or ar.get('actual_counts',{}).get('full_model_calls')!=24:
        raise ValueError('the exact preceding AR24 attempt must be complete')
    if binding['risk_admission'] not in ('accepted_after_saved_f32_gate','rejected_by_predeclared_gate'):
        raise ValueError('risk gates must be terminal before new corpus access')
    expected = ['original','risk'] if binding['risk_admission']=='accepted_after_saved_f32_gate' else ['original']
    if list(binding['candidates'])!=expected:
        raise ValueError('fixed original and optional unique admitted risk endpoint')
    models = {}
    for name,item in binding['candidates'].items():
        saved_binding = item['saved_binding']
        if (saved_binding['head_shape']!=[50304,128] or saved_binding['denominator']!='constant_one'
                or saved_binding['parent_f32_raw_sha256']!='c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6'):
            raise ValueError('unchanged exact parent binding')
        models[name] = FixedCell(ROOT/item['directory'],
            {'saved_f32_manifest_sha256':item['manifest_sha256'],'saved_binding':saved_binding})
    original = models['original']
    if binding['candidates']['original']['manifest_sha256']!='6d5a7f1a2424390b0b002c9902c82815d6d3c0132706facb09d0f1561cb733e8':
        raise ValueError('original first F32 endpoint changed')
    if 'risk' in models:
        risk = models['risk']
        if (not np.array_equal(risk.centers,original.centers) or not np.array_equal(risk.columns,original.columns)
                or risk.variance!=original.variance):
            raise ValueError('risk must use same original40 centers/16 columns/variance')
    return binding,models


def run(model_directory,dataset_path,output):
    started,cpu_started = time.perf_counter(),time.process_time()
    output = Path(output)
    output.mkdir(parents=True,exist_ok=False)
    report = {'schema':'hepta.pythia-train-origin-held-out.result.v2','status':'admission_started',
              'corpus_rows_read':False,'full_model_calls':0,'backbone_calls':0,'candidate_fits':0,'scores':{}}
    try:
        binding,models = admit_candidates()
        protocol = json.loads((ROOT/PROTOCOL_NAME).read_text())
        lock = json.loads((ROOT/'ENVIRONMENT_LOCK.json').read_text())
        versions = {name:importlib.metadata.version(name) for name in lock['runtime_versions']}
        if versions!=lock['runtime_versions'] or list(sys.version_info[:2])!=lock['python_major_minor']:
            raise ValueError('pre-existing runtime admission')
        if sha(ROOT/'EXCLUSIONS_V2.json')!=protocol['selection']['exclusions_sha256']:
            raise ValueError('complete old exposure set identity')
        exclusions = json.loads((ROOT/'EXCLUSIONS_V2.json').read_text())
        adapter.checked_file(dataset_path,protocol['dataset']['sha256'],protocol['dataset']['max_bytes'])
        if Path(dataset_path).stat().st_size!=protocol['dataset']['exact_bytes']:
            raise ValueError('exact original train parquet byte count')
        model_protocol = json.loads((ROOT/'MODEL_PROTOCOL.json').read_text())
        for name,pin in model_protocol['model']['files'].items():
            adapter.checked_file(Path(model_directory)/name,pin,model_protocol['model']['maximum_file_bytes'])
        from tokenizers import Tokenizer
        tokenizer = Tokenizer.from_file(str(Path(model_directory)/'tokenizer.json'))
        write_json(output/'BEFORE_CORPUS_READ.json',{'candidate_bindings_sha256':sha(ROOT/'CANDIDATE_BINDINGS.json'),
            'freeze_sha256':sha(ROOT/'FROZEN_HELDOUT.json'),'runtime_versions':versions,
            'protocol_sha256':sha(ROOT/PROTOCOL_NAME),'candidate_names':list(models)})
        texts = adapter.articles(dataset_path)
        report['corpus_rows_read'] = True
        selected,roster = select_panel(texts,lambda text:tokenizer.encode(text).ids,exclusions,count=32)
        report['roster'] = save_roster(selected,roster,output/'roster')
        report['risk_admission'] = binding['risk_admission']
        run_native(selected,models,model_directory,model_protocol,report,output,started)
        report['status'] = 'completed'
    except SelectionFailure as exc:
        report.update(status='failed_roster',message=str(exc),selection_receipt=exc.receipt)
        raise
    except BaseException as exc:
        report.update(status='failed',error=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        raise
    finally:
        report['cost'] = {'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu_started,
                         'peak_rss_linux_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                         'scope':'local source/candidate/data admission, roster, shared actual backbone, both admitted endpoint scores and raw saves; public downloads/transport excluded'}
        write_json(output/'result.json',report)
    return report


def run_native(selected,models,model_directory,model_protocol,report,output,started):
    native = None
    saved_batches = set()
    parent_directory = output/'shared_parent'
    parent_directory.mkdir(exist_ok=False)
    report['shared_parent_files'] = []
    def save_available():
        if native is None or native.partial_articles is None:
            return
        partial = native.partial_articles
        for index,(h,z) in enumerate(zip(partial.get('hidden_batches',[]),partial.get('logits_batches',[]))):
            if index in saved_batches:
                continue
            for name,array in (('hidden',h),('parent_logits',z)):
                path = parent_directory/('%02d_%s.npy'%(index,name))
                np.save(path,array,allow_pickle=False)
                report['shared_parent_files'].append({'file':str(path.relative_to(output)),
                    'bytes':path.stat().st_size,'sha256':sha(path),'shape':list(array.shape),'dtype':array.dtype.str})
            saved_batches.add(index)
    def event(record):
        if record['event'].endswith('_forward_started') and time.perf_counter()-started>450:
            raise TimeoutError('cooperative held-out wall limit before next batch')
        if record['event']=='manual_batch_forward_completed':
            save_available()
        with (output/'events.jsonl').open('a') as stream:
            stream.write(json.dumps(record,sort_keys=True,allow_nan=False)+'\n')
    try:
        with (output/'HELDOUT_SCIENCE_STARTED.json').open('x') as stream:
            json.dump({'roster_sha256':report['roster']['roster_sha256'],
                       'candidate_names':list(models),'planned_backbone_calls':8},stream,sort_keys=True)
        load_start = time.perf_counter()
        native = adapter.FrozenNativeModel(model_directory,model_protocol,event)
        report.update(model_load_seconds=time.perf_counter()-load_start,full_state_before=native.before,
                      backbone_before=native.backbone_before)
        observation = native.observe_articles(selected,stage='new_train_origin_heldout_parent')
        np.save(output/'labels.npy',observation['labels'],allow_pickle=False)
        np.save(output/'source_article_index.npy',observation['source_article_index'],allow_pickle=False)
        for name,model in models.items():
            report['scores'][name] = score(observation['logits'],observation['hidden'],observation['labels'],model,output/name)
            write_json(output/'checkpoint.json',report)
        expected = {'full_model_calls':0,'backbone_calls':8,'head_module_calls':8,'head_module_rows':64,
                    'manual_batch_calls':8,'backbone_input_tokens':4096,'head_parameter_copies':0,'backward_calls':0}
        if any(native.counts[name]!=value for name,value in expected.items()):
            raise ValueError('shared backbone actual counter contract')
    finally:
        if native is not None:
            try:
                save_available()
                report['actual_counts'] = dict(native.counts)
                report['full_model_calls'] = native.counts['full_model_calls']
                report['backbone_calls'] = native.counts['backbone_calls']
                report['parent_head_after'] = native._check_frozen_state()
                report['full_state_after'] = native.state_digest()
                report['backbone_after'] = native.state_digest(exclude=(native.head_parameter_name,))
                report['parent_state_unchanged'] = report['full_state_after']==native.before
                if not report['parent_state_unchanged']:
                    raise ValueError('parent full model state changed')
            finally:
                native.close()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-directory',type=Path,required=True)
    parser.add_argument('--dataset-file',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=Path.cwd()/'heldout_first_run')
    arguments = parser.parse_args()
    result = run(arguments.model_directory,arguments.dataset_file,arguments.output)
    print(json.dumps({'status':result['status'],'candidates':list(result['scores'])}))
