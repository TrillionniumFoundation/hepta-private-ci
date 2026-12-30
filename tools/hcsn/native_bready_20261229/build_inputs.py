"""Create the bounded HCSN affine-step Core and independent rational fixtures."""
import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path
import random

SCALE = 1 << 24
LANE = 1 << 32
U64_MAX = (1 << 64) - 1
FUNCTION = "hcsn_bready_q24_step"


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def reference(arguments):
    """Exact affine map on decoded Q24 rationals, then one floor per output."""
    if len(arguments) != 6 or any(type(v) is not int or not 0 <= v <= U64_MAX
                                  for v in arguments):
        raise ValueError("six canonical u64 arguments required")
    packed, db, coupling, rb, da, ra = arguments
    b, ready = packed % LANE, packed // LANE
    if b > SCALE or ready > SCALE:
        raise ValueError("state lane outside [0, SCALE]")
    if db + coupling + rb > SCALE or da + ra > SCALE:
        raise ValueError("nonnegative affine row budget exceeded")
    b_real, a_real = Fraction(b, SCALE), Fraction(ready, SCALE)
    next_b = (Fraction(db, SCALE) * b_real
              + Fraction(coupling, SCALE) * a_real + Fraction(rb, SCALE))
    next_a = Fraction(da, SCALE) * a_real + Fraction(ra, SCALE)
    quantized = [value * SCALE for value in (next_b, next_a)]
    b_word, a_word = [v.numerator // v.denominator for v in quantized]
    if not (0 <= b_word <= SCALE and 0 <= a_word <= SCALE):
        raise AssertionError("affine domain failed its invariant")
    return b_word + LANE * a_word


def core(factored):
    """Author HIA directly. No alternate native compiler is used."""
    params = [{"name": name, "type": "u64"}
              for name in ("state", "db", "coupling", "rb", "da", "ra")]
    ops = []

    def op(name, instruction, args=(), attrs=None):
        ops.append(dict(op=instruction, args=list(args),
                        out=[dict(name=name, type="u64")],
                        attrs={} if attrs is None else attrs))

    for name, value in (("scale", SCALE), ("mask", LANE - 1),
                        ("fraction_bits", 24), ("lane_bits", 32)):
        op(name, "const", attrs=dict(value=value))
    op("b", "bit.and", ("state", "mask"))
    op("ready", "int.shr.checked", ("state", "lane_bits"))
    op("guard_b", "int.sub.checked", ("scale", "b"))
    op("guard_ready", "int.sub.checked", ("scale", "ready"))
    # These guards reject every oversized coefficient and row sum before products.
    op("boundary_budget0", "int.sub.checked", ("scale", "db"))
    op("boundary_budget1", "int.sub.checked", ("boundary_budget0", "coupling"))
    op("boundary_budget2", "int.sub.checked", ("boundary_budget1", "rb"))
    op("ready_budget0", "int.sub.checked", ("scale", "da"))
    op("ready_budget1", "int.sub.checked", ("ready_budget0", "ra"))
    # Admitted products are at most SCALE**2; admitted sums cannot overflow u64.
    op("boundary_product", "int.mul.wrap", ("db", "b"))
    op("coupling_product", "int.mul.wrap", ("coupling", "ready"))
    op("boundary_sum", "int.add.wrap", ("boundary_product", "coupling_product"))
    op("ready_product", "int.mul.wrap", ("da", "ready"))
    if factored:
        op("boundary_fraction", "int.shr.checked", ("boundary_sum", "fraction_bits"))
        op("next_b", "int.add.wrap", ("boundary_fraction", "rb"))
        op("ready_fraction", "int.shr.checked", ("ready_product", "fraction_bits"))
        op("next_ready", "int.add.wrap", ("ready_fraction", "ra"))
    else:
        op("boundary_bias_scaled", "int.shl.checked", ("rb", "fraction_bits"))
        op("boundary_full", "int.add.wrap", ("boundary_sum", "boundary_bias_scaled"))
        op("next_b", "int.shr.checked", ("boundary_full", "fraction_bits"))
        op("ready_bias_scaled", "int.shl.checked", ("ra", "fraction_bits"))
        op("ready_full", "int.add.wrap", ("ready_product", "ready_bias_scaled"))
        op("next_ready", "int.shr.checked", ("ready_full", "fraction_bits"))
    op("ready_lane", "int.shl.checked", ("next_ready", "lane_bits"))
    op("answer", "bit.or", ("next_b", "ready_lane"))
    function = dict(name=FUNCTION, params=params, returns=["u64"], effects=["trap"],
                    entry="entry", blocks=[dict(id="entry", params=params, ops=ops,
                                                term=dict(op="ret", values=["answer"]))])
    return dict(schema="hepta.hia.program.v8", module="hcsn_bready_q24_v1",
                functions=[function])


def workload():
    rng = random.Random(202612291596)
    valid = []
    for b in (0, 1, SCALE - 1, SCALE):
        for ready in (0, 1, SCALE - 1, SCALE):
            state = b + LANE * ready
            for coeff in ((SCALE, 0, 0, SCALE, 0), (0, 0, SCALE, 0, SCALE),
                          (0, SCALE, 0, SCALE, 0), (0, 0, 0, 0, 0)):
                valid.append([state, *coeff])
    while len(valid) < 384:
        db = rng.randrange(SCALE + 1)
        coupling = rng.randrange(SCALE - db + 1)
        rb = rng.randrange(SCALE - db - coupling + 1)
        da = rng.randrange(SCALE + 1)
        ra = rng.randrange(SCALE - da + 1)
        state = rng.randrange(SCALE + 1) + LANE * rng.randrange(SCALE + 1)
        valid.append([state, db, coupling, rb, da, ra])
    invalid = []
    for i in range(128):
        row = list(valid[i])
        mode = i % 13
        if mode == 0:
            row[0] = SCALE + 1
        elif mode == 1:
            row[0] = (SCALE + 1) * LANE
        elif mode == 2:
            row[0] = U64_MAX
        elif 3 <= mode <= 7:
            row[mode - 2] = SCALE + 1
        elif mode == 8:
            row[1:4] = [SCALE, 1, 0]
        elif mode == 9:
            row[1:4] = [0, SCALE, 1]
        elif mode == 10:
            row[4:6] = [SCALE, 1]
        elif mode == 11:
            row[1] = U64_MAX
        else:
            row[5] = U64_MAX
        invalid.append(row)
    cases = []
    for row in valid + invalid:
        try:
            expected = dict(status="returned", values=[reference(row)])
        except ValueError:
            expected = dict(status="trapped")
        cases.append(dict(function=FUNCTION, arguments=row, expected=expected))
    assert sum(c["expected"]["status"] == "returned" for c in cases) == 384
    return dict(schema="hepta.hia.agent.workload.v1", cases=cases,
                warmup_iterations=0, repetitions=1)


def write_inputs(destination):
    destination.mkdir(parents=True, exist_ok=True)
    full_workload = workload()
    hia_workload = dict(full_workload, cases=full_workload["cases"][:256]
                        + full_workload["cases"][384:])
    items = {
        "baseline.core.json": core(False),
        "candidate.core.json": core(True),
        "workload.json": full_workload,
        "hia_workload.json": hia_workload,
        "objective.json": dict(schema="hepta.hia.agent.objective.v1",
            allow_unchanged=True, metric="artifact_bytes", min_improvement_ratio=0,
            required_claims=["core_admission", "behavior_equivalence",
                             "encoding_check", "lowering_refinement"]),
        "cost_policy.json": dict(schema="hepta.hia.agent.cost-policy.v1",
            expected_invocations="512", external_costs_complete=False,
            external_costs=dict(model_tokens=None, model_wall_ns=None,
                                discovery_wall_ns=None)),
    }
    manifest = {}
    for name, value in items.items():
        data = encoded(value)
        path = destination / name
        if path.exists() and path.read_bytes() != data:
            raise FileExistsError(path)
        path.write_bytes(data)
        manifest[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    print(json.dumps(dict(files=manifest, valid_cases=384, invalid_cases=128,
        baseline_operations=len(core(False)["functions"][0]["blocks"][0]["ops"]),
        candidate_operations=len(core(True)["functions"][0]["blocks"][0]["ops"])),
        sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    write_inputs(parser.parse_args().output)
