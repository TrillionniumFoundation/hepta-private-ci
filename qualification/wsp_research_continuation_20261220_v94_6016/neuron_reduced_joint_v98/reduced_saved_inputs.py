"""Read exact saved V95/V97 words; no row reduction, dot product or solver.

The new archive is only a byte transport.  Its manifest is frozen after the
independent V97 collection closes; it is not a caller's claim of a new proof.
"""
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
import zlib
from fkeep_core import need
from joint_core import METHOD, OPTIONS, STRICT_MARGIN

V95 = {'bytes': 9603105,
       'sha256': '72778fd948d05d81345954d8428b1580b4b48bf56ba567bb639d63e1c62cdac8'}
V97 = {'bytes': 4438019,
       'sha256': '0a44b20e4f651886ec2aa1b3d9da47be89d0370c0d326c9a8137a15acbe03e80'}
RESULT = {'bytes': 5419,
          'sha256': '124342cc0b30fa2804e9a0f0c81286b307f467f5f8498fd3f539f7b488442049'}
ZERO = bytes(8)
ONE = struct.pack('<d', 1.0)
MINUS_ONE = struct.pack('<d', -1.0)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def unzip_one(raw, size):
    need(type(size) is int and 0 <= size <= 262144, 'finite saved raw slice')
    d = zlib.decompressobj(31)
    out = d.decompress(raw, size + 1)
    need(d.eof and not d.unused_data and not d.unconsumed_tail and len(out) == size,
         'whole saved gzip member with no trailing stream')
    return out


