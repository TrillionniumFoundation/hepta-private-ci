"""Finite closed-box coverage with same-point policies and no supplied oracle values."""
from fractions import Fraction
from math import gcd

from .binding import admit_weights
from .common import Meter, S, T, bounded_int, ceildiv, digest, integer, need
from .contract import (Cell, CoverState, MAX_CELLS, MAX_COVER_EVENTS,
                       _issue, require_family, require_cover, require_point)
from .point_binding import evaluate_point


def _event(family, state, m):
    require_family(family, m.work)
    log = family.journal
    need(log.cover_head is state, "CURRENT_IN_MEMORY_COVER_VERSION")
    need(log.cover_events < MAX_COVER_EVENTS, "COVER_EVENT_CAP")
    log.cover_events += 1
    m.p["cover_event"] = log.cover_events
    return log.cover_events


def _cell(state, index):
    integer(index, 0, 2*MAX_CELLS, "CELL_ID")
    matches = [cell for cell in state.cells if cell.index == index]
    need(len(matches) == 1 and matches[0].status not in ("pruned", "empty"), "OPEN_CELL")
    return matches[0]



def _empty_certificate(bounds):
    sums = []
    for side in (0, 1):
        numerator, denominator = 0, 1
        for pair in bounds:
            x = pair[side]
            a = numerator*x.denominator+x.numerator*denominator
            b = denominator*x.denominator
            bounded_int(a, 4096, "SIMPLEX_SUM_NUMERATOR")
            bounded_int(b, 4096, "SIMPLEX_SUM_DENOMINATOR")
            divisor = gcd(a, b)
            numerator, denominator = a//divisor, b//divisor
        sums.append((numerator, denominator))
    if sums[0][0] > sums[0][1]:
        return ("sum_lower_gt_one", *sums[0])
    if sums[1][0] < sums[1][1]:
        return ("sum_upper_lt_one", *sums[1])
    return None


def _radius(bounds, weights, m):
    numerator, denominator = 0, 1
    m.p["radius_prefix"] = []
    for (lo, hi), w in zip(bounds, weights):
        def one():
            nonlocal numerator, denominator
            left = (abs(lo.numerator*w.denominator-w.numerator*lo.denominator),
                    lo.denominator*w.denominator)
            right = (abs(hi.numerator*w.denominator-w.numerator*hi.denominator),
                     hi.denominator*w.denominator)
            n, d = left if left[0]*right[1] >= right[0]*left[1] else right
            new_n, new_d = numerator*d+n*denominator, denominator*d
            bounded_int(new_n, 4096, "RADIUS_RAW_NUMERATOR")
            bounded_int(new_d, 4096, "RADIUS_RAW_DENOMINATOR")
            divisor = gcd(new_n, new_d)
            numerator, denominator = new_n//divisor, new_d//divisor
            m.p["radius_prefix"].append((numerator, denominator))
            return numerator, denominator
        m.step("radius_row", 128, one)
    if numerator > 2*denominator:
        return 2, 1
    return numerator, denominator


def _upper(cell, point, m):
    n, d = _radius(cell.bounds, point.weights, m)
    def bound():
        numerator = point.cn_upper_units*(7*T*n+10*d)
        denominator = 10*T*d
        bounded_int(numerator, 4096, "COVER_MULTIPLICATION")
        bounded_int(denominator, 4096, "COVER_DENOMINATOR")
        upper = min(0, point.tick_value.hi+ceildiv(numerator, denominator))
        return min(cell.upper_units, upper)
    return m.step("coverage_bound", 256, bound)


def _commit(family, cells, parents, points, event, previous, m):
    need(1 <= len(cells) <= MAX_CELLS and len(parents) < MAX_CELLS,
         "FINITE_COVER_SHAPE")
    best = None if not points else max(range(len(points)),
                                      key=lambda i: points[i].tick_value.lo)
    lower = None if best is None else points[best].tick_value.lo
    active = tuple(cell for cell in cells if cell.status != "empty")
    need(bool(active), "NONEMPTY_COVERED_SIMPLEX")
    upper = max(cell.upper_units for cell in active)
    need(-4*S <= upper <= 0 and (lower is None or lower <= upper),
         "ORDERED_COMPLETE_COVER")
    gap = None if lower is None else upper-lower
    def document():
        return dict(schema="hepta.h36-weight-cover.v1", family_digest=family.digest,
            binding_digest=family.binding.digest, event=event,
            previous_state_sha256=None if previous is None else previous.digest,
            cells=[[c.index, c.status, c.upper_units,
                    [[[x.numerator, x.denominator] for x in pair]
                     for pair in c.bounds], c.empty_certificate] for c in cells],
            archived_parents=[[c.index, c.upper_units, origin] for c, origin in parents],
            points=[[p.point_digest, p.tick_value.lo, p.raw_upper_units] for p in points],
            selected_point=best, lower_units=lower, upper_units=upper, gap_units=gap,
            denominator_bits=256, includes_pruned_and_unprocessed_uppers=True,
            excluded_empty_cells_have_exact_sum_certificate=True,
            source_authenticity=None, actual_owner_admission=None,
            scope="one fixed raw family, original success graph, fee and paid face",
            execution_permission="DENY_ALL")
    raw, key = family.journal.build_record("cover."+str(event)+".json",
                                           document, 163840, m)
    def finish():
        value = _issue(CoverState, family=family, cells=tuple(cells),
            parents=tuple(parents), points=tuple(points), best_point=best,
            events=event, record=raw, digest=key)
        m.p["provisional"] = value
        m.p["work_after_return"] = m.work.snapshot()
        return value
    result = m.step("cover_return", 4096, finish)
    family.journal.cover_head = result
    m.p["returned"] = True
    return result


