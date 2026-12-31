"""One frozen finite-utility qualification: exact CPU weights and direct edits."""
from dataclasses import asdict
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback


def encode(value):
    if isinstance(value, Fraction):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, bytes):
        return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest(), "hex": value.hex()}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def canonical(value):
    return json.dumps(encode(value), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def import_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run(source, protocol_path, output):
    output.mkdir(parents=True, exist_ok=False)
    current = {"stage": "preflight"}
    counts, completed, reference, heads, states, traces = {}, [], {}, {}, {}, {}
    started = time.monotonic()
    stream = (output / "EVENTS.jsonl").open("xb")
    primary = None

    def emit(stage, payload):
        stream.write(canonical(dict(stage=stage, current=current, payload=payload)) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())

    def write(name, data):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())

    def check(condition, label):
        if not condition:
            raise AssertionError(label)

    try:
        protocol_bytes = protocol_path.read_bytes()
        protocol = json.loads(protocol_bytes)
        check(protocol["schema"] == "hepta.finite-utility-stopping-qualification.v1", "final protocol required")
        for name, expected in protocol["files"].items():
            raw = (source / name).read_bytes()
            check(dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) == expected, "source preflight " + name)
            write("source/" + name, raw)
        write("PROTOCOL.json", protocol_bytes)
        emit("import_intent", dict(candidate_imports=1, reference_module_imports=1, rejection_module_imports=1,
                                   tracked_candidate_entries_before_profile=0,
                                   import_work="candidate computes source/runtime metadata hashes"))
        field = import_file("finite_utility_candidate_frozen", source / "field.py")
        oracle = import_file("finite_utility_oracle_frozen", source / "oracle.py")
        negative = import_file("finite_utility_refusals_frozen", source / "rejections.py")
        tracked = {
            field.Task.__post_init__.__code__: "task", field.Profile.__post_init__.__code__: "profile",
            field.compile_head.__code__: "compile", field.Grid.__init__.__code__: "grid",
            field.solve.__code__: "solve", field.evaluate_policy.__code__: "policy_evaluate",
            field.document.__code__: "document", field.LoadedHead.__init__.__code__: "load",
            field.LoadedHead.forward.__code__: "forward", field.LoadedHead.observe.__code__: "observe",
            field.LoadedHead.genesis.__code__: "genesis", field.LoadedHead.restore.__code__: "restore",
            field.LoadedHead.save_state.__code__: "save_state", field.LoadedHead._check.__code__: "state_check",
            field.strict_json.__code__: "strict_json", oracle.solve_dense.__code__: "reference_solve",
            field.transform_objective.__code__: "transform",
        }

        def profile(frame, event, arg):
            label = tracked.get(frame.f_code)
            if label is None:
                return
            if event == "call":
                counts[label] = counts.get(label, 0) + 1
                emit("api_enter", dict(api=label, ordinal=counts[label]))
            elif event == "return" and label in ("solve", "policy_evaluate"):
                emit("solver_return", dict(api=label, actual=arg,
                    retained_history=frame.f_locals.get("history", []) if arg is None else []))
            elif event == "return" and label == "grid":
                grid = frame.f_locals.get("self")
                if grid is not None:
                    emit("grid_return", dict(q=getattr(grid, "q", {}), steps=getattr(grid, "steps", None),
                                             internal=getattr(grid, "internal", []), saved=getattr(grid, "saved", [])))

        sys.setprofile(profile)
        cases = protocol["cases"]
        by_name = {case["name"]: case for case in cases}
        for case in cases:
            name = case["name"]
            current = dict(stage="reference", case=name)
            if case.get("parent"):
                ref = oracle.reuse_affine(case, reference[case["parent"]], by_name[case["parent"]], emit)
            else:
                ref = oracle.enumerate_orbit(case, emit)
            reference[name] = ref
            write(name + "/REFERENCE.json", canonical(ref))
            current = dict(stage="construct", case=name)
            if case.get("parent"):
                parent = heads[case["parent"]]
                parent_bytes = parent.payload
                before = tuple(counts.get(k, 0) for k in ("solve", "policy_evaluate"))
                payload, trace = field.transform_objective(parent_bytes, Fraction(case["scale"]),
                                      tuple(Fraction(x) for x in case["offsets"]))
                write(name + "/HEAD.json", payload)
                write(name + "/TRANSFORM_TRACE.json", canonical(trace))
                emit("transform_return", dict(payload=payload, trace=trace))
                check(before == tuple(counts.get(k, 0) for k in ("solve", "policy_evaluate")),
                      "stored-weight transform must not solve policy")
                check(parent.payload == parent_bytes and trace["parent_head_sha256"] == parent.identity,
                      "parent bytes and transform lineage")
                check(trace["policy_evaluations"] == 0 and trace["complete_payload_admissions"] == 2,
                      "transform budget")
            else:
                task = field.Task(*(Fraction(case[k]) for k in ("b", "p", "c")),
                                  tuple(tuple(Fraction(x) for x in row) for row in case["u"]))
                payload, trace = field.compile_head(task, field.Profile())
                write(name + "/HEAD.json", payload)
                write(name + "/COMPILATION_TRACE.json", canonical(trace))
                emit("compile_return", dict(payload=payload, trace=trace))
                n = len(ref["indices"])
                check(trace["policy_evaluations"] <= n + 1 if n else trace["policy_evaluations"] == 0,
                      "N+1 exact evaluation bound")
                previous = set()
                for item in trace["policies"]:
                    chosen = {i for i, bit in enumerate(item["policy"]) if bit}
                    check(previous <= chosen, "monotone continue set")
                    previous = chosen
            raw = json.loads(payload)
            check(raw["task"]["terminal_utilities"] == case["u"]
                  and raw["task"]["prior_h0"] == case["b"]
                  and raw["task"]["observation_accuracy"] == case["p"]
                  and raw["task"]["observation_cost"] == case["c"], "complete prescribed objective")
            check(raw["continuation_envelope"] == case["envelope"], "prescribed exact envelope")
            traces[name] = trace
            current = dict(stage="load", case=name)
            before = counts.get("policy_evaluate", 0)
            head = field.LoadedHead(payload)
            emit("load_return", dict(identity=head.identity, payload=head.payload, weights=head.weights,
                                      beliefs=head.beliefs, actions=head.actions, children=head.children,
                                      initial_row=head.initial_row))
            check(counts.get("policy_evaluate", 0) == before, "loader must not solve policy")
            check(head.payload == payload and head.identity == hashlib.sha256(payload).hexdigest(), "actual stored payload")
            heads[name] = head
            if case.get("parent"):
                parent = heads[case["parent"]]
                check(head.identity != parent.identity and head.task_id != parent.task_id
                      and head.actions == parent.actions and head.children == parent.children,
                      "new objective identity with exact policy invariance")
            state = head.genesis()
            saved = head.save_state(state)
            restored = head.restore(saved)
            emit("state_roundtrip", dict(original=asdict(state), bytes=saved, restored=asdict(restored)))
            check(restored == state, "same-runtime persisted state identity")
            states[name] = state
            for row, expected in enumerate(ref["rows"]):
                current = dict(stage="forward", case=name, row=row)
                bound = field.State(head.identity, head.task_id, field.RUNTIME_ID, row)
                old_counts = tuple(counts.get(k, 0) for k in ("grid", "solve", "document"))
                actual = head.forward(bound)
                emit("forward_return", dict(actual=actual, expected=expected))
                check(actual["weights"] == expected["weights"] and actual["value"] == expected["value"]
                      and actual["action"] == expected["action"] and head.beliefs[row] == expected["belief_h0"]
                      and list(head.children[row]) == expected["children"], "full independent readout")
                check(actual["head_sha256"] == head.identity and actual["task_id"] == head.task_id
                      and actual["runtime_id"] == field.RUNTIME_ID and actual["row"] == row, "readout identity")
                check(old_counts == tuple(counts.get(k, 0) for k in ("grid", "solve", "document")), "forward consumes stored rows")
                for observation in (-1, 1):
                    current = dict(stage="observe", case=name, row=row, observation=observation)
                    try:
                        following = head.observe(bound, observation)
                    except ValueError as error:
                        emit("observe_rejected", dict(error=str(error), expected_action=expected["action"]))
                        check(expected["action"] != len(case["u"]), "unexpected observation refusal")
                    else:
                        emit("observe_return", dict(actual=asdict(following), expected_child=expected["children"][int(observation == 1)]))
                        check(expected["action"] == len(case["u"]) and following == field.State(head.identity, head.task_id,
                              field.RUNTIME_ID, expected["children"][int(observation == 1)]), "fixed stored child transition")
            completed.append(name)
            write(name + "/COMPLETE.json", canonical(dict(case=name, rows=len(ref["rows"]), head=head.identity)))
        current = dict(stage="positive_budget")
        for key, value in protocol["positive_api_calls"].items():
            check(counts.get(key, 0) == value, "positive API budget " + key)
        write("POSITIVE_COUNTS.json", canonical(counts))
        refusals = []
        fixtures = negative.callbacks(field, heads, states)
        check([name for name, _ in fixtures] == protocol["negative_names"], "frozen negative order")
        original_payloads = {name: head.payload for name, head in heads.items()}
        original_states = {name: asdict(state) for name, state in states.items()}
        for ordinal, (name, callback) in enumerate(fixtures, 1):
            current = dict(stage="negative", ordinal=ordinal, name=name)
            emit("negative_enter", dict(name=name))
            try:
                result = callback()
            except ValueError as error:
                record = dict(name=name, type=type(error).__name__, error=str(error))
                emit("negative_rejected", record)
                wanted = "BudgetExceeded" if name in protocol["budget_refusal_names"] else "ValueError"
                check(type(error).__name__ == wanted, "engineering refusal classification")
                refusals.append(record)
            else:
                unexpected = AssertionError("negative returned: " + name)
                try:
                    emit("negative_unexpected_return", dict(name=name, type=type(result).__name__))
                    description = repr(result)
                    emit("negative_unexpected_repr", dict(length=len(description), prefix=description[:8192]))
                except BaseException as retention_error:
                    unexpected.add_note("unexpected return retention also failed: " + repr(retention_error))
                raise unexpected
            check({name: head.payload for name, head in heads.items()} == original_payloads
                  and {name: asdict(state) for name, state in states.items()} == original_states,
                  "refusal changed complete immutable head/state")
        sys.setprofile(None)
        expected_counts = protocol["total_api_calls"]
        for key, value in expected_counts.items():
            check(counts.get(key, 0) == value, "exact entered API budget " + key)
        check(counts["policy_evaluate"] == sum(t["policy_evaluations"] for t in traces.values()) + 1,
              "retained partial one-evaluation budget refusal")
        check(sum(x["new_solves"] for x in reference.values()) == 60, "sixty distinct reference systems")
        check(sum(x.get("retained_policy_residual_checks", 0) for x in reference.values()) == 16,
              "sixteen retained policy residual checks; zero additional solves")
        check(len(completed) == 15 and len(refusals) == 41, "complete finite protocol")
        for name, expected in protocol["files"].items():
            raw = (source / name).read_bytes()
            check(dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) == expected, "source unchanged " + name)
        result = dict(status="passed", completed_cases=completed, api_calls=counts,
            original_source_files=protocol["files"], traces=traces,
            new_heads=15, direct_compilations=13, stored_weight_transforms=2, head_rows=44,
            stored_q_scalars=166, new_dense_reference_systems=60,
            retained_policy_residual_checks=16, old_systems_reexecuted=0,
            successful_forward=44, observation_attempts_over_all_stored_rows=88,
            explicit_negative_refusals=refusals, in_process_state_save_restore_pairs=15,
            actual_cold_processes=0, model_cost_contract_only=True,
            same_objective_improvement_claim=False, native_calls=0, core_vm_calls=0,
            gpu_calls=0, natural_samples=0, runtime_id=field.RUNTIME_ID,
            candidate_imports=1, reference_module_imports=1, rejection_module_imports=1,
            elapsed_seconds=time.monotonic()-started)
        write("RESULT.json", canonical(result))
        print(json.dumps(dict(status="passed", heads=15, transforms=2, systems=60, api_calls=counts)))
    except BaseException as error:
        primary = error
        sys.setprofile(None)
        failure = dict(status="failed", type=type(error).__name__, error=str(error), current=current,
                       api_calls=counts, completed_cases=completed, retained_traces=traces,
                       traceback=traceback.format_exc(), no_retry=True)
        try:
            write("FAILURE.json", canonical(failure))
        except BaseException as secondary:
            error.add_note("failure retention also failed: " + repr(secondary))
        raise
    finally:
        sys.setprofile(None)
        try:
            stream.close()
        except BaseException as cleanup:
            if primary is None:
                raise
            primary.add_note("event stream close also failed: " + repr(cleanup))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("qualify.py SOURCE PROTOCOL NEW_OUTPUT")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
