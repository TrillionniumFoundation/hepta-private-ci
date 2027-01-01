"""Six fixed full forwards, only after the separate original admission.

Import performs no Torch import, checkpoint load, model call, fitting or editing.
The controller supplies a verified cell, sealed input plan, bounded writer and
shared failure ledger. No labels or oracle values enter this module.
"""
from pathlib import Path
import hashlib
import math
import struct
import sys

INPUTS = ('input_ids', 'attention_mask', 'marker_pos', 'marker_mask', 'qtype')
REFERENCE_NAMES = ('scorer1_input', 'scorer3_input', 'act_input', 'act2_input',
                   'price_logits', 'action_logits', 'raw_price_probs')
OBSERVATION_NAMES = ('encoder_cls_and_markers', 'pre_layernorm_markers')
CALL_AXIS = ((0, 0), (0, 1), (15, 0), (15, 1), (31, 0), (31, 1))
SHAPES = {'scorer1_input': [1, 7, 768], 'scorer3_input': [1, 7, 768],
          'act_input': [1, 772], 'act2_input': [1, 256],
          'price_logits': [1, 7], 'action_logits': [1, 2],
          'raw_price_probs': [1, 7], 'encoder_cls_and_markers': [1, 8, 768],
          'pre_layernorm_markers': [1, 7, 768]}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def read_saved(root, descriptor):
    name = descriptor['name']
    need(Path(name).name == name, 'FIXED_INPUT_BASENAME')
    path = Path(root) / name
    need(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1,
         'FIXED_REGULAR_SINGLE_LINK_INPUT')
    need(0 < descriptor['bytes'] <= 65536 and path.stat().st_size == descriptor['bytes'],
         'FIXED_SMALL_INPUT_LENGTH')
    raw = path.read_bytes()
    need(len(raw) == descriptor['bytes'] and
         hashlib.sha256(raw).hexdigest() == descriptor['sha256'], 'FIXED_INPUT_HASH')
    return raw


def tensor_words(torch, tensor, shape):
    need(tensor.dtype == torch.float32 and list(tensor.shape) == shape,
         'ACTUAL_F32_TENSOR_INTERFACE')
    # Preserve actual F32 words, without a cast or merged representation.
    cpu = tensor.detach().contiguous().view(torch.uint8).cpu()
    return cpu.numpy().tobytes(order='C')


def comparison(actual, reference):
    need(len(actual) == len(reference) and len(actual) % 4 == 0, 'WORD_COMPARISON_SHAPE')
    count = len(actual) // 4
    x = struct.unpack('<' + 'f' * count, actual)
    y = struct.unpack('<' + 'f' * count, reference)
    finite = all(math.isfinite(v) for v in x + y)
    mismatch = sum(actual[4*i:4*i+4] != reference[4*i:4*i+4] for i in range(count))
    return {'words': count, 'word_mismatches': mismatch,
            'byte_identical': actual == reference, 'all_finite': finite,
            'max_absolute_difference_F64_display': max((abs(a-b) for a, b in zip(x, y)), default=0.0)
            if finite else None}


def parameter_words(torch, cell):
    state = cell.trainable_state()
    wanted = {'model.scorer.1.A': [2, 768], 'model.scorer.1.B': [4, 2],
              'model.scorer.3.A': [1, 768], 'model.scorer.3.B': [1, 1],
              'model.act_head.2.A': [1, 64], 'model.act_head.2.B': [2, 1]}
    need(set(state) == set(wanted), 'SIX_FROZEN_CHILD_PARAMETER_KEYS')
    return {name: tensor_words(torch, state[name], wanted[name]) for name in sorted(wanted)}


