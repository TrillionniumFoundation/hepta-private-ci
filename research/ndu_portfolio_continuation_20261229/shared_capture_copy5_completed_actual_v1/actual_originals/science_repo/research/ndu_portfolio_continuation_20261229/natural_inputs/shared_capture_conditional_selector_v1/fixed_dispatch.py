"""Executable fixed comparators through the same actual JointForward API."""
import time

from .portfolio_catalog import AXES, PRICE_SPEC


BASELINES = {
    "no_output_wait_to_deadline": (False, 0),
    "image_only": (True, 0),
    "video_only": (False, 4),
    "original_full_parallel": (True, 4),
    "known_image_copy_and_video": (False, 4),
}


def schedule(key):
    if key not in BASELINES:
        raise ValueError("one predeclared fixed comparator")
    image, video = BASELINES[key]
    rows = []
    for slot in range(8):
        actions = []
        if key == "known_image_copy_and_video":
            if slot == 1:
                actions.append(("image", "initialize"))
        elif image and slot < 2:
            actions.append(("image", "initialize" if slot == 0 else "readout"))
        if slot < 2*video:
            actions.append(("video", "initialize" if slot == 0 else ("readout" if slot % 2 else "advance")))
        rows.append(tuple(actions))
    return tuple(rows)


def execute_fixed(joint, key, batch_prefix, raw_provider, evidence):
    """The caller supplies real independently bound members, not a fake NDU table."""
    if set(joint.members) != {"image", "video"} or joint.control["phase"] != "NEW":
        raise ValueError("fresh two-model comparator owner")
    if key == "known_image_copy_and_video":
        from .known_image_copy import KnownImageCopyAdapter
        if type(joint.members["image"].adapter) is not KnownImageCopyAdapter:
            raise ValueError("actual known-past copy adapter required")
    elif tuple(joint.members["image"].adapter.allowed_actions) != ("initialize", "readout", "stop"):
        raise ValueError("original image action contract")
    started = time.perf_counter()
    rows = schedule(key)
    before = joint.owner.inspect(joint.frontier.run_id)["run"]
    if before["used_operations"] != 0:
        raise ValueError("fixed comparator has no previously paid plan or work")
    joint.execute(batch_prefix+".setup", "setup", (),
        lambda control, successors, records: dict(control, phase="READY", baseline_key=key, baseline_slot=0))
    evidence.append({"phase": "SETUP", "baseline": key, "native_calls": 0})
    for slot, actions in enumerate(rows):
        joint.verify_local()
        if joint.control["baseline_key"] != key or joint.control["baseline_slot"] != slot:
            raise ValueError("fixed comparator cursor changed")
        admitted_actions = tuple((kind, action, raw_provider(kind) if action == "initialize" else None)
                                 for kind, action in actions)
        def update(control, successors, records):
            return dict(control, baseline_slot=slot+1, baseline_members=successors)
        actual = joint.execute(batch_prefix+".slot"+str(slot),
            "dispatch" if actions else "wait", admitted_actions, update)
        evidence.append({"phase": "SLOT", "slot": slot, "actions": [list(x) for x in actions],
                         "physical": {a: sum(r["observed_cost"][a] for r in actual.records) for a in AXES}})
    stops = tuple((kind, "stop", None) for kind in ("image", "video")
                  if joint.members[kind].payload["phase"] != "TERMINAL")
    joint.execute(batch_prefix+".cleanup", "cleanup" if stops else "wait", stops,
        lambda control, successors, records: dict(control, phase="CLEANED", baseline_members=successors))
    joint.execute(batch_prefix+".close", "close", (),
        lambda control, successors, records: dict(control, phase="TERMINAL"))
    after = joint.owner.inspect(joint.frontier.run_id)["run"]
    return {"baseline": key, "native_calls": 0, "native_work": 0,
            "host_wall_including_actual_models": time.perf_counter()-started,
            "not_zero_total_planning_cost": True,
            "setup_fee_ticks": PRICE_SPEC["selector_fixed_ticks"]+PRICE_SPEC["owner_operation_ticks"],
            "generation_and_cleanup_owner_operations": after["used_operations"]-1,
            "actual_physical_used": {a: before["initial"][a]-after["remaining"][a] for a in AXES},
            "full_setup_ndu_value": None}
