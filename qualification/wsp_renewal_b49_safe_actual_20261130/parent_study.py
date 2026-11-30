"""One preselected exact-H class and one fixed numerical LP per parent."""
import json
import os
from pathlib import Path
import time
import traceback
import numpy as np

MAX_CONSTRAINT_BYTES = 200000 * 50 * 8
MAX_VECTOR_BYTES = 16 << 20


def retain_vectors(directory, vectors, helpers):
    """Retain every returned numerical vector, including nonfinite diagnostics."""
    total = 0
    for name, value in vectors.items():
        if not isinstance(name, str) or not isinstance(value, np.ndarray) or value.dtype.hasobject:
            raise ValueError('plain named numerical vectors')
        total += value.nbytes
    if total > MAX_VECTOR_BYTES:
        raise ValueError('predeclared full-vector byte cap')
    pins = {k: dict(shape=list(v.shape), dtype=str(v.dtype), bytes=v.nbytes,
                   sha256=helpers.sha(v.tobytes()), all_finite=bool(np.isfinite(v).all()))
            for k, v in vectors.items()}
    if vectors:
        with (Path(directory) / 'VECTORS.npz').open('xb') as handle:
            np.savez_compressed(handle, **vectors); handle.flush(); os.fsync(handle.fileno())
    helpers.save(Path(directory) / 'VECTOR_PINS.json', dict(total_uncompressed_bytes=total, arrays=pins))


