"""Counts and scope gate after the complete actual study return is retained."""
EXPECTED = {
  "study": 1,
  "anchor": 1,
  "observed_fixture": 2,
  "serialize": 56,
  "memory_admit": 8,
  "decode": 136,
  "input_packet": 2,
  "video_geometry": 2,
  "budget": 35,
  "allocator": 2,
  "direct_allocator": 2,
  "image_work": 4,
  "compose": 10,
  "payload_write_read": 40,
  "assert_visible": 120,
  "video_block": 64,
  "video_completed": 4,
  "video_hard": 4,
  "synthetic_target_release": 2,
  "target_values": 2,
  "target_corruption_check": 10,
  "exact_reward": 10,
  "modality_quality": 40,
  "joint_quality": 10,
  "pooled_ce": 14,
  "exp": 28,
  "fsum": 14,
  "log": 14,
  "analytic_bounds": 1,
  "owner_recheck": 1
}


def verify(meter, result):
    record = meter.record()
    aggregate = {}
    for key, row in record["calls"].items():
        operation = key.split(":", 1)[1]
        prior = aggregate.setdefault(operation, {name: 0 for name in row})
        for name, value in row.items():
            prior[name] += value
    okay = set(aggregate) == set(EXPECTED)
    for operation, count in EXPECTED.items():
        row = aggregate.get(operation, {})
        okay = okay and all(row.get(name) == count for name in
                            ("requested", "attempted", "returned"))
        okay = okay and all(row.get(name) == 0 for name in
                            ("failed", "refused_before_call"))
    okay = okay and not record["open_call_ids"] and not record["logging_errors"]
    okay = okay and len(result["checks"]) == 16 and all(x["passed"] for x in result["checks"])
    okay = okay and result["actual_generations"] == 10
    okay = okay and result["hard_payloads_read_back"] == 40
    okay = okay and result["actual_image_blocks"] == 4 and result["actual_video_blocks"] == 64
    okay = okay and len(result["finite_paid_policy_table"]) == 9
    okay = okay and result["finite_optimal_actions"] == ("image", "video")
    okay = okay and all(result[k] == 0 for k in
                        ("physical_model_calls", "C0_calls", "bank_reads", "eval_reads"))
    gate = {"passed": bool(okay), "actual": record, "aggregated": aggregate,
            "expected": EXPECTED, "actual_complete_calls": sum(EXPECTED.values()),
            "scope": "named entrypoints, not every primitive or validation operation"}
    meter.snapshot("final_success_gate", gate)
    if not okay:
        raise AssertionError("actual complete-call/count/scope gate")
    return gate
