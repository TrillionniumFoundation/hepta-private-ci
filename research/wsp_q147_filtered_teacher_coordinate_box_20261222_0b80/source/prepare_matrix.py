"""Unexecuted once-only CSR and positive teacher-support preparation."""
from fractions import Fraction as F
import hashlib
import math
import struct
from bounded_io import need, pin, json_bytes
from teacher_inputs import AXIS, bind, common, load_case
from teacher_support import positive_support
from teacher_geometry import geometry, comparison_rows, solver_row, MUTABLE

STREAM_NAMES = ('CSR_DATA.f64le','CSR_COLUMNS.i32le','CSR_ROWPTR.i32le',
    'BOUNDS.f64le','ROW_AXIS.u32le','ROW_BOX_OBSTRUCTION.u8')


def run(index, extra_metadata, reader, writer, work, ledger):
    bind(index, reader, extra_metadata)
    reader.scope.reads.update(ref['path'] for ref in index['common'].values())
    reader.scope.reads.update(ref['path'] for c in index['cases'] for ref in c['roles'].values())
    first_payload_read = len(reader.log)
    parent, reference, binding, schema = common(index, reader)
    parameter = geometry(parent, reference, work)
    need(tuple(binding['body_mutable_indices']) == MUTABLE and
        str(parameter['norm']) == binding['reference_delta_norm_squared'] and
        str(parameter['rho']) == binding['rho_squared_exact'], 'actual fixed parameter-axis and radius equality')
    streams = {name: writer.stream(name) for name in STREAM_NAMES}
    streams['CSR_ROWPTR.i32le'].write(struct.pack('<i',0))
    rows = nonzeros = support_states = support_edges = exact_row_bytes = 0
    obstruction_count, obstructions, supports = 0, [], []
    exact_sha = hashlib.sha256()
    ledger['phase'] = 'complete_fixed_teacher_support_and_exact_rows'
    try:
        for case in index['cases']:
            work.tick(); ledger['case_ordinal'] = case['ordinal']
            original = load_case(case, reader)
            support = positive_support(original['teacher'], original['law']['masks'],
                original['law']['normalized_own_edges'], budget=work.tick, work=work)
            support_states += len(support['states']); support_edges += support['positive_edges']
            need(support_states <= 21417, 'whole proven support bound')
            supports.append({k:case[k] for k in AXIS} | dict(support=support,
                source_roles=case['roles'], teacher=pin(original['teacher'])))
            for state in support['states']:
                work.tick()
                selected = original['teacher'][state]
                compare = comparison_rows(parameter, original['hidden'][384*state:384*(state+1)],
                    original['scores'][48*state:48*(state+1)], original['law']['masks'][state], selected, work)
                for row in compare:
                    encoded, bound, scale = solver_row(row, work)
                    need(rows < 107085 and nonzeros+len(encoded) <= 10494330, 'complete CSR count cap')
                    axis = (case['ordinal'],state,selected,row['competitor'])
                    exact = json_bytes(dict(axis=axis, row=row))
                    need(len(exact) <= 1<<20 and exact_row_bytes+len(exact) <= 2<<30, 'bounded exact-row hash work')
                    exact_row_bytes += len(exact); exact_sha.update(exact)
                    minimum = work.sum(min(F(0),v) for _,v in row['coefficients'])
                    impossible = minimum > row['bound']
                    obstruction_count += impossible
                    if impossible and len(obstructions) < 16:
                        obstructions.append(dict(row=rows,axis=axis,minimum_over_box=minimum,
                            upper_bound=row['bound'],scope='this exact sufficient-margin row only'))
                    streams['ROW_BOX_OBSTRUCTION.u8'].write(bytes([int(impossible)]))
                    if encoded:
                        streams['CSR_DATA.f64le'].write(struct.pack('<'+'d'*len(encoded),*(v for _,v in encoded)))
                        streams['CSR_COLUMNS.i32le'].write(struct.pack('<'+'i'*len(encoded),*(j for j,_ in encoded)))
                    streams['BOUNDS.f64le'].write(struct.pack('<d',bound))
                    streams['ROW_AXIS.u32le'].write(struct.pack('<4I',*axis))
                    nonzeros += len(encoded); rows += 1
                    streams['CSR_ROWPTR.i32le'].write(struct.pack('<i',nonzeros))
            del original
    finally:
        for stream in streams.values():
            stream.close()
    active = [d != 0 for d in parameter['delta']]
    weights = [float(w) for w in parameter['objective']]
    need(all(math.isfinite(v) and (v>0) == a for v,a in zip(weights,active)), 'no lost objective direction')
    weight_ref = writer.save('OBJECTIVE.f64le',struct.pack('<147d',*weights))
    support_ref = writer.json('SUPPORT_INDEX.json',supports)
    rows_refs = {name:s.ref for name,s in streams.items()}
    need(len(reader.log)-first_payload_read == 889 and
        sum(x['bytes'] for x in reader.log[first_payload_read:]) == 28486330,
        'all and only fixed payload reads, each once')
    seal = dict(schema='hepta.filtered-teacher-single-LP-matrix.v1',complete=True,
        teacher='filtered_direct_q147',worlds=177,full_states=76984,variables=147,
        source_index=pin(json_bytes(index)), original_source_index=ledger['input_index_identity'],
        parent=pin(parent),reference=pin(reference),norm_squared=parameter['norm'],rho_squared=parameter['rho'],
        active_directions=active,rows=rows,nonzeros=nonzeros,support_states=support_states,
        support_positive_edges=support_edges,exact_row_sha256=exact_sha.hexdigest(),
        exact_row_hash_bytes=exact_row_bytes,rows_artifacts=rows_refs,objective=weight_ref,support_index=support_ref,
        single_row_box_obstructions=obstruction_count,first16_obstructions=obstructions,
        LP_should_start=obstruction_count==0,scope='fixed177 own support and strengthened affine teacher constraints',
        no_actual_head=True,no_LP_yet=True,no_PMF_or_value_DP=True)
    # Every matrix/support artifact is read back in full before this seal is returned.
    writer_reader = type(reader)(reader.scope,work.tick,file_cap=128<<20,bytes_cap=192<<20,reads_cap=32)
    for ref in (*rows_refs.values(),weight_ref,support_ref):
        writer_reader.read(ref)
    seal['complete_artifact_readback'] = writer_reader.log
    seal_ref = writer.json('MATRIX_SEAL.json',seal,terminal=True)
    writer.sync_directory(); ledger['phase']='matrix_complete'
    return dict(complete=True,matrix_seal=seal_ref,rows=rows,nonzeros=nonzeros,
        support_states=support_states,single_row_box_obstructions=obstruction_count,
        original_reads=reader.log,expanded_bytes=reader.expanded_bytes,arithmetic=work.result(),
        LP=0,head_calls=0,Actor=0,PMF=0,DP=0)
