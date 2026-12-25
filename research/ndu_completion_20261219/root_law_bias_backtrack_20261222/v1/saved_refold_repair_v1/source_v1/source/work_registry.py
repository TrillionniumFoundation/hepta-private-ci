"""Every prior aggregate work condition remains; one exact dynamic proof counter is registered."""
PROOF = dict(array_node_bindings=144384, table_consistency_checks=144384,
    endpoint_laws=1024, leaf_numerators=327680, reward_score_attempts=327680,
    new_reward_evaluations=327680, new_qplus_CE_interval_calls=1024)
DYNAMIC = "new_reward_exp_keys"


def compare(actual, result, count, cache):
    stored = result["actual_work"]
    checks = []

    def check(path, observed, expected, typed=True):
        equal = observed == expected and (not typed or type(observed) is type(expected))
        checks.append(dict(field=path, observed=observed, expected=expected, equal=equal))

    for section in ("phases", "totals"):
        if section == "phases":
            check("phases.keys", sorted(stored["phases"]), sorted(actual["phases"]))
            for phase, values in actual["phases"].items():
                saved = stored["phases"].get(phase, {})
                check("phases." + phase + ".keys", sorted(saved), sorted(values))
                for key, value in values.items():
                    check("phases." + phase + "." + key, saved.get(key), value)
        else:
            check("totals.keys", sorted(stored["totals"]), sorted(actual["totals"]))
            for key, value in actual["totals"].items():
                check("totals." + key, stored["totals"].get(key), value)
    expected = dict(reverse_macs=None, optimizer_steps=0, sampler_draws=0,
        new_reverse_API_calls=0, upstream_reverse_API_calls=4608,
        pair_rows=count * 512, volumes=count * 16)
    for key, value in expected.items():
        check(key, stored.get(key), value)
    check("proof.keys", sorted(stored["proof"]), sorted(set(PROOF) | {DYNAMIC}))
    for key, unit in PROOF.items():
        check("proof." + key, stored["proof"].get(key), count * unit)
    check("cache.pair_rows", cache["pair_rows"], count * 512)
    check("cache.volumes", len(cache["volumes"]), count * 16)
    check("cache.total_keys.domain", type(cache["total_keys"]) is int
          and count * 512 <= cache["total_keys"] <= count * 512 * 640, True)
    check("proof." + DYNAMIC, stored["proof"].get(DYNAMIC), cache["total_keys"])
    check("all_witnesses_compared", result["all_witnesses_compared"], count * 10)
    old = dict(
        phases=actual["phases"] == stored["phases"],
        totals=actual["totals"] == stored["totals"],
        reverse_macs=stored["reverse_macs"] is None,
        optimizer_and_sampler=stored["optimizer_steps"] == stored["sampler_draws"] == 0,
        new_reverse_calls=stored["new_reverse_API_calls"] == 0,
        upstream_reverse_calls=stored["upstream_reverse_API_calls"] == 4608,
        pair_rows=stored["pair_rows"] == count * 512,
        volumes=stored["volumes"] == count * 16,
        proof_keys_subset=set(stored["proof"]) <= set(PROOF),
        fixed_proof_counts=all(stored["proof"].get(key, 0) == count * unit for key, unit in PROOF.items()),
        witnesses=result["all_witnesses_compared"] == count * 10)
    return dict(schema="hepta.saved-work-comparison.v2", checks=checks,
        differences=[row for row in checks if not row["equal"]],
        all_checks_pass=all(row["equal"] for row in checks),
        original_gate_conditions=old, original_gate_would_pass=all(old.values()),
        original_unregistered_proof_keys=sorted(set(stored["proof"]) - set(PROOF)),
        newly_registered_proof_keys=[DYNAMIC], unknown_fields_are_rejected=True)
