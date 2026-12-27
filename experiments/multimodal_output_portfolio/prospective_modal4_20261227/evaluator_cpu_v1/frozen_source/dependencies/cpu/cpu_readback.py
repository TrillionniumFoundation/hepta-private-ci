"""Expand every saved CPU tensor return without a model or candidate import."""
import hashlib
import math
from pathlib import Path
import struct
from gpu_io import checked, descriptor, need, parse, stable, canonical
from erp_words import decode_capture, pooling_pair_words
from n4_return_pack import RecordReader, parse_json
from n4_return_reader import _index, _expand_capture


def tensor_domains(value):
    if type(value) in (tuple, list):
        for v in value: tensor_domains(v)
    elif type(value) is dict:
        if value.get('kind') == 'torch-tensor-values-v1':
            widths = {'torch.float32': 4, 'torch.float64': 8, 'torch.float16': 2, 'torch.bfloat16': 2,
                'torch.int64': 8, 'torch.int32': 4, 'torch.int16': 2, 'torch.int8': 1, 'torch.uint8': 1, 'torch.bool': 1}
            raw, shape, dtype = value['contiguous_value_bytes'], value['shape'], value['dtype']
            need(type(raw) is bytes and type(shape) is tuple and all(type(n) is int and n >= 0 for n in shape)
                 and dtype in widths and value['device'] == 'cpu' and value['layout'] == 'torch.strided'
                 and value['byteorder'] == 'little' and len(value['stride']) == len(shape)
                 and math.prod(shape) * widths[dtype] == len(raw) == value['nbytes']
                 and hashlib.sha256(raw).hexdigest() == value['sha256'], 'Complete CPU tensor descriptor and words')
        elif value.get('kind') == 'numpy-values-v1':
            import numpy as np
            dtype = np.dtype(value['dtype']); shape = value['shape']; raw = value['value_bytes']
            need(not dtype.hasobject and dtype.fields is None and type(shape) is tuple
                 and all(type(n) is int and n >= 0 for n in shape) and type(raw) is bytes
                 and math.prod(shape)*dtype.itemsize == len(raw), 'Complete numeric NumPy word descriptor')
        for v in value.values(): tensor_domains(v)


