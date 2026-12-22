"""One fixed 72-input arm; no model/label import at module import time."""
from pathlib import Path
import hashlib
import math
import struct
import sys

INPUTS = ('input_ids', 'attention_mask', 'marker_pos', 'marker_mask', 'qtype')
NAMES = ('scorer1_input', 'scorer3_input', 'act_input', 'act2_input', 'price_logits',
         'action_logits', 'raw_price_probs', 'encoder_cls_and_markers', 'pre_layernorm_markers')
SHAPES = {'scorer1_input': [1, 7, 768], 'scorer3_input': [1, 7, 768],
          'act_input': [1, 772], 'act2_input': [1, 256], 'price_logits': [1, 7],
          'action_logits': [1, 2], 'raw_price_probs': [1, 7],
          'encoder_cls_and_markers': [1, 8, 768], 'pre_layernorm_markers': [1, 7, 768]}
COUNT_KEYS = ('call_intents', 'full_model_started', 'full_model_returned', 'observers_completed',
              'derived_raw_softmax_started', 'derived_raw_softmax_returned', 'encoder_hook_returns',
              'input_rows_validated', 'final_frozen_base_check_started', 'final_frozen_base_check_returned')

def need(value, reason):
    if not value: raise ValueError(reason)

def read_saved(root, descriptor):
    from cloud_support import read_bound
    need(Path(descriptor['name']).name == descriptor['name'], 'FIXED_INPUT_BASENAME')
    return read_bound(Path(root) / descriptor['name'], descriptor, 65536)

def tensor_words(torch, tensor, shape):
    need(tensor.dtype == torch.float32 and list(tensor.shape) == shape
         and tensor.device.type == 'cpu', 'ACTUAL_CPU_F32_TENSOR_INTERFACE')
    cpu = tensor.detach().contiguous().view(torch.uint8).cpu()
    return cpu.numpy().tobytes(order='C')

def parameter_words(torch, cell, descriptors):
    state = cell.trainable_state()
    need(set(state) == set(descriptors), 'EXACT_ARM_PARAMETER_KEYS')
    out = {name: tensor_words(torch, state[name], descriptors[name]['shape']) for name in sorted(state)}
    need({k: hashlib.sha256(v).hexdigest() for k, v in out.items()} ==
         {k: v['sha256'] for k, v in descriptors.items()}, 'ACTUAL_ARM_PARAMETER_WORDS')
    return out

