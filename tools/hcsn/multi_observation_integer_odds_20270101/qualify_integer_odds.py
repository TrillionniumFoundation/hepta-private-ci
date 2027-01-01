"""Frozen qualification driver; scientific invocations use a new output directory."""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value, raw=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(value if raw else json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def cold_child(packet_path, output_path):
    packet = json.loads(packet_path.read_text())
    import integer_odds as candidate
    before = digest(ROOT / "integer_odds.py")
    attempts = []
    def forbidden(*args, **kwargs):
        attempts.append(True)
        raise RuntimeError("solver forbidden in cold restoration")
    candidate.solve = forbidden
    loaded = candidate.load_head(packet["head"])
    state = packet["state"]
    old_state = canonical(state)
    rows = [candidate.forward(loaded, {"head_id": loaded.identity, "row": i}) for i in range(len(loaded.rows))]
    restored = candidate.forward(loaded, state)
    result = dict(status="passed", pid=os.getpid(), parent_pid=packet["parent_pid"],
                  source_sha256_before=before, source_sha256_after=digest(ROOT / "integer_odds.py"),
                  head_sha256=hashlib.sha256(packet["head"].encode("ascii")).hexdigest(),
                  stats=dict(loaded.stats), solver_attempts=len(attempts),
                  oracle_imported="independent_oracle" in sys.modules,
                  state_unchanged=old_state == canonical(state), rows=rows, restored=restored)
    if attempts or result["oracle_imported"] or result["pid"] == result["parent_pid"]:
        raise RuntimeError("cold process separation failure")
    save(output_path, result)


def qualify(out):
    if out.exists():
        raise FileExistsError("qualification output directory already exists")
    out.mkdir(parents=True)
    manifest = json.loads((ROOT / "INPUT_MANIFEST.json").read_text())
    before = {name: digest(ROOT / name) for name in manifest["sha256"]}
    checks, references, compiled, counts = [], {}, {}, {}
    counts.update(compiles_entered=0, references_entered=0, loads_entered=0,
                  edits_entered=0, forward_entered=0, observe_entered=0,
                  solver_forbidden_attempts=0, cold_processes=0,
                  cold_processes_attempted=0, cold_process_terminals=0)
    current = "source identity"
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    result = dict(schema="hepta.integer-odds-qualification-result.v1", status="running",
                  python=platform.python_version(), implementation=platform.python_implementation(),
                  system=platform.system(), machine=platform.machine(),
                  source_hashes_before=before, checks=checks, counts=counts)

    def check(name, condition, **details):
        entry = dict(name=name, passed=bool(condition), **details)
        checks.append(entry)
        if not condition:
            raise AssertionError(name)

    def entered(name, function, *args, **kwargs):
        counts[name + "_entered"] += 1
        return function(*args, **kwargs)

    def refusal(name, expected, function):
        error = None
        try:
            function()
        except ValueError as exc:
            error = str(exc)
        check(name, error is not None and expected in error, error=error, expected=expected)

    def equal_rows(name, text, reference):
        body = json.loads(text)
        check(name + ":interior", body["cache"]["I"] == reference["interior"])
        check(name + ":saved", body["indices"] == reference["saved_indices"])
        check(name + ":initial", body["initial_row"] == reference["initial_row"])
        check(name + ":all_rows", body["rows"] == reference["rows"],
              rows=len(body["rows"]), q_scalars=sum(len(row["weights"]) for row in body["rows"]))
        return body

    def expected_forward(identity, row_number, row):
        return dict(head_id=identity, row=row_number, **row)

    try:
        check("frozen input identities", before == manifest["sha256"])
        import integer_odds as candidate
        from independent_oracle import run_reference
        cases = json.loads((ROOT / "CASES.json").read_text())["cases"]
        protocol = json.loads((ROOT / "QUALIFICATION_PROTOCOL.json").read_text())
        check("fixed case count", len(cases) == 18)
        for case in cases:
            name, task = case["name"], copy.deepcopy(case["task"])
            current = "compile:" + name
            save(out / "progress" / (name + ".intent.json"), dict(case=name, task=task, phase="before numerical calls"))
            original = canonical(task)
            made = entered("compiles", candidate.compile_head, task)
            check(name + ":input_unchanged", canonical(task) == original)
            save(out / "heads" / (name + ".json"), made["head"], raw=True)
            current = "independent_reference:" + name
            reference = entered("references", run_reference, copy.deepcopy(task))
            save(out / "references" / (name + ".json"), reference)
            references[name], compiled[name] = reference, made
            check(name + ":expected_interior", reference["interior"] == case["expected_interior"])
            check(name + ":expected_policy_count", reference["policy_count"] == case["expected_policy_count"])
            equal_rows(name, made["head"], reference)
            save(out / "progress" / (name + ".complete.json"), dict(status="passed", candidate_stats=made["stats"],
                  policy_count=reference["policy_count"], residual_equations=reference["stats"]["residual_equations"]))

        check("all independent policy assignments", sum(r["policy_count"] for r in references.values()) == 21677)
        check("all nonempty independent systems", sum(r["linear_solves"] for r in references.values()) == 21673)
        check("all exact residual equations", sum(r["stats"]["residual_equations"] for r in references.values()) == 186672)
        baseline_text = compiled["baseline"]["head"]
        base_body = json.loads(baseline_text)
        check("automatic baseline cache matches published fixed witness", base_body["cache"]["S"] == [-1, 0, 1]
              and base_body["cache"]["Z"] == [-2, 2]
              and base_body["cache"]["H"] == [["13/16", "3/16"], ["1/2", "1/2"], ["3/16", "13/16"]]
              and base_body["cache"]["M"] == [["1/1", "3/8"], ["0/1", "1/1"], ["1/1", "3/8"]])
        check("new policy reconstructed", json.loads(compiled["new_policy_required"]["head"])["cache"]["policy"] != base_body["cache"]["policy"])
        check("expanded domain reconstructed", len(json.loads(compiled["expanded_envelope"]["head"])["cache"]["I"]) == 9)
        original_solver = candidate.solve

        def forbidden(*args, **kwargs):
            counts["solver_forbidden_attempts"] += 1
            raise RuntimeError("solver forbidden in load/edit/forward/observe")

        candidate.solve = forbidden
        loaded_heads = {}
        try:
            for name, made in compiled.items():
                current = "loaded_queries:" + name
                loaded = entered("loads", candidate.load_head, made["head"])
                loaded_heads[name] = loaded
                stats = dict(loaded.stats)
                check(name + ":load_zero_solves", stats["linear_solves"] == stats["policy_evaluations"] == 0)
                check(name + ":head_identity", loaded.identity == hashlib.sha256(made["head"].encode("ascii")).hexdigest())
                actual_rows = []
                for i, row in enumerate(references[name]["rows"]):
                    state = dict(head_id=loaded.identity, row=i)
                    old_state = canonical(state)
                    returned = entered("forward", candidate.forward, loaded, state)
                    check(name + ":forward:" + str(i), returned == expected_forward(loaded.identity, i, row))
                    actual_rows.append(returned)
                    chosen = row["action"] - loaded.actions
                    for sign in (-1, 1):
                        label = name + ":observe:" + str(i) + ":" + str(sign)
                        if chosen < 0:
                            refusal(label, "terminal state", lambda: entered("observe", candidate.observe, loaded, state, 0, sign))
                        else:
                            child = entered("observe", candidate.observe, loaded, state, chosen, sign)
                            check(label, child == dict(head_id=loaded.identity, row=row["children"][0 if sign == -1 else 1]))
                    check(name + ":state_unchanged:" + str(i), canonical(state) == old_state)
                save(out / "queries" / (name + ".json"), dict(rows=actual_rows, load_stats=stats))
            task_map = {c["name"]: c["task"] for c in cases}
            for name in ("accepted_cost_edit", "new_abstain"):
                current = "cache_edit:" + name
                edited = entered("edits", candidate.edit_head, baseline_text, copy.deepcopy(task_map[name]))
                body = equal_rows("edited:" + name, edited["head"], references[name])
                check(name + ":parent_cache_retained", body["cache"] == base_body["cache"])
                check(name + ":edit_zero_solves", edited["stats"]["linear_solves"] == edited["stats"]["policy_evaluations"] == 0)
                edited_loaded = entered("loads", candidate.load_head, edited["head"])
                check(name + ":edited_load_zero_solves", dict(edited_loaded.stats)["linear_solves"] == 0)
                save(out / "edits" / (name + ".json"), edited["head"], raw=True)
            for name, expected in (("new_policy_required", "Bellman optimality"), ("expanded_envelope", "exceeds cached interior")):
                refusal("old_cache_refuses:" + name, expected, lambda: entered("edits", candidate.edit_head, baseline_text, copy.deepcopy(task_map[name])))
            for negative in protocol["cache_mutations"]:
                body = copy.deepcopy(base_body)
                field = negative["field"]
                if field == "H":
                    body["cache"]["H"][0] = ["329/400", "71/400"]
                elif field == "M":
                    body["cache"]["M"][0][1] = "1/2"
                elif field == "Z":
                    body["cache"]["Z"].reverse()
                elif field == "P":
                    body["cache"]["P"][0][0] = "1/100"
                elif field == "Q":
                    body["rows"][body["initial_row"]]["weights"][2] = "1/2"
                refusal("corrupt:" + field, negative["error"], lambda: entered("loads", candidate.load_head, canonical(body)))
            changed_law = copy.deepcopy(task_map["baseline"])
            changed_law["prior"] = "1/3"
            refusal("changed observation law", "fixed observation law", lambda: entered("edits", candidate.edit_head, baseline_text, changed_law))
            base = loaded_heads["baseline"]
            state = candidate.initial_state(base)
            refusal("cross-head state", "state identity", lambda: entered("forward", candidate.forward, loaded_heads["accepted_cost_edit"], state))
            refusal("wrong selected channel", "selected observation channel", lambda: entered("observe", candidate.observe, base, state, 0, 1))
            refusal("invalid sign", "observation", lambda: entered("observe", candidate.observe, base, state, 1, 0))
            refusal("bool channel", "channel", lambda: entered("observe", candidate.observe, base, state, True, 1))
            refusal("bool row", "state row", lambda: entered("forward", candidate.forward, base, dict(head_id=base.identity, row=True)))
            refusal("output byte admission", "head byte budget", lambda: entered("loads", candidate.load_head, baseline_text, {"head_bytes": 1}))
            refusal("saved row admission", "saved state budget", lambda: entered("loads", candidate.load_head, baseline_text, {"saved": 1}))
            check("all protected paths used no solver", counts["solver_forbidden_attempts"] == 0)
            check("baseline parent bytes retained", compiled["baseline"]["head"] == baseline_text)
        finally:
            candidate.solve = original_solver

        current = "input_and_resource_refusals"
        for negative in protocol["input_mutations"]:
            task = copy.deepcopy(task_map["baseline"])
            if negative["field"] == "extra":
                task["extra"] = 1
            elif negative["field"] == "steps":
                task["steps"][0] = negative["value"]
            else:
                task["costs"][0] = negative["value"]
            refusal(negative["name"], negative["error"], lambda: entered("compiles", candidate.compile_head, task))
        for negative in protocol["limit_mutations"]:
            refusal(negative["name"], negative["error"], lambda: entered("compiles", candidate.compile_head, task_map["baseline"], negative["limits"]))

        for name in protocol["cold_cases"]:
            current = "cold_restore:" + name
            loaded = loaded_heads[name]
            row_number = next(i for i, row in enumerate(references[name]["rows"]) if row["action"] >= loaded.actions)
            row = references[name]["rows"][row_number]
            state = entered("observe", candidate.observe, loaded, dict(head_id=loaded.identity, row=row_number), row["action"] - loaded.actions, -1)
            check(name + ":persist_noninitial_row", state["row"] != loaded.initial_row)
            packet = dict(head=compiled[name]["head"], state=state, parent_pid=os.getpid())
            packet_path, child_path = out / "cold" / (name + ".input.json"), out / "cold" / (name + ".result.json")
            save(packet_path, packet)
            command = [sys.executable, "-B", str(Path(__file__).resolve()), "--cold-child", str(packet_path.resolve()), "--cold-output", str(child_path.resolve())]
            counts["cold_processes_attempted"] += 1
            child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                     env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"}, cwd=ROOT)
            counts["cold_processes"] += 1
            save(out / "cold" / (name + ".started.json"), dict(pid=child.pid, parent_pid=os.getpid()))
            timed_out = False
            try:
                stdout, stderr = child.communicate(timeout=60)
            except subprocess.TimeoutExpired:
                timed_out = True
                child.kill()
                stdout, stderr = child.communicate()
            counts["cold_process_terminals"] += 1
            save(out / "cold" / (name + ".stdout.log"), stdout, raw=True)
            save(out / "cold" / (name + ".stderr.log"), stderr, raw=True)
            save(out / "cold" / (name + ".terminal.json"), dict(pid=child.pid, returncode=child.returncode, timed_out=timed_out))
            check(name + ":cold_exit", child.returncode == 0 and stderr == "" and not timed_out,
                  returncode=child.returncode, timed_out=timed_out)
            recovered = json.loads(child_path.read_text())
            expected_rows = [expected_forward(loaded.identity, i, row) for i, row in enumerate(references[name]["rows"])]
            check(name + ":cold_complete_rows", recovered["rows"] == expected_rows)
            check(name + ":cold_restored_state", recovered["restored"] == expected_rows[state["row"]] and recovered["state_unchanged"])
            check(name + ":cold_source_identity", recovered["source_sha256_before"] == recovered["source_sha256_after"] == before["integer_odds.py"])
            check(name + ":cold_zero_solves", recovered["solver_attempts"] == recovered["stats"]["linear_solves"] == 0)
            check(name + ":cold_process_separation", recovered["pid"] != os.getpid() and not recovered["oracle_imported"])
        result["status"] = "passed"
        result["summary"] = dict(successful_fresh_compiles=len(compiled), independent_references=len(references),
            policy_assignments=sum(r["policy_count"] for r in references.values()),
            independent_linear_systems=sum(r["linear_solves"] for r in references.values()),
            residual_equations=sum(r["stats"]["residual_equations"] for r in references.values()),
            saved_rows=sum(len(r["rows"]) for r in references.values()),
            saved_q_scalars=sum(len(row["weights"]) for r in references.values() for row in r["rows"]),
            candidate_successful_compile_stats={k: v["stats"] for k, v in compiled.items()})
    except Exception as exc:
        result.update(status="failed", failed_phase=current, error_type=type(exc).__name__, error=str(exc))
    finally:
        result["source_hashes_after"] = {name: digest(ROOT / name) for name in before}
        result["sources_unchanged"] = before == result["source_hashes_after"]
        result["wall_seconds"] = time.perf_counter() - start_wall
        result["parent_cpu_seconds"] = time.process_time() - start_cpu
        result["parent_cpu_excludes_cold_children"] = True
        result["automatic_retry"] = False
        result["all_blockers_closed"] = False
        if not result["sources_unchanged"]:
            result.update(status="failed", source_identity_failure=True)
        save(out / "RESULT.json", result)
        print(canonical(dict(status=result["status"], checks=len(checks), counts=counts, wall_seconds=result["wall_seconds"])))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--cold-child", type=Path)
    parser.add_argument("--cold-output", type=Path)
    arguments = parser.parse_args()
    if arguments.cold_child is not None:
        if arguments.cold_output is None or arguments.output_dir is not None:
            parser.error("cold child requires only cold output")
        cold_child(arguments.cold_child, arguments.cold_output)
    elif arguments.output_dir is not None and arguments.cold_output is None:
        sys.exit(qualify(arguments.output_dir))
    else:
        parser.error("specify a fresh output directory")
