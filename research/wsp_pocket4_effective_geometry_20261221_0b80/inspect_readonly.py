"""Exact real-matrix geometry of the pinned Pocket4 adapters; no model import."""
import base64
import datetime
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import time

BASE = Path('/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67')
CHILD = Path('/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact')
PARENT = Path('/home/alex/.local/state/heptatrader/neuron-learning/laya-candidates/resume-real-v3')
PINS = {
    'child_json': '4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9',
    'child_adapter': '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0',
    'base_manifest': '3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701',
    'base_header': '22ab94329063133fdd2944997b906bb6076d2cfd3e43eb05d7ea92187e9c3984',
    'base_sha256_prior_full_read': '9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204',
}
BASE_IDENTITY = {'device': 66306, 'inode': 33440709, 'size': 643835514,
                 'mtime_ns': 1791333288314559557, 'ctime_ns': 1797862462301861757}

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def ident(s):
    return dict(device=s.st_dev, inode=s.st_ino, size=s.st_size,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)

def stable_read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, 'bounded regular file')
        raw = f.read(cap + 1)
        after = os.fstat(f.fileno())
    need(len(raw) == before.st_size and ident(before) == ident(after), 'stable complete descriptor')
    return raw, {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw), 'identity': ident(before)}

def tensors(raw):
    need(len(raw) >= 8, 'safetensors size')
    n = struct.unpack_from('<Q', raw)[0]
    need(n <= 65536 and 8 + n <= len(raw), 'bounded header')
    header = json.loads(raw[8:8+n])
    ans = {}
    intervals = []
    for name, entry in header.items():
        if name == '__metadata__':
            continue
        need(entry['dtype'] == 'F32' and len(entry['shape']) == 2, 'F32 matrix factors')
        lo, hi = entry['data_offsets']
        count = math.prod(entry['shape'])
        need(0 <= lo <= hi <= len(raw)-8-n and hi-lo == count*4, 'tensor extent')
        vals = struct.unpack('<'+str(count)+'f', raw[8+n+lo:8+n+hi])
        need(all(math.isfinite(x) for x in vals), 'finite factors')
        ans[name] = {'shape': entry['shape'], 'values': [Fraction(x) for x in vals]}
        intervals.append((lo, hi))
    intervals.sort()
    need(intervals and intervals[0][0] == 0 and intervals[-1][1] == len(raw)-8-n, 'complete data extent')
    need(all(a[1] == b[0] for a, b in zip(intervals, intervals[1:])), 'nonoverlapping packed tensors')
    return ans

def product(factors, module, rows, cols, rank, allow_absent=False):
    akey, bkey = 'model.'+module+'.A', 'model.'+module+'.B'
    if akey not in factors and bkey not in factors and allow_absent:
        return [Fraction(0)] * (rows*cols)
    a, b = factors[akey], factors[bkey]
    need(a['shape'] == [rank, cols] and b['shape'] == [rows, rank], 'factor shape '+module)
    return [sum((b['values'][i*rank+k]*a['values'][k*cols+j] for k in range(rank)), Fraction(0))
            for i in range(rows) for j in range(cols)]

def fjson(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator), 'display': float(x)}

