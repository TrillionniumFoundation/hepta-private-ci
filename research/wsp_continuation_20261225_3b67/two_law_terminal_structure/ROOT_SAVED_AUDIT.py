"""Read-only independent reconstruction of the completed two-law diagnostic."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import gzip
import json
import struct
import time
import zipfile

HERE = Path(__file__).resolve().parent
start, cpu = time.perf_counter(), time.process_time()
directory = Path('/tmp/hepta-wsp-3b67-two-law-potential-q1')
raw = (directory / 'RESULT.json').read_bytes()
assert sha256(raw).hexdigest() == '850a5f7ed41b4406a67891c965b33e55e0d00c9128689e7dbf3ab0bacdca64bb'
r = json.loads(raw)
fractions_raw = (directory / 'FRACTIONS.private.json').read_bytes()
assert sha256(fractions_raw).hexdigest() == r['fractions']['sha256']
fractions = {}
for key, rec in json.loads(fractions_raw)['fractions'].items():
    a, b = int(rec['numerator_hex'], 16), int(rec['denominator_hex'], 16)
    q = F(-a if rec['negative'] else a, b)
    assert abs(q.numerator) == a and q.denominator == b
    n = a.to_bytes(max(1, (a.bit_length()+7)//8), 'big')
    d = b.to_bytes(max(1, (b.bit_length()+7)//8), 'big')
    assert sha256(bytes([int(q < 0)]) + len(n).to_bytes(4,'big') + len(d).to_bytes(4,'big') + n+d).hexdigest() == key
    fractions[key] = q


def value(rec):
    q = fractions[rec['sha256']]
    x = q * (1 << 64)
    floor = x.numerator // x.denominator
    assert rec['Q64'] == [floor, floor + int(x.denominator != 1)]
    return q


source = HERE / 'inputs/SUPPORT_INPUT.private.zip'
assert sha256(source.read_bytes()).hexdigest() == 'fc1072463d66ab1a85eddde2353db431b0dc0f5c6756c58c92caec577cd31a94'
with zipfile.ZipFile(source) as z:
    manifest = json.loads(z.read('MANIFEST.json'))
    for name, pin in manifest['files'].items():
        b = z.read(name)
        assert len(b) == pin['bytes'] and sha256(b).hexdigest() == pin['sha256']
    layout = json.loads(z.read('CLOSURE_LAYOUT.private.json'))
    program = json.loads(z.read('PROGRAM.private.json'))
    world = json.loads(gzip.decompress(z.read('world.json.gz')))
    scalars = []
    for part in layout['parts']:
        b = z.read(part['file'])
        magic, first, count, width = struct.unpack_from('<8sIII', b)
        assert magic == b'HPTGEV1\0' and first == len(scalars) and width == 1
        offset = 20
        for _ in range(count):
            sign = b[offset]
            n = int.from_bytes(b[offset+1:offset+5], 'big')
            d = int.from_bytes(b[offset+5:offset+9], 'big')
            offset += 9
            a = int.from_bytes(b[offset:offset+n], 'big')
            den = int.from_bytes(b[offset+n:offset+n+d], 'big')
            scalars.append(F(-a if sign else a, den))
            offset += n+d
        assert offset == len(b)
assert len(scalars) == 833
nodes = program['nodes']
law = world['raw_laws']['independent']
aggregated, events = {}, 0
for u, (node, fixed) in enumerate(zip(nodes, layout['nodes'])):
    for action_text in sorted(node['branches'], key=int):
        action = int(action_text)
        secondary = law['edges'][node['state']][action-1]
        normalizer = sum((F(float(e[0])) for e in secondary), F())
        for ordinal, (decl, bound, se) in enumerate(zip(node['branches'][action_text], fixed['edges'][action_text], secondary)):
            p0, p1 = scalars[bound['probability_index']], F(float(se[0]))/normalizer
            v = decl['child']
            assert bound['child'] == v and nodes[v]['state'] == se[1]
            assert F(nodes[v]['fee']) == F(node['fee']) + F(float(se[2]))
            actual = r['original_events'][events]
            assert (actual['parent'],actual['action'],actual['child'],actual['ordinal']) == (u,action,v,ordinal)
            assert (value(actual['primary_probability']),value(actual['secondary_probability'])) == (p0,p1)
            assert p0 > 0 and p1 > 0
            a,b = aggregated.get((u,action,v),(F(),F()))
            aggregated[u,action,v] = (a+p0,b+p1)
            events += 1
assert events == len(aggregated) == len(r['aggregate_edge_checks']) == 437
edges = r['aggregate_edge_checks']
for e in edges:
    assert (value(e['primary_probability']),value(e['secondary_probability'])) == aggregated[e['parent'],e['action'],e['child']]


def walk(ids):
    current, p0, p1 = 0, F(1), F(1)
    for k in ids:
        e = edges[k]
        assert e['parent'] == current
        p0 *= value(e['primary_probability'])
        p1 *= value(e['secondary_probability'])
        current = e['child']
    return current, p0, p1


rho = []
for n in r['nodes']:
    v,p0,p1 = walk(n['canonical_primary_path'])
    assert v == n['node'] and len(n['canonical_primary_path']) == n['tick']
    assert p0 == value(n['canonical_path_primary_product']) and p1 == value(n['canonical_path_secondary_product'])
    assert p1/p0 == value(n['rho'])
    rho.append(p1/p0)
assert len(rho) == 396 and rho[0] == 1
failures = []
for e in edges:
    q = rho[e['child']]*value(e['primary_probability']) - rho[e['parent']]*value(e['secondary_probability'])
    assert q == value(e['residual']) and e['equal_exactly'] is (q == 0)
    if q:
        assert nodes[e['child']]['tick'] == 6 and not nodes[e['child']]['branches']
        failures.append(e['edge'])
assert failures == [174,215,256,297,344]
w = r['shortest_witness']
v,a0,a1 = walk([e['edge'] for e in w['path_a']])
u,b0,b1 = walk([e['edge'] for e in w['path_b']])
cross = a1*b0-b1*a0
assert v == u == w['node'] == 167 and a0 == b0
assert cross != 0 and cross == value(w['cross_product_nonzero'])
assert a1/a0 == value(w['path_a_ratio']) and b1/b0 == value(w['path_b_ratio'])
assert w['shortest_depth'] == 6
for t,n,fixed in zip(r['terminal_coefficients'],nodes,layout['nodes']):
    assert value(t['positive_primary']) == scalars[fixed['positive_index']]
    assert value(t['positive_secondary']) == F(float(law['posterior'][n['state']]))
    assert value(t['fee']) == F(n['fee']) and t['calls_if_terminal'] == n['tick']+1
out = {'schema':'hepta.wsp.two-law-saved-independent-audit.v1','passed':True,
       'source_result_sha256':sha256(raw).hexdigest(),'closure_scalars':833,'source_events':437,
       'canonical_rhos':396,'terminal_posterior_pairs':396,'failing_edges':failures,
       'all_failures_at_terminal_depth':6,'shortest_witness_node':167,
       'same_primary_history_probability':True,'ratio_difference_approx':float(a1/a0-b1/b0),
       'cross_product_Q64':w['cross_product_nonzero']['Q64'],
       'new_policy_model_native_optimization_calls':0,
       'scope':'Saved diagnostic reconstruction; not impossibility of all shared policies.',
       'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu}
(HERE/'ROOT_SAVED_AUDIT.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
