"""Every saved state coefficient, evidence and conditioned-tail check."""
from fractions import Fraction


def verify_states(candidate, reference, reader):
    states = candidate["states"]
    reader.need(type(states) is list and len(states) == 91, "91_original_states")
    exact = {row["name"]: row for row in reference["states"]}
    reader.need(len(exact) == 91, "91_exact_states")
    observed = {}
    for row in states:
        name = row["name"]
        reader.need(name in exact and name not in observed, "unique_original_state")
        observed[name] = row
        target = exact[name]
        reader.need(row["history"] == target["history"]
                    and row["predicted_duration"] == target["predicted_duration"]
                    and row["model_id"] == candidate["gamma_model_id"]
                    and row["dtype"] == "<f8" and row["shape"] == [25, 4], "state_identity_axes")
        body = row["raw_hex"]
        reader.need(type(body) is str and len(body) == 3280
                    and all(c in "0123456789abcdef" for c in body), "1640_original_bytes")
        raw = bytes.fromhex(body)
        ticks = int.from_bytes(raw[:8], "little")
        expected_ticks = sum(step[1] for step in target["history"]) + (target["predicted_duration"] or 0)
        reader.need(type(row["ticks"]) is int and ticks == row["ticks"] == expected_ticks, "state_ticks")
        reader.need(len(target["cells"]) == 100, "count_phase_axis")
        for index, ratio in enumerate(target["cells"]):
            truth = reader.fraction(ratio, 512)
            lo = reader.word(raw[8 + 8 * index:16 + 8 * index].hex())
            hi = reader.word(raw[808 + 8 * index:816 + 8 * index].hex())
            reader.need(0 <= lo <= truth <= hi, "retained_count_coefficient")
        scalars = tuple(reader.word(raw[1608 + 8 * j:1616 + 8 * j].hex()) for j in range(4))
        lost, cumulative = reader.fraction(target["lost"], 512), reader.fraction(target["cumulative"], 512)
        reader.need(0 <= scalars[0] <= lost <= scalars[1], "omitted_joint_mass")
        reader.need(0 <= scalars[2] <= cumulative <= scalars[3], "cumulative_first_exit")
        total = reader.fraction(target["evidence"], 512)
        conditional = reader.fraction(target["conditional_tail"], 512)
        reader.need(total > 0 and conditional == lost / total, "true_conditional_tail")
        if len(target["history"]) == 2:
            reader.need(conditional < Fraction(1696, 3 ** 26), "conditional_cap24_bound")
    summaries = candidate["summaries"]
    reader.need(type(summaries) is list and len(summaries) == 73, "73_original_summaries")
    for index, summary in enumerate(summaries):
        target = exact["H%03d" % index]
        retained, lost = reader.pair(summary["retained_joint"]), reader.pair(summary["lost_joint"])
        total = reader.fraction(target["evidence"], 512)
        reader.need(retained[0] + lost[0] <= total <= retained[1] + lost[1], "full_evidence")
        p = reader.fraction(target["positive"], 512)
        lo, hi = reader.pair(summary["p_plus_interval"])
        reader.need(lo <= p <= hi, "full_phase_probability")
        truncation = reader.word(summary["truncation_mass_upper"])
        reader.need(truncation >= reader.fraction(target["conditional_tail"], 512), "conditioned_tail_upper")
        tail_lo, tail_hi = reader.pair(summary["prior_tail"])
        reader.need(tail_lo <= reader.fraction(target["prior_tail"], 512) <= tail_hi, "prior_tail_outer")
        reader.need(summary["ticks"] == observed["H%03d" % index]["ticks"], "summary_state_clock")
    return exact
