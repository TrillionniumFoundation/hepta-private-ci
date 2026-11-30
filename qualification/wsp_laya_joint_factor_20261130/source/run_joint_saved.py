"""One saved-feature analysis. No torch, NumPy, subprocess, or model imports."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
import time
import traceback
import zipfile
from fractions import Fraction as Q
from last_row_bound import N, norm_budgets
from joint_factor_bound import JointFactorEnvelope


def sha(b):
    return hashlib.sha256(b).hexdigest()


def packed(v):
    if isinstance(v, Q):
        return {"numerator": str(v.numerator), "denominator": str(v.denominator)}
    if isinstance(v, dict):
        return {k: packed(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [packed(x) for x in v]
    return v


def write_new(path, value):
    b = (json.dumps(packed(value), sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    if len(b) > 16 << 20:
        raise ValueError('bounded receipt')
    with path.open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    return {"bytes": len(b), "sha256": sha(b)}


def tensors(b):
    n, = struct.unpack('<Q', b[:8])
    if n > 16384 or 8 + n > len(b):
        raise ValueError('bounded safetensors header')
    header = json.loads(b[8:8+n]); data = b[8+n:]; out = {}; extents = []
    for name, s in header.items():
        if set(s) != {'dtype', 'shape', 'data_offsets'} or s['dtype'] not in ('F32', 'BOOL'):
            raise ValueError('exact F32/BOOL tensor descriptor')
        lo, hi = s['data_offsets']; count = math.prod(s['shape'])
        if not 0 <= lo <= hi <= len(data) or hi-lo != count * (4 if s['dtype'] == 'F32' else 1):
            raise ValueError('tensor extent')
        extents.append((lo, hi)); payload = data[lo:hi]
        if s['dtype'] == 'F32':
            words = struct.unpack('<%df' % count, payload)
            if not all(math.isfinite(x) for x in words):
                raise ValueError('nonfinite original word')
            values = tuple(Q.from_float(x) for x in words)
        else:
            if any(x not in (0, 1) for x in payload): raise ValueError('BOOL word')
            values = tuple(payload)
        out[name] = (s['shape'], values, payload)
    if sorted(extents) != list(zip([0] + [x[1] for x in sorted(extents)[:-1]],
                                   [x[1] for x in sorted(extents)])) or max(x[1] for x in extents) != len(data):
        raise ValueError('complete nonoverlapping payload')
    return out


def execute(protocol_path, protocol_sha, archive_path, parent_path, output):
    cpu = time.process_time(); wall = time.monotonic()
    proto_b = Path(protocol_path).read_bytes()
    if sha(proto_b) != protocol_sha: raise ValueError('protocol whole SHA')
    protocol = json.loads(proto_b)
    if protocol['status'] != 'FROZEN_FOR_ONE_SAVED_ANALYSIS': raise ValueError('frozen analysis')
    for name, pin in protocol['source_files'].items():
        b = Path(__file__).with_name(name).read_bytes()
        if len(b) != pin['bytes'] or sha(b) != pin['sha256']: raise ValueError('source closure')
    root = Path(output); root.mkdir()
    result = {"schema": "hepta-laya-joint-factor-saved-certificate-v1", "status": "FAILED",
              "protocol_sha256": protocol_sha, "source_files": protocol['source_files'],
              "model_forwards": 0, "head_forwards": 0, "gradient_calls": 0, "solver_calls": 0,
              "rows_completed": 0, "exact_pair_comparisons": 0, "private_rows": []}
    write_new(root/'CLAIM.json', {"protocol_sha256": protocol_sha, "inputs": protocol['inputs']})
    def budget():
        if time.process_time()-cpu > 60 or time.monotonic()-wall > 90:
            raise TimeoutError('cooperative saved-arithmetic budget')
    try:
        buffers = {}
        for role, path in [('archive', archive_path), ('parent', parent_path)]:
            pin = protocol['inputs'][role]
            with Path(path).open('rb') as f: b = f.read(pin['bytes'] + 1)
            if len(b) != pin['bytes'] or sha(b) != pin['sha256']: raise ValueError('whole original input')
            buffers[role] = b
        with zipfile.ZipFile(io.BytesIO(buffers['archive'])) as z:
            infos = z.infolist(); names = [i.filename for i in infos]
            if len(names) != 196 or len(set(names)) != 196 or sum(i.file_size for i in infos) > 32 << 20:
                raise ValueError('original complete196 ZIP')
            members = {i.filename: z.read(i) for i in infos}  # checks every CRC
        manifest = json.loads(members['ARTIFACT_MEMBERS.json'])
        if set(manifest) != set(members)-{'ARTIFACT_MEMBERS.json'}: raise ValueError('complete manifest')
        for name, spec in manifest.items():
            if len(members[name]) != spec['bytes'] or sha(members[name]) != spec['sha256']:
                raise ValueError('member whole SHA')
        old = json.loads(members['RESULT.private.json']); split = json.loads(members['SPLIT.private.json'])
        if old['status'] != 'COMPLETE_HISTORICAL_CPU_DIAGNOSTIC': raise ValueError('original completion')
        parent = tensors(buffers['parent']); incumbent = tensors(members['R0_KEEP.safetensors'])
        if members['R0_KEEP.safetensors'] != members['R1_KEEP.safetensors']: raise ValueError('same incumbent')
        for d, hashes in [(parent, old['original_parent_state']), (incumbent, old['original_current_state'])]:
            for name, (shape, _, payload) in d.items():
                canonical = json.dumps({'dtype': 'torch.float32', 'shape': shape}, sort_keys=True, separators=(',', ':')).encode()
                if sha(canonical+payload) != hashes[name]: raise ValueError('original state-word commitment')
        for tag in ('R0', 'R1'):
            if members[tag+'_DIRECT_LAST_ROW.safetensors'] != members[tag+'_GD_PROXY_64.safetensors']:
                raise ValueError('original exact DIRECT/PROXY result')
            candidate = tensors(members[tag+'_DIRECT_LAST_ROW.safetensors'])
            if any(v[2] != candidate[k][2] for k, v in incumbent.items() if k != 'model.scorer.3.A'):
                raise ValueError('original fixed B and fixed other factors')
        a0 = parent['model.scorer.3.A'][1]; b0 = parent['model.scorer.3.B'][1][0]
        ac = incumbent['model.scorer.3.A'][1]; bc = incumbent['model.scorer.3.B'][1][0]
        if parent['model.scorer.3.A'][0] != [1,N] or incumbent['model.scorer.3.A'][0] != [1,N]:
            raise ValueError('actual rank-one shape')
        budgets = norm_budgets(old['original_current_norm']['layers'])
        envelopes = {name: JointFactorEnvelope(a0,b0,ac,bc,budgets['parent_norm_upper'],budgets[key])
                     for name,key in [('ORIGINAL_LAYER_BALL','layer_radius_upper'),
                                      ('GLOBAL_ONLY_COUNTERFACTUAL','global_only_radius_upper')]}
        result['norm_budgets'] = budgets
        result['envelopes'] = {k: {n: getattr(v,n) for n in ('w','x0','xc','x','radius','displacement','pre_x','pre_a','old_constant','new_constant')}
                               for k,v in envelopes.items()}
        entries = [json.loads(x) for x in members['JOURNAL.jsonl'].splitlines()]
        singles = [e for e in entries if e['event']=='CACHE_PARITY_CHECKED' and not e['grad_enabled'] and len(e['row_ids'])==1]
        ids = split['training_ids'] + split['purged_historical_ids']
        profiles = protocol['renderers']
        if len(singles)!=84 or any([e['row_ids'][0] for e in singles if e['profile']==pr] != ids for pr in profiles):
            raise ValueError('complete84 singleton order')
        for entry in singles:
            budget(); name = entry['raw_tensor_artifact']['name']; ts = tensors(members[name])
            if ts['g'][0]!=[1,7,N] or ts['original_price'][0]!=[1,7] or ts['marker_mask'][1]!=(1,)*7:
                raise ValueError('original feature layout/mask')
            g = [ts['g'][1][i*N:(i+1)*N] for i in range(7)]; scores = ts['original_price'][1]
            if scores != tuple(Q.from_float(x) for x in entry['price'][0]): raise ValueError('saved original score words')
            record = {"profile": entry['profile'], "row_id": entry['row_ids'][0],
                      "split": 'TRAIN' if entry['row_ids'][0] in split['training_ids'] else 'PURGED_HISTORICAL',
                      "feature": {"name": name, **manifest[name]},
                      "balls": {name: env.row(g,scores) for name,env in envelopes.items()}}
            write_new(root/('ROW_%03d.private.json' % (result['rows_completed']+1)), record)
            result['private_rows'].append(record); result['rows_completed'] += 1
            result['exact_pair_comparisons'] += 12
        budget()
        result.update(status='COMPLETE_SAVED_ANALYSIS', arithmetic_premises=protocol['arithmetic_premises'],
                      hardware_arithmetic_profile_proved=False, unrestricted_factor_gauge_certified=False,
                      factor_box=protocol['factor_box'], simultaneous_A_B_edits_certified=True,
                      other_layer_directions_excluded=False, act_predictions_certified=False,
                      fresh_quality_claimed=False, current_base_exact_weights_read=False)
    except BaseException as exc:
        result['error'] = {'type':type(exc).__name__, 'message':str(exc), 'traceback':traceback.format_exc(limit=8)}
    finally:
        result['body_cpu_seconds'] = time.process_time()-cpu
        result['body_wall_seconds'] = time.monotonic()-wall
        result['max_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        write_new(root/'RESULT.private.json', result)
    if result['status'] != 'COMPLETE_SAVED_ANALYSIS': raise SystemExit(1)


if __name__ == '__main__':
    execute(*sys.argv[1:])