def main():
    start, cpu = time.monotonic(), time.process_time()
    childraw, child_record = stable_read(CHILD/'candidate.json', 8388608)
    childbytes, child_adapter_record = stable_read(CHILD/'adapter.safetensors', 131072)
    parentraw, parent_record = stable_read(PARENT/'candidate.json', 8388608)
    parentbytes, parent_adapter_record = stable_read(PARENT/'adapter.safetensors', 131072)
    manifestbytes, manifest_record = stable_read(BASE/'base-manifest.json', 131072)
    need(sha(childraw) == PINS['child_json'] and sha(childbytes) == PINS['child_adapter'], 'pinned child')
    need(sha(manifestbytes) == PINS['base_manifest'], 'pinned manifest')
    child, parent = json.loads(childraw), json.loads(parentraw)
    need(child['parent_id'] == parent['candidate_id'], 'declared parent identity')
    need(child['base_id'] == parent['base_id'], 'same base')
    need(child['adapter_sha256'] == sha(childbytes) and parent['adapter_sha256'] == sha(parentbytes), 'both adapter hashes')
    cf, pf = tensors(childbytes), tensors(parentbytes)
    wanted = {'model.'+m+'.'+a for m in ('scorer.1','scorer.3','act_head.2') for a in ('A','B')}
    need(set(cf) == wanted, 'child factor keys')
    need(set(pf) in (wanted, wanted-{'model.act_head.2.A','model.act_head.2.B'}), 'parent factor keys')
    layers = []
    numerator = denominator = Fraction(0)
    fd = os.open(BASE/'model.safetensors', os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and ident(before) == BASE_IDENTITY, 'same previously hashed base descriptor identity')
        hn = struct.unpack('<Q', f.read(8))[0]
        need(hn == 17504, 'pinned base header length')
        rawh = f.read(hn)
        need(sha(rawh) == PINS['base_header'], 'pinned base header')
        header = json.loads(rawh)
        for module, rows, cols, rank, axis in (
            ('scorer.1', 4, 768, 2, 'rows'),
            ('scorer.3', 1, 768, 1, 'rows'),
            ('act_head.2', 2, 64, 1, 'cols'),
        ):
            keys = [k for k in header if k == module+'.weight' or k == 'model.'+module+'.weight']
            need(len(keys) == 1, 'unique base weight '+module)
            key = keys[0]; spec = header[key]
            need(spec['dtype'] == 'F16' and len(spec['shape']) == 2, 'base F16 matrix')
            nr, nc = spec['shape']; lo, hi = spec['data_offsets']
            need(0 <= lo < hi and hi-lo == nr*nc*2 and 8+hn+hi <= before.st_size, 'base weight extent')
            need((axis == 'rows' and nr >= rows and nc == cols) or (axis == 'cols' and nr == rows and nc >= cols), 'base support shape')
            f.seek(8+hn+lo); raw = f.read(hi-lo)
            need(len(raw) == hi-lo, 'base tensor complete')
            vals = struct.unpack('<'+str(nr*nc)+'e', raw)
            need(all(math.isfinite(x) for x in vals), 'finite base weight')
            # Every binary16 number is exactly an integer multiple of 2^-24.
            base_square_integer = sum(int(x*(1<<24))**2 for x in vals)
            base_squared = Fraction(base_square_integer, 1<<48)
            indices = [i*nc+j for i in range(rows) for j in range(cols)]
            selected = [Fraction(vals[i]) for i in indices]
            old = product(pf, module, rows, cols, rank, allow_absent=(module == 'act_head.2'))
            new = product(cf, module, rows, cols, rank)
            dn = sum(((a-b)**2 for a,b in zip(new,old)), Fraction(0))
            de = base_squared + sum((2*w*b+b*b for w,b in zip(selected,old)), Fraction(0))
            need(de > 0, 'positive parent norm')
            numerator += dn; denominator += de
            layers.append({
                'module': module, 'base_tensor_name': key, 'base_tensor_shape': spec['shape'],
                'base_tensor_bytes': len(raw), 'base_tensor_sha256': sha(raw),
                'base_full_squared_integer_2pow48': str(base_square_integer),
                'selected_base_f16_base64': base64.b64encode(b''.join(raw[2*i:2*i+2] for i in indices)).decode(),
                'support_rows': rows, 'support_cols': cols, 'rank_budget': rank,
                'real_changed_coordinates': sum(a != b for a,b in zip(new,old)),
                'exact_delta_squared': fjson(dn), 'exact_parent_squared': fjson(de),
                'relative_l2_display': math.sqrt(float(dn/de)),
                'within_real_matrix_layer_limit': dn*40000 <= de,
                'parent_action_zero_delta_initialization': module == 'act_head.2' and 'model.act_head.2.A' not in pf,
            })
        after = os.fstat(f.fileno())
        need(ident(before) == ident(after), 'base descriptor unchanged across tensor reads')
    result = {
        'schema': 'hepta.wsp.pocket4.exact_real_effective_geometry.v1',
        'observed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'atomic_across_files': False,
        'source_commit': 'ffec655e69c610e0c4af41c00e3565e84edeb940',
        'base_prior_full_hash': PINS['base_sha256_prior_full_read'], 'base_full_hash_repeated': False,
        'base_identity': ident(before), 'child_metadata': child_record, 'parent_metadata': parent_record,
        'child_adapter': child_adapter_record, 'parent_adapter': parent_adapter_record,
        'manifest': manifest_record, 'base_id': child['base_id'],
        'child_candidate_id': child['candidate_id'], 'parent_candidate_id': parent['candidate_id'],
        'parent_adapter_base64': base64.b64encode(parentbytes).decode(),
        'parent_adapter_factor_keys': sorted(pf),
        'candidate_recorded_plasticity': child.get('plasticity'),
        'candidate_recorded_effective_changed_coordinates': child.get('effective_changed_coordinates'),
        'candidate_recorded_action_adapter_validation': child.get('action_adapter_validation'),
        'layers': layers, 'global_exact_delta_squared': fjson(numerator),
        'global_exact_parent_squared': fjson(denominator),
        'global_relative_l2_display': math.sqrt(float(numerator/denominator)),
        'within_real_matrix_global_limit': numerator*160000 <= denominator,
        'real_matrix_budget_pass': numerator*160000 <= denominator and all(x['within_real_matrix_layer_limit'] for x in layers),
        'scope': 'Exact rational real-matrix algebra of stored factors and binary16 base; not ROCm fused/two-linear FP32 execution or runtime admission.',
        'parent_absent_action_semantics': 'ResidentDecisionCell.restore_parent(...,allow_scorer_only=True); constructor B=0, hence exact action effective delta=0.',
        'model_forwards': 0, 'gradient_steps': 0, 'parameter_writes': 0,
        'cpu_seconds': time.process_time()-cpu, 'wall_seconds': time.monotonic()-start,
        'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    print(json.dumps(result, sort_keys=True, allow_nan=False))

if __name__ == '__main__':
    main()
