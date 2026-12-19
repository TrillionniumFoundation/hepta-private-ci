"""Exact helper definitions copied as text from the new worker; no science imports."""
def cohort_metrics(records):
    def qp(value):
        return F(*map(int, value))
    def pack(values):
        return [[str(x.numerator), str(x.denominator)] for x in values]
    rows = []
    for record in records:
        qualities = [qp(p["quality"]) for p in record["payloads"]]
        weighted, uniform, fee, reward, incomplete_mass = [F(0)]*4, [F(0)]*4, F(0), F(0), 0
        depth_mass = [0, 0, 0]
        for leaf in record["leaves"]:
            count = leaf["count"]
            for m, index in enumerate(leaf["payload_ids"]):
                uniform[m] += qualities[index]
                weighted[m] += count*qualities[index]
            fee += count*qp(leaf["fee"])
            reward += count*qp(leaf["reward"])
            depth_mass[leaf["depth"]] += count
            incomplete_mass += count*int(not leaf["structural_complete"])
        need(sum(depth_mass) == 1024, "all recorded law mass")
        rows.append({"video_id": record["video_id"], "targets_sha256": record["targets_sha256"],
            "fixed_mu_quality": pack([q/73 for q in uniform]),
            "policy_weighted_quality": pack([q/1024 for q in weighted]),
            "expected_fee": pack([fee/1024])[0], "expected_reward": pack([reward/1024])[0],
            "depth_mass": depth_mass, "incomplete_mass": incomplete_mass,
            "law_denominator": 1024,
            "root_counts": record["policy_nodes"][0]["integer_counts"],
            "all_node_counts": [n["integer_counts"] for n in record["policy_nodes"]]})
    need(len(rows) == 8, "fixed eight contexts")
    return {"schema": "memory-generator-law-floor-cohort-metrics.v1", "contexts": rows,
        "fixed_mu_quality": pack([sum(qp(r["fixed_mu_quality"][m]) for r in rows)/8 for m in range(4)]),
        "policy_weighted_quality": pack([sum(qp(r["policy_weighted_quality"][m]) for r in rows)/8 for m in range(4)]),
        "expected_fee": pack([sum(qp(r["expected_fee"]) for r in rows)/8])[0],
        "expected_reward": pack([sum(qp(r["expected_reward"]) for r in rows)/8])[0],
        "incomplete_mass": sum(r["incomplete_mass"] for r in rows),
        "law_denominator": 8192, "fixed_mu_denominator": 584,
        "qualities_recomputed_from_saved_rational_fields_only": True,
        "natural_population_guarantee": False}

def comparable_record(record):
    value = dict(record)
    value["payload_storage"] = dict(record["payload_storage"])
    value["payload_storage"]["bundle"] = {
        k: v for k, v in record["payload_storage"]["bundle"].items() if k != "name"}
    return value

def law_floor_gate(metrics, floor):
    rows = []
    need(len(metrics["contexts"]) == len(floor["rows"]) == 8, "exact floor row domain")
    for actual, fixed in zip(metrics["contexts"], floor["rows"]):
        need(actual["video_id"] == fixed["video_id"] and actual["law_denominator"] == 1024,
             "same conditional context and full candidate law")
        for m, (value, threshold) in enumerate(zip(
                actual["policy_weighted_quality"], fixed["policy_law_quality_floor"])):
            q, kappa = F(*map(int, value)), F(*map(int, threshold))
            need(F(0) <= q <= 1 and F(0) <= kappa <= 1, "bounded rational quality")
            delta = q-kappa
            rows.append({"video_id": actual["video_id"], "modality": m,
                         "candidate": value, "floor": threshold,
                         "difference": [str(delta.numerator), str(delta.denominator)],
                         "passed": delta >= 0})
    need(len(rows) == 32, "all conditional floors without omissions")
    return {"schema": "memory-generator-32-conditional-law-floor.v1", "rows": rows,
            "passed": all(r["passed"] for r in rows), "tolerance": ["0", "1"],
            "measure": "each context: same actual candidate count/chance law as CE",
            "context_prior_for_global_CE": ["1", "8"],
            "pathwise_floor_claimed": False, "natural_population_guarantee": False}

def checkpoint_distance(before, after):
    need(len(before) == len(after) == 3308492, "two full exact F32 checkpoints")
    def units(word):
        sign, exponent, mantissa = word >> 31, (word >> 23) & 255, word & 8388607
        need(exponent != 255, "finite checkpoint distance words")
        magnitude = mantissa if exponent == 0 else (8388608+mantissa) << (exponent-1)
        return -magnitude if sign else magnitude
    changed, squared = 0, 0
    for (a,), (b,) in zip(struct.iter_unpack("<I", before), struct.iter_unpack("<I", after)):
        changed += int(a != b)
        squared += (units(a)-units(b))**2
    return {"old_sha256": sha(before), "new_sha256": sha(after), "changed_F32_words": changed,
            "squared_norm_integer": str(squared), "squared_norm_scale_exponent": -298,
            "is_a_new_total_radius_acceptance_gate": False,
            "repair_R8_center_is_post_soft_candidate_not_incumbent": True}
