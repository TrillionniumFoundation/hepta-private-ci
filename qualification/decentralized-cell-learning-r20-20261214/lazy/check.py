"""Offline accounting checks independent of native builds, numpy and the dataset."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

D = Path(__file__).resolve().parent
R = D.parent if (D.parent / 'intent').is_dir() else (D.parent / 'r20').resolve()
N = R / 'intent/native'


def read(path):
    return json.loads(path.read_bytes())


def bits(n):
    return (n-1).bit_length()


a, phy, c = [read(D / f) for f in ('all.json','physical.json','channel.json')]
pins = read(N / 'native.json')
gold = read(N / 'fuse.json') | read(N / 'fuse_extra.json')
assert set(a['replay']) == set(gold)
partitions = set()
for name,n in [('probe',32768),('direct',16384)]:
    p = a['proof']['paths'][name]
    codes = Counter()
    classes = Counter()
    for pattern,count in p['partition'].items():
        row = tuple(map(int,pattern))
        assert tuple(row.index(x) for x in row) == row
        partitions.add(row)
        k = len(set(row))
        classes[str(k)] += count
        codes[str(8 if k > 2 else sum((int(x != 0) << j) for j,x in enumerate(row[1:])))] += count
    assert classes == p['classes'] and codes == p['requests'] and sum(classes.values()) == n
assert Counter(len(set(r)) for r in partitions) == {1:1,2:5,3:5,4:1}
assert phy['checked'] - phy['invalid_low'] == a['proof']['continuations'] == 49152
assert phy['nodes'] == 280
for name,row in a['replay'].items():
    assert sum(row['classes'].values()) == sum(row['paths'].values()) == row['tasks']
    assert row['paired'] == 4*row['tasks'] == gold[name]['trials']
    assert row['baseline_sha256'] == gold[name]['sha256']
    assert 4*row['paths'].get('early/0',0) == gold[name]['early_return']
assert sum(r['paired'] for r in a['replay'].values()) == 18280
assert c['baseline'] == dict(application_bytes=520,payload_bytes=160,calls=640)
assert c['codec_checks'] == 1000
for mode in ('original','joint'):
    tests = a['replay']['test/'+mode]['classes']
    cases = {int(k):16*n for k,n in tests.items()}
    joint_bits = bits(math.prod(k**n for k,n in cases.items()))
    point_bits = sum(n*bits(k) for k,n in cases.items())
    assert 640+joint_bits > 1280
    assert len({r['action_read_score_sha256'] for r in c[mode].values()}) == 1
    for method,n in [('point',7),('batch',12),('skip',2)]:
        r = c[mode][method]
        assert r['classes'] == {str(k):count for k,count in cases.items()}
        assert len(r['alphabet']) == n
        assert r['grouped_clean_verified'] and all(
            v == pins['receiver_forward'][mode][k] for k,v in r['metrics'].items())
        w = r['wire']
        assert w['language_calls'] == 640-cases[1] == 400
        assert w['point_lower_bits'] == point_bits
        assert joint_bits <= w['batch_lower_bits'] < joint_bits+10
        assert w['forward_bits'] == dict(skip=800, point=point_bits,batch=w['batch_lower_bits'])[method]
        assert w['round_trips'] == 10 and w['reverse_bits'] == 10*bits(n**64)
        assert w['reverse_bytes'] == 10*(36+(bits(n**64)+7)//8)
        assert w['application_bytes'] == w['reverse_bytes'] + w['forward_bytes']
        assert 0 <= 8*(w['forward_bytes']-360)-w['forward_bits'] <= 70
        for parts in partitions:
            # The sender may provide a finer response than the device needs.
            assert any(all(response[i] != response[j] or parts[i] == parts[j]
                           for i in range(4) for j in range(4))
                       and len(set(response)) == dict(point=1 << bits(len(set(parts))),
                            batch=len(set(parts)),skip=1 if len(set(parts))==1 else 4)[method]
                       for response in r['alphabet'])
        meta = json.dumps(['lazy-telecom-v1',pins['version'],a['proof']['query_sha256'],
                           phy['machine_sha256'],64,method,mode,r['alphabet']],separators=(',',':')).encode()
        assert hashlib.sha256(meta).hexdigest() == r['version']
    print(mode, 'whole-panel payload lower bound', 640+joint_bits, 'vs eager',1280)
print('Verified path classes, 18,280 paired baselines, packet accounting and versions')
