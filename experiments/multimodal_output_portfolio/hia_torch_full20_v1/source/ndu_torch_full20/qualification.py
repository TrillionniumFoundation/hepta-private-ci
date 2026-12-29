"""Exactly four saved controls, one real graph and one grad request each."""
from ndu_bridge.identity import digest
from ndu_bridge.node import NodeOwner
from .inputs import IDS, INPUT_BYTES
from .graph import prepare, request_grad, observe_and_compare
from .compare import compare, layout, ROOT_ORDER


def check(row, label, passed, **details):
    record = {"label": label, "passed": bool(passed), **details}
    row.setdefault("checks", []).append(record)
    if not record["passed"]:
        raise AssertionError("full20 qualification: "+label)


def qualify(native, evidence, source_binding, session_id, menu, budget, report, cases):
    saved_layout, p160_layout = layout()
    if (tuple(x["id"] for x in menu["cases"]) != IDS
            or tuple(x["id"] for x in cases) != IDS or native.call_cap != 1024
            or not native.prepared or budget.spent != INPUT_BYTES
            or menu["comparison_layout"] != {"saved_binary64": saved_layout,
                                             "saved_P160": p160_layout}
            or menu["p160_root_record_order"] != list(ROOT_ORDER)):
        raise ValueError("frozen inputs/layout/native cap before full20 graph")
    report.update(complete=False, cases=[], checks=[], full20_forwards_started=0,
                  full20_forwards_completed=0, grad_requests_started=0,
                  grad_requests_returned=0, old_menu_replays=0,
                  encoder_or_generative_model_calls=0, training_updates=0,
                  control_optimizer_calls=0, waterfill_calls=0, compiler_calls=0,
                  reference_roots=0, reference_vjp=0, interval_evaluations=0,
                  finite_differences=0, numerical_error_certificate=False)
    report["terminal_expm1_counts"] = {"api_intents": 0, "api_returns": 0,
                                       "elements_intended": 0, "elements_returned": 0}
    owners, sessions = [], []
    for index, case in enumerate(cases):
        budget.checkpoint()
        row = {"id": case["id"], "started": True, "complete": False,
               "first_error": None, "checks": [], "expected_rejection": False,
               "original_input": case["physical"],
               "p160_original": case["p160_result_identity"],
               "saved_original_final": case["original_final_fields_retained"]}
        report["cases"].append(row)
        owner, live, primary, case_pin = None, {}, None, None
        evidence.event("full20_case_intent", {"case": row["id"],
                        "original_input": case["physical"], "menu": menu["cases"][index]})
        try:
            meter = budget.episode(row["id"])
            owner = NodeOwner(native, meter, evidence, source_binding,
                digest("ndu.torch.full20.case-session.v1",
                       {"root_session": session_id, "case": row["id"],
                        "input_sha256": case["physical"]["sha256"]}))
            owners.append(owner)
            report["full20_forwards_started"] += 1
            prepare(owner, budget, row, case, live)
            report["full20_forwards_completed"] += 1
            request_grad(owner, row, live)
            observe_and_compare(owner, row, live, case, compare)
            session = live["session"]
            check(row, "five-owned-forward-and-backward-nodes",
                  owner.counts["forward_completed"] == owner.counts["backward_completed"] == 5
                  and session.counts["forward_completed"] == session.counts["backward_completed"] == 5
                  and session.counts["backward_entered"] == 5)
            check(row, "exact-typed-guard-inventory", session.guard_units == 40144
                  and session.counts["guards_started"] == session.counts["guards_completed"] == 39)
            check(row, "same-case-structural-account", meter.spent == 17206400
                  and owner.counts["structural_units_charged"] == 17169536)
            check(row, "actual-terminal-expm1-prefix", row["terminal_expm1"]["api_intents"]
                  == row["terminal_expm1"]["api_returns"] == 3
                  and row["terminal_expm1"]["elements_intended"]
                  == row["terminal_expm1"]["elements_returned"] == 24)
            check(row, "original-typed-and-native-owners-not-rejected",
                  owner.first_error is None and session.first_error is None
                  and meter.first_error is None and native.first_error is None
                  and evidence.first_error is None)
            row["complete"] = True
        except BaseException as error:
            primary = error
            row["first_error"] = {"type": type(error).__name__, "message": str(error)}
            if "session" in live and live["session"].first_error is None:
                live["session"].reject("full20-case", error)
            elif owner is not None and owner.first_error is None:
                owner.first_error = {"stage": "full20-case", **row["first_error"]}
                try:
                    owner.meter.reject(error)
                except BaseException as late:
                    owner.late_errors.append({"where": "full20-reject", "type": type(late).__name__,
                                              "message": str(late)})
            budget.reject(error)
        finally:
            report["grad_requests_started"] += len(row.get("autograd_requests", []))
            report["grad_requests_returned"] += sum(
                item["returned"] for item in row.get("autograd_requests", []))
            for counter in report["terminal_expm1_counts"]:
                report["terminal_expm1_counts"][counter] += row.get("terminal_expm1", {}).get(counter, 0)
            if "session" in live:
                sessions.append(live["session"])
            def retain():
                nonlocal case_pin
                row["owner_counts"] = None if owner is None else dict(owner.counts)
                row["owner_attempts"] = [] if owner is None else list(owner.attempts)
                row["owner_first_error"] = None if owner is None else owner.first_error
                row["owner_late_errors"] = [] if owner is None else list(owner.late_errors)
                row["adapter"] = None if "session" not in live else live["session"].report()
                row["outer_work_prefix"] = budget.report()
                case_pin = evidence.json("CASE_M"+str(index)+".json", row)
            evidence.cleanup("retain-full20-case:"+row["id"], retain)
            if case_pin is not None:
                # Full case bytes have their own create-only artifact. The final
                # index references them instead of triplicating all native rows.
                report["cases"][index] = {
                    key: row.get(key) for key in ("id", "started", "complete", "first_error",
                        "comparison_counts", "comparison_failure_first", "owner_counts",
                        "p160_root_record_order", "terminal_expm1", "autograd_requests")}
                report["cases"][index]["complete_case_file"] = case_pin
        if primary is not None:
            raise primary
        if evidence.first_error is not None:
            raise RuntimeError("case retention failed; next case forbidden")

    updates, backward_atoms = 0, []
    for case_index, owner in enumerate(owners):
        for attempt in owner.attempts:
            if attempt["kind"] == "forward":
                trace = attempt["root_iterations"]
                count = len(trace)-1
                check(report, "root-update-cap:"+str(case_index)+":"+str(attempt["ordinal"]),
                      0 <= count <= 64)
                updates += count
                for i, step in enumerate(trace):
                    final = i == len(trace)-1
                    check(report, "residual-first:"+str(case_index)+":"+
                          str(attempt["ordinal"])+":"+str(i),
                          step["index"] == i and step["residual_returned"]
                          and step["accepted"] == final
                          and step["slope_started"] == (not final)
                          and step["division_started"] == (not final))
            elif attempt["kind"] == "backward":
                backward_atoms.append(len(attempt["forward_record"]["inputs"]["p_f64_hex"]))
    expected_native = {"residual": 20+updates, "slope": 20+updates,
                       "division": 20+updates, "scale7": 180}
    check(report, "actual-native-menu-identity", native.counts["by_kernel"] == expected_native
          and native.counts["native_intents"] == native.counts["native_returns"] == 240+3*updates
          and native.counts["native_intents"] <= 1024 and native.counts["image_loads"] == 5)
    check(report, "twenty-real-node-pullbacks", sorted(backward_atoms) == [1]*16+[8]*4)
    node_counts = {name: sum(x.counts[name] for x in owners) for name in
                   ("forward_started", "forward_completed", "backward_started", "backward_completed")}
    adapter_counts = {name: sum(x.counts[name] for x in sessions) for name in sessions[0].counts}
    check(report, "exact-one-forward-one-grad-per-control", node_counts == {
        "forward_started": 20, "forward_completed": 20,
        "backward_started": 20, "backward_completed": 20}
        and adapter_counts["backward_entered"] == adapter_counts["backward_completed"] == 20
        and report["full20_forwards_started"] == report["full20_forwards_completed"] == 4
        and report["grad_requests_started"] == report["grad_requests_returned"] == 4)
    check(report, "fixed-comparison-distribution", all(x["comparison_counts"]["total"] == 66
        and x["comparison_counts"]["saved_binary64"] == {"value": 9, "q": 20, "z": 4, "alpha": 0, "total": 33}
        and x["comparison_counts"]["saved_P160"] == {"value": 5, "q": 20, "z": 4, "alpha": 4, "total": 33}
        and x["comparison_counts"]["finite_passed"] == 66 for x in report["cases"]))
    check(report, "same-complete-work-account", budget.spent == 70553938
          and budget.guard_spent == 160576 and budget.first_error is None)
    check(report, "actual-four-case-terminal-api-counts", report["terminal_expm1_counts"] == {
        "api_intents": 12, "api_returns": 12, "elements_intended": 96, "elements_returned": 96})
    for i, native_row in enumerate(native.rows):
        check(report, "native-return:"+str(i), native_row["complete"] and native_row["native_returned"]
              and native_row["return_u64"] == "0"
              and native_row["mxcsr_before"] == native_row["mxcsr_after"]
              and native_row["mxcsr_before"] & 0xffc0 == 0x1f80)
    report.update(complete=True, actual_newton_updates=updates, node_counts=node_counts,
        adapter_counts=adapter_counts, actual_native_counts=dict(native.counts),
        actual_backward_atom_order=backward_atoms,
        comparison_totals={"saved_binary64": 132, "saved_P160": 132, "total": 264,
            "strict_membership_true": sum(x["comparison_counts"]["strict_membership_true"]
                                          for x in report["cases"]),
            "strict_membership_false": sum(x["comparison_counts"]["strict_membership_false"]
                                           for x in report["cases"])},
        requested_gradient_coordinates=112, full_native_ndu=False,
        upstream_law_or_encoder_training_qualified=False,
        z_alpha_utility_improvement_is_not_external_quality=True)
    return report
