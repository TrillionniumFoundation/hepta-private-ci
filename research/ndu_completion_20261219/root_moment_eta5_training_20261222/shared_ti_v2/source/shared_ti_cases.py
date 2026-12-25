"""Nine fixed synthetic checks. No old16 replay, training, full tree or actual-data selection."""
import torch
from model import key
from single_path_cases import models, public_input, forbidden, FULL_METHODS, TAPES
from single_path_support import ORDER, Q32, CAPS, need, new_work
from single_path_generate import generate
from shared_ti_state import TABLES, TIContinuation, admit_registry, suffix_choice, words

NAMES = (
    "S01_all_nine_visible_token_tables",
    "S02_same_mean_cache_keeps_original_output",
    "S03_two_original_refiners_share_one_actual_prefix",
    "S04_duplicate_suffix_rejected_before_forward",
    "S05_changed_shared_cache_rejected_before_forward",
    "S06_zeroed_prefix_budget_rejected_before_forward",
    "S07_effective_path_budget_is_not_reset",
    "S08_different_root_policy_rejected_before_forward",
    "S09_unreached_TI_gate_preserves_STOP")


def new_record():
    return dict(schema="hepta.shared-TI.qualification.v1", cases=[
        dict(name=n, status="not_run", error=None) for n in NAMES], paths=[], admission=[],
        first_error=None, completed=False, passed=False, fixture_models=0,
        deterministic_bias_adds=0, deterministic_cache_edits=0, extra_image_exports=0, checks_of_exported_values=0,
        network_attempted={k: 0 for k in CAPS}, network_returned={k: 0 for k in CAPS},
        path_calls_started=0, path_calls_returned=0, counterfactual_calls_started=0,
        counterfactual_calls_returned=0, attempted_linear_mac=0, returned_linear_mac=0,
        new_full_tree_calls=0, new_training=0, new_random_draws=0, old_cases_replayed=0)


def expect_error(function, code):
    try:
        function()
    except ValueError as error:
        need(str(error) == code, "exact_shared_qualification_rejection")
        return
    raise AssertionError("expected_shared_rejection_not_raised")


