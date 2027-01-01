"""Version-preserving cover sampling; old default sampling stays unchanged."""
from h36_weight_terminal_v1.common import Meter, need
from h36_weight_terminal_v1.binding import admit_weights
from h36_weight_terminal_v1.contract import Cell, require_cover, require_point
from h36_weight_terminal_v1.cover_state import _event, _cell, _upper, _commit
from .contract import require_session
from .point import evaluate_point


def sample_cell(session, state, index, weights, *, work, trace):
    m = Meter(work, trace, (session, state, index, weights))
    try:
        def shared():
            require_session(session, work)
            require_cover(state, work)
            need(state.family is session.family, "SAME_COVER_SHARED_TABLE_FAMILY")
        m.step("point_binding", 4096, shared)
        event = m.step("cover_check", 256, lambda: _event(state.family, state, m))
        cell = _cell(state, index)
        m.step("weights", 512, lambda: admit_weights(state.family.binding, weights, m))
        need(all(lo <= w <= hi for (lo, hi), w in zip(cell.bounds, weights)),
             "REPRESENTATIVE_INSIDE_CELL")
        local = {}
        trace["point_trace"] = local
        point = evaluate_point(session, weights,
            expected_session_digest=session.digest, work=work, trace=local)
        trace["point_returned_before_cover_commit"] = point
        work.check()
        require_point(point, state.family)
        upper = _upper(cell, point, m)
        updated = Cell(cell.index, cell.bounds, upper, "sampled")
        cells = tuple(updated if c.index == index else c for c in state.cells)
        return _commit(state.family, cells, state.parents, state.points+(point,),
                       event, state, m)
    except BaseException as error:
        m.failed(error)
        raise