def complete_readback(output, result, ledger):
    root = Path(output); records = root / 'returns'
    index = _index(records)
    need(len(index['captures']) == 203 and len(index['events']) == 86 and index['frame_count'] == 289,
         'Complete 28 CPU profile capture/event/frame cardinality')
    expected_names = {'cpu_complete_public_inputs','encoder_admitted_original_assets',
        'encoder_actual_transformer_sources','encoder_processor_loaded','encoder_model_loading_return',
        'encoder_final_assets_and_counts','complete_cpu_encoder_return'}
    expected_names.update('encoder_f32_return_%03d' % j for j in range(28))
    expected_names.update('encoder_request_%06d' % n for n in range(1,85))
    expected_names.update('encoder_return_%06d_%s' % (n,('processor','model_forward','pooling')[(n-1)%3]) for n in range(1,85))
    need(set(index['captures']) == expected_names, 'Every actual declared load/request/return/F32/final capture present')
    need(ledger['requested_calls'] == 84 and ledger['requested_not_attempted'] == 0 and ledger['open_call'] is None,
         'Every declared CPU call actually returned')
    reader = RecordReader(index['path']); retained = {}; returns = {}; requests = set(); originals = []
    try:
        for name, target in index['captures'].items():
            expanded = _expand_capture(target, index, reader)
            value = decode_capture(expanded); tensor_domains(value)
            originals.append({'name': name, 'frame_sequence': target['frame_sequence'], 'saved_manifest': target,
                              'expanded_manifest': descriptor(canonical(expanded['manifest']))})
            if name.startswith('encoder_request_'):
                requests.add(name); number = int(name.rsplit('_',1)[1]); j = (number-1)//3
                phase = (number-1)%3; mode = j%4
                original_input = retained['cpu_complete_public_inputs']['original_observed_payloads'][j]
                if phase == 0:
                    need(value['mode'] == mode and value['actual_observed_bytes'] == original_input,
                         'Actual processor request consumes this exact public payload')
                elif phase == 1:
                    need(value['mode'] == mode and value['input_sha256'] == hashlib.sha256(original_input).hexdigest()
                         and value['model_revision'] == 'f9972ac22e696a105c482202646979e33e4b5a1e'
                         and value['explicit_extra_model_kwargs'] == {}, 'Exact declared model request')
                else:
                    need(value == {'model_call_id':number-1,'input_sha256':hashlib.sha256(original_input).hexdigest()},
                         'Pooling belongs to the immediately completed actual forward')
            elif name.startswith('encoder_return_'):
                number, role = value['id'], value['role']; need(number not in returns, 'One actual return per call')
                returns[number] = {'role': role, 'pair': pooling_pair_words(value['value']) if role == 'pooling' else None}
            else: retained[name] = value
        events = [parse_json(reader.raw(x, x['sha256'])) for x in index['events']]
    finally: reader.close()
    # Events are literal original begin headers, not inferred from snapshots.
    intents = [e['data'] for e in events if e['tag'] == 'encoder_call_intent']
    need(len(intents) == 84 and len(returns) == 84 and len(requests) == 84, 'Complete saved requests/intents/returns')
    need([e['tag'] for e in events[:2]] == ['encoder_processor_load_intent', 'encoder_model_load_intent'], 'Two actual loading intents')
    for n, intent in enumerate(intents, 1):
        role = ('processor', 'model_forward', 'pooling')[(n - 1) % 3]
        name = 'encoder_request_%06d' % n
        need(intent == {'id': n, 'role': role, 'request_capture': name} and name in requests
             and returns[n]['role'] == role, 'Original fixed three-stage order')
        row = ledger['completed_returns'].get(str(n), ledger['completed_returns'].get(n))
        need(row is not None and row['recorded'] is True and row['durable'] is True
             and row['capture'] == 'encoder_return_%06d_%s' % (n, role), 'Returned and actual durable ledger converge')
    for role in ('processor', 'model_forward', 'pooling'):
        need(ledger['counts'][role] == {'attempted': 28, 'returned': 28, 'recorded': 28, 'durable': 28, 'retained': 28}, 'All actual stage frontiers')
    public = retained['cpu_complete_public_inputs']['manifest']
    source_inputs = retained['cpu_complete_public_inputs']
    need(parse(source_inputs['binding_original']) == source_inputs['binding']
         and descriptor(source_inputs['binding_original']) == result['binding']
         and parse(source_inputs['public_manifest_original']) == public
         and descriptor(source_inputs['public_manifest_original']) == {k:result['public_manifest'][k] for k in ('bytes','sha256')}
         and descriptor(source_inputs['source_public_manifest_original']) == {k:public['source_public_manifest'][k] for k in ('bytes','sha256')},
         'Complete original request and both public manifests inside the typed journal')
    need(retained['complete_cpu_encoder_return'] == result and len(result['rows']) == len(public['rows']) == 7, 'Complete typed final result')
    pairs = []; towers = {'vision':0,'audio':0,'language':0}
    for i, row in enumerate(result['rows']):
        for mode, key in enumerate(('text', 'image', 'audio', 'video')):
            j = i * 4 + mode; pair = row['embeddings'][key]
            raw = checked(root / pair['file']['path'], pair['file'], 6144)
            words = struct.unpack('<1536f', raw)
            need(len(raw) == 6144 and all(math.isfinite(v) for v in words)
                 and abs(math.sqrt(sum(v*v for v in words[768:])) - 1) <= 1e-5, 'Original finite 768+768 F32 pair and tolerance')
            need(pair['mode'] == mode and pair['input_sha256'] == public['rows'][i]['observed'][mode]['sha256']
                 and pair['raw_f32_sha256'] == hashlib.sha256(raw[:3072]).hexdigest()
                 and pair['unit_f32_sha256'] == hashlib.sha256(raw[3072:]).hexdigest(), 'Pair modality/source/full halves')
            actual = retained['encoder_f32_return_%03d' % j]
            need(actual['raw_and_unit_f32le'] == returns[(j+1)*3]['pair'] == raw
                 and actual['input_sha256'] == pair['input_sha256'] and actual['mode'] == mode
                 and actual['shape'] == (2, 768), 'Actual pooling output bytes equal complete exported pair')
            delta = {'vision':int(mode in (1,3)),'audio':int(mode==2),'language':1}
            need(actual['towers_before'] == towers and pair['towers'] == delta,
                 'Actual ordered modality tower prefix')
            towers = {k:towers[k]+delta[k] for k in towers}
            need(actual['towers_after'] == towers, 'Actual modality tower hook return at this input')
            observed = retained['cpu_complete_public_inputs']['original_observed_payloads'][j]
            need(descriptor(observed) == {k: public['rows'][i]['observed'][mode][k] for k in ('bytes','sha256')}, 'Original observed public payload full readback')
            pairs.append({'ordinal': i, 'mode': mode, **pair})
    need(result['final']['actual_foundation_forwards'] == 28
         and result['final']['towers'] == towers == {'vision': 14, 'audio': 7, 'language': 28}
         and result['final']['calls'] == ledger['counts'] and result['final']['complete'] is True
         and result['final']['target_accesses'] == 0 and result['final']['model_parameters_trained'] is False,
         'Actual full modality tower/call totals and fixed model')
    return {'schema': 'ndu.cpu28.complete-typed-readback.v1', 'passed': True, 'captures': 203, 'events': 86,
            'frames': 289, 'named_calls': 84, 'full_pairs': 28, 'capture_identities': originals,
            'whole_journal': {'bytes': index['bytes'], 'sha256': index['sha256']},
            'durability_checkpoint': index['durability_checkpoint'], 'pairs': pairs,
            'all_original_tensor_bytes_read': True, 'new_model_or_pooling_calls': 0}
