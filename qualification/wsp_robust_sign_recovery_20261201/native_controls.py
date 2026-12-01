"""Actual binary refusals plus a deliberately non-tight TV positive control."""
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import subprocess
import tempfile

HERE = Path(__file__).parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def synthetic(probability, radius, posteriors=(0.55, 0.7, 0.9)):
    n = len(posteriors) + 1
    graph = bytearray(b'RGGRAPH2' + struct.pack('<IIId', 1, n, 1, radius))
    graph.extend(struct.pack('<II', n, 0))
    output = bytearray(b'RSGOUT01' + struct.pack('<IId', n, 1, 0.0))
    for i in range(n):
        p = 0.6 if i == 0 else posteriors[i-1]
        scores = [0., 0.8 if i == 0 else -1., -1., -1., 0.25, -0.25]
        mask = 51 if i == 0 else 49
        graph.extend(struct.pack('<IB8d', 0 if i == 0 else 1, mask, p, p, *scores))
        graph.extend(struct.pack('<B', len(probability) if i == 0 else 0))
        if i == 0:
            for j, mass in enumerate(probability):
                graph.extend(struct.pack('<dI', mass, j+1))
        graph.extend(b'\x00\x00')
        scores[4], scores[5] = scores[5], scores[4]
        output.extend(struct.pack('<8dB', p, p, *scores, 1))
    return bytes(graph), bytes(output)


def vertex_minimum(probability, values, radius):
    total = sum(probability, F(0))
    p = [v/total for v in probability]
    lo = [max(F(0), v-radius) for v in p]
    hi = [min(F(1), v+radius) for v in p]
    possible = []
    for a, b in itertools.combinations(range(3), 2):
        c = 3-a-b
        for qa, qb in itertools.product((lo[a], hi[a]), (lo[b], hi[b])):
            q = [F(0)]*3
            q[a], q[b], q[c] = qa, qb, 1-qa-qb
            if all(lo[j] <= q[j] <= hi[j] for j in range(3)):
                assert sum(abs(q[j]-p[j]) for j in range(3)) <= 2*radius
                possible.append(sum(q[j]*values[j] for j in range(3)))
    return min(possible)


