"""Two existing native kernels for one frozen terminal point, no code generation."""
import struct
from fractions import Fraction
import box_layout
import box_reference
import actual_wire
import r4_layout
import durable
from native_driver import Journal, NativeSet


def start(root, output, protocol):
    caps = dict(libc_handles=1, elf_load_started=2, elf_load_returned=2,
                fenv_get_started=6, fenv_get_returned=6,
                fenv_set_started=2, fenv_set_returned=2, native_started=2, native_returned=2)
    journal = Journal(output, caps)
    return NativeSet(root, protocol['kernels'], journal), journal


def file_case(output, name, raw, write):
    item = write(name, raw)
    return dict(path=output.name+'/'+name, **{k: item[k] for k in ('bytes', 'sha256')})


def project(root, output, protocol, protocol_raw, data, native, count, write, save, event):
    if count.get('native_projection_stage_started', 0):
        raise ValueError('only one terminal projection')
    count['native_projection_stage_started'] = 1
    parents = struct.unpack_from('<147Q', data['SHARED_PARAMETERS.f64le'], 490*8)
    queries = struct.unpack('<147Q', data['N1_X'])
    eta = Fraction(protocol['original_outer_box_halfside_exact'])
    lo, hi, power = box_reference.dyadic128(eta)
    if power != 128 or eta.numerator != 112263146002103006206191890674319089359:
        raise ValueError('unchanged original exact dyadic128 radius')
    rows = [(p, lo, hi, power, q) for p, q in zip(parents, queries)]
    bindings = [bytes.fromhex(durable.pin(raw)['sha256']) for raw in
                (protocol_raw, data['N1_X'], data['SHARED_PARAMETERS.f64le'], data['E6_MODEL'], data['SAFE_GROUPS'])]
    wire, header = box_reference.pack_wire(rows, bindings)
    count['host_projection_reference_started'] = 1
    event('HOST_PROJECTION_REFERENCE_INTENT', maximum_coordinates=147)
    expected, details = box_reference.expected_output(rows, header)
    count['host_projection_reference_completed'] = 1
    count['host_projection_coordinates'] = count['host_RN32_calls'] = 147
    count['host_inward_F32_endpoint_calls'] = 294
    count['host_query_neighbor_endpoint_calls'] = 294
    count['host_RN32_internal_endpoint_calls'] = 2*sum(bool(q & ((1 << 63)-1)) for q in queries)
    count['host_total_F32_boundary_search_calls'] = 588 + count['host_RN32_internal_endpoint_calls']
    save('HOST_PROJECTION_DETAILS.private.json', details)
    case = dict(id='box', kernel='box', output_mode='box_full', expected_status=0,
                physical_rows=147, output_bytes=box_layout.OUTPUT_BYTES, sentinel='a5')
    for key, name, raw in [('wire', 'BOX_INPUT.bin', wire), ('header', 'BOX_HEADER.bin', header),
                          ('expected', 'BOX_EXPECTED.bin', expected)]:
        case[key] = file_case(output, name, raw, write)
    save('BOX_NATIVE_CASE.json', case)
    raw = native.call(case)
    words = [struct.unpack_from('<Q', raw, box_layout.RESULTS_AT+i*box_layout.RESULT_ROW_BYTES+5*8)[0]
             for i in range(147)]
    stored = b''.join(struct.pack('<I', w) for w in words)
    count['native_box_search_steps'] = struct.unpack_from('<Q', raw, 232)[0]
    count['native_box_coordinates'] = 147
    count['native_projection_stage_completed'] = 1
    summary = dict(coordinates=147, clipped_coordinates=struct.unpack_from('<Q', raw, 24)[0],
                   native_output_matches_host_exact_specification=True, unique_stored_vector=True,
                   source_query_sha256=durable.pin(data['N1_X'])['sha256'],
                   stored_Q147=durable.pin(stored), original_center_not_rounded=True,
                   original_Fraction_eta_preserved=True, source_real_point_reselected=False)
    save('PROJECTION_RESULT.json', summary)
    event('NATIVE_PROJECTION_COMPLETED', **summary)
    return stored, summary


def radius(root, output, protocol, data, native, candidate_raw, head_raw, original, count, write, save, event):
    count['native_R4_stage_started'] = 1
    reference = data['SHARED_PARAMETERS.f64le'][490*8:686*8]
    wire = actual_wire.bound_wire(reference, head_raw, protocol['r4_specification_sha256'],
                                  data['SHARED_PARAMETERS.f64le'], candidate_raw)
    header = wire[:r4_layout.HEADER_BYTES]
    admitted = actual_wire.admit_bound_wire(wire, header, durable.pin(wire)['sha256'],
                protocol['r4_specification_sha256'], data['SHARED_PARAMETERS.f64le'],
                candidate_raw, reference, head_raw)
    count['R4_wire_finite_word_checks'] = 2*392
    value = Fraction(original['full196_parent_norm_squared_exact'])
    expected = actual_wire.cached_expected_output(header, str(value.numerator)+'/'+str(value.denominator))
    case = dict(id='r4', kernel='r4', output_mode='r4_full', expected_status=0,
                physical_rows=196, output_bytes=r4_layout.OUTPUT_BYTES, sentinel='r4-pattern',
                within=original['original_parent_R4_pass'])
    for key, name, raw in [('wire', 'R4_INPUT.bin', wire), ('header', 'R4_HEADER.bin', header),
                          ('expected', 'R4_EXPECTED.bin', expected)]:
        case[key] = file_case(output, name, raw, write)
    save('R4_NATIVE_CASE.json', case)
    raw = native.call(case)
    count['native_R4_stage_completed'] = 1
    count['native_R4_complete_coordinate_pairs'] = 196
    summary = dict(passed=bool(struct.unpack_from('<Q', raw, 40)[0]), all196_native_pairs_completed=True,
                   native_full2048_bytes_equal_original_exact_host_norm=True,
                   full196_norm_squared_exact=str(value), original_parent_not_R3=True,
                   fixed_B49_not_quantized=True, wire_admission=admitted)
    save('NATIVE_R4_RESULT.json', summary)
    event('NATIVE_R4_COMPLETED', passed=summary['passed'])
    return summary