def new_cover(family, *, expected_family_digest, work, trace):
    m = Meter(work, trace, (family, expected_family_digest))
    try:
        def check():
            require_family(family, work)
            digest(expected_family_digest)
            need(family.digest == expected_family_digest, "EXPECTED_FAMILY")
            return _event(family, None, m)
        event = m.step("cover_check", 256, check)
        def initial():
            paid = family.binding.paid
            epsilon = family.binding.epsilon
            high = 1-(sum(paid)-1)*epsilon
            bounds = tuple((epsilon, high) if active else (Fraction(0), Fraction(0))
                           for active in paid)
            need(_empty_certificate(bounds) is None, "INITIAL_SIMPLEX_FEASIBILITY")
            return Cell(0, bounds, 0, "unprocessed")
        cell = m.step("cover_start", 1024, initial)
        return _commit(family, (cell,), (), (), event, None, m)
    except BaseException as error:
        m.failed(error)
        raise


def sample_cell(state, index, weights, *, work, trace):
    m = Meter(work, trace, (state, index, weights))
    try:
        require_cover(state, work)
        event = m.step("cover_check", 256, lambda: _event(state.family, state, m))
        cell = _cell(state, index)
        m.step("weights", 512, lambda: admit_weights(state.family.binding, weights, m))
        need(all(lo <= w <= hi for (lo, hi), w in zip(cell.bounds, weights)),
             "REPRESENTATIVE_INSIDE_CELL")
        local = {}
        trace["point_trace"] = local
        point = evaluate_point(state.family, weights,
            expected_family_digest=state.family.digest, work=work, trace=local)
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


def split_cell(state, index, coordinate, cut, *, work, trace):
    m = Meter(work, trace, (state, index, coordinate, cut))
    try:
        require_cover(state, work)
        event = m.step("cover_check", 256, lambda: _event(state.family, state, m))
        cell = _cell(state, index)
        integer(coordinate, 0, len(cell.bounds)-1, "SPLIT_COORDINATE")
        need(type(cut) is Fraction, "EXACT_SPLIT")
        bounded_int(cut.numerator, 512, "SPLIT_NUMERATOR")
        bounded_int(cut.denominator, 512, "SPLIT_DENOMINATOR")
        lo, hi = cell.bounds[coordinate]
        need(lo < cut < hi and len(state.cells) < MAX_CELLS, "INTERIOR_SPLIT")
        def children():
            first = max([c.index for c in state.cells]
                        + [c.index for c, _ in state.parents])+1
            left, right = list(cell.bounds), list(cell.bounds)
            left[coordinate], right[coordinate] = (lo, cut), (cut, hi)
            def child(i, box):
                proof = _empty_certificate(box)
                return Cell(i, tuple(box), cell.upper_units,
                            "empty" if proof else "unprocessed", proof)
            pair = (child(first, left), child(first+1, right))
            trace["provisional_children"] = pair
            return pair
        pair = m.step("cover_split", 1024, children)
        cells = tuple(c for c in state.cells if c.index != index)+pair
        parents = state.parents+((cell, state.digest),)
        return _commit(state.family, cells, parents, state.points, event, state, m)
    except BaseException as error:
        m.failed(error)
        raise


def prune_cell(state, index, *, work, trace):
    m = Meter(work, trace, (state, index))
    try:
        require_cover(state, work)
        event = m.step("cover_check", 256, lambda: _event(state.family, state, m))
        cell = _cell(state, index)
        need(state.best_point is not None
             and cell.upper_units <= state.points[state.best_point].tick_value.lo,
             "PROVED_PRUNING_ONLY")
        changed = Cell(cell.index, cell.bounds, cell.upper_units, "pruned")
        cells = tuple(changed if c.index == index else c for c in state.cells)
        return _commit(state.family, cells, state.parents, state.points, event, state, m)
    except BaseException as error:
        m.failed(error)
        raise
