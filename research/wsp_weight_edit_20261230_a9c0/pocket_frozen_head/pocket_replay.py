"""Materialize frozen real-adapter candidates and exercise offline rejection."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import numpy as np
import torch
import pocket_core as core
from weight_artifact import publish_inactive_f32

def main(args):
    torch.set_num_threads(1)
    fit,output,native_root = Path(args.fit),Path(args.output),Path(args.native)
    output.mkdir(parents=True,exist_ok=False)
    frozen_raw = (fit/'SELECTIONS.frozen.private.json').read_bytes()
    frozen = json.loads(frozen_raw)
    fit_raw = (fit/'RESULT.private.json').read_bytes()
    protocol_raw = (fit/'PROTOCOL.private.json').read_bytes()
    if core.sha(fit_raw) != frozen['fit_result_sha256'] or core.sha(protocol_raw) != frozen['protocol_sha256']:
        raise ValueError('frozen selection binding differs')
    protocol = json.loads(protocol_raw)
    fit_result = json.loads(fit_raw)
    if (fit_result['protocol_sha256'] != frozen['protocol_sha256'] or
            frozen['selections'] != fit_result['selections']):
        raise ValueError('frozen choices differ from the bound fit result')
    core.verify_pins(protocol['input_pins']);core.verify_pins(protocol['source_pins'])
    data,pins = core.read_inputs(args.capture,args.binding,args.parent,args.child)
    if pins != protocol['input_pins']:
        raise ValueError('replay inputs differ from the frozen fit source')
    native_pins = {str(p.resolve()):core.sha(p.read_bytes()) for p in [
        native_root/'native_f32_chunks.py',native_root/'runtime_identity.py',
        native_root/'RUNTIME_DEPENDENCIES.v2.json',native_root/'build_f32_v2/wsp_f32_replace_chunk_v1.so']}
    metadata_path = Path(args.capture)/'ROW_METADATA.private.json'
    rows = json.loads(metadata_path.read_text())['rows']
    targets = json.loads((Path(args.binding)/'CPU_INPUTS.json').read_text())['targets']
    if (len(rows) != 32 or [row['index'] for row in rows] != list(range(32)) or
            [row['target'] for row in rows] != targets or
            any(row['training_row_id'] != target['training_row_id'] or
                row['price_input_id'] != target['price_input_id'] for row,target in zip(rows,targets))):
        raise ValueError('row metadata differs from the frozen fit target identities')
    metadata_pins = {str(metadata_path.resolve()):core.sha(metadata_path.read_bytes())}
    ordered = all(rows[i]['anchor_ms']<rows[i+1]['anchor_ms'] for i in range(31))
    separation = [max(r['outcome_available_at_ms'] for r in rows[:16])<rows[16]['anchor_ms'],
                  max(r['outcome_available_at_ms'] for r in rows[16:24])<rows[24]['anchor_ms']]
    if not ordered or not all(separation):
        raise ValueError('historical chronological split contract differs')
    declared = {'schema':'hepta.wsp.pocket-native-replay.v2','frozen_selection_sha256':core.sha(frozen_raw),
                'fit_protocol_sha256':core.sha(protocol_raw),'fit_result_sha256':core.sha(fit_raw),
                'source_pins':{str(Path(__file__).resolve()):core.sha(Path(__file__).read_bytes())},
                'input_pins':pins,'native_pins':native_pins,'row_metadata_sha256':core.sha(metadata_path.read_bytes()),
                'chronological_indices':True,'labels_mature_before_next_partition':separation,
                'all_rows_previously_exposed':True,'new_independent_future_rows':0,
                'production_adoption':False,'offline_quality_rule':'strict correct gain, no CE/Brier regression, NDU gain; independent future data also required',
                'baseline_ablations':['parent','pretrained_head','child_first_only','child_last_only','child_full'],
                 'materialization_target':core.KEY_A,'ACT_forward_measured':False,
                 'rollback_scope':'offline selector and PRICE logits, handled Python exits only',
                 'process_crash_safe_rollback':False,'same_source_as_frozen_fit':True}
    core.save(output/'PROTOCOL.private.json',declared)
    sys.path.insert(0,str(native_root))
    from native_f32_chunks import NativeF32Chunks,NativeRefusal
    started,cpu = time.monotonic(),time.process_time()
    hidden = core.forward_hidden(data,data['parent'],list(range(32)))
    baseline = core.forward_tail(data,data['parent'],hidden)
    def all_metrics(scores):
        return {name:core.metrics(scores[a:b],data['labels'][a:b]) for name,a,b in
                [('fit16',0,16),('selection8',16,24),('retrospective8',24,32),('all32',0,32)]}
    parent_metrics = all_metrics(baseline)
    result = {'schema':'hepta.wsp.pocket-native-result.v2','protocol_sha256':core.sha((output/'PROTOCOL.private.json').read_bytes()),
              'parent':parent_metrics,'candidates':{},'ablations':{},'new_encoder_calls':0,
              'new_gpu_calls':0,'production_writes':0,'ACT_forward_measured':False}
    generation = 0
    events = []
    def select(path,reason,expected_sha=None):
        nonlocal generation
        digest = core.sha(Path(path).read_bytes())
        if expected_sha is not None and digest != expected_sha:
            raise ValueError('offline selector target identity differs')
        generation += 1
        state={'generation':generation,'path':str(Path(path).resolve()),'sha256':digest,
               'reason':reason,'offline_only':True}
        temporary = output/('selector_%d.tmp'%generation)
        core.save(temporary,state);os.replace(temporary,output/'OFFLINE_SELECTOR.private.json')
        events.append(state)
        return core.load_adapter(state['path'],state['sha256'])
    select(args.parent,'retained_parent',core.PARENT_SHA)
    core.save(output/'parent_logits.f32.bin',baseline.numpy().astype('<f4').tobytes())
    (output/'artifacts').mkdir(exist_ok=False)
    with NativeF32Chunks(compiler_root=args.compiler) as native:
        for family,chosen in sorted(frozen['selections'].items()):
            if chosen is None:
                result['candidates'][family]={'status':'NO_RESEARCH_CANDIDATE'}
                continue
            raw = (fit/chosen['A_file']).read_bytes()
            if core.sha(raw) != chosen['A_sha256']:
                raise ValueError('selected A identity differs')
            receipt = publish_inactive_f32(args.parent,core.PARENT_SHA,core.KEY_A,raw,native,output/'artifacts')
            candidate_error = None
            try:
                adapter = select(receipt['path'],'replay_'+family)
                if adapter.keys() != data['parent'].keys():
                    raise ValueError('candidate tensor set changed')
                for key in adapter:
                    if key != core.KEY_A and not torch.equal(adapter[key],data['parent'][key]):
                        raise ValueError('frozen tensor changed')
                scores = core.forward_tail(data,adapter,hidden)
                quality,limits = all_metrics(scores),core.budget(data,adapter)
                if not limits['within_profile']:
                    raise ValueError('materialized candidate exceeded the declared budget')
                core.save(output/(family+'_logits.f32.bin'),scores.numpy().astype('<f4').tobytes())
                candidate,reference=quality['retrospective8'],parent_metrics['retrospective8']
                gain=(candidate['correct']>reference['correct'] and candidate['ce']<=reference['ce'] and
                      candidate['brier']<=reference['brier'] and candidate['logscore_ndu_beta_0_1']>reference['logscore_ndu_beta_0_1'])
            except BaseException as error:
                candidate_error = {'type':type(error).__name__,'message':str(error)}
                raise
            finally:
                recovery = {'schema':'hepta.wsp.offline-recovery.v1','family':family,
                    'offline_only':True,'process_crash_safe':False,'candidate_error':candidate_error,
                    'trigger':'handled_python_exit' if candidate_error else 'research_quality_rejection'}
                try:
                    restored = select(args.parent,'restore_parent_'+family,core.PARENT_SHA)
                    rollback = core.forward_tail(data,restored,hidden)
                    if not torch.equal(rollback,baseline):
                        raise RuntimeError('offline rollback did not restore exact parent logits')
                    recovery.update(status='RESTORED_PARENT',selector_sha256=core.PARENT_SHA,
                                    rollback_logits_bitwise_parent=True)
                except BaseException as error:
                    recovery.update(status='RESTORE_FAILED',rollback_logits_bitwise_parent=False,
                                    recovery_error={'type':type(error).__name__,'message':str(error)})
                    core.save(output/(family+'_RECOVERY.private.json'),recovery)
                    raise
                core.save(output/(family+'_RECOVERY.private.json'),recovery)
            result['candidates'][family]={'selected_index':chosen['index'],'artifact':receipt,'metrics':quality,
                'budget':limits,'historical_strict_quality_gate':bool(gain),'adopted':False,
                'rejection':'NO_INDEPENDENT_FUTURE_DATA' if gain else 'NO_STRICT_ACCURACY_GAIN_AND_NO_INDEPENDENT_FUTURE_DATA',
                'rollback_logits_bitwise_parent':True,'recovery_receipt':family+'_RECOVERY.private.json',
                'unchanged_tensor_count':len(adapter)-1,
                'argmax_changes_vs_parent':int((scores.argmax(-1)!=baseline.argmax(-1)).sum())}
        old = data['parent'][core.KEY_A].numpy().astype('<f4').tobytes()
        stale = bytearray(old);stale[-1] ^= 1
        before_files = sorted(p.name for p in (output/'artifacts').iterdir())
        try:
            native.replace_tensor(old,bytes(stale),old)
        except NativeRefusal as error:
            result['stale_word_refusal']=error.receipt
        else:
            raise RuntimeError('stale old word was accepted')
        before_calls = len(native.receipts)
        try:
            publish_inactive_f32(args.parent,'0'*64,core.KEY_A,old,native,output/'artifacts')
        except ValueError as error:
            result['wrong_artifact_identity']={'error':str(error),'native_calls':len(native.receipts)-before_calls}
        else:
            raise RuntimeError('wrong original artifact identity was accepted')
        if sorted(p.name for p in (output/'artifacts').iterdir()) != before_files:
            raise RuntimeError('negative path changed published artifact directory')
        result['native_receipts']=native.receipts
        result['native_calls']=len(native.receipts)
        result['runtime_identity']=native.runtime_identity
    for name in ('pretrained_head','child_first_only','child_last_only','child_full'):
        adapter={key:value.clone() for key,value in data['parent'].items()}
        if name=='pretrained_head':
            adapter['model.scorer.1.A'].zero_();adapter[core.KEY_A].zero_()
        else:
            layers=['1'] if name=='child_first_only' else ['3'] if name=='child_last_only' else ['1','3']
            for layer in layers:
                for factor in ('A','B'):
                    key='model.scorer.'+layer+'.'+factor
                    adapter[key]=data['child'][key].clone()
        scores=core.forward(data,adapter,list(range(32)))
        core.save(output/(name+'_logits.f32.bin'),scores.numpy().astype('<f4').tobytes())
        result['ablations'][name]={'metrics':all_metrics(scores),
            'argmax_changes_vs_parent':int((scores.argmax(-1)!=baseline.argmax(-1)).sum())}
        if name=='child_full':
            error=float((scores-data['recorded_child']).abs().max())
            if error>core.REPLAY_ATOL:raise RuntimeError('actual child replay differs')
            result['ablations'][name]['gpu_recorded_maxabs']=error
    selected_direct=frozen['selections'].get('direct')
    if selected_direct is not None:
        index=selected_direct['index']
        free=next(row for row in json.loads(fit_raw)['rows'] if row['family']=='unconstrained_diagnostic' and row['index']==index)
        adapter={key:value.clone() for key,value in data['parent'].items()}
        raw=(fit/free['A_file']).read_bytes()
        if core.sha(raw)!=free['A_sha256']:raise ValueError('unconstrained diagnostic identity differs')
        adapter[core.KEY_A]=torch.from_numpy(np.frombuffer(raw,dtype='<f4').copy().reshape(1,768))
        scores=core.forward_tail(data,adapter,hidden)
        result['unconstrained_diagnostic']={'metrics':all_metrics(scores),'budget':core.budget(data,adapter),
                                           'materialized_or_adopted':False}
    core.verify_pins(pins);core.verify_pins(native_pins);core.verify_pins(protocol['source_pins'])
    core.verify_pins(declared['source_pins']);core.verify_pins(metadata_pins)
    final_selector=json.loads((output/'OFFLINE_SELECTOR.private.json').read_text())
    if final_selector['sha256']!=core.PARENT_SHA:raise RuntimeError('final offline selector is not parent')
    result.update(status='PASS_REPLAY_ALL_CANDIDATES_REJECTED_FOR_ADOPTION',offline_selector_final=final_selector,
                  wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,
                  new_fit_or_gradient_steps=0,selected_candidates=sum(choice is not None for choice in frozen['selections'].values()),
                  process_crash_safe_rollback=False)
    core.save(output/'EVENTS.private.json',events)
    core.save(output/'RESULT.private.json',result)
    print(json.dumps({'status':result['status'],'native_calls':result['native_calls'],
        'parent':parent_metrics['all32'],'candidates':{key:value['metrics']['all32'] if 'metrics' in value else value for key,value in result['candidates'].items()},
        'wall_seconds':result['wall_seconds']}))

if __name__=='__main__':
    parser=core.input_arguments(argparse.ArgumentParser())
    parser.add_argument('--fit',required=True);parser.add_argument('--native',required=True)
    parser.add_argument('--compiler',required=True)
    main(parser.parse_args())
