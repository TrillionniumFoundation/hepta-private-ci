"""Read only existing Pure8 originals; no scientific candidate import or replay.

This is a narrow evidence inspection, not another implementation of the
producer's 340 checks. It verifies the pinned bytes and independently derives
six selected rational entries from saved inputs. All 3992-coordinate comparison
results remain attributed to the already saved reference and reader reports.
"""
from pathlib import Path
from fractions import Fraction as Q
import ast
import hashlib
import importlib.abc
import json
import struct
import sys

ROOT = Path('/workspace/scratch/29c21622cfa1')
ACTUAL = ROOT / 'runtime_hia_adaptive_readout_pure_v1/actual_v1'
SOURCE = ACTUAL.parent / 'frozen_source'
OUT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def identity(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


def verify(row):
    found = identity(Path(row['path']))
    if any(found[k] != row[k] for k in ('bytes', 'sha256')):
        raise AssertionError(('saved identity', row['path']))
    return found


def rational(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


class NoScientificImport(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if (fullname.startswith(('learned_', 'natural400_', 'readout_', 'native_',
                                 'walsh_', 'qualify_', 'run_readout'))):
            raise ImportError('Scientific import forbidden during evidence inspection: ' + fullname)
        return None


def decode_npy(raw):
    if raw[:6] != b'\x93NUMPY':
        raise ValueError('NPY magic')
    version = tuple(raw[6:8])
    if version == (1, 0):
        width, length = 2, struct.unpack_from('<H', raw, 8)[0]
    elif version in ((2, 0), (3, 0)):
        width, length = 4, struct.unpack_from('<I', raw, 8)[0]
    else:
        raise ValueError('NPY version')
    start = 8 + width
    header = ast.literal_eval(raw[start:start+length].decode('utf8' if version == (3, 0) else 'latin1'))
    if header['descr'] != '<f8' or header['fortran_order'] is not False:
        raise ValueError('Only retained C-order little-endian binary64')
    count = 1
    for n in header['shape']:
        count *= n
    body = raw[start+length:]
    if len(body) != count * 8 or count > 8192:
        raise ValueError('Bounded complete NPY')
    return {'shape': header['shape'], 'values': struct.unpack('<' + 'd'*count, body),
            'word_sha256': hashlib.sha256(body).hexdigest(), 'raw': body}


def plain(capture):
    seen = {}
    def walk(x):
        if x is None or type(x) in (str, bool, int):
            return x
        fields = set(x)
        if fields == {'fraction_numerator_decimal', 'fraction_denominator_decimal'}:
            return Q(int(x['fraction_numerator_decimal']), int(x['fraction_denominator_decimal']))
        if fields == {'python_float_hex', 'ieee754_le_hex'}:
            return struct.unpack('<d', bytes.fromhex(x['ieee754_le_hex']))[0]
        if fields == {'object_ref'}:
            return seen[x['object_ref']]
        token = x['object_id']
        if 'array' in x:
            value = decode_npy(capture['array_bytes'][x['array']['content']])
            seen[token] = value
            return value
        if 'dict_items' in x:
            value = {}
            seen[token] = value
            value.update((walk(k), walk(v)) for k, v in x['dict_items'])
            return value
        for field in ('tuple', 'list'):
            if field in x:
                value = []
                seen[token] = value
                value.extend(walk(v) for v in x[field])
                return value
        value = {'__class__': x['class']}
        seen[token] = value
        value.update((k, walk(v)) for k, v in x['fields'])
        return value
    return walk(capture['value'])


def item(array, *indices):
    offset = 0
    if len(indices) != len(array['shape']):
        raise ValueError('Index rank')
    for i, size in zip(indices, array['shape']):
        if not 0 <= i < size:
            raise ValueError('Index extent')
        offset = offset * size + i
    return Q.from_float(array['values'][offset])


def nested(value, indices):
    for i in indices:
        value = value[i]
    return value


def main():
    handoff_pin = {'path': str(ACTUAL/'HANDOFF.json'), 'bytes': 26069,
        'sha256': '3a5348ede0e3173ff66d3878cb5685584943269092588180f8662825fb5845c8'}
    pins = [verify(handoff_pin)]
    h = read(ACTUAL/'HANDOFF.json')
    for row in h['originals']:
        pins.append(verify(row['local']))
    for key in ('actual_success_binding', 'analysis', 'audit', 'original_path_map'):
        pins.append(verify(h[key]))
    pins.extend(verify(r) for r in h['audit_source'])
    source_pins = []
    for name, row in read(SOURCE/'SOURCE_MANIFEST.json')['files'].items():
        source_pins.append(verify({'path': str(SOURCE/name), **row}))
    review_path = ROOT/'repo_audit_adaptive_readout_v1/REVIEW_PACKET_V1.json'
    pins.append(verify({'path': str(review_path), 'bytes': 97452,
        'sha256': '53c1201d7c2ceaa19b1672cf0b07abf5de0cf4e41055f8f1db84bac91daa236d'}))
    original = read(review_path)['files']
    candidate_keys = {}
    for name in ('learned_mass_readout.py', 'readout_pure_cases.py', 'readout_fraction_reference.py'):
        keys = [k for k in original if k.endswith('/'+name) or k == name]
        if len(keys) != 1 or (SOURCE/name).read_bytes() != original[keys[0]].encode():
            raise AssertionError(('candidate changed', name))
        candidate_keys[name] = keys[0]

    status = read(ACTUAL/'NORMAL_STATUS.original.json')
    kernel = read(ACTUAL/'originals/science/KERNEL_RESULT.original.json')
    audit = read(ACTUAL/'INDEPENDENT_AUDIT.json')
    if not (status['state'] == 'succeeded' and status['exit_code'] == 0
            and status['output_complete'] and status['output_durable']
            and kernel['passed'] and audit['passed']):
        raise AssertionError('Original successful controls')

    # Use only the already frozen storage reader. Neither candidate modules nor
    # their constructors, validators, forward, reverse or reference are loaded.
    sys.dont_write_bytecode = True
    sys.meta_path.insert(0, NoScientificImport())
    sys.path.insert(0, str(SOURCE))
    import n4_return_reader as reader
    protocol = read(SOURCE/'PROTOCOL.json')
    suffixes = ('fraction_reference_request', 'fraction_reference_returned',
                'mixed_forward_returned', 'mixed_vjp_returned',
                'old_null_returned', 'learned_null_returned',
                'signed_forward_returned', 'reject_mix_exception',
                'reject_phi_exception', 'reject_l1_exception', 'reject_tape_exception')
    names = []
    for suffix in suffixes:
        found = [n for n in protocol['capture_names'] if n.endswith('_'+suffix)]
        if len(found) != 1:
            raise AssertionError(('capture uniqueness', suffix))
        names.append(found[0])
    decoded, captures = {}, []
    for suffix, (name, capture) in zip(suffixes, reader.read_captures(ACTUAL/'originals/science/records', names)):
        decoded[suffix] = plain(capture)
        captures.append({'name': name, 'frame_sequence': capture['manifest']['frame_sequence'],
            'arrays': {k: {'bytes': len(v), 'sha256': hashlib.sha256(v).hexdigest()}
                       for k, v in capture['array_bytes'].items()}})

    args = decoded['fraction_reference_request']['args']
    boundary, active, age, escape, phi, mix, bar, wa, wg, low, span = args
    exact = decoded['fraction_reference_returned']
    output, tape = decoded['mixed_forward_returned']
    backward = decoded['mixed_vjp_returned']
    coeff = tuple(item(wa, k) for k in range(40)) + tuple(item(wg, k) for k in range(8)) + (Q(1),)
    def mass(n, c, k):
        return item(active, n,c,k) if k < 40 else item(age,n,c,k-40) if k < 48 else item(escape,n,c)
    def old(n,j):
        return 2*sum((coeff[k]*mass(n,j,k) for k in range(49)), Q())-1
    def learned(n,j):
        return sum((item(phi,j,c,k)*mass(n,c,k) for c in range(8) for k in range(49)), Q())/8

    selected = []
    def prove(name, indices, formula, returned_word, reference_key=None):
        expected = nested(exact[reference_key or name], indices)
        if formula != expected:
            raise AssertionError(('independent selected rational formula', name, indices))
        error = abs(returned_word-formula)
        limit = Q(1, 2**38)*(1+abs(formula))
        if error > limit:
            raise AssertionError(('saved error', name, indices))
        selected.append({'quantity': name, 'indices': list(indices), 'derived': rational(formula),
            'saved_reference_equal': True, 'returned_word': rational(returned_word),
            'absolute_error': rational(error), 'fixed_limit': rational(limit)})
    n,j = 0,3
    prove('output',(n,8+j),(1-item(mix,j))*old(n,j)+item(mix,j)*learned(n,j),item(output,n,8+j))
    prove('learned',(1,4),learned(1,4),item(tape['learned'],1,4))
    prove('boundary_bar',(0,0),2*item(bar,0,0)/Q.from_float(span),item(backward['state']['boundary'],0,0))
    n,c,k = 1,1,48
    massbar = 2*(1-item(mix,c))*item(bar,n,8+c)*coeff[k]+sum((item(mix,j)*item(bar,n,8+j)*item(phi,j,c,k)/8 for j in range(8)),Q())
    prove('mass_bar',(n,c,k),massbar,item(backward['state']['escape'],n,c))
    j,c,k = 4,2,17
    phibar = item(mix,j)*sum((item(bar,n,8+j)*mass(n,c,k) for n in range(2)),Q())/8
    prove('potentials_bar',(j,c,k),phibar,item(backward['weights']['potentials'],j,c,k))
    j=4
    mixbar = sum((item(bar,n,8+j)*(learned(n,j)-old(n,j)) for n in range(2)),Q())
    prove('mix_bar',(j,),mixbar,item(backward['weights']['mix'],j))

    null_old = decoded['old_null_returned'][0]
    null_new = decoded['learned_null_returned'][0]
    delta_new = item(null_new,1,8)-item(null_new,0,8)
    max_old = max(abs(item(null_old,1,j)-item(null_old,0,j)) for j in range(16))
    if delta_new != Q(1,256) or max_old > Q(1,2**38):
        raise AssertionError('Saved null-separation pair')
    signed = decoded['signed_forward_returned'][1]['masses']
    signed_words = signed['raw'][:16].hex()
    if item(signed,0,0,0) != -Q(1,2**48) or signed['raw'][8:16] != bytes.fromhex('0000000000000080'):
        raise AssertionError('Saved negative and negative-zero mass words')
    errors = {s: decoded[s] for s in suffixes if s.endswith('_exception')}

    result = {'schema':'ndu.learned8.pure8.evidence-narrow-review.v1',
        'scope':'Existing originals and selected saved-word algebra only; not a second qualification.',
        'normal_job':status['job_id'], 'source_manifest':identity(SOURCE/'SOURCE_MANIFEST.json'),
        'verified_evidence_pins':pins, 'verified_source_pins':source_pins,
        'unchanged_three_scientific_members':candidate_keys,
        'selected_capture_readback':captures, 'selected_rational_entries':selected,
        'R02':{'saved_new_difference':rational(delta_new),'saved_old_max_difference':rational(max_old),
               'scope':'Synthetic instantaneous readout; not reachability or future unobservability.'},
        'R04':{'first_two_mass_words_le_hex':signed_words,'negative_and_negative_zero_preserved':True},
        'original_expected_errors':errors,
        'full_comparison_attribution':{'original_independent_audit':identity(ACTUAL/'INDEPENDENT_AUDIT.json'),
            'saved_checks':audit['check_count'],'saved_R03_coordinates':audit['saved_arithmetic']['R03_coordinates'],
            'not_reexecuted_here':True},
        'new_candidate_imports':0,'new_candidate_forward':0,'new_candidate_VJP':0,
        'new_qualification_calls':0,'new_model_calls':0,'new_target_reads':0,
        'archive_scope':'Byte-bind local originals/frames; no new outer/science ZIP scan or download.'}
    path=OUT/'EVIDENCE_INSPECTION.json'
    with path.open('x') as f:
        json.dump(result,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')
    print(json.dumps({'evidence':identity(path),'selected_entries':len(selected),
                      'selected_captures':len(captures),'scientific_calls':0},sort_keys=True))


if __name__=='__main__':
    main()
