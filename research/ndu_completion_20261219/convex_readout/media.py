"""Fixed existing bank and canonical codecs, with train-only readout targets."""
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np
from solver import Block

HERE = Path(__file__).parent
MODES = ('text', 'image', 'audio', 'video')
EXTS = ('txt', 'png', 'wav', 'avi')
TRAIN = list(range(8, 16))
EVAL = list(range(8))
BANK_SHA = '909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c'
CODEC_SHA = '628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36'
AUDIT_SHA = '108c3b898b8bd813f4cdd1b3e0a953964646a5e61187bbdfedbd415e1a7bf702'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def module(name, path, expected):
    assert sha(path.read_bytes()) == expected, name
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


CODEC = module('frozen_readout_codec', HERE.parent/'persistent_s32/task/sources/neural_media_codecs.py', CODEC_SHA)
AUDIT = module('frozen_readout_arithmetic', HERE.parent/'scientific_results/independent_review/audit_s32.py', AUDIT_SHA)


def checked(bank, entry):
    raw = (bank/entry['name']).read_bytes()
    assert len(raw) == entry['bytes'] and sha(raw) == entry['sha256'], entry['name']
    return raw


def load_inputs(bank):
    raw = (bank/'BANK_MANIFEST.json').read_bytes()
    assert sha(raw) == BANK_SHA
    manifest = json.loads(raw)
    packets = sorted(manifest['packets'], key=lambda p:p['embedding']['name'])
    assert len(packets) == 16
    embeddings, inputs = [], []
    for i, packet in enumerate(packets):
        assert packet['embedding']['name'] == f'packets/{i:02}/unit4x768.f32le'
        assert packet['split'] == ('train' if i in TRAIN else 'eval')
        assert packet['mask'] == [1, 1, 1, 1]
        embeddings.append(np.frombuffer(checked(bank, packet['embedding']), dtype='<f4').reshape(4, 768))
        inputs.append([checked(bank, entry) for entry in packet['inputs']])
    assert not ({packets[i]['participant_id'] for i in TRAIN}
                & {packets[i]['participant_id'] for i in EVAL})
    return packets, np.array(embeddings, dtype=np.float64).reshape(16, -1), inputs


def arrays(raws):
    text = CODEC.decode(0, raws[0])
    assert CODEC.output_complete(0, text)
    tokens = list(text[1])+[256]*(64-len(text[1]))
    outputs = [np.eye(257, dtype=np.float64)[tokens]]
    for mode in range(1, 4):
        decoded = CODEC.decode(mode, raws[mode]); assert CODEC.output_complete(mode, decoded)
        values = np.array(decoded[1], dtype=np.float64)
        outputs.append(values/32768 if mode == 2 else values/127.5-1)
    return outputs


def design(embeddings, name):
    if name == 'constant':
        return np.ones((16, 1)), {'mean':[], 'scale':1.0}
    if name == 'raw':
        state, mean, scale = embeddings/2, np.zeros(3072), 2.0
    elif name == 'centered':
        mean = embeddings[TRAIN].mean(axis=0)
        scale = float(np.sqrt(np.mean(np.sum((embeddings[TRAIN]-mean)**2, axis=1))))
        assert scale > 0
        state = (embeddings-mean)/scale
    else:
        raise ValueError('unknown feature design')
    return np.concatenate([state, np.ones((16, 1))], axis=1)/np.sqrt(2), {
        'mean':mean.tolist(), 'scale':scale}


def training_blocks(bank, packets, input_arrays, residual):
    # Only the eight declared training targets are opened here.
    target_arrays, lengths = [], []
    for i in TRAIN:
        raws = [checked(bank, entry) for entry in packets[i]['targets']]
        target_arrays.append(arrays(raws)); lengths.append(len(raws[0])+1)
    lengths = np.array(lengths)
    blocks = []
    for position in range(64):
        expected = np.stack([row[0][position] for row in target_arrays])
        if residual:
            expected -= np.stack([input_arrays[i][0][position] for i in TRAIN])
        weights = np.where(position < lengths, 64/lengths, 0)
        blocks.append(Block(0, expected, weights, 128.0))
    for mode in range(1, 4):
        expected = np.stack([row[mode] for row in target_arrays])
        if residual:
            expected -= np.stack([input_arrays[i][mode] for i in TRAIN])
        blocks.append(Block(mode, expected, np.ones(8), 4.0*expected.shape[1]))
    return blocks


def emitted(predicted, input_arrays, residual, index):
    values = [np.stack([row[index] for row in predicted[:64]])]
    values += [row[index] for row in predicted[64:]]
    outputs = []
    for mode, value in enumerate(values):
        if residual:
            value = value+input_arrays[index][mode]
        value = np.asarray(value, dtype=np.float32)
        assert np.isfinite(value).all()
        if mode == 0:
            output = CODEC.emit(mode, CODEC.utf8_tokens(value.tolist()))
        else:
            output = CODEC.emit(mode, np.clip(value, -1, 1).tolist())
        assert CODEC.output_complete(mode, CODEC.decode(mode, output))
        outputs.append(output)
    return outputs


def quality_record(outputs, targets, indices):
    from fractions import Fraction as F
    decoded = [[CODEC.decode(m, outputs[i][m]) for m in range(4)] for i in indices]
    expected = [[CODEC.decode(m, targets[i][m]) for m in range(4)] for i in indices]
    scores = [[CODEC.quality(m, row[m], target[m]) for m in range(4)]
              for row, target in zip(decoded, expected)]
    utility = [CODEC.joint_quality(row) for row in scores]
    matrices, retrieval = [], []
    for m in range(4):
        matrix = [[CODEC.quality(m, actual[m], target[m]) for target in expected]
                  for actual in decoded]
        credits = [F(1, sum(q == max(row) for q in row)) if row[i] == max(row) else F(0)
                   for i, row in enumerate(matrix)]
        retrieval.append(AUDIT.qrecord(sum(credits)/len(indices)))
        matrices.append([[AUDIT.pair(q) for q in row] for row in matrix])
    return {'packet_indices':indices, 'quality_by_packet':[[AUDIT.pair(q) for q in row] for row in scores],
            'mean_quality':[AUDIT.qrecord(sum(row[m] for row in scores)/len(indices)) for m in range(4)],
            'joint_mean':AUDIT.qrecord(sum(utility)/len(indices)),
            'joint_ce':AUDIT.interval_record(AUDIT.ce_enclosure(tuple((1, q) for q in utility))),
            'net_ce_one_emission':AUDIT.interval_record(AUDIT.ce_enclosure(tuple((1, q-CODEC.fee(0)) for q in utility))),
            'logical_fee':AUDIT.qrecord(CODEC.fee(0)), 'dynamic_policy_executed':False,
            'fractional_top1':retrieval, 'cross_target_matrices':matrices,
            'exact_text_matches':sum(outputs[i][0] == targets[i][0] for i in indices),
            'text_bytes_hex':[outputs[i][0].hex() for i in indices],
            'unique_payload_counts':[len({outputs[i][m] for i in indices}) for m in range(4)]}
