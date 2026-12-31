"""Exact two-endpoint rounding, with no sensitivity or NDU evaluation."""

from joint_mass_trainable_critic_v1.contract import JointDirection

from .bounded import Work
from .contract import (
    MAX_OPERATIONS, MAX_OUTCOMES, MAX_STATES, MAX_UPSTREAM_BYTES,
    Endpoint, EndpointErrors, EndpointGrid, EndpointRequest, PreparedEndpoint,
    QuantizationBounds, QuantizedBridge, Ratio, SourceBinding,
)
from .wire import evidence_identity, source_identity


def _shape(value, size, work, code):
    work.require(type(value) is tuple and len(value) == size, code)


def _binding(value, work):
    work.require(type(value) is SourceBinding, "BINDING_TYPE")
    name = value.innovation_id
    work.require(type(name) is str and 1 <= len(name) <= 64 and name.isascii(),
                 "INNOVATION_ID")
    digests = [value.output_semantics_digest]
    for pair in (value.encoder_generations, value.generator_generations,
                 value.emission_generations, value.critic_generations):
        _shape(pair, 2, work, "GENERATION_PAIR")
        digests.extend(pair)
    for digest in digests:
        work.require(type(digest) is bytes and len(digest) == 32
                     and digest != bytes(32), "GENERATION_DIGEST")
    error = value.upstream_error_wire
    work.require(error is None or (type(error) is bytes and len(error) <= MAX_UPSTREAM_BYTES),
                 "UPSTREAM_EVIDENCE_CAP")


def _admit_vector(values, size, work, code):
    _shape(values, size, work, code)
    return tuple(work.source_fraction(value) for value in values)


def _admit_cube(values, outer, middle, inner, work, code):
    _shape(values, outer, work, code)
    output = []
    for matrix in values:
        _shape(matrix, middle, work, code)
        output.append(tuple(_admit_vector(row, inner, work, code) for row in matrix))
    return tuple(output)


def _probability_row(row, work, code):
    for value in row:
        lo = work.icmp(value.numerator, 0)
        hi = work.icmp(value.numerator, value.denominator)
        work.require(lo >= 0 and hi <= 0, code + "_RANGE")
    total = work.total(row)
    work.require(total.numerator == total.denominator, code + "_NORMALIZATION")


def _admit_endpoint(value, n, y, work):
    work.require(type(value) is Endpoint, "ENDPOINT_TYPE")
    belief = _admit_vector(value.belief, n, work, "BELIEF_SHAPE")
    kernel = _admit_cube(value.kernel, n, n, y, work, "KERNEL_SHAPE")
    critics = _admit_cube(value.critics, y, n, n, work, "CRITIC_SHAPE")
    _probability_row(belief, work, "BELIEF")
    for matrix in kernel:
        _probability_row(tuple(v for row in matrix for v in row), work, "KERNEL")
    for matrix in critics:
        for row in matrix:
            for value in row:
                lower = work.imul(-4, value.denominator)
                low_ok = work.icmp(lower, value.numerator) <= 0
                high_ok = work.icmp(value.numerator, 0) <= 0
                work.require(low_ok and high_ok, "CRITIC_RANGE")
    return PreparedEndpoint(belief, kernel, critics)


def _round_row(values, quantum, work):
    counts, remainders = [], []
    floor_total = 0
    for value in values:
        count, remainder = work.idivmod(work.imul(quantum, value.numerator),
                                       value.denominator)
        counts.append(count)
        remainders.append(Ratio(remainder, value.denominator))
        floor_total = work.iadd(floor_total, count)
    units = work.isub(quantum, floor_total)
    work.require(0 <= units < len(values), "REMAINDER_UNIT_COUNT")
    # Insertion is bounded by row length <=16, not by quantum=2**q.
    # Strict comparison keeps equal remainders in original index order.
    order = []
    for index in range(len(values)):
        position = len(order)
        while position and work.compare(remainders[index], remainders[order[position - 1]]) > 0:
            position -= 1
        order.insert(position, index)
    for position in range(units):
        index = order[position]
        counts[index] = work.iadd(counts[index], 1)
    total = 0
    errors, absolute = [], []
    for value, count in zip(values, counts):
        work.require(0 <= count <= quantum, "GRID_PROBABILITY_RANGE")
        work.require(value.numerator != 0 or count == 0, "SUPPORT_EXPANSION")
        total = work.iadd(total, count)
        error = work.sub(Ratio(count, quantum), value)
        magnitude = work.absolute(error)
        work.require(work.compare(magnitude, Ratio(1, quantum)) < 0,
                     "PROBABILITY_ROUNDING_BOUND")
        errors.append(error)
        absolute.append(magnitude)
    work.require(total == quantum, "GRID_NORMALIZATION")
    row_error = work.total(tuple(absolute))
    work.require(work.compare(row_error, Ratio(len(values), quantum)) < 0,
                 "ROW_ROUNDING_BOUND")
    dropped = tuple(i for i, (value, count) in enumerate(zip(values, counts))
                    if value.numerator > 0 and count == 0)
    return tuple(counts), tuple(errors), row_error, dropped


