"""Nine fixed algebra/rounding cases; no model or data input."""
from fractions import Fraction as F
from proposal_core import RootAggregate, closest_triangle, fraction_record

DIM = 64


def lane(*values):
    return tuple(F(v) for v in values) + (F(0),) * (DIM - len(values))


def floating(first):
    return [float(first)] + [0.0] * (DIM - 1)


def unpack(record):
    return F(int(record["numerator_hex"], 16), int(record["denominator_hex"], 16))


def save(records, name, checks, details):
    row = dict(name=name, checks=checks, passed=all(checks.values()), details=details)
    records.append(row)
    if not row["passed"]:
        raise ValueError("qualification_failed:" + name)


def aggregate(values, original=0.0):
    model = RootAggregate(7103, [float(original)] + [0.0] * 63)
    for index in range(512):
        m, dm, dq, de = values(index)
        model.add_row(index, dict(moment=float(m), quality=0.5, pixel_error=0.5),
                      dict(moment=floating(dm), quality=floating(dq), pixel_error=floating(de)))
    proposal, report = model.finish()
    return proposal, report


def run(records):
    specifications = (
        ("origin_in_hull", (lane(1, 0), lane(-1, 0), lane(0, 1)), lane(0), F(0), "zero"),
        ("duplicate_collinear_positive", (lane(1), lane(1), lane(3)), lane(1), F(1), "singular"),
        ("strict_positive_interior", (lane(1, 0, 1), lane(F(-1, 2), 1, 1), lane(F(-1, 2), -1, 1)),
         lane(0, 0, 1), F(1), "interior"),
        ("strict_positive_edge", (lane(2, 0), lane(0, 2), lane(2, 2)), lane(1, 1), F(2), "edge_01"))
    for name, vectors, expected, squared, branch in specifications:
        actual, report = closest_triangle(vectors)
        branch_ok = (report["zero_direction"] if branch == "zero" else
            not report["interior"]["considered"] if branch == "singular" else report["chosen"] == branch)
        save(records, name, dict(expected_direction=actual == expected,
             expected_squared_norm=unpack(report["squared_norm"]) == squared, expected_branch=branch_ok),
             dict(vectors=[[fraction_record(v) for v in g] for g in vectors],
                  expected=[fraction_record(v) for v in expected], actual=report))
    _, report = aggregate(lambda index: (1.0, 1.0, 0.0, 0.0) if index < 256 else (3.0, 0.0, 0.0, 0.0))
    gradient = unpack(report["gradients"]["root_net_CE"][0])
    save(records, "root_not_mean_conditional",
         dict(root_derivative=gradient == F(-1, 20), differs_from_conditional=gradient != F(-1, 10),
              actual_mean_moment=unpack(report["mean_reference_moments"]["moment"]) == 2), report)
    proposal, report = aggregate(lambda index: (1.0, 0.0, 0.0, 0.0))
    save(records, "all_zero_gradients",
         dict(zero_hull=report["geometry"]["zero_direction"], exact_zero_step=proposal == (0.0,) * DIM,
              zero_products=all(unpack(x) == 0 for x in report["stored_directional_products"])), report)
    cases = (
        ("exact_radius_step", 0.0, 4.0, 1.0 / 16.0, 0, True),
        ("positive_half_ulp_guard", float.fromhex("0x1.0000000000001p+49"), 4.0,
         float.fromhex("0x1.0000000000001p+49"), 1, False),
        ("negative_half_ulp_guard", -float.fromhex("0x1.0000000000001p+49"), -4.0,
         -float.fromhex("0x1.0000000000001p+49"), 1, False))
    for name, old, g, expected, repairs, strict in cases:
        proposed, report = aggregate(lambda index: (1.0, -5.0 * g, g, -g), old)
        changes = [F.from_float(a) - F.from_float(b) for a, b in
                   zip(proposed, [old] + [0.0] * 63)]
        save(records, name, dict(expected_stored_value=proposed[0].hex() == expected.hex(),
             full_stored_radius=max(abs(v) for v in changes) <= F(1, 16),
             nextafter_count=report["nextafter_calls"] == repairs,
             stored_directional_sign=report["stored_reference_common_strict_ascent"] is strict), report)
    aggregate_records = [r["details"] for r in records if r["details"].get("schema") == "hepta.root-law-bias.proposal.v1"]
    return dict(cases=len(records), checks=sum(len(r["checks"]) for r in records),
                aggregate_rows=sum(r["rows"] for r in aggregate_records), aggregate_finishes=len(aggregate_records),
                geometry_calls=len(records), real_model_calls=0)