def capture(torch, cell, plan, arm, input_root, writer, ledger):
    need(sys.byteorder == 'little' and arm in ('parent', 'child'), 'FIXED_CPU_ARM')
    need([r['index'] for r in plan['rows']] == list(range(72)), 'ALL_FIXED_72_INPUTS')
    need(all(not module.training for module in cell.modules()), 'ALL_MODULES_EVAL')
    need(all(ledger[k] == 0 for k in COUNT_KEYS), 'NEW_ARM_ZERO_COUNTERS')
    descriptors = plan['arms'][arm]['tensor_words']
    before = parameter_words(torch, cell, descriptors)
    state, handles, records = {}, [], []

    def store(name, value):
        need(name not in state['captures'], 'HOOK_CALLED_MORE_THAN_ONCE:' + name)
        need(value.dtype == torch.float32 and list(value.shape) == SHAPES[name], 'HOOK_F32_SHAPE:' + name)
        state['captures'][name] = value.detach().clone()

    def pre(name):
        def callback(_module, args):
            need(len(args) >= 1, 'PREHOOK_INPUT')
            store(name, args[0])
        return callback

    def encoder_hook(_module, _args, output):
        ledger['encoder_hook_returns'] += 1
        h = output.last_hidden_state
        need(list(h.shape) == [1, state['length'], 768], 'ENCODER_FULL_SEQUENCE_INTERFACE')
        store('encoder_cls_and_markers', h.index_select(1, state['encoder_indices']))

    modules = {'scorer1_input': cell.model.scorer[1], 'scorer3_input': cell.model.scorer[3],
               'act_input': cell.model.act_head[0], 'act2_input': cell.model.act_head[2],
               'pre_layernorm_markers': cell.model.scorer[0]}
    try:
        for name, module in modules.items():
            handles.append(module.register_forward_pre_hook(pre(name)))
        handles.append(cell.model.encoder.register_forward_hook(encoder_hook))
        for row in plan['rows']:
            index = row['index']; tag = f'{arm}_{index:03d}'
            need(set(row['inputs']) == set(INPUTS), 'FIVE_TENSORS_ONLY')
            batch = {}
            for name in INPUTS:
                descriptor = row['inputs'][name]
                dtype = torch.bool if name == 'marker_mask' else torch.int64
                need(descriptor['dtype'] == str(dtype) and descriptor['byte_order'] == 'little',
                     'SAVED_INPUT_DTYPE')
                raw = read_saved(input_root, descriptor)
                batch[name] = torch.frombuffer(bytearray(raw), dtype=dtype).reshape(descriptor['shape'])
            length = row['inputs']['input_ids']['shape'][1]
            need(list(batch['input_ids'].shape) == list(batch['attention_mask'].shape) == [1, length]
                 and list(batch['marker_pos'].shape) == list(batch['marker_mask'].shape) == [1, 7]
                 and list(batch['qtype'].shape) == [1], 'FIXED_INPUT_SHAPES')
            need(bool((batch['marker_mask'] == True).all()) and bool((batch['qtype'] == 0).all())
                 and bool((batch['marker_pos'] >= 0).all()) and bool((batch['marker_pos'] < length).all()),
                 'FIXED_LEGAL_MARKERS_AND_QTYPE')
            ledger['input_rows_validated'] += 1
            state.clear()
            state.update(captures={}, length=length,
                         encoder_indices=torch.cat((torch.zeros(1, dtype=torch.int64),
                                                    batch['marker_pos'].reshape(7))))
            ledger['call_intents'] += 1
            writer.json(tag + '_INTENT.json', {'arm': arm, 'index': index, 'ledger': dict(ledger),
                                              'input_profile': 'EXACT_SAVED_FIVE_TENSORS'})
            with torch.no_grad():
                ledger['full_model_started'] += 1
                logits, action = cell(**batch)
            ledger['full_model_returned'] += 1
            writer.json(tag + '_RETURNED.json', {'arm': arm, 'index': index, 'ledger': dict(ledger)})
            ledger['derived_raw_softmax_started'] += 1
            with torch.no_grad():
                probs = torch.softmax(logits.detach(), -1)
            ledger['derived_raw_softmax_returned'] += 1
            state['captures'].update(price_logits=logits.detach(), action_logits=action.detach(),
                                     raw_price_probs=probs.detach())
            need(set(state['captures']) == set(NAMES), 'COMPLETE_NINE_OBSERVATIONS')
            artifacts, finite = {}, {}
            for name in NAMES:
                raw = tensor_words(torch, state['captures'][name], SHAPES[name])
                artifacts[name] = writer.blob(tag + '_' + name + '.f32le.bin', raw)
                finite[name] = all(math.isfinite(v[0]) for v in struct.iter_unpack('<f', raw))
            ledger['observers_completed'] += 1
            record = {'arm': arm, 'index': index, 'artifacts': artifacts,
                      'finite': finite, 'all_finite': all(finite.values()), 'ledger': dict(ledger)}
            writer.json(tag + '_RESULT.json', record)
            records.append(record)
            state.clear()
            del batch, logits, action, probs
        after = parameter_words(torch, cell, descriptors)
        need(after == before, 'ARM_WORDS_CHANGED_WITHOUT_EDIT')
        ledger['final_frozen_base_check_started'] += 1
        cell.assert_frozen()
        ledger['final_frozen_base_check_returned'] += 1
        need(all(ledger[k] == 72 for k in COUNT_KEYS[:8]), 'EXACT_72_ARM_CALLS')
        return {'arm': arm, 'records': records, 'ledger': dict(ledger),
                'all_finite': all(r['all_finite'] for r in records), 'adapter_words_unchanged': True,
                'frozen_base_hash_check_returned': True,
                'parameter_word_snapshot_bytes': sum(map(len, before.values())) * 2,
                'frozen_parameter_hash_bytes': sum(p.numel()*p.element_size()
                    for p in cell.model.parameters() if not p.requires_grad)}
    finally:
        state.clear()
        for handle in reversed(handles): handle.remove()