def _round_critic(value, quantum, lower, work):
    magnitude = work.imul(quantum, work.isub(0, value.numerator))
    top = work.iadd(work.shift(magnitude, 1), value.denominator)
    bottom = work.shift(value.denominator, 1)
    count, _ = work.idivmod(top, bottom)
    signed = work.isub(0, count)
    work.require(lower <= signed <= 0, "GRID_CRITIC_RANGE")
    error = work.sub(Ratio(signed, quantum), value)
    absolute = work.absolute(error)
    work.require(work.compare(absolute, Ratio(1, work.shift(quantum, 1))) <= 0,
                 "CRITIC_ROUNDING_BOUND")
    return signed, error, absolute


def _round_endpoint(value, n, y, quantum, work):
    b, b_errors, b_l1, b_dropped = _round_row(value.belief, quantum, work)
    kernels, k_errors, k_l1, k_dropped = [], [], [], []
    for x, matrix in enumerate(value.kernel):
        flat = tuple(v for row in matrix for v in row)
        grid, errors, row_error, dropped = _round_row(flat, quantum, work)
        kernels.append(tuple(tuple(grid[j * y + k] for k in range(y)) for j in range(n)))
        k_errors.append(tuple(tuple(errors[j * y + k] for k in range(y)) for j in range(n)))
        k_l1.append(row_error)
        k_dropped.extend((x, index // y, index % y) for index in dropped)
    critics, c_errors = [], []
    c_max = Ratio(0, 1)
    lower = work.imul(-4, quantum)
    for matrix in value.critics:
        grid_rows, error_rows = [], []
        for row in matrix:
            grid_values, error_values = [], []
            for original in row:
                grid, error, magnitude = _round_critic(original, quantum, lower, work)
                grid_values.append(grid)
                error_values.append(error)
                if work.compare(magnitude, c_max) > 0:
                    c_max = magnitude
            grid_rows.append(tuple(grid_values))
            error_rows.append(tuple(error_values))
        critics.append(tuple(grid_rows))
        c_errors.append(tuple(error_rows))
    return (
        EndpointGrid(b, tuple(kernels), tuple(critics)),
        EndpointErrors(b_errors, tuple(k_errors), tuple(c_errors), b_l1,
                       tuple(k_l1), c_max, b_dropped, tuple(k_dropped)),
    )


def _backend_vector(base, end, quantum, r, step, work):
    values, directions = [], []
    for old, new in zip(base, end):
        value = work.backend_fraction(old, quantum)
        direction = work.backend_fraction(work.shift(work.isub(new, old), r), quantum)
        actual = work.add(Ratio(value.numerator, value.denominator),
                          work.mul(step, Ratio(direction.numerator, direction.denominator)))
        work.require(work.compare(actual, Ratio(new, quantum)) == 0,
                     "BACKEND_ENDPOINT_READBACK")
        values.append(value)
        directions.append(direction)
    return tuple(values), tuple(directions)


def _backend_cube(base, end, quantum, r, step, work):
    values, directions = [], []
    for old_matrix, new_matrix in zip(base, end):
        rows, direction_rows = [], []
        for old_row, new_row in zip(old_matrix, new_matrix):
            a, d = _backend_vector(old_row, new_row, quantum, r, step, work)
            rows.append(a)
            direction_rows.append(d)
        values.append(tuple(rows))
        directions.append(tuple(direction_rows))
    return tuple(values), tuple(directions)


def _backend(spec, base, end, quantum, step, work):
    b, db = _backend_vector(base.belief, end.belief, quantum, spec.r, step, work)
    k, dk = _backend_cube(base.kernel, end.kernel, quantum, spec.r, step, work)
    c, dc = _backend_cube(base.critics, end.critics, quantum, spec.r, step, work)
    rows = [(b, db)]
    rows.extend((tuple(v for row in a for v in row), tuple(v for row in d for v in row))
                for a, d in zip(k, dk))
    for values, direction in rows:
        mass = work.total(tuple(Ratio(v.numerator, v.denominator) for v in values))
        tangent = work.total(tuple(Ratio(v.numerator, v.denominator) for v in direction))
        work.require(mass.numerator == mass.denominator, "BACKEND_MASS")
        work.require(tangent.numerator == 0, "BACKEND_TANGENT")
    radius = work.backend_fraction(step.numerator, step.denominator)
    return JointDirection(spec.outcome_ids, b, k, db, dk, c, dc, radius)


def _bounds(n, y, quantum, r, work):
    row_size = work.imul(n, y)
    return QuantizationBounds(
        work.ratio(n, quantum), work.ratio(row_size, quantum),
        work.ratio(work.shift(work.imul(2, n), r), quantum),
        work.ratio(work.shift(work.imul(2, row_size), r), quantum),
        work.ratio(1, work.shift(quantum, 1)),
        work.ratio(work.shift(1, r), quantum),
    )


def quantize_endpoints(spec: EndpointRequest, *, deadline_ns: int,
                       operation_limit: int = MAX_OPERATIONS) -> QuantizedBridge:
    work = Work(deadline_ns, operation_limit)
    work.require(type(spec) is EndpointRequest, "SPEC_TYPE")
    work.require(type(spec.q) is int and 1 <= spec.q <= 61, "PROFILE_Q")
    work.require(type(spec.r) is int and 0 <= spec.r <= 60, "PROFILE_R")
    work.require(spec.q + spec.r + 3 <= 64, "PROFILE_BITS")
    work.require(type(spec.base) is Endpoint, "ENDPOINT_TYPE")
    work.require(type(spec.base.belief) is tuple, "BELIEF_SHAPE")
    n = len(spec.base.belief)
    work.require(1 <= n <= MAX_STATES, "STATE_COUNT")
    work.require(type(spec.outcome_ids) is tuple, "OUTCOME_TUPLE")
    y = len(spec.outcome_ids)
    work.require(1 <= y <= MAX_OUTCOMES, "OUTCOME_COUNT")
    for name in spec.outcome_ids:
        work.require(type(name) is str and 1 <= len(name) <= 32 and name.isascii()
                     and all(ch.isalnum() or ch in "_-" for ch in name), "OUTCOME_ID")
    work.require(len(set(spec.outcome_ids)) == y, "DUPLICATE_OUTCOME")
    _binding(spec.binding, work)
    step = work.source_fraction(spec.parameter_step, 64)
    work.require(step == Ratio(1, work.shift(1, spec.r)), "STEP_MISMATCH")
    base = _admit_endpoint(spec.base, n, y, work)
    end = _admit_endpoint(spec.end, n, y, work)
    source = source_identity(spec, base, end, step, work)
    quantum = work.shift(1, spec.q)
    old_grid, old_errors = _round_endpoint(base, n, y, quantum, work)
    new_grid, new_errors = _round_endpoint(end, n, y, quantum, work)
    backend = _backend(spec, old_grid, new_grid, quantum, step, work)
    bounds = _bounds(n, y, quantum, spec.r, work)
    evidence = evidence_identity(spec, (old_grid, new_grid), (old_errors, new_errors),
                                 bounds, backend, source.identity, work)
    receipt = work.finish()
    result = QuantizedBridge(
        backend=backend, base_grid=old_grid, end_grid=new_grid,
        base_errors=old_errors, end_errors=new_errors, bounds=bounds,
        q=spec.q, r=spec.r, binding=spec.binding,
        source_identity=source.identity, evidence_identity=evidence.identity,
        source_wire=source.chunks, evidence_wire=evidence.chunks, work=receipt,
    )
    work.clock()
    return result