@torch.no_grad()
def run_cases(*, record, deadline):
    need(type(record) is dict and record == new_record(), "fresh_shared_qualification")
    extensions, pending = [], None
    try:
        policies, public = models(), public_input()
        record["fixture_models"] = 3
        for name, offset in (("initial_baseline", -0.125), ("full_root600", 0.125)):
            policies[name].theta[key("image_refiner.2.bias")].add_(offset)
            record["deterministic_bias_adds"] += 64
        for model in policies.values():
            for name in FULL_METHODS:
                setattr(model, name, forbidden)
        registry = admit_registry(policies, public, deadline, record["admission"])

        def path(extension=None, *, tape=None, cap=14496, counts=(0, Q32, 0)):
            need(record["path_calls_started"] < 9, "nine_qualification_paths")
            child = new_work()
            row = dict(work=child, returned=False, result=None, extension=None, error=None)
            record["paths"].append(row)
            record["path_calls_started"] += 1
            if extension is not None:
                extensions.append(extension)
            try:
                output = generate(policies, public, counts, 0, TAPES["TI"] if tape is None else tape,
                    work=child, deadline=deadline, forward_mac_limit=cap, ti_continuation=extension)
                row["returned"] = True
                record["path_calls_returned"] += 1
                row["result"] = {k: v for k, v in output.items() if k != "image"}
                if extension is not None and output["route"] == "TI":
                    extension.seal(output, child)
                return output, child
            except BaseException as error:
                row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
                raise
            finally:
                row["extension"] = None if extension is None else extension.report()

        def counter(extension, source):
            need(record["counterfactual_calls_started"] < 5, "five_qualification_counterfactual_calls")
            record["counterfactual_calls_started"] += 1
            answer = extension.counterfactual(source)
            record["counterfactual_calls_returned"] += 1
            return answer

        shared = {}
        def c1():
            for table in TABLES:
                for token in range(10):
                    need(suffix_choice(table, token) == table[0 if token < 5 else 1],
                         "exact_visible_token_halves")
        def c2():
            old, _ = path()
            extension = TIContinuation(registry, ("mean600", "mean600"))
            new, _ = path(extension)
            record["extra_image_exports"] += 64
            old_words = words(old["image"])
            need(old_words == extension.state["selected_image_hex"]
                 and old["leaf_index"] == new["leaf_index"] == 119, "same_mean_control_words")
            shared["extension"] = extension
        def c3():
            extension = shared["extension"]
            lower = counter(extension, "initial_baseline")
            upper = counter(extension, "full_root600")
            center = extension.state["selected_image_hex"]
            record["checks_of_exported_values"] += 64
            need(all(float.fromhex(a) < float.fromhex(b) < float.fromhex(c)
                     for a, b, c in zip(lower["image_hex"], center, upper["image_hex"])),
                 "different_refiner_same_generated_cache")
            need(all(row["returned_delta"]["linear_mac"] == 4928 for row in (lower, upper))
                 and all(row["work"]["returned"]["linear_mac"] == 14496 for row in (lower, upper)),
                 "branch_delta_and_carried_total")
            for source, branch in (("initial_baseline", lower), ("full_root600", upper)):
                selected = TIContinuation(registry, ("mean600", source))
                path(selected)
                need(selected.state["selected_source"] == source
                     and selected.state["words"] == extension.state["words"]
                     and selected.state["selected_image_hex"] == branch["image_hex"],
                     "actual_selector_matches_same_cache_suffix")
        def c4():
            extension = shared["extension"]
            size = len(extension.branch_rows)
            expect_error(lambda: counter(extension, "initial_baseline"),
                         "distinct_bounded_counterfactual")
            need(len(extension.branch_rows) == size, "duplicate_has_no_new_branch")
        def c5():
            extension = TIContinuation(registry, ("mean600", "mean600"))
            path(extension)
            extension.state["context"].reshape(-1)[0].add_(0.25)
            record["deterministic_cache_edits"] += 1
            expect_error(lambda: counter(extension, "initial_baseline"), "shared_prefix_cache_unchanged")
            need(extension.branch_rows[-1]["work"] is None, "changed_cache_no_forward")
        def c6():
            extension = TIContinuation(registry, ("mean600", "mean600"))
            path(extension)
            for phase in ("attempted", "returned"):
                extension.state["prefix"][phase]["linear_mac"] = 0
            expect_error(lambda: counter(extension, "initial_baseline"), "carried_prefix_budget")
            need(extension.branch_rows[-1]["work"] is None, "reset_budget_no_forward")
        def c7():
            extension = TIContinuation(registry, ("mean600", "mean600"))
            expect_error(lambda: path(extension, cap=14495), "single_path_forward_budget")
            child = record["paths"][-1]["work"]
            need(child["returned"]["linear_mac"] == 12448
                 and child["rejected_operation"]["name"] == "image_refiner.2"
                 and not child["completed"], "partial_budget_keeps_actual_cost")
        def c8():
            extension = TIContinuation(registry, ("mean600", "mean600"))
            expect_error(lambda: path(extension, counts=(Q32, 0, 0)), "mean_prefix_registry_and_root")
            need(record["paths"][-1]["work"]["returned"]["linear_mac"] == 0, "wrong_root_zero_forward")
        def c9():
            extension = TIContinuation(registry, ("full_root600", "initial_baseline"))
            output, child = path(extension, tape=TAPES["STOP"])
            need(output["route"] == "STOP" and child["returned"]["linear_mac"] == 6080
                 and extension.state is None, "unreached_suffix_has_no_forward")
        for pending, function in zip(record["cases"], (c1, c2, c3, c4, c5, c6, c7, c8, c9)):
            pending["status"] = "started"
            function()
            pending["status"] = "passed"
        record["completed"] = True
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        if pending is not None:
            pending["status"], pending["error"] = "failed", record["first_error"]
    finally:
        for phase, cost_field in (("attempted", "attempted_linear_mac"), ("returned", "returned_linear_mac")):
            totals = {k: sum(row["work"][phase][k] for row in record["paths"])
                + sum(row["work"][phase][k] for row in record["admission"]) for k in CAPS}
            for extension in extensions:
                for row in extension.branch_rows:
                    delta = row[phase + "_delta"]
                    if delta is not None:
                        for k in CAPS:
                            totals[k] += delta[k]
            record["network_" + phase] = totals
            record[cost_field] = totals["linear_mac"]
        for row, extension in zip([r for r in record["paths"] if r["extension"] is not None], extensions):
            row["extension"] = extension.report()
    record["passed"] = (record["completed"] and record["first_error"] is None
        and all(row["status"] == "passed" for row in record["cases"])
        and (record["path_calls_started"], record["path_calls_returned"]) == (9, 7)
        and (record["counterfactual_calls_started"], record["counterfactual_calls_returned"]) == (5, 2)
        and record["attempted_linear_mac"] == record["returned_linear_mac"] == 115360)
    return record
