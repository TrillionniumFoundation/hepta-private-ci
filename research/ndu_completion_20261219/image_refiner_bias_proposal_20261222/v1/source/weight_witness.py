"""Real selected-path witnesses and later byte comparison to the matching complete endpoint."""
import time
import traceback
import torch
from forward_ledger import need
from directed_path import attempt as directed_attempt

ROUTES = ("STOP", "T", "TI", "I", "IT")
LEAF = {"STOP": 0, "T": 11, "TI": 111, "I": 210, "IT": 221}


def attempt(model, inputs, spec, edit, checkpoint, record):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    record.update(spec=dict(spec), complete=False, path={})
    primary, result, restored = None, None, None
    try:
        need(spec["weight_role"] in ("baseline", "candidate")
             and spec["route"] in ROUTES and spec["input_index"] == 0, "fixed_weight_witness")
        with torch.inference_mode():
            record["model_identity"] = edit(spec["weight_role"])
        result = directed_attempt(model, inputs, spec, checkpoint, record["path"])
    except BaseException as error:
        primary = error
        record["failure"] = dict(type=type(error).__name__, message=str(error),
                                 traceback=traceback.format_exc())
    finally:
        try:
            with torch.inference_mode():
                edit("baseline")
            restored = True
        except BaseException as error:
            restored = False
            record["weight_restore_failure"] = dict(type=type(error).__name__, message=str(error))
            if primary is None:
                primary = error
        record.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu,
                      baseline_restored=restored, complete=primary is None and restored is True
                      and record["path"].get("complete") is True)
    if primary is not None:
        raise primary
    need(record["complete"] and result is not None, "weight_witness_complete")
    return result


def check_set(records):
    expected = {(seed, role, route) for seed in (7103, 8207, 9301)
                for role in ("baseline", "candidate") for route in ROUTES}
    observed = [(r["spec"]["seed"], r["spec"]["weight_role"], r["spec"]["route"]) for r in records]
    need(len(records) == len(observed) == len(set(observed)) == 30 and set(observed) == expected
         and all(r["complete"] and r["spec"]["input_index"] == 0 for r in records),
         "complete_thirty_weight_witnesses")


def compare(records, seed, role, arrays):
    chosen = [r for r in records if r["spec"]["seed"] == seed and r["spec"]["weight_role"] == role]
    need(len(chosen) == 5 and {r["spec"]["route"] for r in chosen} == set(ROUTES), "matching_witness_group")
    for record in chosen:
        route = record["spec"]["route"]
        i = LEAF[route]
        terminal = record["path"]["terminal"]
        image = arrays["images"][int(arrays["leaf_image_index"][i])]
        need(terminal["route"] == route and terminal["token"] == int(arrays["leaf_token"][i])
             and terminal["macs"] == int(arrays["leaf_macs"][i])
             and terminal["image_f64_le_hex"] == image.astype("<f8", copy=False).tobytes().hex(),
             "same_actual_selected_terminal")
        for decision in record["path"]["decisions"]:
            suffix, index = {"actor0": ("0", 0), "actorT": ("1", (0, 1)), "actorI": ("2", 0)}[decision["state"]]
            for field, key in (("feature_f64_le_hex", "feature_" + suffix),
                               ("logits_f64_le_hex", "actor_" + suffix + "_logits"),
                               ("probability_f64_le_hex", "actor_" + suffix + "_probability")):
                need(decision[field] == arrays[key][index].astype("<f8", copy=False).tobytes().hex(),
                     "same_actual_selected_actor")
        record["full_endpoint_comparison"] = dict(input_index=0, leaf=i, terminal_equal=True,
                                                   actor_fields_equal=True)
    return len(chosen)
