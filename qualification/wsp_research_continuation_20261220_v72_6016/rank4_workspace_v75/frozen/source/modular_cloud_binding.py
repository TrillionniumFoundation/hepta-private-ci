"""Source-only fixed original72 binding. No tensor floating-point decoding."""
from pathlib import Path
import hashlib
import json
import struct

PARENT = '52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'
CURRENT = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
BASE = '24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7'
KEY = 'wsp601614-pocket4-rank4-mod65521-workspace-v75'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError('duplicate JSON key')
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs, parse_float=str)


def factors(raw):
    if len(raw) < 8:
        raise ValueError('short adapter')
    n = struct.unpack_from('<Q', raw)[0]
    if not 0 < n < len(raw)-8 or n > 65536:
        raise ValueError('adapter header extent')
    header = parse(raw[8:8+n])
    out = {}
    extents = []
    for name, meta in header.items():
        if name == '__metadata__':
            continue
        lo, hi = meta['data_offsets']
        if type(lo) is not int or type(hi) is not int or not 0 <= lo < hi <= len(raw)-8-n:
            raise ValueError('adapter factor extent')
        if meta['dtype'] != 'F32':
            raise ValueError('adapter factor dtype')
        body = raw[8+n+lo:8+n+hi]
        count = 1
        for d in meta['shape']:
            if type(d) is not int or d <= 0:
                raise ValueError('factor dimension')
            count *= d
        if len(body) != 4 * count:
            raise ValueError('factor size')
        extents.append((lo, hi))
        out[name] = {'shape': meta['shape'], 'bytes': body}
    extents.sort()
    if not extents or extents[0][0] != 0 or extents[-1][1] != len(raw)-8-n:
        raise ValueError('complete adapter data extent')
    if any(a[1] != b[0] for a, b in zip(extents, extents[1:])):
        raise ValueError('adapter gap/overlap')
    return out


