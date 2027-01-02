"""Bounded feedback from a committed future-output plan; no authority."""
import copy

VALUE_SCHEMA = "hepta.future-portfolio-value.v1"


def next_plan_step(value, slot, progress, remaining, used_operations):
    """Pure plan state feedback, not a fresh NDU solve or permission to execute."""
    if (type(value) is not dict or value.get("schema") != "hepta.future-portfolio-value.v1"
            or value.get("authority") != "DENY_ALL" or type(slot) is not int or not 0 <= slot < 8):
        raise ValueError("complete saved plan and bounded slot")
    query, plan = value["query"], value["selected_plan"]
    expected_before = (0, 0) if slot == 0 else tuple(plan["steps"][slot-1]["progress_after"])
    spent = (0, 0, 0, 0) if slot == 0 else tuple(plan["steps"][slot-1]["cumulative_physical"])
    operations = 0 if slot == 0 else plan["steps"][slot-1]["cumulative_owner_operations"]
    if (tuple(progress) != expected_before
            or tuple(remaining) != tuple(a-b for a, b in zip(query["remaining"], spent))
            or used_operations != query["used_operations_post_admit"] + operations):
        raise ValueError("actual progress/budget/operations differ from the paid plan")
    step = plan["steps"][slot]
    return {"authority": "DENY_ALL", "control_action": "dispatch" if step["actions"] else "wait",
            "actions": copy.deepcopy(step["actions"]),
            "expected_physical_cost": dict(zip(
                ("dense_macs", "neural_calls", "events", "output_bytes"), step["physical_cost"]))}
