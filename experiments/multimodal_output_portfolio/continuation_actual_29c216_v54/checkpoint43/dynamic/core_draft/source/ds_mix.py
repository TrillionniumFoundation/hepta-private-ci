"""Three explicit exposure choices entering the original 16-step physical path."""
import numpy as np
import qvi_batch as q
import natural400_adaptive_actor_core as core
import modal_execution as execution
import gc_contract as G
from modal_recording import cost
from natural400_common import owned, seal
import ds_contract as C
import ds_current as current


def mixed(share_id, dT, dA, dI, dV):
    weights = C.share(share_id)
    drives = (dT, dA, dI, dV)
    C.need(all(d.shape == (1, 5) and d.dtype == np.dtype('<f8') for d in drives), 'Four F64 held drive buffers')
    out = np.empty((1, 5), dtype='<f8')
    for j in range(5):
        # All four products and all three additions execute, including zero shares.
        total = float(weights[0]) * float(drives[0][0, j])
        for m in range(1, 4):
            total = total + float(weights[m]) * float(drives[m][0, j])
        out[0, j] = total
    C.need(np.all(np.isfinite(out)), 'Finite actual held drive; no clipping')
    return owned(out)


def physics(base, owner, root, node, signals, atom, share_id, recorder, retain):
    C.need(type(atom) is int and 0 <= atom < 16, 'Fixed complete atom ordinal')
    shares = C.share(share_id)
    first_call = len(recorder.rows)
    signs = C.ATOMS[atom]
    drives = tuple(recorder.call('ds.original_drive.%d' % m,
        cost(scalar_multiply=5, scalar_add=10, tanh=5), execution._drive,
        root.encoded, owner.drive_raw, m, sign) for m, sign in zip(C.MODES, signs))
    held = recorder.call('ds.mixed_held_drive', cost(scalar_multiply=20, scalar_add=15),
                         mixed, share_id, *(d['driven'] for d in drives))
    initial = node['physical'].copy()
    state, steps = initial.copy(), []
    for tick in range(C.TICKS):
        step = recorder.call('ds.q_step.%d' % tick, cost(q_step=1), q.step, base.body, state, held)
        steps.append(step)
        state = step.state
        state.validate()
    trace = recorder.call('ds.full_rollout', cost(), q.Rollout, owned(base.body),
                          owned(np.broadcast_to(held, (16, 1, 5))), initial, steps)
    cache = execution._compose_state(base, state, recorder)
    p = {'schema': 'ndu.dynamic-share.current-physics.v1', 'parent_identity': node['identity'],
         'gain_parent_identity': node['parent']['identity'], 'origin_root_identity': root.identity,
         'signal_identity': signals['identity'], 'atom': atom, 'signs': signs,
         'share_id': share_id, 'portfolio': shares, 'drives': drives, 'held': held,
         'law_order_project_indices': C.MODES,
         'held_rounding_order': 'four-RN64-products-left-fold-in-T-A-I-V-order-including-zero-products',
         'trace': trace, 'state': state, 'cache': cache,
         'original_call_ids': tuple(r['id'] for r in recorder.rows[first_call:])}
    p['identity'] = seal(C.PROFILE + ':physics:' + repr((node['identity'], signals['identity'], atom,
        share_id, shares, core.trace_id(trace), cache.identity)),
        (('held', held),) + tuple(zip(C.STATE_NAMES, state.arrays())))
    core._same_state(trace.initial, node['physical'], 'Actual same current state for every exposure')
    core._same_state(trace.state(16), state, 'Actual endpoint after sixteen physical steps')
    core._same_words(trace.parameters, base.body, 'Same fixed physical owner')
    G.same(trace.inputs, np.broadcast_to(held, (16, 1, 5)), 'Complete held input on all ticks')
    current.same_state(state, cache.readout_tape.state, 'Physical/readout join')
    return p, G.keep(retain, 'ds.complete_current_physics', p)