def execute(fit, current, directory, vg, core, proposal, candidate, dc, helpers, global_work, budget):
    """All160 original cache entries must have been authenticated by the caller."""
    directory = Path(directory); directory.mkdir(exist_ok=False)
    started_cpu, started_wall = time.process_time(), time.monotonic()
    row = dict(status='STARTED', selected='KEEP', accepted=False, work={}, worlds=[],
               error=None, numerical_minimum_proved=False, infeasibility_proved=False)
    vectors, returned = {}, {}
    helpers.save(directory / 'STARTED.json', dict(fit=fit, before_work=global_work.copy(),
        solver_limit=1, parent_cpu_seconds=20, parent_wall_seconds=24))
    head, base, graphs = current['head'], current['base'], current['graphs']
    try:
        if len(graphs) != 32:
            raise ValueError('exact original32 ordered graph entries')
        worlds = [dict(hidden=item['hidden'], scores=item['old']['detail']['scores'],
                       masks=np.asarray(item['graph']['masks'], dtype=bool),
                       terminal=np.asarray(item['graph']['terminal'], dtype='<f8'),
                       occupancy=item['old']['detail']['occupancy']) for item in graphs]
        selection, flip = core.choose_class(worlds, row['work'], budget)
        row['selection'] = selection
        for ordinal, mask in enumerate(flip):
            vectors[f'must_flip_{ordinal:02d}'] = mask
        helpers.save(directory / 'SELECTION.json', dict(selection=selection,
            exact_class_mask_pins=[dict(ordinal=i, rows=len(mask), bytes=mask.nbytes,
                sha256=helpers.sha(mask.tobytes())) for i, mask in enumerate(flip)],
            original_world_identities=[item['old']['identity'] for item in graphs]))
        if selection['status'] != 'ONE_CLASS_SELECTED':
            row['status'] = selection['status']
            return row
        blocks, rhs, identities, byte_count = [], [], [], 0
        for ordinal, item in enumerate(graphs):
            budget(); world = worlds[ordinal]
            matrix, bounds, ids = core.build_world(world['hidden'], head, world['scores'],
                world['masks'], world['terminal'], flip[ordinal], row['work'], budget)
            byte_count += matrix.nbytes + bounds.nbytes
            if len(identities) + len(ids) > core.MAX_ROWS or byte_count > MAX_CONSTRAINT_BYTES:
                raise ValueError('complete parent constraint row/byte cap')
            blocks.append(matrix); rhs.append(bounds)
            identities.extend(dict(ordinal=ordinal, **identity) for identity in ids)
        matrix, bounds = np.concatenate(blocks, axis=0), np.concatenate(rhs)
        if matrix.nbytes + bounds.nbytes != byte_count or matrix.shape != (len(bounds), 49):
            raise ValueError('complete parent constraint dimensions')
        vectors['rhs'] = bounds
        helpers.save(directory / 'SYSTEM.json', dict(fit=fit, rows=len(bounds), columns=49,
            matrix_sha256=helpers.sha(matrix.tobytes()), rhs_sha256=helpers.sha(bounds.tobytes()),
            matrix_and_rhs_bytes=byte_count, identities=identities, margin=core.MARGIN,
            exact_radius_source='original Q147', affine_proxy_is_not_F64_certificate=True,
            target_class=selection['target']['H49_word_sha256']))
        # Durable before invocation: a hard stop must not erase the intended LP.
        helpers.save(directory / 'LP_CONFIGURATION.json', dict(method='highs-ds',
            options=proposal.OPTIONS, authority=proposal.source_identity(),
            variables=50, original_rows=len(bounds), total_rows=len(bounds)+98,
            source_matrix_sha256=helpers.sha(matrix.tobytes()),
            source_rhs_sha256=helpers.sha(bounds.tobytes()), call_limit=1,
            original_ball_constraint_in_LP=False, scientific_return_not_yet_observed=True))
        rows, report, _ = proposal.propose(matrix, bounds, head, row['work'], budget, returned)
        row['proposal'] = report
        if rows is None:
            row['status'] = 'LP_ABSTAINED_NO_CANDIDATE'
            return row
        row['changed_B_words'] = int(np.count_nonzero(rows[3].view('u8') != head[3].view('u8')))
        if rows.tobytes() == head.tobytes():
            for ordinal, item in enumerate(graphs):
                budget(); world = worlds[ordinal]; old = item['old']
                gate = core.policy_gate(world['scores'], world['scores'], world['masks'],
                                        world['terminal'], flip[ordinal])
                row['worlds'].append(dict(ordinal=ordinal, qualified=gate['passed'],
                    policy_gate=gate, cached_unchanged_model=True, utility_difference=0.,
                    report=old['report'], KEEP_report=old['report'], identity=old['identity']))
            budget()
            row.update(status='UNCHANGED_KEEP', accepted=False, candidate_replays=0)
            return row
        actual, gate = candidate.serialized(base, rows, directory, dc, helpers)
        row['model_gate'] = gate
        if actual is None:
            row['status'] = 'REJECTED_EXACT_BALL'
            return row
        for ordinal, item in enumerate(graphs):
            budget(); prefix, observed = {}, None
            try:
                observed = candidate.evaluate(item['graph'], item['hidden'], actual, item['old'],
                    vg, core, row['work'], prefix, budget, flip[ordinal])
                observed.update(ordinal=ordinal, identity=item['old']['identity'])
                row['worlds'].append(observed)
            finally:
                candidate.persist(directory / f'WORLD_{ordinal:02d}.npz', prefix, observed, helpers)
        budget()
        accepted = len(row['worlds']) == 32 and all(w['qualified'] for w in row['worlds'])
        row.update(status='ACCEPTED_SAFE_B49' if accepted else 'REJECTED_ACTUAL_GATES',
            accepted=accepted, selected='B49' if accepted else 'KEEP')
        return row
    except TimeoutError as error:
        row.update(status='BUDGET_EXHAUSTED', error=dict(type=type(error).__name__, message=str(error)))
        return row
    except BaseException:
        row.update(status='FAILED', error=dict(traceback=traceback.format_exc()))
        return row
    finally:
        # The numerical core fills this before its post-call budget gate. Preserve
        # all results even when that gate raises before the ordinary return.
        if 'report' in returned:
            row['proposal'] = returned['report']
        for name, value in returned.get('vectors', {}).items():
            vectors['solver_' + name] = value
        retain_vectors(directory, vectors, helpers)
        row.update(process_cpu_seconds=time.process_time()-started_cpu,
            wall_seconds=time.monotonic()-started_wall,
            tail='parent RESULT fsync included in whole-process wait4')
        helpers.save(directory / 'RESULT.json', row)