def main():
    original_graph = (HERE/'NATIVE_GRAPH.private.bin').read_bytes()
    original_sign = (HERE/'OUTPUT.private.bin').read_bytes()
    world_start = 20 + 8*struct.unpack_from('<I', original_graph, 16)[0]
    n = struct.unpack_from('<I', original_graph, world_start)[0]
    node_start = world_start + 8
    first_row = node_start + 69
    arity = original_graph[first_row]
    assert arity > 0
    first_mass = first_row + 1
    sign_start = 16 + 8*struct.unpack_from('<I', original_sign, 12)[0]
    cases = []

    def graph_edit(name, patches, reason):
        modified = bytearray(original_graph)
        edits = []
        for offset, data in patches:
            edits.append({'offset': offset, 'before_hex': modified[offset:offset+len(data)].hex(), 'after_hex': data.hex()})
            modified[offset:offset+len(data)] = data
        cases.append((name, bytes(modified), original_sign, reason, edits, False))

    graph_edit('zero_mass_row', [(first_mass+12*j, struct.pack('<d', 0.0)) for j in range(arity)], 'zero total transition mass')
    graph_edit('self_cycle', [(first_mass+8, struct.pack('<I', 0))], 'strict DAG transition')
    graph_edit('successor_out_of_range', [(first_mass+8, struct.pack('<I', n))], 'invalid successor')
    graph_edit('terminal_illegal', [(node_start+4, bytes([original_graph[node_start+4] & ~16]))], 'both terminal actions must be legal')
    graph_edit('nonfinite_source_interval', [(node_start+5, struct.pack('<d', math.nan))], 'nonfinite input')
    cases.append(('trailing_graph_bytes', original_graph+b'\x00', original_sign, 'graph length mismatch', [{'append_hex':'00'}], False))
    for name, offset, reason in [('protected_score_tamper', sign_start+24, 'protected score word changed'),
                                 ('interval_tamper', sign_start, 'declared outward expansion')]:
        modified = bytearray(original_sign)
        old = struct.unpack_from('<d', modified, offset)[0]
        new = struct.pack('<d', math.nextafter(old, math.inf))
        modified[offset:offset+8] = new
        cases.append((name, original_graph, bytes(modified), reason,
                      [{'sign_offset':offset,'before_hex':struct.pack('<d',old).hex(),'after_hex':new.hex()}], False))
    small_graph, small_sign = synthetic([1.0], 0.0, (math.nextafter(0.5, math.inf),))
    cases.append(('near_zero_reward_margin', small_graph, small_sign, 'rounding margin unresolved',
                  [{'synthetic_graph_hex':small_graph.hex(),'synthetic_sign_hex':small_sign.hex()}], False))
    cases.append(('existing_certificate_protected', original_graph, original_sign, 'File exists', [], True))
    records = []
    with tempfile.TemporaryDirectory(prefix='hepta-native-gain-controls-') as temporary:
        directory = Path(temporary)
        for name, graph, sign, reason, edits, existing in cases:
            gp, sp, out = directory/'graph.bin', directory/'sign.bin', directory/'result.bin'
            gp.write_bytes(graph); sp.write_bytes(sign)
            if existing:
                out.write_bytes(b'unchanged-existing-certificate')
            result = subprocess.run([str(HERE/'native_gain'),str(gp),str(sp),str(out)],capture_output=True,text=True,timeout=20)
            assert result.returncode == 2 and reason in result.stderr, (name,result.returncode,result.stderr)
            if existing:
                assert out.read_bytes() == b'unchanged-existing-certificate'
                out.unlink()
            else:
                assert not out.exists()
            records.append({'name':name,'expected_error':reason,'exit_code':result.returncode,
                            'stderr':result.stderr,'patches':edits,'graph_sha256':sha(graph),
                            'sign_sha256':sha(sign),'partial_output_published':False})
        graph, sign = synthetic([0.7,0.29,0.01], 0.05)
        gp.write_bytes(graph);sp.write_bytes(sign)
        result = subprocess.run([str(HERE/'native_gain'),str(gp),str(sp),str(out)],capture_output=True,text=True,timeout=20)
        assert result.returncode == 0, result.stderr
        bounds = struct.unpack_from('<4d', out.read_bytes(), 40)
        terminal = [4*F(p)-2-F(2)**-50 for p in (0.55,0.7,0.9)]
        exact = vertex_minimum([F(p) for p in (0.7,0.29,0.01)], terminal, F(0.05))
        assert 0 <= F(bounds[0]) < exact
        assert all(0 <= F(v) <= t for v,t in zip(bounds[1:],terminal))
        positive = {'name':'probability_saturation_is_conservative_not_exact','native_root':bounds[0],
                    'exact_root_fraction':[str(exact.numerator),str(exact.denominator)],
                    'exact_root_display':float(exact),'strict_gap_display':float(exact-F(bounds[0])),
                    'graph_hex':graph.hex(),'sign_hex':sign.hex()}
    report = {'schema':'hepta.native-gain-controls.v2','status':'PASS',
              'binary_sha256':sha((HERE/'native_gain').read_bytes()),
              'source_sha256':sha((HERE/'native_gain.rs').read_bytes()),
              'control_source_sha256':sha(Path(__file__).read_bytes()),
              'refusal_controls':records,'positive_control':positive,
              'actual_checkpoint_parameters_modified':False,'production_adoption':False}
    (HERE/'NATIVE_GAIN_CONTROLS.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'status':'PASS','refusals':len(records),'positive_control':{k:v for k,v in positive.items() if not k.endswith('_hex')}}))


if __name__ == '__main__':
    main()