def capture(torch, cell, plan, input_root, writer, ledger):
    need(sys.byteorder == 'little', 'LITTLE_ENDIAN_HOST_REQUIRED')
    need([(x['index'], x['repeat']) for x in plan['call_axis']] == list(CALL_AXIS),
         'UNCHANGED_SIX_CALL_AXIS')
    need(set(plan['rows']) == {'0', '15', '31'}, 'THREE_PREDECLARED_INPUTS')
    need(not cell.training and not cell.model.training, 'EVAL_MODE_REQUIRED')
    need(all(not module.training for module in cell.model.modules()), 'ALL_MODULES_EVAL')
    before = parameter_words(torch, cell)
    need({k: hashlib.sha256(v).hexdigest() for k, v in before.items()} ==
         plan['adapter_tensor_raw_sha256'], 'CURRENT_ADAPTER_ACTUAL_WORDS')
    ledger.update(call_intents=0, full_model_started=0, full_model_returned=0, observers_completed=0,
                  derived_raw_softmax_started=0, derived_raw_softmax_returned=0,
                  encoder_hook_returns=0, runtime_warmups=0, optimizer_steps=0,
                  experimental_parameter_edits=0)
    state, handles, records, repeats = {}, [], [], {}

    def store(name, value):
        need(name not in state['captures'], 'HOOK_CALLED_MORE_THAN_ONCE:' + name)
        need(value.dtype == torch.float32 and list(value.shape) == SHAPES[name],
             'HOOK_F32_SHAPE:' + name)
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

    modules = {'scorer1_input': cell.model.scorer[1],
               'scorer3_input': cell.model.scorer[3],
               'act_input': cell.model.act_head[0],
               'act2_input': cell.model.act_head[2],
               'pre_layernorm_markers': cell.model.scorer[0]}
    try:
        for name, module in modules.items():
            handles.append(module.register_forward_pre_hook(pre(name)))
        handles.append(cell.model.encoder.register_forward_hook(encoder_hook))
        for ordinal, (index, repeat) in enumerate(CALL_AXIS):
            row = plan['rows'][str(index)]
            descriptors = row['inputs']
            need(set(descriptors) == set(INPUTS), 'FIVE_INPUT_TENSORS_ONLY')
            batch = {}
            for name in INPUTS:
                descriptor = descriptors[name]
                dtype = torch.bool if name == 'marker_mask' else torch.int64
                need(descriptor['dtype'] == str(dtype) and descriptor['byte_order'] == 'little',
                     'SAVED_INPUT_DTYPE')
                raw = read_saved(input_root, descriptor)
                cpu = torch.frombuffer(bytearray(raw), dtype=dtype).reshape(descriptor['shape'])
                batch[name] = cpu.to(device='cpu', non_blocking=False)
            references = {name: read_saved(input_root, row['references'][name])
                          for name in REFERENCE_NAMES}
            state.clear()
            state.update(captures={}, length=row['sequence_length'],
                         encoder_indices=torch.tensor([0] + row['marker_positions'],
                                                      dtype=torch.int64, device='cpu'))
            ledger['call_intents'] += 1
            writer.json(f'CALL_{ordinal:02}_INTENT.json', {
                'index': index, 'repeat': repeat, 'row_id': row['row_id'],
                'input_id': row['input_id'], 'ledger': dict(ledger),
                'input_profile': 'EXACT_SAVED_FIVE_TENSORS_NO_RETOKENIZATION'})
            with torch.no_grad():
                # Invocation attempted after the durable intent, so an output
                # failure before this statement is not counted as a model call.
                ledger['full_model_started'] += 1
                logits, action = cell(**batch)
            ledger['full_model_returned'] += 1
            writer.json(f'CALL_{ordinal:02}_RETURNED.json', {'ledger': dict(ledger)})
            # Extra seven-element softmax, explicitly outside the six model calls.
            ledger['derived_raw_softmax_started'] += 1
            with torch.no_grad():
                probs = torch.softmax(logits.detach(), -1)
            ledger['derived_raw_softmax_returned'] += 1
            state['captures'].update(price_logits=logits.detach(), action_logits=action.detach(),
                                     raw_price_probs=probs.detach())
            need(set(state['captures']) == set(REFERENCE_NAMES + OBSERVATION_NAMES),
                 'COMPLETE_FIXED_OBSERVATION_SET')
            artifacts, checks, repeated, words = {}, {}, {}, {}
            for name in REFERENCE_NAMES + OBSERVATION_NAMES:
                raw = tensor_words(torch, state['captures'][name], SHAPES[name])
                words[name] = raw
                artifacts[name] = writer.blob(f'CALL_{ordinal:02}_{name}.f32le.bin', raw)
                if name in references:
                    checks[name] = comparison(raw, references[name])
                if repeat:
                    repeated[name] = comparison(raw, repeats[index][name])
            if not repeat:
                repeats[index] = words
            # CPU operators and completed byte copies are synchronous.
            # This explicitly new CPU epoch makes no GPU synchronization call.
            ledger['observers_completed'] += 1
            record = {'ordinal': ordinal, 'index': index, 'repeat': repeat,
                      'artifacts': artifacts, 'old_saved_word_checks': checks,
                      'same_worker_repeat_checks': repeated, 'ledger': dict(ledger),
                      'historical_saved_outputs_all_bitmatch': all(
                          v['byte_identical'] and v['all_finite'] for v in checks.values()),
                      'repeat_all_bitmatch': all(v['byte_identical'] and v['all_finite']
                                                for v in repeated.values()) if repeat else None}
            writer.json(f'CALL_{ordinal:02}_RESULT.json', record)
            records.append(record)
            # Negative checks never trigger a new backend, tolerance or redraw.
            state.clear()
            del batch, logits, action, probs, words
        after = parameter_words(torch, cell)
        need(after == before, 'CURRENT_CHILD_WORDS_CHANGED_WITHOUT_EDIT')
        ledger['final_frozen_base_check_started'] = 1
        cell.assert_frozen()
        ledger['final_frozen_base_check_returned'] = 1
        need(ledger['full_model_started'] == ledger['full_model_returned'] ==
             ledger['encoder_hook_returns'] == ledger['observers_completed'] == 6,
             'FIXED_COMPLETE_MODEL_COST_AXIS')
        return {'records': records, 'ledger': dict(ledger),
                'all_historical_word_checks_passed': all(r['historical_saved_outputs_all_bitmatch'] for r in records),
                'all_repeat_word_checks_passed': all(r['repeat_all_bitmatch'] for r in records if r['repeat']),
                'adapter_words_unchanged': True, 'actual_accuracy_claimed': False,
                'production_adoption': False, 'WATCH226_used': False}
    finally:
        for handle in reversed(handles):
            handle.remove()
