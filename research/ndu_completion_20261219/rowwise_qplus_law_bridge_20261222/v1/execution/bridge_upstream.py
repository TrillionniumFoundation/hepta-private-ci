"""Saved V3 source/run and qualified q+ provenance; bytes/JSON only, never array decode."""
import json
from pathlib import Path
from bootstrap import identity, inventory, need
from eval_evidence import read_pinned

SEEDS = (7103, 8207, 9301)
V3_PUBLICATION = "9fdf7a06df0ba109d00be58aca43f67100677512"


def pin_id(pin):
    return {k: pin[k] for k in ("bytes", "sha256")}


def qualified_component(root, pins):
    q = {key: read_pinned(pin) for key, pin in pins.items()}
    component = identity(root / "source/references/positive_midpoint.py")
    need(component == q["freeze"]["files"]["references/positive_midpoint.py"]
         and q["result"]["passed"] is True and q["result"]["failures"] == []
         and (q["result"]["cases"], q["result"]["checks"], q["result"]["records"]) == (315, 4548, 4863)
         and q["result"]["actual_work"] == q["result"]["plan"]["work"]
         and q["result"]["plan"] == q["freeze"]["plan"]
         and q["result"]["identity_before"] == q["result"]["identity_after"]
         and q["result"]["identity_before"]["files"]["references/positive_midpoint.py"] == component,
         "qualified_qplus_component")
    a = q["actual"]
    need(a["schema"] == "hepta.positive-support-midpoint.actual-exit.v1"
         and a["source_publication"] == "bbdfc9f7ef086c02c5c8c3ac2a090397e0539082"
         and a["job_id"] == "1a2a2b3d9ae-d253-12aca" and a["state"] == "succeeded"
         and a["exit_code"] == 0 and a["timed_out"] is False
         and all(a[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed"))
         and a["stdout"]["eof"] is True and a["stdout"]["bytes"] == 64
         and len(a["stdout"]["text"].encode()) == 64 and a["stderr"] == {"bytes": 0, "eof": True}
         and json.loads(a["stdout"]["text"]) == dict(passed=True, cases=315, checks=4548, records=4863),
         "qplus_saved_actual_exit")
    return a


def upstream(root, bindings):
    need(bindings["schema"] == "hepta.rowwise-qplus-bridge.inputs.v1"
         and bindings["old_source_publication"] == V3_PUBLICATION
         and set(bindings["models"]) == set(bindings["v3"]) == set(map(str, SEEDS)), "input_contract")
    pins = bindings["provenance"]
    data = {k: read_pinned(v) for k, v in pins.items() if k != "qualification"}
    legacy_root = Path(pins["legacy_freeze"]["path"]).parent
    paths = {"inputs/data.npz": bindings["data"]}
    for seed in SEEDS:
        model = bindings["models"][str(seed)]
        need(set(model) == {"actor", "generator", "checkpoint"}, "three_model_files")
        for role, pin in model.items():
            name = "STEP600.npz" if role == "checkpoint" else role + ".npz"
            paths["inputs/" + str(seed) + "/" + name] = pin
    inputs = {}
    for name, pin in paths.items():
        path = Path(pin["path"])
        need(path == legacy_root / name, "original_model_data_location")
        actual = identity(path)
        need(actual == pin_id(pin) == data["legacy_freeze"]["files"][name], "original_model_data_bytes")
        inputs[str(path)] = actual
    source_root = Path(pins["v3_freeze"]["path"]).parent
    source = inventory(source_root)
    old_freeze = data["v3_freeze"]
    need(old_freeze["schema"] == "hepta.scalar-c.freeze.v1"
         and old_freeze["locations"]["frozen_root"] == str(source_root)
         and source == old_freeze["files"] | {"SOURCE_FREEZE.json": pin_id(pins["v3_freeze"])}, "old_source_closure")
    publication = data["v3_publication"]
    need(publication["schema"] == "hepta.scalar-c.publication.v1" and publication["publication"] == V3_PUBLICATION
         and publication["files"] == source and publication["readback_all_equal"] is True
         and publication["actual_ls_remote"] == dict(exit_code=0, observed_commit=V3_PUBLICATION), "old_source_publication")
    for new, old in (("model", "references/model"), ("positive_midpoint", "references/positive_midpoint"),
                     ("interval_math", "interval_math")):
        need(identity(root / "source/references" / (new + ".py")) == source["source/" + old + ".py"],
             "same_frozen_reference:" + new)
    run_root = Path(pins["v3_manifest"]["path"]).parent
    need(old_freeze["locations"]["outer_output"] == str(run_root)
         and pins["v3_outer"]["path"] == str(run_root / "RESULT.json")
         and pins["v3_science_manifest"]["path"] == str(run_root / "science/MANIFEST.json"), "original_run_roles")
    run = inventory(run_root)
    need(run == data["v3_manifest"] | {"MANIFEST.json": pin_id(pins["v3_manifest"])} and len(run) == 131,
         "full_original_run_byte_closure")
    science = {n.removeprefix("science/"): v for n, v in run.items() if n.startswith("science/")}
    need(science == data["v3_science_manifest"] | {"MANIFEST.json": pin_id(pins["v3_science_manifest"])}
         and len(science) == 125, "nested_original_manifest")
    outer = data["v3_outer"]
    need(outer["passed"] is True and outer["actual_child_exit"] == 0 and outer["timed_out"] is False
         and outer["output_complete"] is True and outer["errors"] == outer["io_errors"] == []
         and outer["identity_before"] == outer["identity_after"]
         and outer["identity_before"]["files"] == source
         and outer["descendant_cleanup"]["complete"] is True
         and outer["descendant_cleanup"]["final_waitid"] == "ECHILD"
         and outer["descendant_cleanup"]["observed"] == [], "old_actual_owned_completion")
    need(all(outer["identity_before"]["external"][p] == v for p, v in inputs.items()), "same_V3_external_inputs")
    check_actual(data["v3_actual"], pins)
    for seed in SEEDS:
        row = bindings["v3"][str(seed)]
        need(set(row) == {"proposal", "result", "batches"} and set(row["batches"]) == set(map(str, range(0, 512, 32))),
             "complete_V3_saved_roles")
        members = {"PROPOSAL.json": row["proposal"], "RESULT.json": row["result"]}
        members.update({"BATCH_" + str(i).zfill(3) + ".npz": row["batches"][str(i)] for i in range(0, 512, 32)})
        for name, pin in members.items():
            relative = "science/" + str(seed) + "/" + name
            need(pin["path"] == str(run_root / relative) and pin_id(pin) == run[relative], "bound_saved_member")
    q = qualified_component(root, pins["qualification"])
    return dict(inputs=inputs, V3_source=source, V3_run=run, V3_actual_projection=data["v3_actual"],
                qplus_actual_projection=q, provenance={k: pin_id(v) for k, v in pins.items() if k != "qualification"},
                qplus_pins={k: pin_id(v) for k, v in pins["qualification"].items()},
                scope="Byte checks of complete retained V3 source/run plus saved actual-exit projections; no new provider query or scientific replay.")


def check_actual(actual, pins):
    h = actual["science"]
    need(actual["source_publication"] == V3_PUBLICATION and actual["source_freeze"] == pin_id(pins["v3_freeze"])
         and h["job_id"] == "1a2a37a7444-d253-13d80" and h["state"] == "succeeded" and h["exit_code"] == 0
         and h["timed_out"] is False and h["cancelled"] is False
         and all(h[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed")),
         "original_H_terminal_projection")
    for name, size in (("stdout", 86), ("stderr", 0)):
        stream = h["streams"][name]
        need(stream["size"] == size and stream["eof"] is True
             and len(stream["complete_text"].encode()) == size and h["log_bytes"][name] == dict(seen=size, stored=size)
             and h["log_synced"][name] is True and h["log_truncated"][name] is False and h["log_errors"][name] is None,
             "original_H_complete_stream:" + name)
    need(json.loads(h["streams"]["stdout"]["complete_text"]) ==
         dict(passed=True, actual_child_exit=0, timed_out=False, output_complete=True), "original_H_return")
