"""Fixed-artifact retrospective PRICE replay on the previously exposed 226 cache.

No fitting, selection, encoder, native materialization, GPU, or production writes.
ACT logits are deliberately unmeasured when the actual frozen ACT matrices are
not present in the recovered evidence. All raw results remain private.
"""
import argparse
from bisect import bisect_right
from collections import Counter
from decimal import Decimal
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

BASE_SHA='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
PARENT_SHA='52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'
CURRENT_SHA='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
CAPTURE_SHA='e6bc65cc9c8b344907c306f20c8b4e52aa826588b920fea7ee3684c78e543974'
FAMILIES=('CE_Adam','CE_PGD','NDU_Adam','NDU_PGD','direct','norm_matched_random','permuted_labels','retained_direct')
BIN_EDGES=(-10.,-3.,-1.,1.,3.,10.)
REPLAY_ATOL=2e-5
KEY_A='model.scorer.3.A'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=value if isinstance(value,bytes) else (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    with path.open('xb') as handle:handle.write(raw)


class Inputs:
    def __init__(self):self.pins={};self.entries={}
    def read(self,path,expected=None,size=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=sha(raw)
        if expected is not None and digest!=expected:raise ValueError('input hash differs: '+str(path))
        if size is not None and len(raw)!=size:raise ValueError('input size differs: '+str(path))
        if str(path) in self.pins and self.pins[str(path)]!=digest:raise ValueError('input changed during read')
        self.pins[str(path)]=digest;self.entries[str(path)]={'sha256':digest,'bytes':len(raw)}
        return raw
    def json(self,path,expected=None,size=None):return json.loads(self.read(path,expected,size))
    def check(self):
        for path,digest in self.pins.items():
            if sha(Path(path).read_bytes())!=digest:raise ValueError('input changed during execution: '+path)


def f32(raw,shape):
    array=np.frombuffer(raw,dtype='<f4').copy().reshape(shape)
    if not np.isfinite(array).all():raise ValueError('nonfinite tensor')
    return torch.from_numpy(array)


def hidden(data,adapter):
    x=data['h1'];first=F.linear(x,data['w1'],data['b1'])
    delta=F.linear(F.linear(x,adapter['model.scorer.1.A']),adapter['model.scorer.1.B'])
    return F.gelu(first.index_add(-1,torch.arange(4),delta),approximate='none')


def tail(data,adapter,h):
    z=(F.linear(h,data['w3'],data['b3'])+
       F.linear(F.linear(h,adapter[KEY_A]),adapter['model.scorer.3.B'])).squeeze(-1)
    return z.masked_fill(~data['mask'],-1e4)


def confidence(z,mask):
    p=torch.softmax(z.detach(),-1);k=mask.sum(-1).clamp(min=2).float()
    entropy=-(p*torch.log(p.clamp_min(1e-9))).sum(-1)/torch.log(k)
    top=p.topk(2,-1).values
    return torch.stack([top[:,0],top[:,0]-top[:,1],entropy,k/255.0],-1)


def row_outputs(z,y,horizons):
    logp=torch.log_softmax(z.double(),-1);prob=logp.exp();pred=z.argmax(-1)
    onehot=F.one_hot(y,7).double()
    return [{'index':i,'horizon_sec':int(horizons[i]),'target_class':int(y[i]),
             'prediction':int(pred[i]),'correct':bool(pred[i]==y[i]),
             'CE':float(-logp[i,y[i]]),'Brier':float(((prob[i]-onehot[i])**2).sum())} for i in range(len(y))]


def main(args):
    torch.set_num_threads(1);torch.set_grad_enabled(False)
    output=Path(args.output);output.mkdir(parents=True,exist_ok=False)
    started,cpu=time.monotonic(),time.process_time()
    sys.path.insert(0,str(Path(args.core_root).resolve()))
    core=importlib.import_module('pocket_core')
    artifact_module=importlib.import_module('weight_artifact')
    tracker=Inputs();recovery=Path(args.recovery);cohort=recovery/'future226_library'
    fit=Path(args.fit);native=Path(args.native)
    source_pins={str(p.resolve()):sha(p.read_bytes()) for p in
                 [Path(__file__),Path(core.__file__),Path(artifact_module.__file__)]}
    retention=tracker.json(cohort/'FINAL_RETENTION_MANIFEST.json')
    retained={e['name']:e for e in retention['files']}
    def original(name):
        item=retained[name]
        return tracker.read(cohort/name,item['sha256'],item['bytes'])
    old_protocol_raw=original('evaluation_v3/protocol.json');old_protocol=json.loads(old_protocol_raw)
    capture_raw=original('evaluation_v3/worker/CAPTURE_MANIFEST.private.json')
    if sha(capture_raw)!=CAPTURE_SHA:raise ValueError('unexpected historical capture manifest')
    capture=json.loads(capture_raw)
    if capture['protocol_sha256']!=sha(old_protocol_raw):raise ValueError('capture/protocol binding differs')
    if old_protocol['base_sha256']!=BASE_SHA or old_protocol['parent_sha256']!=PARENT_SHA:
        raise ValueError('historical base/parent identity differs')
    if old_protocol['artifacts'][0]['sha256']!=CURRENT_SHA:raise ValueError('historical current reference differs')
    old_pins={Path(e['path']).name:e for e in old_protocol['pins']}
    contract_pin=old_pins['pocket4_future_eval_contract_v3.py']
    contract_raw=tracker.read(Path(args.capture_contract),contract_pin['sha256'],contract_pin['bytes'])
    save(output/'original_contract.pinned.py',contract_raw)
    job_pin=old_pins['TRAINING_JOB.original.json']
    job=tracker.json(recovery/'binding/ORIGINAL_JOB.json',job_pin['sha256'],job_pin['bytes'])
    runtime_sources={}
    for name in ('model.py','resident_model.py','dataset.py','integrity.py'):
        rel='learn/laya_cell/'+name
        raw=tracker.read(recovery/'forward_payload/runtime'/rel,job['runtime_sha256'][rel])
        runtime_sources[name]={'sha256':sha(raw),'bytes':len(raw)}
    worker_pin=old_pins['pocket4_future_eval_worker_v3.py']
    worker_transport=tracker.read(recovery/'future_cache/pocket4_future_eval_worker_v3.py')
    worker_raw=worker_transport
    removed_lf=False
    if sha(worker_raw)!=worker_pin['sha256']:
        if worker_raw.endswith(b'\n') and sha(worker_raw[:-1])==worker_pin['sha256']:
            worker_raw=worker_raw[:-1];removed_lf=True
        else:raise ValueError('historical worker source not recoverable at its pinned hash')
    if len(worker_raw)!=worker_pin['bytes']:raise ValueError('historical worker source length differs')
    save(output/'original_worker.pinned.py',worker_raw)
    semantics=json.loads(original('diagnostics/price_semantics/RESULT.json'))
    semantic_rows=json.loads(original('diagnostics/price_semantics/ROWS.json'))
    semantic_pins={Path(path).name:spec for path,spec in semantics['pins'].items()}
    for local,name in [('forward_payload/source/laya_common.py','common.py'),
                       ('forward_payload/base_small/base-manifest.json','base-manifest.json')]:
        spec=semantic_pins[name];tracker.read(recovery/local,spec['sha256'],spec['bytes'])
    base_manifest=tracker.json(recovery/'forward_payload/base_small/base-manifest.json')
    if base_manifest['files']['model.safetensors']['sha256']!=BASE_SHA:raise ValueError('base manifest mismatch')
    checkpoint_audit=json.loads(original('history/current_checkpoint_audit.json'))
    if checkpoint_audit['base_pin']['sha256']!=BASE_SHA or checkpoint_audit['adapter_pin']['sha256']!=CURRENT_SHA:
        raise ValueError('historical full checkpoint audit differs')
    if not checkpoint_audit['base_binding_matches'] or not checkpoint_audit['candidate']['pretrained_base_unchanged']:
        raise ValueError('frozen upstream proof absent')
    frozen_rows_raw=original('frozen_evaluation/rows.json')
    dataset_raw=original('frozen_evaluation/dataset.json')
    if sha(frozen_rows_raw)!=old_protocol['rows_sha256']:raise ValueError('frozen row identity differs')
    frozen_rows=json.loads(frozen_rows_raw);dataset=json.loads(dataset_raw)
    quotes_raw=original('source/capture/native-source/quotes.jsonl')
    quotes=[json.loads(line,parse_float=Decimal) for line in quotes_raw.splitlines()]
    quotes=[q for q in quotes if q['kind']=='QUOTE']
    quote_by_receipt={q['sha256']:q for q in quotes};quote_by_time={}
    for q in quotes:quote_by_time.setdefault(q['data']['observed_at_ms'],[]).append(q)
    samples={s['sample_id']:s for s in dataset['samples']}
    if dataset['fitting_selection_edit_planning_allowed'] or dataset['training_or_model_adoption']:
        raise ValueError('cohort role unexpectedly changed')
    if not (len(frozen_rows)==len(capture['rows'])==len(semantic_rows)==226):raise ValueError('cohort size differs')
    historical_parent=json.loads(original('evaluation_v3/worker/ARTIFACT_15_ROWS.private.json'))
    historical_current=json.loads(original('evaluation_v3/worker/ARTIFACT_00_ROWS.private.json'))
    old_result=json.loads(original('evaluation_v3/worker/RESULT.json'))
    if old_result['protocol_sha256']!=sha(old_protocol_raw):raise ValueError('historical result protocol differs')
    delays=[];features={key:[] for key in ('scorer1_input','scorer3_input','price_logits','act_input','action_logits')}
    for i,(row,cap,sem) in enumerate(zip(frozen_rows,capture['rows'],semantic_rows)):
        if row['fitting_selection_edit_planning_allowed']:raise ValueError('row role changed')
        for key in ('sample_id','anchor_ms','horizon_sec','target_class'):
            if row[key]!=cap[key]:raise ValueError('row/capture identity differs')
        # The capture contract appends LF to canonical JSON. The training
        # integrity helper used for outcome receipts below does not append LF.
        if cap['index']!=i or cap['input_digest']!=sha(canonical(row['state'])+b'\n'):
            raise ValueError('state/input identity differs')
        if sem['index']!=i or sem['horizon_sec']!=row['horizon_sec'] or sem['target_class']!=row['target_class']:
            raise ValueError('semantic row identity differs')
        if not sem['exact_decimal_mid_class_agrees'] or not sem['target_reconstructed_from_source']:
            raise ValueError('original semantic validation incomplete')
        sample=samples[row['sample_id']];position=(300,900).index(row['horizon_sec'])
        receipt=sample['outcome_receipts'][position]
        if sha(canonical(receipt))!=row['outcome_receipt_digest']:raise ValueError('outcome receipt identity differs')
        outcome=quote_by_receipt[receipt['source_receipt']]['data']
        anchors=quote_by_time[row['anchor_ms']]
        anchor_prices={(q['data']['bid'],q['data']['ask']) for q in anchors}
        if len(anchor_prices)!=1:raise ValueError('ambiguous anchor quote')
        bid,ask=next(iter(anchor_prices));reference=(bid+ask)/2
        observed=(outcome['bid']+outcome['ask'])/2
        bps=Decimal(10000)*(observed/reference-1)
        if bisect_right(tuple(Decimal(str(x)) for x in BIN_EDGES),bps)!=row['target_class']:
            raise ValueError('exact source-based label differs')
        value=sample['targets'][position]
        if bisect_right(BIN_EDGES,value*100)!=row['target_class'] or abs(value-receipt['target_scaled'])>1e-12:
            raise ValueError('stored percent-return label differs')
        if abs(Decimal(str(value))-bps/100)>Decimal('1e-10'):raise ValueError('source return differs from target units')
        delay=outcome['observed_at_ms']-(row['anchor_ms']+row['horizon_sec']*1000)
        if not 0<=delay<=5000:raise ValueError('maturity timing differs')
        delays.append(delay)
        for history in (historical_parent,historical_current):
            if history[i]['index']!=i or history[i]['target']!=row['target_class'] or history[i]['horizon_sec']!=row['horizon_sec']:
                raise ValueError('historical metric row identity differs')
        for key,spec in cap['tensors'].items():
            name=spec['name']
            if Path(name).name!=name:raise ValueError('unexpected cache path')
            raw=tracker.read(cohort/'evaluation_v3/worker/capture'/name,spec['sha256'],spec['bytes'])
            features[key].append(f32(raw,spec['shape']).squeeze(0))
        if bytes.fromhex(historical_current[i]['price_f32_hex'])!=features['price_logits'][-1].numpy().astype('<f4').tobytes():
            raise ValueError('current row output differs from saved capture')
    frozen_raw=tracker.read(fit/'SELECTIONS.frozen.private.json');frozen=json.loads(frozen_raw)
    fit_protocol_raw=tracker.read(fit/'PROTOCOL.private.json',frozen['protocol_sha256'])
    fit_protocol=json.loads(fit_protocol_raw)
    fit_result=json.loads(tracker.read(fit/'RESULT.private.json',frozen['fit_result_sha256']))
    if fit_result['protocol_sha256']!=frozen['protocol_sha256'] or fit_result['selections']!=frozen['selections']:
        raise ValueError('fit selections differ')
    core.verify_pins(fit_protocol['source_pins']);core.verify_pins(fit_protocol['input_pins'])
    for path,digest in fit_protocol['input_pins'].items():tracker.read(path,digest)
    native_result_raw=tracker.read(native/'RESULT.private.json');native_result=json.loads(native_result_raw)
    native_protocol_raw=tracker.read(native/'PROTOCOL.private.json',native_result['protocol_sha256'])
    native_protocol=json.loads(native_protocol_raw)
    if (native_protocol['frozen_selection_sha256']!=sha(frozen_raw) or
        native_protocol['fit_protocol_sha256']!=sha(fit_protocol_raw) or
        native_protocol['fit_result_sha256']!=frozen['fit_result_sha256']):raise ValueError('materialization source differs')
    if tuple(sorted(native_result['candidates']))!=tuple(sorted(FAMILIES)):raise ValueError('fixed eight candidate set differs')
    features32=tracker.json(recovery/'binding/FEATURES.json')
    cpu_inputs=tracker.json(recovery/'binding/CPU_INPUTS.json')
    if sha((recovery/'binding/FEATURES.json').read_bytes())!=cpu_inputs['captured_features']['sha256']:
        raise ValueError('base tensor capture binding differs')
    data={};base_specs={}
    for key,name in [('w1','1.base.weight'),('b1','1.base.bias'),('w3','3.base.weight'),('b3','3.base.bias'),
                     ('layernorm_weight','0.weight'),('layernorm_bias','0.bias')]:
        spec=features32['parent_scorer_tensors'][name]
        raw=tracker.read(recovery/'capture32'/spec['path'],spec['sha256'],spec['bytes'])
        data[key]=f32(raw,spec['shape']);base_specs[name]={'sha256':sha(raw),'shape':spec['shape'],'bytes':len(raw)}
    parent_path=recovery/'forward_payload/adapters/parent.safetensors'
    current_path=recovery/'forward_payload/adapters/child.safetensors'
    tracker.read(parent_path,PARENT_SHA);tracker.read(current_path,CURRENT_SHA)
    parent=core.load_adapter(parent_path,PARENT_SHA);current=core.load_adapter(current_path,CURRENT_SHA)
    expected_parent={'model.scorer.'+layer+'.'+factor for layer in ('1','3') for factor in ('A','B')}
    if set(parent)!=expected_parent or set(current)!=expected_parent|{'model.act_head.2.A','model.act_head.2.B'}:
        raise ValueError('unreviewed upstream adapter tensors')
    data.update(h1=torch.stack(features['scorer1_input']),mask=torch.tensor([r['marker_mask'] for r in semantic_rows],dtype=torch.bool).reshape(226,7),parent=parent)
    labels=torch.tensor([r['target_class'] for r in frozen_rows],dtype=torch.int64)
    horizons=torch.tensor([r['horizon_sec'] for r in frozen_rows],dtype=torch.int64)
    if not data['mask'].all():raise ValueError('original seven-option validity contract differs')
    candidates={};candidate_bindings={}
    for family in FAMILIES:
        chosen=frozen['selections'][family]
        if chosen is None:raise ValueError('required fixed candidate was absent')
        rec=native_result['candidates'][family];receipt=rec['artifact'];path=Path(receipt['path'])
        raw=tracker.read(path,receipt['candidate_sha256']);adapter=core.load_adapter(path,receipt['candidate_sha256'])
        if receipt['source_sha256']!=PARENT_SHA or receipt['changed_tensor']!=KEY_A or not receipt['outside_tensor_bytes_unchanged']:
            raise ValueError('materialized edit support differs')
        if rec['selected_index']!=chosen['index'] or set(adapter)!=set(parent):raise ValueError('materialized selection differs')
        if any(not torch.equal(adapter[key],parent[key]) for key in parent if key!=KEY_A):raise ValueError('frozen factors changed')
        if sha(adapter[KEY_A].numpy().astype('<f4').tobytes())!=chosen['A_sha256']:raise ValueError('candidate A differs from frozen fit')
        if not core.budget(data,adapter)['within_profile']:raise ValueError('candidate budget differs')
        candidates[family]=adapter
        candidate_bindings[family]={'sha256':sha(raw),'bytes':len(raw),'selected_index':chosen['index'],
            'A_sha256':chosen['A_sha256'],'parent_sha256':PARENT_SHA,'frozen_other_tensors_equal':True,'budget':core.budget(data,adapter)}
    protocol={'schema':'hepta.wsp.retrospective226-fixed8.v1','sample_role':'PREVIOUSLY_EXPOSED_20261221_CACHE_RETROSPECTIVE_ONLY',
        'independent_new_holdout':False,'new_cohort_rows':0,'new_fit':False,'new_selection':False,
        'rows':226,'horizons':dict(Counter(int(h) for h in horizons)),
        'base_sha256':BASE_SHA,'parent_sha256':PARENT_SHA,'verified_current_reference_sha256':CURRENT_SHA,
        'claim_all_latest_training_checkpoints_evaluated':False,
        'fit_protocol_sha256':sha(fit_protocol_raw),'frozen_selection_sha256':sha(frozen_raw),
        'materialization_result_sha256':sha(native_result_raw),'materialization_protocol_sha256':sha(native_protocol_raw),
        'candidates':candidate_bindings,'replay_atol':REPLAY_ATOL,'baseline_argmax_match_required':True,
        'execution':'CPU F32 nested RowLoRA; recompute parent/current scorer1 and exact GELU from h1; reuse parent hidden only after all candidate scorer1 factors are bitwise equal',
        'cached_current_h3_used_for_parent':False,'metric_beta':.1,'metric_epsilon':1.,
        'financial_return_ndu_measured':False,'ACT_forward_measured':False,
        'ACT_missing_actual_tensors':['act_head.0.weight','act_head.0.bias','act_head.2.base.weight','act_head.2.base.bias'],
        'ACT_scope':'Only original confidence-input construction is checked. No ACT logits or recommendation replay.',
        'source_pins':source_pins,'fit_source_pins':fit_protocol['source_pins'],
        'base_tensor_hashes':base_specs,'historical_worker_sha256':sha(worker_raw),
        'historical_contract_sha256':sha(contract_raw),'capture_state_digest_has_terminating_LF':True,
        'historical_worker_transport_extra_trailing_lf_removed':removed_lf,
        'upstream_identity_evidence':{'same_complete_base_file_sha':True,'same_base_manifest_sha':True,'same_common_source_sha':True,
            'same_runtime_sources':runtime_sources,'old_worker_hooks_verified':'scorer.1 forward pre-hook after frozen LayerNorm; original state digest and full-base identity pinned',
            'adapter_key_sets_exclude_encoder_and_layernorm':True,'full_base_reopened_this_run':False},
        'new_encoder_calls':0,'new_gpu_calls':0,'new_native_materializations':0,'new_gradient_or_optimizer_steps':0,
        'production_weight_writes':0,'broker_orders':0,'production_adoption':False}
    save(output/'PROTOCOL.private.json',protocol)
    save(output/'INPUT_MANIFEST.private.json',{'files':tracker.entries,'protocol_sha256':sha((output/'PROTOCOL.private.json').read_bytes())})
    save(output/'COMMAND.private.json',{'argv':sys.argv,'python_executable':sys.executable,'python':platform.python_version(),
                                      'torch':torch.__version__,'numpy':np.__version__,'source_pins':source_pins})
    parent_h=hidden(data,parent);current_h=hidden(data,current)
    parent_z=tail(data,parent,parent_h);current_z=tail(data,current,current_h)
    recorded_current=torch.stack(features['price_logits'])
    recorded_parent=torch.stack([f32(bytes.fromhex(r['price_f32_hex']),(7,)) for r in historical_parent])
    preflight={'parent_logit_maxabs':float((parent_z-recorded_parent).abs().max()),
        'current_logit_maxabs':float((current_z-recorded_current).abs().max()),
        'parent_argmax_changes':int((parent_z.argmax(-1)!=recorded_parent.argmax(-1)).sum()),
        'current_argmax_changes':int((current_z.argmax(-1)!=recorded_current.argmax(-1)).sum()),
        'current_h3_maxabs':float((current_h-torch.stack(features['scorer3_input'])).abs().max()),
        'parent_h3_vs_recorded_current_h3_maxabs':float((parent_h-torch.stack(features['scorer3_input'])).abs().max()),
        'confidence_input_current_maxabs':float((confidence(current_z,data['mask'])-torch.stack(features['act_input'])[:,-4:]).abs().max()),
        'all_labels_recomputed_from_exact_quote_midpoints':True,'labels':226,
        'maximum_outcome_delay_ms':max(delays),'recorded_tolerance':REPLAY_ATOL,
        'base_tensor_hashes_match':True,'cached_current_h3_used_for_parent':False}
    save(output/'BASELINE_PREFLIGHT.private.json',preflight)
    if (preflight['parent_logit_maxabs']>REPLAY_ATOL or preflight['current_logit_maxabs']>REPLAY_ATOL or
        preflight['parent_argmax_changes'] or preflight['current_argmax_changes']):
        raise ValueError('historical baseline replay failed the predeclared tolerance/argmax gate')
    scores={'parent':parent_z,'verified_current_reference':current_z}
    for family,adapter in candidates.items():scores[family]=tail(data,adapter,parent_h)
    all_results={};parent_pred=parent_z.argmax(-1);current_pred=current_z.argmax(-1)
    parent_correct=parent_pred==labels;current_correct=current_pred==labels
    for name,z in scores.items():
        pred=z.argmax(-1);correct=pred==labels
        all_results[name]={'metrics':core.metrics(z,labels),
            'by_horizon':{str(h):core.metrics(z[horizons==h],labels[horizons==h]) for h in (300,900)},
            'argmax_changes_vs_parent':int((pred!=parent_pred).sum()),
            'argmax_changes_vs_current':int((pred!=current_pred).sum()),
            'correct_gain_rows_vs_parent':int((correct&~parent_correct).sum()),
            'correct_loss_rows_vs_parent':int((~correct&parent_correct).sum()),
            'correct_gain_rows_vs_current':int((correct&~current_correct).sum()),
            'correct_loss_rows_vs_current':int((~correct&current_correct).sum()),
            'ACT_forward_measured':False,'financial_return_ndu_measured':False,'adopted':False}
        raw=z.numpy().astype('<f4').tobytes();save(output/(name+'.logits.f32.bin'),raw)
        save(output/(name+'.rows.private.json'),row_outputs(z,labels,horizons))
        all_results[name]['logits_sha256']=sha(raw)
    direct=scores['direct'];permuted=scores['permuted_labels']
    comparisons={'direct_minus_permuted_CE':all_results['direct']['metrics']['ce']-all_results['permuted_labels']['metrics']['ce'],
        'direct_minus_permuted_Brier':all_results['direct']['metrics']['brier']-all_results['permuted_labels']['metrics']['brier'],
        'direct_minus_permuted_logscore_NDU':all_results['direct']['metrics']['logscore_ndu_beta_0_1']-all_results['permuted_labels']['metrics']['logscore_ndu_beta_0_1'],
        'direct_vs_permuted_argmax_changes':int((direct.argmax(-1)!=permuted.argmax(-1)).sum()),
        'permutation_scope':'Original frozen fit16 label-permuted candidate; 226 labels unchanged; no permutation search'}
    tracker.check();core.verify_pins(source_pins);core.verify_pins(fit_protocol['source_pins'])
    result={'schema':'hepta.wsp.retrospective226-fixed8-result.v1','status':'COMPLETE_RETROSPECTIVE_ONLY_NO_ADOPTION',
        'protocol_sha256':sha((output/'PROTOCOL.private.json').read_bytes()),'baseline_preflight':preflight,
        'artifacts':all_results,'label_permuted_control':comparisons,'candidate_bindings':candidate_bindings,
        'new_encoder_calls':0,'new_gpu_calls':0,'new_native_materializations':0,'new_gradient_or_optimizer_steps':0,
        'new_fit':False,'new_selection':False,'new_cohort_rows':0,'independent_new_holdout':False,
        'cached_PRICE_row_evaluations':226*10,'scorer1_row_evaluations':226*2,'candidate_tail_row_evaluations':226*8,
        'ACT_forward_measured':False,'financial_return_ndu_measured':False,'production_weight_writes':0,'broker_orders':0,
        'wall_seconds':time.monotonic()-started,'cpu_seconds':time.process_time()-cpu,
        'torch':torch.__version__,'python':platform.python_version(),'confidence_intervals_claimed':False,
        'limitations':['Previously exposed, correlated historical observations; no independent prospective claim.',
            'Only actual cached PRICE computation evaluated. Missing full ACT base weights prevent ACT-logit evaluation.',
            'Full frozen base identity is bound to verified prior capture/audit; full 643835514-byte checkpoint not reopened.',
            'Logscore NDU is not financial wealth NDU; no returns, orders, adoption or new candidate selection.']}
    save(output/'RESULT.private.json',result)
    print(json.dumps({'status':result['status'],'preflight':preflight,
        'metrics':{name:value['metrics'] for name,value in all_results.items()},
        'label_permuted_control':comparisons,'wall_seconds':result['wall_seconds']},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('recovery','fit','native','core-root','capture-contract','output'):parser.add_argument('--'+name,required=True)
    arguments=parser.parse_args()
    try:main(arguments)
    except BaseException as error:
        destination=Path(arguments.output)
        if destination.exists() and not (destination/'FAILURE.private.json').exists():
            save(destination/'FAILURE.private.json',{'status':'FAILED','error_type':type(error).__name__,
                'message':str(error),'encoder_calls':0,'GPU_calls':0,'production_writes':0})
        raise
