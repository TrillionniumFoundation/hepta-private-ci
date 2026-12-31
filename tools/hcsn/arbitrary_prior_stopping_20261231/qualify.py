"""Single finite CPU qualification under a byte-pinned execution protocol."""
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


def run(source, protocol_path, legacy_path, output):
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
        check(protocol["schema"] == "hepta.arbitrary-prior-stopping-qualification.v1", "final protocol required")
        for name, expected in protocol["files"].items():
            raw = (source / name).read_bytes()
            check(dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) == expected, "source preflight " + name)
            write("source/" + name, raw)
        legacy_bytes = legacy_path.read_bytes()
        check(dict(bytes=len(legacy_bytes), sha256=hashlib.sha256(legacy_bytes).hexdigest()) == protocol["legacy_head"], "legacy original identity")
        write("PROTOCOL.json", protocol_bytes)
        write("LEGACY_HEAD.json", legacy_bytes)
        emit("import_intent", dict(candidate_imports=1, reference_module_imports=1, rejection_module_imports=1,
                                   tracked_candidate_entries_before_profile=0,
                                   import_work="candidate computes source/runtime metadata hashes"))
        field = import_file("arbitrary_prior_candidate_frozen", source / "field.py")
        oracle = import_file("arbitrary_prior_oracle_frozen", source / "oracle.py")
        negative = import_file("arbitrary_prior_refusals_frozen", source / "rejections.py")
        tracked = {
            field.Task.__post_init__.__code__: "task", field.Profile.__post_init__.__code__: "profile",
            field.compile_head.__code__: "compile", field.Grid.__init__.__code__: "grid",
            field.solve.__code__: "solve", field.evaluate_policy.__code__: "policy_evaluate",
            field.document.__code__: "document", field.LoadedHead.__init__.__code__: "load",
            field.LoadedHead.forward.__code__: "forward", field.LoadedHead.observe.__code__: "observe",
            field.LoadedHead.genesis.__code__: "genesis", field.LoadedHead.restore.__code__: "restore",
            field.LoadedHead.save_state.__code__: "save_state", field.LoadedHead._check.__code__: "state_check",
            field.strict_json.__code__: "strict_json", oracle.solve_dense.__code__: "reference_solve",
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
        for case in cases:
            name = case["name"]
            current = dict(stage="reference", case=name)
            if case.get("reference_reuse"):
                ref = oracle.reuse_shifted(case, reference["half"], cases[0], emit)
            else:
                ref = oracle.enumerate_orbit(case, emit)
            reference[name] = ref
            write(name + "/REFERENCE.json", canonical(ref))
            current = dict(stage="compile", case=name)
            task = field.Task(*(Fraction(case[k]) for k in ("b", "p", "c")))
            payload, trace = field.compile_head(task, field.Profile())
            write(name + "/HEAD.json", payload)
            write(name + "/COMPILATION_TRACE.json", canonical(trace))
            emit("compile_return", dict(payload=payload, trace=trace))
            n = len(ref["indices"])
            check(trace["policy_evaluations"] <= n + 1 if n else trace["policy_evaluations"] == 0, "N+1 evaluation bound")
            previous = set()
            for item in trace["policies"]:
                chosen = {i for i, bit in enumerate(item["policy"]) if bit}
                check(previous <= chosen, "monotone continue set")
                previous = chosen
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
                        check(expected["action"] != 2, "unexpected observation refusal")
                    else:
                        emit("observe_return", dict(actual=asdict(following), expected_child=expected["children"][int(observation == 1)]))
                        check(expected["action"] == 2 and following == field.State(head.identity, head.task_id,
                              field.RUNTIME_ID, expected["children"][int(observation == 1)]), "fixed stored child transition")
            completed.append(name)
            write(name + "/COMPLETE.json", canonical(dict(case=name, rows=len(ref["rows"]), head=head.identity)))
        current = dict(stage="retained_half_prior_comparison")
        legacy = json.loads(legacy_bytes)
        half = heads["half"]
        old_rows = []
        for i, pair in enumerate(legacy["initial_domain"]["beliefs"]):
            q = Fraction(*pair)
            if q not in half.beliefs:
                continue
            row = half.beliefs.index(q)
            actual = dict(belief=q, action=half.actions[row], value=max(half.weights[row]))
            expected = dict(belief=q, action=legacy["actions"][i],
                            value=Fraction(legacy["value"]["numerators"][i], legacy["value"]["denominator"]))
            emit("retained_legacy_row", dict(actual=actual, expected=expected))
            check(actual == expected, "old stored half-prior overlap")
            old_rows.append(dict(actual=actual, expected=expected))
        check(len(old_rows) == 7, "seven exact old stored rows")
        write("RETAINED_LEGACY_COMPARISON.json", canonical(old_rows))
        refusals = []
        fixtures = negative.callbacks(field, half, states["half"])
        check([name for name, _ in fixtures] == protocol["negative_names"], "frozen negative order")
        original_payload, original_state = half.payload, asdict(states["half"])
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
            check(half.payload == original_payload and asdict(states["half"]) == original_state,
                  "refusal changed complete immutable head/state")
        current = dict(stage="parser_positive")
        nested = 0
        for i in range(32):
            nested = [nested] if i % 2 == 0 else {"x": nested}
        parser_inputs = [b"[" * 32 + b"0" + b"]" * 32,
                         b'{"x":' * 32 + b"0" + b"}" * 32,
                         canonical(nested), canonical(["[]{}" * 5000]),
                         canonical(["\\" * n + '"' + "\\" * n for n in range(6)]),
                         b"9999999999"]
        for ordinal, raw in enumerate(parser_inputs, 1):
            current = dict(stage="parser_positive", ordinal=ordinal)
            emit("parser_enter", dict(payload=raw))
            actual = field.strict_json(raw)
            emit("parser_return", dict(actual=actual))
            check(canonical(actual) == raw, "canonical positive parser return")
        sys.setprofile(None)
        expected_counts = protocol["expected_api_calls"]
        for key, value in expected_counts.items():
            check(counts.get(key, 0) == value, "exact entered API budget " + key)
        check(counts["policy_evaluate"] == sum(t["policy_evaluations"] for t in traces.values()) + 1,
              "retained partial one-evaluation budget refusal")
        check(sum(x["new_solves"] for x in reference.values()) == 448, "distinct reference systems")
        check(len(completed) == 13 and len(refusals) == 59, "complete finite protocol")
        for name, expected in protocol["files"].items():
            raw = (source / name).read_bytes()
            check(dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) == expected, "source unchanged " + name)
        result = dict(status="passed", completed_cases=completed, api_calls=counts, original_source_files=protocol["files"],
            new_heads=13, same_payload_loads=13, head_rows=70, new_dense_reference_systems=448,
            retained_reference_systems_reused=128, legacy_stored_rows_checked=7, original_legacy_systems_reexecuted=0,
            successful_forward=70, observation_attempts_over_all_stored_rows=140, explicit_negative_refusals=refusals,
            parser_positive_cases=6, in_process_state_save_restore_pairs=13, actual_cold_processes=0,
            model_cost_contract_only=True, native_calls=0, core_vm_calls=0, gpu_calls=0, natural_samples=0,
            runtime_id=field.RUNTIME_ID, candidate_imports=1, reference_module_imports=1,
            rejection_module_imports=1, unprofiled_setup_json_loads=1, elapsed_seconds=time.monotonic()-started)
        write("RESULT.json", canonical(result))
        print(json.dumps(dict(status="passed", cases=13, systems=448, api_calls=counts)))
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
    if len(sys.argv) != 5:
        raise SystemExit("qualify.py SOURCE PROTOCOL LEGACY_HEAD NEW_OUTPUT")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
