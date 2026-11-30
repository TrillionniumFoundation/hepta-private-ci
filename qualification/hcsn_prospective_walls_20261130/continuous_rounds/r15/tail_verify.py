"""Certify that pair A's zero-input rounded wall streams agree forever."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from interval import I, Interval, inf_norm, inverse
from model import Cell, dot
from verify import bound, certify_pair, continuation, strict_code


HERE = Path(__file__).resolve().parent


def state_step(cell, state, directions=()):
    """One exact zero-raw step in coordinates (twelve active masses, signal)."""
    p, signal = state[:-1], state[-1]
    mark = (1+cell.wall_gain*signal).log()
    f = 1-sum(p)
    tables = [[x+signal*y for x, y in zip(row, slope)]
              for row, slope in zip(cell.price, cell.price_slope)]
    prices = [dot(row, p) for row in tables]
    derivatives = None
    if directions:
        df = [-sum(d[:-1]) for d in directions]
        dm = [cell.wall_gain*d[-1]/(1+cell.wall_gain*signal) for d in directions]
        dq = [[dot(row, d[:-1])+d[-1]*dot(slope, p)
               for row, slope in zip(tables, cell.price_slope)] for d in directions]
        derivatives = df, dm, dq
    trace = cell.path([I(0)], initial=(p, [d[:-1] for d in directions], f, mark, prices),
                      initial_derivatives=derivatives, raw=True)[-1][-1]
    return [*trace.population, trace.signal], [
        [*p_derivative, signal_derivative]
        for p_derivative, signal_derivative in zip(trace.d_population, trace.d_signal)]


def invariant(cell, spec, bits):
    center = list(map(I, spec["center"]))
    basis = [list(map(I, row)) for row in spec["basis"]]
    back = inverse(basis)
    radius = I(spec["radius"])
    physical_box = [c.inflate(radius*sum(x.abs_bound() for x in row)) for c, row in zip(center, basis)]
    assert all(x.sign() > 0 for x in physical_box[:-1])
    assert (1-sum(physical_box[:-1])).sign() > 0
    assert physical_box[-1].abs_bound().hi < I(".75").lo
    at_center, _ = state_step(cell, center)
    offset = [x-y for x, y in zip(at_center, center)]
    displacement = bound([dot(row, offset) for row in back])
    _, tangent_columns = state_step(cell, physical_box, list(zip(*basis)))
    contraction = inf_norm([[dot(row, col) for col in tangent_columns] for row in back])
    ratio = contraction+displacement/radius
    assert ratio.hi < I(".95").lo
    wall = (1+cell.wall_gain*physical_box[-1]).log()
    code = strict_code(wall, bits)
    assert code is not None
    proof = dict(contraction=contraction.display(), displacement=displacement.display(),
                 invariant_ratio=ratio.display(), invariant_wall=wall.display(),
                 invariant_wall_code=code)
    return center, back, radius, proof


def certify_tail(cell, pair, spec, bits, fixed_box, noise_radius):
    center, back, radius, proof = fixed_box
    entry = spec["entry_frame"]
    traces = [continuation(cell, state, [I(0)]*entry) for state in pair]
    assert all(frame.signal.abs_bound().hi < I(".75").lo for trace in traces for frame in trace)
    codes = [[strict_code(frame.wall, bits) for frame in trace] for trace in traces]
    assert all(code is not None for row in codes for code in row)
    assert codes[0] == codes[1]
    assert codes[0][-1] == proof["invariant_wall_code"]
    entry_bounds = []
    for trace in traces:
        last = trace[-1]
        diff = [x-y for x, y in zip([*last.population, last.signal], center)]
        norm = bound([dot(row, diff) for row in back])
        assert (radius-norm).sign() > 0
        entry_bounds.append(norm.display())
    gap = bound([a.wall-b.wall for a, b in zip(*traces)])
    wall_low, wall_high = map(I, proof["invariant_wall"])
    tail_gap = wall_high-wall_low
    assert (2*noise_radius-gap).sign() > 0
    assert (2*noise_radius-tail_gap).sign() > 0
    return dict(**proof, entry_frame=entry, entry_norms=entry_bounds,
                incoming_wall_gap_inf=gap.display(), tail_wall_gap_upper=tail_gap.display()[1],
                noise_radius=noise_radius.display(), common_prefix_wall_codes=codes[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bits", type=int, default=672)
    parser.add_argument("--root-radius", default="1e-158")
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--invariant-only", action="store_true")
    args = parser.parse_args()
    Interval.precision(args.bits)
    cell = Cell()
    data = (HERE/"WITNESSES.json").read_bytes()
    witness = next(row for row in json.loads(data) if row["name"] == "A")
    tail_data = (HERE/"TAIL.json").read_bytes()
    tail = json.loads(tail_data)
    fixed_box = invariant(cell, tail, witness["quantizer_bits"])
    if args.progress:
        print("Invariant box checked", file=sys.stderr, flush=True)
    if args.invariant_only:
        result = fixed_box[-1]
    else:
        pair, certified = certify_pair(cell, dict(witness, radius=args.root_radius), iterations=4)
        if args.progress:
            print("Exact reachable pair checked", file=sys.stderr, flush=True)
        result = dict(witness=certified,
                      **certify_tail(cell, pair, tail, witness["quantizer_bits"], fixed_box,
                                     I(witness["noise_radius"])))
    print(json.dumps(dict(bits=args.bits, witness_sha256=hashlib.sha256(data).hexdigest(),
                          tail_sha256=hashlib.sha256(tail_data).hexdigest(), **result),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
