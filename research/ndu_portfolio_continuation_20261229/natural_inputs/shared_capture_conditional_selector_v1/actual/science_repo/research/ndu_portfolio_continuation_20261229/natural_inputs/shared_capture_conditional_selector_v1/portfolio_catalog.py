"""Executable fixed-prefix catalog and explicit economic prices."""
from dataclasses import dataclass

from .return_contract import digest, integer, sha, validate_features

AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
HORIZON = 8
PROFILE = (1.0, 0.02, 0.005, 0.1, 4.0, 0.03125)
COSTS = {
    ("image", "initialize"): (254464, 1, 28, 0),
    ("image", "readout"): (58368, 1, 0, 3136),
    ("video", "initialize"): (729088, 1, 256, 0),
    ("video", "readout"): (229376, 1, 0, 12288),
    ("video", "advance"): (182272, 1, 64, 0),
}
PRICE_SPEC = {
    "schema": "hepta.shared-capture-conditional-prices.v1",
    "scale": 10_000_000_000,
    "resource_ticks_per_unit": [10, 1_000_000, 10_000, 10],
    "owner_operation_ticks": 100_000,
    "selector_fixed_ticks": 1_000_000,
    "native_tick_price": 1,
    "selector_reservations": 2,
    "setup_coordinator_operations": 1,
    "native_work_is_not_cpu_instructions": True,
    "host_time_is_measured_separately": True,
}
PROFILE_SPEC = {
    "schema": "hepta.shared-capture-conditional-objective.v1",
    "horizon": 8, "profile_F64": list(PROFILE),
    "risk_reveal": "terminal future only, no intermediate exogenous observation",
    "catalog": "image absent/present x first 0..4 video outputs; front-loaded parallel",
    "missing_loss": 1, "image_weight": "1/2", "each_video_weight": "1/8",
    "cleanup_and_close_fee": "charged in final stage rate",
    "setup_fee": "one common outer h inverse after native work has been recorded",
    "plan_once_then_execute": True,
}


@dataclass(frozen=True)
class PaidQuery:
    run_id: str
    capture_id: str
    past_rgb_sha256: str
    features: dict
    model_family_generation: str
    objective_digest: str
    binding_set_digest: str
    admitted_batch_digest: str
    owner_anchor_digest: str
    remaining: tuple
    used_operations_post_admit: int
    maximum_operations: int
    future_targets_exposed: bool = False

    def __post_init__(self):
        if not all(type(v) is str and 1 <= len(v) <= 96 for v in (self.run_id, self.capture_id)):
            raise ValueError("run and capture identities")
        for value in (self.past_rgb_sha256, self.model_family_generation, self.objective_digest,
                      self.binding_set_digest, self.admitted_batch_digest, self.owner_anchor_digest):
            sha(value, "bound paid query")
        validate_features(self.features)
        if type(self.remaining) is not tuple or len(self.remaining) != 4:
            raise ValueError("four true post-admission remaining axes")
        for value in self.remaining:
            integer(value, (1 << 63) - 1, "remaining resource")
        integer(self.used_operations_post_admit, 32, "reserved owner operations")
        if (self.maximum_operations != 32 or type(self.maximum_operations) is not int
                or self.used_operations_post_admit != 3 or self.future_targets_exposed is not False):
            raise ValueError("fresh setup plus one two-ticket decision; no future labels")

    def identity(self):
        from dataclasses import asdict
        return digest(asdict(self))


def physical(actions):
    return tuple(sum(COSTS[action][j] for action in actions) for j in range(4))


def rate_ticks(actions):
    return sum(a * b for a, b in zip(physical(actions), PRICE_SPEC["resource_ticks_per_unit"])) + (
        1 + len(actions)) * PRICE_SPEC["owner_operation_ticks"]


def catalog(query):
    if type(query) is not PaidQuery:
        raise ValueError("typed paid query")
    plans = []
    for image in (False, True):
        for video in range(5):
            steps = []
            progress = (0, 0)
            physical_used = (0, 0, 0, 0)
            operations = 0
            for slot in range(HORIZON):
                actions = []
                if image and slot < 2:
                    actions.append(("image", "initialize" if slot == 0 else "readout"))
                if slot < 2 * video:
                    action = "initialize" if slot == 0 else ("readout" if slot % 2 else "advance")
                    actions.append(("video", action))
                actions = tuple(actions)
                used = physical(actions)
                progress = (progress[0] + int(any(k == "image" for k, _ in actions)),
                            progress[1] + int(any(k == "video" for k, _ in actions)))
                physical_used = tuple(a + b for a, b in zip(physical_used, used))
                operations += 1 + len(actions)
                steps.append({"slot": slot, "actions": [list(x) for x in actions],
                              "progress_after": list(progress), "physical_cost": list(used),
                              "cumulative_physical": list(physical_used),
                              "cumulative_owner_operations": operations,
                              "fee_rate_ticks": rate_ticks(actions)})
            # Every unfinished model and the decision member stop, then separate close.
            cleanup_operations = 2 + int(not image) + int(video < 4)
            final_operations = cleanup_operations + 1
            steps[-1]["fee_rate_ticks"] += final_operations * PRICE_SPEC["owner_operation_ticks"]
            if (any(cost > left for cost, left in zip(physical_used, query.remaining))
                    or query.used_operations_post_admit + operations + final_operations >
                    query.maximum_operations):
                continue
            plans.append({"key": "image%d_video%d" % (image, video), "image": image,
                          "video": video, "steps": steps, "physical_cost": list(physical_used),
                          "generation_owner_operations": operations,
                          "cleanup_owner_operations": cleanup_operations, "close_owner_operations": 1})
    if not plans:
        raise ValueError("no feasible fixed catalog plan including no-output")
    return plans


def fixed_baseline_key(name):
    return {
        "no_output_wait_to_deadline": "image0_video0",
        "image_only": "image1_video0",
        "video_only": "image0_video4",
        "original_full_parallel": "image1_video4",
    }[name]