def load(spec, read_pinned, budget, count, emit, bound, pages):
    budget('retained_input_archive', 0)
    raw = read_pinned(spec['archive'])
    need(len(raw) <= 4194304, 'one normal private input file cap')
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(1 <= len(infos) <= 512 and len({x.filename for x in infos}) == len(infos)
         and all(not x.is_dir() and x.filename == Path(x.filename).name for x in infos)
         and sum(x.file_size for x in infos) <= 4194304,
         'bounded flat compressed-payload archive')
    manifest_raw = z.read('INPUT_MANIFEST.json')
    need(pin(manifest_raw) == spec['member_manifest'], 'frozen exact transport manifest')
    m = json.loads(manifest_raw)
    need(m['schema'] == 'v98-exact-retained-original-word-transport-v1'
         and m['V95_archive'] == V95 and m['V97_archive'] == V97
         and m['V97_result'] == RESULT and m['V97_byte_closure'] == spec['byte_closure'],
         'same completed source attempts and independent byte closure')
    need(set(z.namelist()) == set(m['members']) | {'INPUT_MANIFEST.json'},
         'all and only frozen members')
    data = {}
    for number, (name, expected) in enumerate(m['members'].items()):
        budget('retained_member_binding', number)
        body = z.read(name)
        need(pin(body) == expected, 'original compressed payload or metadata word bytes')
        data[name] = body
    z.close()
    used = set()
    def metadata(role):
        name = m['metadata'][role]
        need(name in data and name not in used, 'one declared metadata role')
        used.add(name)
        return data[name]
    result_raw = metadata('V97_result')
    need(pin(result_raw) == RESULT and json.loads(result_raw)['completed'],
         'actual completed V97 scientific result')
    closure_raw = metadata('V97_byte_closure')
    need(pin(closure_raw) == spec['byte_closure'], 'actual complete after-only byte closure')
    closure = json.loads(closure_raw)
    need(closure['completed'] and closure['archive'] == V97
         and closure['retained_rows_compared_by_bytes'] == 10518
         and closure['original_problem_and_objective_preserved']
         and closure['independent_mathematical_replay']['passed'],
         'complete original row-byte mapping with inherited independent exact proof')
    summary_raw = metadata('V97_reduction_summary')
    summary = json.loads(summary_raw)
    need(pin(summary_raw) == spec['reduction_summary'], 'same actual reduction summary')
    kept = summary['kept_original_row_indices']
    need(kept == sorted(set(kept)) and len(kept) == 10518
         and kept[-310:] == list(range(18251, 18561)), 'actual retained subsequence')
    arrays = {}
    total = 0
    for role, item in m['arrays'].items():
        budget('saved_array_bytes', len(arrays))
        chunks = []
        offset = 0
        for part in item['parts']:
            budget('saved_array_slice', offset)
            name = part['name']
            need(name in data and name not in used and part['offset'] == offset,
                 'unique contiguous saved payload')
            packed = data[name]
            body = unzip_one(packed, part['raw']['bytes'])
            need(pin(body) == part['raw'], 'same decoded original words')
            used.add(name)
            chunks.append(body)
            offset += len(body)
            total += len(body)
            need(total <= 50331648, 'whole bounded saved decompression')
        body = b''.join(chunks)
        need(pin(body) == {k: item[k] for k in ('bytes', 'sha256')},
             'complete saved array role')
        if role in ('b', 'objective', 'original_problem'):
            need(pin(body) == {k: summary['reduced_arrays'][role][k]
                              for k in ('bytes', 'sha256')}, 'actual V97 array bytes')
        arrays[role] = body
    need(used == set(data) and set(arrays) == {
        'comparison_suffixes', 'epigraph_A', 'b', 'objective', 'original_problem', 'original_C_words',
        'original_b_words', 'reference_reserves'}, 'complete declared roles')
    # Lossless transport deduplication: the old admitted archive already owns
    # all Q-prefix words. Copy those words and the actual V97 suffix words;
    # bind the WHOLE resulting byte string to the actual saved V97 A digest.
    # This performs no floating arithmetic or new constraint assembly.
    suffix, epigraph = arrays['comparison_suffixes'], arrays['epigraph_A']
    b, c = arrays['b'], arrays['objective']
    A = bytearray(10518 * 2488)
    need(len(suffix) == 10208 * 1312 and len(epigraph) == 310 * 2488
         and len(b) == 10518 * 8
         and c == ZERO * 156 + ONE * 155, 'same retained dimensions and objective words')
    problem = json.loads(arrays['original_problem'])
    need(problem['rows'] == 18561 and problem['columns'] == 311
         and problem['original_comparison_rows'] == 18251
         and problem['additional_epigraph_rows'] == 310
         and problem['strict_margin_exact'] == str(STRICT_MARGIN)
         and problem['method'] == METHOD and problem['options'] == OPTIONS
         and problem['original_square16_checked_only_after_actual_storage'] is True
         and problem['original_B49_and_body_fixed'] is True
         and problem['original_Q_fixed'] is False and problem['feature_rescaling'] is False,
         'same original absolute-coordinate optimization contract')
    parameters = bound['parameters_raw']
    need(len(parameters) == 5488, 'same 686 parameter words')
    bounds = problem['bounds']
    need(len(bounds) == 311, 'all original variable bounds')
    for j in range(147):
        need(struct.pack('<d', bounds[j][0]) == parameters[(147+j)*8:(148+j)*8]
             and struct.pack('<d', bounds[j][1]) == parameters[(294+j)*8:(295+j)*8],
             'Q box still bound to the same original parameter words')
    need(bounds[147:155] == [[-1.0, 1.0]] * 8
         and bounds[155] == [float(STRICT_MARGIN)] * 2
         and bounds[156:] == [[0.0, None]] * 155, 'same z box, exact tau and abs auxiliaries')
    C, old_b = arrays['original_C_words'], arrays['original_b_words']
    need(len(C) == 18251 * 64 and len(old_b) == 18251 * 8,
         'all original saved C conversion and guarded RHS words')
    mapped = 0
    next_original = 0
    for first, last, qraw, _ in pages():
        budget('actual_input_Q_row_mapping', first)
        need(first == next_original and len(qraw) == (last-first)*1184,
             'all original Q147-plus-strict input pages')
        while mapped < 10208 and first <= kept[mapped] < last:
            old = kept[mapped]
            oldq = qraw[(old-first)*1184:(old-first+1)*1184]
            r = oldq[:1176] + suffix[mapped*1312:(mapped+1)*1312]
            A[mapped*2488:(mapped+1)*2488] = r
            need(r[:1176] == oldq[:1176] and r[1240:1248] == oldq[1176:1184]
                 and r[1176:1240] == C[old*64:(old+1)*64]
                 and r[1248:] == ZERO*155
                 and b[mapped*8:(mapped+1)*8] == old_b[old*8:(old+1)*8],
                 'same kept Q, C, strict, zero-aux and guarded RHS bytes')
            mapped += 1
        next_original = last
    need(mapped == 10208 and next_original == 18251, 'whole retained comparison mapping')
    A[10208*2488:] = epigraph
    A = bytes(A)
    need(pin(A) == {k: summary['reduced_arrays']['A'][k] for k in ('bytes', 'sha256')},
         'byte-copy reconstruction equals the complete actual retained original A')
    for j in range(155):
        budget('actual_input_epigraph_mapping', j)
        positive, negative = bytearray(2488), bytearray(2488)
        positive[j*8:(j+1)*8] = ONE
        negative[j*8:(j+1)*8] = MINUS_ONE
        positive[(156+j)*8:(157+j)*8] = MINUS_ONE
        negative[(156+j)*8:(157+j)*8] = MINUS_ONE
        k = 10208 + 2*j
        center = parameters[(490+j)*8:(491+j)*8] if j < 147 else ZERO
        opposite = (int.from_bytes(center, 'little') ^ (1 << 63)).to_bytes(8, 'little')
        need(A[k*2488:(k+1)*2488] == positive
             and A[(k+1)*2488:(k+2)*2488] == negative
             and b[k*8:(k+1)*8] == center and b[(k+1)*8:(k+2)*8] == opposite,
             'all original epigraph rows at actual P_Q and zero z center')
    reserve_strings = json.loads(arrays['reference_reserves'])
    need(type(reserve_strings) is list and len(reserve_strings) == 18251
         and all(type(v) is str for v in reserve_strings), 'all saved reference reserves')
    reserves = tuple(F(v) for v in reserve_strings)
    need(all(v >= 0 for v in reserves), 'original conditional error reserves')
    count['retained_original_rows_byte_checked'] = 10518
    count['original_reference_reserves_decoded'] = 18251
    count['new_constraint_feature_dot_calls'] = 0
    emit('REDUCED_SAVED_INPUT_BINDING.json', {
        'V95_archive': V95, 'V97_archive': V97, 'V97_result': RESULT,
        'V97_byte_closure': spec['byte_closure'], 'transport': pin(raw),
        'retained_original_rows': 10518, 'all_original_Q_input_rows_seen': next_original,
        'all_epigraph_rows': 310, 'original_guarded_C_rhs_rows': 18251,
        'same_original_P196_center_and_Q_bounds': True,
        'fixed_B49_kept_in_original_endpoint_square_budget': True,
        'exact_equivalence_scope': 'original real-dyadic system with tau exactly 2^-20',
        'transport_deduplication': 'existing admitted Q prefix plus original saved V97 suffix and epigraph bytes',
        'whole_actual_retained_A_digest_verified': True,
        'numeric_row_rescaling_or_reduction_replayed': False,
        'original_Q_or_C_dot_products_recomputed_before_LP': 0,
        'new_solver_model_or_candidate_calls': 0})
    return dict(arrays, A=A, problem=problem, kept=kept, reference_reserves=reserves,
                V95_archive=V95, V97_archive=V97, V97_result=RESULT,
                V97_byte_closure=spec['byte_closure'])
