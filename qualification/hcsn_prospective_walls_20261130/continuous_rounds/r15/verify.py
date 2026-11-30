"""Certify exact-summary reachable pairs and finite-precision wall ambiguity."""
import argparse
import hashlib
import json
from pathlib import Path

from interval import I, Interval, inf_norm, inverse
from model import Cell, dot


HERE = Path(__file__).resolve().parent
HORIZON = 32
SCHEDULES = {
    "zero": ["0"]*HORIZON,
    "negative": ["-.6"]*HORIZON,
    "positive": [".6"]*HORIZON,
    "alternating": [".6", "-.6"]*(HORIZON//2),
}


def bound(values):
    """Range of max absolute component from interval component enclosures."""
    lo = max(min(abs(x.lo), abs(x.hi)) if x.sign() else 0 for x in values)
    hi = max(x.abs_bound().hi for x in values)
    return Interval(lo, hi)


def floats_to_exact_intervals(values):
    return [I(float(value)) for value in values]


def seed_state(cell, controls):
    return cell.path([*controls, I(0)])


def continuation(cell, state, raws):
    p, _, f, wall, prices, _ = state
    return cell.path(raws, initial=(p, [], f, wall, prices), raw=True)[-1]


def strict_code(wall, bits):
    """Nearest dyadic code with exact threshold exclusion, for either sign."""
    scale = Interval.scale
    factor = 1 << (bits+1)
    k = (wall.lo*factor+scale)//(2*scale)
    if (2*k-1)*scale < wall.lo*factor and wall.hi*factor < (2*k+1)*scale:
        return k
    return None


def schedule_check(cell, pair, schedule, bits):
    raws = list(map(I, schedule))
    traces = [continuation(cell, state, raws) for state in pair]
    for trace in traces:
        assert all(frame.signal.abs_bound().hi < I(".75").lo for frame in trace)
    walls = [[frame.wall for frame in trace] for trace in traces]
    differences = [l-r for l, r in zip(*walls)]
    codes = [[strict_code(wall, bits) for wall in values] for values in walls]
    assert all(code is not None for row in codes for code in row)
    mismatches = [j+1 for j, (a, b) in enumerate(zip(*codes)) if a != b]
    return dict(wall_inf_9=bound(differences[:9]).display(),
                wall_inf_32=bound(differences).display(),
                wall_gap_trace=[x.display() for x in differences],
                codes=codes, mismatches=mismatches,
                firing_inf_32=bound([a.firing-b.firing for a, b in zip(*traces)]).display()), differences


def certify_pair(cell, spec, iterations=4):
    control_left, control_right = spec["controls"]
    left = seed_state(cell, list(map(I, control_left)))
    right = list(map(I, control_right))
    equal_firings = spec["equal_firings"]
    free = spec["free"]
    assert len(set(free)) == 4+equal_firings == len(free)
    rows = cell.moment_rows()
    assert len(control_left) == len(control_right) == 12
    left_zero = continuation(cell, left, [I(0)]*equal_firings)
    forced = [frame.signal for frame in left_zero]
    goal = [dot(row, left[0]) for row in rows]+[frame.firing for frame in left_zero]

    def system(controls, tangent=True):
        *_, trace = cell.path([*controls, I(0), *forced],
                            directions=free if tangent else ())
        observed = trace[len(controls)]
        future = trace[len(controls)+1:]
        outputs = [dot(row, observed.population) for row in rows]
        outputs.extend(frame.firing for frame in future)
        jacobian = [[dot(row, d) for d in observed.d_population] for row in rows]
        jacobian.extend(frame.d_firing for frame in future)
        return [x-y for x, y in zip(outputs, goal)], jacobian

    original_residual, _ = system(floats_to_exact_intervals(control_right), tangent=False)
    binary_left = seed_state(cell, floats_to_exact_intervals(control_left))
    binary_right = seed_state(cell, floats_to_exact_intervals(control_right))
    binary_moment_difference = [dot(row, [a-b for a,b in zip(binary_left[0], binary_right[0])])
                                for row in rows]
    assert any(x.sign() for x in binary_moment_difference)
    assert bound(binary_moment_difference).hi < I("5e-12").lo

    # Newton point proposals only. The proof begins with the box tests.
    for _ in range(iterations):
        residual, jacobian = system(right)
        for k, row in zip(free, inverse(jacobian)):
            right[k] = (right[k]-dot(row, residual)).mid()
    residual, jacobian = system(right)
    preconditioner = [[x.mid() for x in row] for row in inverse(jacobian)]
    radius_number = I(spec["radius"]).hi
    radius = Interval(radius_number, radius_number)
    box = [x.inflate(radius) if i in free else x for i, x in enumerate(right)]
    assert all(x.abs_bound().hi < I(".75").lo for x in box)
    assert all(I(s).abs_bound().hi < I(".75").lo for s in control_left)
    _, jac_box = system(box)
    defect = [[I(int(i == j))-dot(row, col) for j, col in enumerate(zip(*jac_box))]
              for i, row in enumerate(preconditioner)]
    contraction = inf_norm(defect)
    displacement = bound([dot(row, residual) for row in preconditioner])
    ratio = contraction+displacement/radius
    assert ratio.hi < I(".01").lo

    right_state = seed_state(cell, box)
    pair = left, right_state
    state_difference = [a-b for a, b in zip(left[0], right_state[0])]
    state_gap = bound(state_difference)
    assert (state_gap-I(spec["minimum_mass_gap"])).sign() == 1
    assert all(p.sign() == 1 for state in pair for p in state[0])
    assert all(state[2].sign() == 1 for state in pair)
    assert all((sum(state[0])+state[2]-1).sign() == 0 for state in pair)
    assert all(state[3].lo == state[3].hi == 0 for state in pair)

    details = dict(name=spec["name"],
                   equality_wall_prefix=equal_firings+1,
                   free_indices_zero_based=free,
                   newton_box_center_dyadic_numerators=[str(right[i].lo) for i in free],
                   radius_dyadic_numerator=str(radius.lo),
                   contraction_upper=contraction.display()[1],
                   displacement_upper=displacement.display()[1],
                   self_map_ratio_upper=ratio.display()[1],
                   binary64_control_moment_gap=[x.display() for x in binary_moment_difference],
                   starting_box_system_gap_against_decimal_left=[x.display() for x in original_residual],
                   state_inf_gap=state_gap.display(),
                   minimax_state_inf_lower=(I(spec["minimum_mass_gap"])/2).display()[0],
                   state_l1_gap=sum(Interval(min(abs(x.lo), abs(x.hi)) if x.sign() else 0,
                                              x.abs_bound().hi) for x in state_difference).display(),
                   populations=[[x.display() for x in state[0]] for state in pair],
                   state_gap=[x.display() for x in state_difference],
                   noise_radius=spec["noise_radius"], quantizer_bits=spec["quantizer_bits"])
    return pair, details


def solve(cell, spec):
    pair, details = certify_pair(cell, spec)
    equal_firings = spec["equal_firings"]
    schedule_results = {}
    for name in spec["schedules"]:
        try:
            result, gaps = schedule_check(cell, pair, SCHEDULES[name], spec["quantizer_bits"])
        except (AssertionError, ValueError) as error:
            raise ValueError(f"witness {spec['name']}, schedule {name}: {error}") from error
        schedule_results[name] = result
        if name == "zero":
            # The interval check is consistency only; exact prefix equality
            # follows from the forced-signal equalities and the raw-input law.
            assert all(x.sign() == 0 for x in gaps[:equal_firings+1])
            assert gaps[equal_firings+1].sign() != 0
            assert (2*I(spec["noise_radius"])-bound(gaps)).sign() == 1
            assert not result["mismatches"]
        elif name == spec.get("separating_schedule"):
            assert (bound(gaps)-2*I(spec["noise_radius"])).sign() == 1
            assert result["mismatches"]

    return dict(**details, schedules=schedule_results)


def run(args):
    Interval.precision(args.bits)
    cell = Cell()
    raw = args.witnesses.read_bytes()
    witnesses = json.loads(raw)
    results = [solve(cell, spec) for spec in witnesses]
    return dict(bits=args.bits, witness_sha256=hashlib.sha256(raw).hexdigest(),
                poisson_mean=cell.lam, truncation=cell.terms,
                poisson_tail_upper=cell.tail.display()[1],
                poisson_first_tail_upper=cell.first_tail.display()[1],
                wall_gain=cell.wall_gain.display(), schedules=SCHEDULES, witnesses=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bits", type=int, choices=(480, 544), default=480)
    parser.add_argument("--witnesses", type=Path, default=HERE/"WITNESSES.json")
    args = parser.parse_args()
    print(json.dumps(run(args), indent=2, allow_nan=False))
