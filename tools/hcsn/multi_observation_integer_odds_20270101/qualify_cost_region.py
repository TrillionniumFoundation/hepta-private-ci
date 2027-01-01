"""Qualify cost regions using frozen, previously collected scientific heads."""

import argparse
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
from types import ModuleType


ROLES = {"integer_odds", "cost_region", "manual", "protocol", "driver",
         "baseline", "accepted_cost_edit", "new_abstain", "empty_head"}
HEAVY = ("linear_solves", "policy_evaluations", "cache_generations")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      default=lambda x: asdict(x) if is_dataclass(x) else str(x))


def qualify(manifest_path, output):
    output.mkdir(parents=True, exist_ok=False)
    records, checks, budgets, forbidden, paths, raw = [], [], [], [], {}, {}
    status, failure = "failed", None
    started, cpu_started = time.perf_counter(), time.process_time()

    def save(name, value, original=False):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if original else encode(value) + "\n", encoding="utf-8")

    def record(stage, name, data):
        event = dict(ordinal=len(records) + 1, stage=stage, name=name, data=data)
        records.append(event)
        with (output / "CALLS.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(encode(event) + "\n")
            stream.flush()

    def check(name, passed, details=None):
        item = dict(name=name, passed=bool(passed), details=details)
        checks.append(item)
        record("check", name, item)
        if not passed:
            raise AssertionError(name)

    def call(name, function, *args, **kwargs):
        begin = len(budgets)
        record("enter", name, dict(args=args, kwargs=kwargs))
        try:
            result = function(*args, **kwargs)
        except Exception as error:
            record("exception", name, dict(type=type(error).__name__, message=str(error),
                   budgets=[dict(b.counts) for b in budgets[begin:]], traceback=traceback.format_exc()))
            raise
        record("return", name, dict(result=result, budgets=[dict(b.counts) for b in budgets[begin:]]))
        stats = dict(result.stats) if hasattr(result, "stats") else result.get("stats") if isinstance(result, dict) else None
        if stats is not None:
            check(name + ":zero_heavy_counts", all(stats[k] == 0 for k in HEAVY), stats)
        return result

    def refuse(name, fragment, function, *args, **kwargs):
        caught = None
        try:
            call(name, function, *args, **kwargs)
        except Exception as error:
            caught = dict(type=type(error).__name__, message=str(error))
        check(name + ":expected_refusal", caught is not None and fragment in caught["message"], caught)

    def module(role):
        loaded = ModuleType(role)
        loaded.__file__ = str(paths[role])
        sys.modules[role] = loaded
        exec(compile(raw[role], str(paths[role]), "exec"), loaded.__dict__)
        return loaded

    try:
        manifest_path = manifest_path.resolve()
        manifest_text = manifest_path.read_text(encoding="utf-8")
        manifest = json.loads(manifest_text)
        save("INPUT_MANIFEST.json", manifest_text, True)
        entries = manifest["files"]
        check("unique_complete_input_roles", len(entries) == len(ROLES) and {x["role"] for x in entries} == ROLES)
        for entry in entries:
            path = (manifest_path.parent / entry["path"]).resolve()
            check("contained_input:" + entry["role"], not Path(entry["path"]).is_absolute() and path.is_relative_to(manifest_path.parent))
            data = path.read_bytes()
            check("input_identity:" + entry["role"], len(data) == entry["bytes"] and hashlib.sha256(data).hexdigest() == entry["sha256"])
            paths[entry["role"]], raw[entry["role"]] = path, data
        check("executed_driver_identity", paths["driver"] == Path(__file__).resolve())
        protocol, manual = json.loads(raw["protocol"]), json.loads(raw["manual"])
        check("protocol_frozen", protocol["status"] == "frozen")
        for role in ("integer_odds", "cost_region"):
            check("protocol_source:" + role, hashlib.sha256(raw[role]).hexdigest() == protocol["source_requirements"][role + ".py_sha256"])
        for artifact in protocol["artifact_requirements"]:
            check("prior_colab_artifact:" + artifact["role"], hashlib.sha256(raw[artifact["role"]]).hexdigest() == artifact["sha256"])
        heads = {role: raw[role].decode("ascii") for role in ("baseline", "accepted_cost_edit", "new_abstain", "empty_head")}
        for role, text in heads.items():
            save("original_heads/" + role + ".json", text, True)
        baseline = json.loads(heads["baseline"])
        check("raw_baseline_task", baseline["task"] == manual["baseline_task"])
        check("raw_baseline_cache", {k: baseline["cache"][k] for k in manual["source_cache"]} == manual["source_cache"])
        save("INTENT.json", dict(started_utc=datetime.now(timezone.utc).isoformat(),
             python=sys.version, platform=platform.platform(), protocol_schema=protocol["schema"],
             sources=entries, provenance=manifest.get("provenance"), automatic_retry=False,
             budget_instrumentation="record original Budget instances; preserve arithmetic methods and limits"))
        core = module("integer_odds")
        original_budget = core.Budget

        def budget_spy(limits=None):
            budget = original_budget(limits)
            budgets.append(budget)
            return budget

        def blocked(*args, **kwargs):
            forbidden.append(dict(args=args, kwargs=kwargs))
            raise RuntimeError("forbidden solve or compile_head invocation")

        core.Budget, core.solve, core.compile_head = budget_spy, blocked, blocked
        region_module = module("cost_region")
        parent = call("load_parent", core.load_head, heads["baseline"])
        state = call("initial_parent_state", core.initial_state, parent)
        before_parent = encode(dict(head=parent, state=state))
        region = call("complete_baseline_region", region_module.cost_halfspaces, heads["baseline"])
        save("regions/baseline.json", region)
        observed = [dict(id=x["id"], relation=x["relation"], values=[x["constant"]] + x["coefficients"]) for x in region["halfspaces"]]
        check("all_24_manual_halfspaces", observed == manual["rows"], observed)
        check("all_witness_equalities", [x["id"] for x in region["halfspaces"] if x.get("witness_action")] == manual["witness_equalities"])
        check("exact_exterior_points", region["exterior_points"] == manual["exterior_points"] and region["envelope_threshold"] == manual["envelope_threshold"])
        for j, key in enumerate(("first_cost_section", "second_cost_section")):
            expected = manual[key]
            section = call(key, region_module.coordinate_interval, heads["baseline"], j, expected["other_costs"])
            save("sections/" + key + ".json", section)
            wanted = {k: v for k, v in expected.items() if k != "other_costs"}
            check(key + ":maximal_interval", not section["section"]["empty"] and {k: section["section"][k] for k in wanted} == wanted)
        edited_region = call("accepted_edit_region", region_module.cost_halfspaces, heads["accepted_cost_edit"])
        save("regions/accepted_cost_edit.json", edited_region)
        check("same_region_after_cost_edit", edited_region["halfspaces"] == region["halfspaces"] and edited_region["exterior_points"] == region["exterior_points"])
        check("edited_current_identity_retained", edited_region["head_id"] == hashlib.sha256(raw["accepted_cost_edit"]).hexdigest() and edited_region["current_costs"] == json.loads(heads["accepted_cost_edit"])["task"]["costs"])
        for item in protocol["endpoint_edits"]:
            task = json.loads(json.dumps(baseline["task"]))
            task["costs"] = item["costs"]
            edited = call(item["name"], core.edit_head, heads["baseline"], task)
            save("endpoints/" + item["name"] + ".head.json", edited["head"], True)
            body = json.loads(edited["head"])
            check(item["name"] + ":source_cache_retained", body["cache"] == baseline["cache"])
            loaded = call(item["name"] + ":load", core.load_head, edited["head"])
            check(item["name"] + ":new_identity", loaded.identity != parent.identity)
            actual_rows = []
            for i, row in enumerate(body["rows"]):
                query_state = dict(head_id=loaded.identity, row=i)
                before = encode(query_state)
                actual = call(item["name"] + ":row:" + str(i), core.forward, loaded, query_state)
                check(item["name"] + ":full_row:" + str(i), actual == dict(head_id=loaded.identity, row=i, **row) and encode(query_state) == before)
                actual_rows.append(actual)
            save("endpoints/" + item["name"] + ".forward.json", actual_rows)
            by_index = {row["index"]: row for row in actual_rows}
            for wanted in item["expected_rows"]:
                actual = by_index[wanted["index"]]
                match = all(actual[k] == v for k, v in wanted.items() if k != "tie")
                if "tie" in wanted:
                    match = match and actual["weights"][wanted["tie"][0]] == actual["weights"][wanted["tie"][1]]
                check(item["name"] + ":endpoint_binding:" + str(wanted["index"]), match, actual)
        row_map = {x["id"]: x["values"] for x in manual["rows"]}
        for item in protocol["outside_edits"]:
            task = json.loads(json.dumps(baseline["task"]))
            task["costs"] = item["costs"]
            coefficients = list(map(F, row_map[item["constraint"]]))
            value = coefficients[0] + sum(a * F(c) for a, c in zip(coefficients[1:], item["costs"]))
            check(item["name"] + ":manual_binding_value", value == F(item["binding_value"]) and value < 0, str(value))
            refuse(item["name"], "Bellman optimality", core.edit_head, heads["baseline"], task)
        empty = call("empty_fixed_cost_slice", region_module.coordinate_interval, heads["baseline"], 0, {"1": "1/100"})
        save("sections/empty.json", empty)
        check("fixed_cost_empty_slice", empty["section"]["empty"] and "envelope:1" in empty["section"]["infeasible_fixed_constraints"])
        for item in protocol["additional_sections"]:
            result = call(item["name"], region_module.coordinate_interval, heads["baseline"], 0, item["other_costs"])
            save("sections/" + item["name"] + ".json", result)
            check(item["name"] + ":expected_section", {k: result["section"][k] for k in item["expected"]} == item["expected"])
        item = protocol["envelope_only_negative"]
        costs = list(map(F, item["costs"]))
        residuals = {name: F(values[0]) + sum(F(a) * c for a, c in zip(values[1:], costs)) for name, values in row_map.items()}
        check("envelope_needed_beyond_internal_bellman", all(v >= 0 for k, v in residuals.items() if k.startswith("bellman:")) and
              residuals["envelope:0"] == F(item["envelope_residual"]), {k: str(v) for k, v in residuals.items()})
        task = json.loads(json.dumps(baseline["task"]))
        task["costs"] = item["costs"]
        refuse("envelope_only_rejection", "new envelope exceeds cached interior", core.edit_head, heads["baseline"], task)
        refuse("empty_source", "nonempty cached interior required", region_module.cost_halfspaces, heads["empty_head"])
        refuse("changed_utility", "fixed source utilities required", region_module.cost_halfspaces, heads["new_abstain"])
        refuse("invalid_channel", "channel", region_module.coordinate_interval, heads["baseline"], 2)
        refuse("extra_fixed_key", "fixed-other-cost keys", region_module.coordinate_interval, heads["baseline"], 0, {"0": "2/25", "1": "7/50"})
        refuse("nonpositive_fixed", "positive fixed costs", region_module.coordinate_interval, heads["baseline"], 0, {"1": "0/1"})
        region_limit = dict(parent.stats)["arithmetic"] + 1
        budget_start = len(budgets)
        refuse("arithmetic_budget", "arithmetic budget", region_module.cost_halfspaces, heads["baseline"], {"arithmetic": region_limit})
        used = budgets[budget_start:]
        check("regional_budget_inherits_load", len(used) == 2 and used[0].counts == dict(parent.stats) and
              used[1].counts["arithmetic"] == region_limit + 1 and
              used[1].counts["cache_admissions"] == dict(parent.stats)["cache_admissions"] > 0)
        check("parent_object_and_state_unchanged", encode(dict(head=parent, state=state)) == before_parent)
        check("all_solver_counters_zero", not forbidden and all(all(b.counts[k] == 0 for k in HEAVY) for b in budgets))
        check("all_frozen_inputs_unchanged", all(paths[role].read_bytes() == data for role, data in raw.items()))
        status = "passed"
    except Exception as error:
        failure = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        record("fatal", "qualification", failure)
    after = {}
    for role, path in paths.items():
        try:
            after[role] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        except Exception as error:
            after[role] = dict(error=str(error))
    result = dict(schema="hepta.cost-region-qualification-result.v1", status=status,
                  checks=checks, check_count=len(checks), passed=sum(x["passed"] for x in checks),
                  entered_calls=sum(x["stage"] == "enter" for x in records),
                  forbidden_calls=forbidden, budget_instances=[dict(b.counts) for b in budgets],
                  error=failure, wall_seconds=time.perf_counter() - started,
                  cpu_seconds=time.process_time() - cpu_started, automatic_retry=False,
                  timing_scope="local validation, imports, model calls and evidence writes; excludes resource provisioning",
                  input_after=after)
    save("RESULT.json", result)
    print(encode({k:result[k] for k in ("status", "check_count", "passed", "entered_calls", "wall_seconds", "cpu_seconds")}))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    sys.exit(qualify(args.manifest, args.output_dir))
