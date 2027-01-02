"""Bounded pure structural/cost qualification: no Torch, models, owner or roots."""
import argparse
from copy import deepcopy
from dataclasses import asdict, replace
from hashlib import sha256
import itertools
import json
from pathlib import Path
import signal
import sys
import time
import traceback


def file_id(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=sha256(raw).hexdigest())


def write_once(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def main():
    began = time.perf_counter()
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here, output = Path(__file__).resolve().parent, Path(args.output)
    output.mkdir(parents=False, exist_ok=False)
    checks, result = [], {}
    freeze_raw = (here/"SOURCE_FREEZE.json").read_bytes()
    if sha256(freeze_raw).hexdigest() != args.freeze_sha256:
        raise ValueError("exact source freeze")
    freeze = json.loads(freeze_raw)
    before = {}
    for name, expected in freeze["files"].items():
        path = here/name
        if path.is_symlink() or not path.is_file() or file_id(path) != expected:
            raise ValueError("source bytes differ: "+name)
        before[name] = expected
    write_once(output/"SOURCE_BEFORE.json", before)
    for name in ("catalog15.py", "registry15.py", "dispatch15.py", "qualify_catalog15.py"):
        compile((here/name).read_bytes(), name, "exec")
    sys.path.insert(0, str(here/"basis"))
    sys.path.insert(0, str(here))
    import catalog15 as new
    from registry15 import emission_sources
    from shared_capture_conditional_selector_v1 import portfolio_catalog as old

    def deadline(signum, frame):
        raise TimeoutError("60 second pure-qualification deadline")

    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 60.0)

    def check(name, ok):
        if len(checks) >= 400:
            raise ArithmeticError("check-record cap")
        checks.append(dict(name=name, passed=bool(ok)))
        if not ok:
            raise AssertionError(name)
        if new.WORK["catalog_attempts"] > 1000 or new.WORK["plan_attempts"] > 15000:
            raise ArithmeticError("predeclared catalog work cap")

    def rejects(name, callback):
        try:
            callback()
        except (ValueError, TypeError):
            check(name, True)
        else:
            check(name, False)

    try:
        task = new.CopyTask(freeze["source_generation"], "1"*64, "2"*64, "3"*64)
        full = (2506240, 10, 476, 52288)
        query = old.PaidQuery("structural", "no_media_fixture", "4"*64,
            dict(cell=0, last_rgb_sum=0, temporal_abs_sum=0), "1"*64,
            task.identity(), "5"*64, "6"*64, "7"*64, full, 3, 32)
        plans = new.catalog(task, query)
        check("fifteen_distinct_routes", len(plans) == len({p["key"] for p in plans}) == 15)
        check("fixed_scope_known_image", task.descriptor()["terminal_score"]["image_is_future_prediction"] is False)
        by_key = {p["key"]: p for p in plans}
        for prior in old.catalog(query):
            current = by_key[prior["key"]]
            same = (current["physical_cost"] == prior["physical_cost"]
                and current["generation_owner_operations"] == prior["generation_owner_operations"]
                and current["cleanup_owner_operations"] == prior["cleanup_owner_operations"]+1)
            for slot, (a, b) in enumerate(zip(current["steps"], prior["steps"])):
                wanted = deepcopy(b)
                wanted["progress_after"] = [b["progress_after"][0], 0, b["progress_after"][1]]
                if slot == 7:
                    wanted["fee_rate_ticks"] += 100000
                same = same and a == wanted
            check("original_route_plus_unused_copy_cleanup."+prior["key"], same)
        reference = json.loads((here/"RECEIPT_REFERENCE.json").read_text())
        copy_full = by_key["imagecopy_video4"]
        check("actual_copy_reference_physical", copy_full["physical_cost"] == reference["copy_physical"])
        expected_fees = list(reference["copy_stage_fee_ticks"])
        expected_fees[-1] += 2*100000
        check("copy_two_extra_cleanup_members_vs_fixed_reference",
              [s["fee_rate_ticks"] for s in copy_full["steps"]] == expected_fees)
        check("full_owner_counts_25_and_24",
              3+by_key["image1_video4"]["generation_owner_operations"]
                +by_key["image1_video4"]["cleanup_owner_operations"]+1 == 25
              and 3+copy_full["generation_owner_operations"]
                +copy_full["cleanup_owner_operations"]+1 == 24)
        check("zero_physical_budget_only_omit", [p["key"] for p in
            new.catalog(task, replace(query, remaining=(0, 0, 0, 0)))] == ["image0_video0"])
        check("copy_admitted_without_neural_budget", [p["key"] for p in
            new.catalog(task, replace(query, remaining=(0, 0, 0, 3136)))]
            == ["image0_video0", "imagecopy_video0"])
        for index, mask in enumerate(itertools.product((0, 1), repeat=4)):
            limit = tuple(x*y for x, y in zip(full, mask))
            feasible = new.catalog(task, replace(query, remaining=limit))
            check("corner_budget."+str(index), any(p["key"] == "image0_video0" for p in feasible)
                  and all(all(c <= b for c, b in zip(p["physical_cost"], limit)) for p in feasible))
        for plan in plans:
            key = plan["key"]
            limit = tuple(plan["physical_cost"])
            check("exact_route_budget."+key, key in {p["key"] for p in
                  new.catalog(task, replace(query, remaining=limit))})
            positive = next((j for j, n in enumerate(limit) if n), None)
            if positive is not None:
                below = list(limit)
                below[positive] -= 1
                check("one_unit_below."+key, key not in {p["key"] for p in
                      new.catalog(task, replace(query, remaining=tuple(below)))})
            choice = new.choose_wire(task, query, key)
            progress, remaining, operations = (0, 0, 0), full, 3
            for slot in range(8):
                step = new.next_step(task, choice, slot, progress, remaining, operations)
                check("step."+key+"."+str(slot), step == plan["steps"][slot])
                if slot in (1, 7):
                    bad_progress = (progress[0]+1, progress[1], progress[2])
                    rejects("stale_progress."+key+"."+str(slot), lambda:
                        new.next_step(task, choice, slot, bad_progress, remaining, operations))
                    bad_remaining = (remaining[0]+1, *remaining[1:])
                    rejects("budget_mismatch."+key+"."+str(slot), lambda:
                        new.next_step(task, choice, slot, progress, bad_remaining, operations))
                    rejects("owner_clock_mismatch."+key+"."+str(slot), lambda:
                        new.next_step(task, choice, slot, progress, remaining, operations+1))
                progress = tuple(step["progress_after"])
                remaining = tuple(a-b for a, b in zip(full, step["cumulative_physical"]))
                operations = 3+step["cumulative_owner_operations"]
            expected_counts = dict(image=int(plan["image_mode"] == "neural"),
                image_copy=int(plan["image_mode"] == "known_copy"), video=plan["video"])
            mapped = emission_sources(task, choice, expected_counts)
            check("explicit_output_member_mapping."+key,
                  mapped["image"] == new.image_member(plan["image_mode"]))
            rejects("two_image_emissions."+key, lambda:
                emission_sources(task, choice, dict(image=1, image_copy=1, video=plan["video"])))
            check("cleanup_each_unselected_image."+key,
                  sum(name in ("image", "image_copy") for name, action in plan["cleanup_actions"])
                  == (2 if plan["image_mode"] == "omit" else 1))
        choice = new.choose_wire(task, query, "imagecopy_video4")
        for label, change in (
                ("authority", lambda x: x.update(authority="EXECUTE")),
                ("old_schema", lambda x: x.update(schema="hepta.paid-decision.v1")),
                ("future_targets", lambda x: x["query"].update(future_targets_exposed=True)),
                ("wrong_plan_digest", lambda x: x.update(plan_digest="0"*64))):
            altered = deepcopy(choice)
            change(altered)
            rejects(label, lambda: new.unpack_choice(task, altered))
        rejects("duplicate_member_action", lambda: new.physical(
            [("video", "readout"), ("video", "readout")]))
        rejects("both_image_routes_same_slot", lambda: new.physical(
            [("image", "initialize"), ("image_copy", "initialize")]))
        rejects("copy_advance_unavailable", lambda: new.quote("image_copy", "advance"))
        check("torch_not_imported", "torch" not in sys.modules)
        result = dict(schema="hepta.copy-catalog-structure-qualification.v1",
            passed=True, fixture_kind="synthetic identity metadata; no media",
            fixture_queries_are_owner_authority=False, plans=plans,
            old_basis_plan_count=10, new_plan_count=15, pruned_plans=0,
            model_calls=0, actual_owner_calls=0, tensor_operations=0,
            inverse_solves=0, loss_evaluations=0, private_input_reads=0,
            full_real_owner_qualification=False,
            missing_runtime_contract="new matching four-noncontroller-member paid decision adapter",
            root_numerical_values_produced=False)
    except BaseException as error:
        result = dict(schema="hepta.copy-catalog-structure-qualification.v1",
            passed=False, error_type=type(error).__name__, error=str(error),
            traceback=traceback.format_exc(), model_calls=0, actual_owner_calls=0,
            inverse_solves=0, automatic_retry=False)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        result.update(checks=checks, check_count=len(checks), work=dict(new.WORK),
            source_freeze_sha256=args.freeze_sha256)
        after = {name: file_id(here/name) for name in freeze["files"]}
        result["sources_unchanged"] = before == after
        if before != after:
            result["passed"] = False
        write_once(output/"SOURCE_AFTER.json", after)
        result["elapsed_seconds"] = time.perf_counter()-began
        result["elapsed_scope"] = "entry through post-identity write; excludes final RESULT/stdout serialization"
        write_once(output/"RESULT.json", result)
        print(json.dumps({k: result[k] for k in ("passed", "check_count", "work",
                         "elapsed_seconds", "source_freeze_sha256")}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