def admit(protocol_path, input_root, source_root):
    protocol_path = Path(protocol_path).resolve()
    raw = protocol_path.read_bytes()
    q = parse(raw)
    if q['key'] != KEY or q['schema'] != 'pocket4.modular-fullrank.protocol.v1':
        raise ValueError('diagnostic identity')
    input_root = Path(input_root).resolve(strict=True)
    source_root = Path(source_root).resolve(strict=True)
    data = {}
    for role, pin in q['inputs'].items():
        name = pin['name']
        if type(name) is not str or Path(name).name != name or name in ('', '.', '..'):
            raise ValueError('fixed flat input name')
        p = input_root / name
        if not p.is_absolute() or p.is_symlink() or p.resolve() != p:
            raise ValueError('input path')
        v = p.read_bytes()
        if len(v) != pin['bytes'] or sha(v) != pin['sha256']:
            raise ValueError('input pin:' + role)
        data[role] = v
    for name, pin in q['sources'].items():
        member = pin['name']
        if member != 'source/' + name or Path(name).name != name:
            raise ValueError('fixed source member')
        p = source_root / member
        if p.is_symlink() or p.resolve() != p:
            raise ValueError('source path')
        v = p.read_bytes()
        if len(v) != pin['bytes'] or sha(v) != pin['sha256']:
            raise ValueError('source pin:' + name)
    if sha(data['parent_adapter']) != PARENT or sha(data['current_adapter']) != CURRENT:
        raise ValueError('complete adapter identity')
    fs = {role: factors(data[role + '_adapter']) for role in ('parent', 'current')}
    for role in fs:
        for suffix, shape in [('A', [2, 768]), ('B', [4, 2])]:
            if fs[role]['model.scorer.1.' + suffix]['shape'] != shape:
                raise ValueError('original scorer1 factor shape')
    rank = parse(data['prior_factor_rank'])
    if rank['status'] != 'PASSED' or rank['parent_sha256'] != PARENT or rank['child_sha256'] != CURRENT:
        raise ValueError('prior factor rank origin')
    if [rank['scorer.1'][name]['rank'] for name in ['B_parent', 'B_current', 'B_parent_current_join']] != [2, 2, 4]:
        raise ValueError('joint B injectivity premise')
    for role in ('parent', 'current'):
        m = parse(data[role + '_manifest'])
        if m['base_id'] != BASE or m['adapter_sha256'] != sha(data[role + '_adapter']) or m['pretrained_base_unchanged'] is not True:
            raise ValueError('base/adaptor manifest')
        if m['profile']['targets'] != {'scorer.1': {'rows': [0, 1, 2, 3], 'rank': 2}, 'scorer.3': {'rows': [0], 'rank': 1}}:
            raise ValueError('unchanged original scorer profile')
        if m['profile']['organ_adapter'] != 'FROZEN_IDENTITY':
            raise ValueError('upstream organ identity')
    cap = parse(data['capture_manifest'])
    started = parse(data['capture_started'])['binding']
    index = parse(data['tap_worklist'])
    head = parse(data['head_manifest'])
    records = {p['name']: p for p in cap['records']}
    if len(records) != 937 or len(index) != 72 or len(started['ordered_rows']) != 72:
        raise ValueError('complete fixed72 axis')
    if cap['status'] != 'CAPTURE_COMPLETE_NOT_REPAIR' or cap['model_forwards_started'] != 72 or cap['model_forwards_returned'] != 72:
        raise ValueError('original completed capture')
    if started['adapter_sha256'] != CURRENT or started['base_id'] != BASE:
        raise ValueError('captured input graph')
    if head['base_id'] != BASE or head['parent_adapter_sha256'] != PARENT or head['latest_adapter_sha256'] != CURRENT:
        raise ValueError('original head provenance')
    actual_factors = {n: {'bytes': len(v['bytes']), 'shape': v['shape'], 'dtype': 'float32', 'sha256': sha(v['bytes'])} for n, v in fs['current'].items()}
    if actual_factors != started['factor_words'] or head['latest_factor_words'] != actual_factors:
        raise ValueError('all six original factors')
    if records['STARTED.json']['sha256'] != sha(data['capture_started']):
        raise ValueError('capture STARTED member')
    packed = data['scorer1_packed']
    if len(packed) != 72 * 21504:
        raise ValueError('complete original tap bytes')
    stream = data['receipt_stream']
    offset = 0
    for i in range(72):
        if offset + 4 > len(stream):
            raise ValueError('receipt framing')
        n = int.from_bytes(stream[offset:offset+4], 'little')
        offset += 4
        if not 0 < n <= 8192 or offset + n > len(stream):
            raise ValueError('receipt frame size')
        receipt_raw = stream[offset:offset+n]
        offset += n
        r = parse(receipt_raw)
        kind = 'PRICE' if i < 32 else 'ACT'
        row = index[i]
        if r['index'] != i or r['kind'] != kind or r['batch_rows'] != 1 or r['forward_mode'] != 'EVAL_NO_GRAD':
            raise ValueError('original group/order/profile')
        if r['historical_pair_grad_mode_replay_claimed'] is not False:
            raise ValueError('historical runtime equivalence boundary')
        if any(r[k] != started['ordered_rows'][i][k] or r[k] != row[k] for k in ('row_id', 'input_id')):
            raise ValueError('original row identity')
        if sha(receipt_raw) != records[f'{i:03d}_receipt.json']['sha256'] or sha(receipt_raw) != row['receipt_sha256']:
            raise ValueError('receipt original SHA')
        t = r['tensors']['scorer1_input']
        body = packed[i*21504:(i+1)*21504]
        if t['shape'] != [1, 7, 768] or t['dtype'] != 'torch.float32' or t['byte_order'] != 'little' or t['bytes'] != 21504:
            raise ValueError('scorer1 original word layout')
        if t['name'] != f'{i:03d}_scorer1_input.bin' or sha(body) != t['sha256'] or sha(body) != records[t['name']]['sha256']:
            raise ValueError('complete original scorer1 input')
        if row['taps']['scorer1_input']['sha256'] != sha(body):
            raise ValueError('prior worklist join')
        for field, dtype, shape, expected in [
                ('input_marker_mask', 'torch.bool', [1, 7], bytes([1]) * 7),
                ('input_qtype', 'torch.int64', [1], bytes(8))]:
            tmeta = r['tensors'][field]
            if tmeta['dtype'] != dtype or tmeta['shape'] != shape or tmeta['byte_order'] != 'little':
                raise ValueError('fixed marker/qtype interpretation')
            if tmeta['bytes'] != len(expected) or tmeta['sha256'] != sha(expected):
                raise ValueError('all seven original markers and choice qtype')
            if records[tmeta['name']]['bytes'] != len(expected) or records[tmeta['name']]['sha256'] != sha(expected):
                raise ValueError('original mask/qtype manifest pin')
    if offset != len(stream):
        raise ValueError('receipt trailing data')
    return q, raw, data, {r: fs[r]['model.scorer.1.A']['bytes'] for r in fs}


def recheck(q, original_data, input_root, source_root):
    for role, pin in q['inputs'].items():
        if (Path(input_root) / pin['name']).read_bytes() != original_data[role]:
            raise ValueError('input modified:' + role)
    for name, pin in q['sources'].items():
        v = (Path(source_root) / pin['name']).read_bytes()
        if len(v) != pin['bytes'] or sha(v) != pin['sha256']:
            raise ValueError('source modified:' + name)
