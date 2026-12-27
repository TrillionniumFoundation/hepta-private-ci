"""Portable Q48 public-data research worker; no privacy or authentication claim."""
import base64
import hashlib
import json
import platform
import sys
import time
import zlib
Q24 = 1 << 24
SCHEMA = "hepta-research-q48-shard-v1"

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def compute(request):
    if request['schema'] != SCHEMA:
        raise ValueError('wrong schema')
    contract, rows = request['contract'], request['rows']
    width, actions = contract['feature_width'], contract['action_ids']
    if type(width) is not int or not 1 <= width <= 64 or not 1 <= len(actions) <= 64:
        raise ValueError('invalid dimensions')
    if len(set(actions)) != len(actions) or not 1 <= len(rows) <= 65536:
        raise ValueError('invalid actions or sample count')
    ids = set()
    gram = [[0] * (width + 1) for _ in range(width + 1)]
    rhs = [[0] * len(actions) for _ in range(width + 1)]
    started = time.perf_counter_ns()
    for row in rows:
        sample = row['sample_id']
        if (len(sample) != 64 or any(c not in '0123456789abcdef' for c in sample)
                or sample in ids):
            raise ValueError('invalid or duplicate sample identity')
        ids.add(sample)
        features, targets = row['features_q24'], row['targets_q24']
        if len(features) != width or len(targets) != len(actions):
            raise ValueError('row dimension mismatch')
        if any(type(v) is not int or abs(v) > 8 * Q24 for v in features + targets):
            raise ValueError('Q24 observation is not a bounded integer')
        augmented = features + [Q24]
        for j, x in enumerate(augmented):
            for k, other in enumerate(augmented):
                gram[j][k] += x * other
            for k, target in enumerate(targets):
                rhs[j][k] += x * target
    return {'schema': SCHEMA, 'contract': contract, 'participant': request['participant'],
            'sample_ids': sorted(ids), 'sample_count': len(ids), 'gram_q48': gram,
            'rhs_q48_feature_major': rhs, 'regularization_added': False}, time.perf_counter_ns() - started

def main():
    raw = sys.stdin.buffer.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError('request exceeds research transport bound')
    result, duration = compute(json.loads(raw))
    moments = canonical(result)
    compressed = zlib.compress(moments, level=9)
    print(json.dumps({'schema': SCHEMA, 'request_sha256': sha256(raw),
                      'moments_sha256': sha256(moments), 'moments_json_bytes': len(moments),
                      'compressed_bytes': len(compressed),
                      'payload_zlib_base64': base64.b64encode(compressed).decode(),
                      'sample_count': result['sample_count'], 'aggregation_elapsed_ns': duration,
                      'python': platform.python_version(), 'platform': platform.system(),
                      'machine': platform.machine()}, sort_keys=True, separators=(',', ':')))

if __name__ == '__main__':
    main()
