"""Two reused input rows, actual native actors and independently observed paths."""
from collections import Counter
import copy
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile

from qualification_common import (BUDGETS, IDS, PLAN, THREAD_ENV, bound_json, dump,
                                  identity, parser, require, verify)
from stage_receipts import verify_stage


def first_rows(path, np):
    values, headers = {}, {}
    with zipfile.ZipFile(path) as archive:
        require(sorted(archive.namelist()) == ["id.npy", "x.npy"], "Only input/id members are allowed")
        for name in ("id", "x"):
            with archive.open(name + ".npy") as stream:
                version = np.lib.format.read_magic(stream)
                require(version in ((1, 0), (2, 0)), "Unsupported NPY header version")
                reader = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
                shape, fortran, dtype = reader(stream)
                expected = (1078,) if name == "id" else (1078, 128)
                require(shape == expected and not fortran and not dtype.hasobject
                        and dtype.str in (("<i8",) if name == "id" else ("<f4", "<f8")), "Unexpected retained array format")
                count = 2 if name == "id" else 256
                raw = stream.read(count * dtype.itemsize)
                require(len(raw) == count * dtype.itemsize, "Incomplete two-row input prefix")
                values[name] = np.frombuffer(raw, dtype=dtype).copy().reshape((2,) if name == "id" else (2, 128))
                headers[name] = dict(stored_shape=list(shape), dtype=dtype.str, fortran=fortran,
                    decoded_rows=2, decoded_bytes=len(raw), prefix_sha256=hashlib.sha256(raw).hexdigest())
    require(values["id"].tolist() == [1059, 205], "Wrong retained qualification inputs")
    return values["x"].astype(np.float64), values["id"], headers


def catalog_gate(args):
    catalog = bound_json(args.catalog, args.catalog_sha256)
    require(catalog["schema"] == "hepta.quantized-native.path-catalog.v1" and catalog["plan"] == PLAN
            and catalog["source_freeze_sha256"] == args.freeze_sha256 and set(catalog["actors"]) == set(IDS),
            "Incomplete or differently frozen path catalog")
    root, selected, calls = args.catalog.resolve().parent, None, 0
    for actor_id in IDS:
        item = catalog["actors"][actor_id]
        require(set(item) == {"build", "integer"}, "Both completed predecessor stages required")
        observed = {}
        for phase in ("build", "integer"):
            terminal, inner, directory = verify_stage(root, item[phase])
            require(terminal["spec"]["phase"] == phase and terminal["spec"]["actor_id"] == actor_id
                    and terminal["identity_before"]["source_freeze_sha256"] == args.freeze_sha256
                    and inner["actor_id"] == actor_id
                    and inner["profile_sha256"] == identity(args.profiles / (actor_id + ".json"))["sha256"],
                    "Predecessor profile/stage/source binding differs")
            observed[phase] = (inner, directory)
        integer = observed["integer"][0]
        require(integer["calls_attempted"] == integer["calls_completed"] == integer["calls_verified"] == 228
                and integer["normal_calls"] == 198 and integer["refused_calls"] == 30
                and integer["end_identity_unchanged"] is True
                and integer["build_manifest_sha256"] == item["build"]["artifact_manifest_sha256"], "Real integer qualification differs")
        calls += integer["calls_verified"]
        if actor_id == args.actor_id:
            selected = (item, observed)
    terminal, fixture, _ = verify_stage(root, catalog["fixtures"])
    require(terminal["spec"]["phase"] == "fixtures" and terminal["spec"]["actor_id"] == "all"
            and terminal["identity_before"]["source_freeze_sha256"] == args.freeze_sha256
            and fixture["native_calls"] == 0 and calls == catalog["actual_integer_calls"] == 4104,
            "Earlier complete qualification is not available")
    return selected


def check_path(output, observed, draws, native_calls, sample_seed, np):
    route, trace = output["route"], output["trace"]
    require(route in ("", "T", "I", "TI", "IT") and len(trace) == (1 if not route else 2), "Missing decision or STOP")
    neural = [row for row in output["linear_calls"] if not row["layer"].startswith("actor_")]
    require(neural == observed.calls, "Reported neural calls differ from actual observations")
    inventory = Counter({"encoder.0": 1, "encoder.2": 1, "text_head": 1, "image_head": 1})
    for letter, prefix in (("T", "text_refiner"), ("I", "image_refiner")):
        if letter in route:
            inventory.update({prefix + ".0": 1, prefix + ".2": 1})
    require(Counter(v["layer"] for v in observed.calls) == inventory, "An unselected refiner was executed")
    used, spent, reconstructed = [False, False], 5792, ""
    for step in trace:
        require(spent + 576 <= output["budget"] and step["decision_reserve"] == 576, "Current decision liability cannot fit")
        menu = [True, not used[0] and spent + 576 + 3200 + (0 if used[1] else 576) <= output["budget"],
                not used[1] and spent + 576 + 4928 + (0 if used[0] else 576) <= output["budget"]]
        expected_r = ((output["budget"] if output["coordinate"] == "physical" else 18000) - spent) / 18000
        require(step["used_before"] == used and step["spent_before"] == spent and step["legal"] == menu
                and step["feature_remaining"] == expected_r and float.fromhex(step["features_hex"][92]) == expected_r,
                "Decision state, physical menu or coordinate differs")
        pair = step["native_linear_macs"], step["f64_linear_macs"]
        require(pair in ((288, 0), (288, 288), (0, 288)) and sum(pair) == step["actual_linear_macs"], "Uncharged control work")
        spent += sum(pair)
        action = step["action"]
        require(spent == step["spent_after"] and menu[action], "Control violated admitted responsibility")
        if action:
            used[action - 1] = True
            reconstructed += "TI"[action - 1]
            spent += (0, 3200, 4928)[action]
        else:
            require(step is trace[-1] and step["stop_payload_preserved"] is True
                    and output["token"] == step["token_before"]
                    and np.array_equal(output["image"], np.asarray(step["image_before"])), "STOP payload differs")
    require(reconstructed == route and output["forced_stop"] == all(used)
            and (all(used) or trace[-1]["action"] == 0), "Path did not complete")
    require(spent == output["spent"] == output["policy_macs"] == sum(v["macs"] for v in output["linear_calls"])
            <= output["budget"], "Independent integer budget ledger differs")
    require(len(native_calls) == sum(step["native_linear_macs"] // 288 for step in trace)
            and all(row["completed"] for row in native_calls), "Native call count differs from the policy ledger")
    require(len(draws) == len(output["samples"]) == 1 + int("T" in route), "Greedy policy consumed a categorical sample")
    replay = np.random.default_rng(sample_seed)
    require(replay.bit_generator.state == output["rng_before"], "Wrong initial RNG")
    for draw, saved in zip(draws, output["samples"]):
        token = int(replay.choice(10, p=np.asarray(draw["p"])))
        require(token == draw["selected"] == saved["selected"]
                and draw["p"][token] == saved["probability"], "Categorical law/order or selected probability differs")
    require(replay.bit_generator.state == output["rng_after"] and output["token"] == draws[-1]["selected"], "RNG had an unreported draw")
    image = 1.0 / (1.0 + np.exp(-observed.image_logits))
    require(np.array_equal(output["image"], image[0]), "Terminal image differs from actually observed refinements")


def observed_types(np, native_type, emit):
    class ObservedGenerator:
        def __init__(self, generator):
            self.generator, self.weights = generator, generator.weights
            self.quantized_checkpoint = generator.quantized_checkpoint
            self.calls, self.image_logits = [], None

        def linear(self, name, values):
            weight = self.weights[name + ".weight"]
            row = dict(layer=name, input_shape=list(values.shape), weight_shape=list(weight.shape),
                weight_layout="out_in", output_shape=None, macs=int(weight.size), arithmetic="F64", status="started")
            self.calls.append(row)
            emit(dict(event="observed_linear_start", call=dict(row)))
            result = self.generator.linear(name, values)
            require(result.dtype == np.float64 and np.isfinite(result).all(), "Observed generator arithmetic differs")
            row.update(output_shape=list(result.shape), status="completed")
            if name == "image_head":
                self.image_logits = result.copy()
            elif name == "image_refiner.2":
                self.image_logits = self.image_logits + result
            emit(dict(event="observed_linear_completed", call=dict(row)))
            return result

    class ObservedNative(native_type):
        def __init__(self, *args, **kwargs):
            self.observed = []
            super().__init__(*args, **kwargs)

        def __call__(self, payload):
            row = dict(input_sha256=hashlib.sha256(payload).hexdigest(), completed=False)
            self.observed.append(row)
            emit(dict(event="observed_native_start", call=dict(row)))
            answer = super().__call__(payload)
            row.update(completed=True, status=answer[0], output_hex=answer[1].hex())
            emit(dict(event="observed_native_completed", call=dict(row)))
            return answer

    class TrackedRNG(np.random.Generator):
        def __init__(self, seed):
            super().__init__(np.random.PCG64(seed))
            self.draws = []

        def choice(self, count, *, p):
            require(count == 10, "Unexpected token alphabet")
            token = super().choice(count, p=p)
            self.draws.append(dict(selected=int(token), p=np.asarray(p).tolist()))
            return token
    return ObservedGenerator, ObservedNative, TrackedRNG


def main():
    options = parser(__doc__)
    options.add_argument("--actor-id", choices=IDS, required=True)
    options.add_argument("--catalog", type=Path, required=True)
    options.add_argument("--catalog-sha256", required=True)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    start, code, native, current = time.monotonic(), 1, None, {}
    keys = ("requests", "admission_refusals", "actual_paths", "policy_linear_macs", "generator_linear_calls",
            "native_policy_calls", "policy_f64_macs", "strict_action_decisions", "ambiguous_f64_decisions",
            "outside_f64_decisions", "legacy_action_differences", "direct_f64_action_differences",
            "exact_real_action_differences", "diagnostic_f64_dot_macs", "diagnostic_integer_oracle_macs",
            "diagnostic_dyadic_products", "diagnostic_rng_replay_draws")
    record = dict(schema="hepta.quantized-native.paths.v1", actor_id=args.actor_id,
        profile_sha256=identity(args.profiles / (args.actor_id + ".json"))["sha256"],
        catalog_sha256=args.catalog_sha256, counts={name: 0 for name in keys}, targets_read=False,
        reused_input_ids=[1059, 205], deployment_latency_measurement=False, automatic_retry=False,
        counts_scope="checked calculations; request count follows durable row write; failed observations remain in originals")
    with (args.output / "events.jsonl").open("x", encoding="utf-8") as journal, (args.output / "records.jsonl").open("x", encoding="utf-8") as rows:
        def emit(row):
            journal.write(json.dumps(dict(request=current, **row), sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        try:
            record["identity_before"] = verify(args)
            selected, predecessors = catalog_gate(args)
            require(all(os.environ.get(k) == v for k, v in THREAD_ENV.items()), "Fixed thread environment required")
            import numpy as np
            from native_loader import NativeDot
            from quantized_path import PathAdmissionRefused, load_pair, rollout
            require(np.__version__ == "2.3.5", "Fixed NumPy required")
            record["numpy_version"], record["python_version"] = np.__version__, sys.version
            ObservedGenerator, ObservedNative, TrackedRNG = observed_types(np, NativeDot, emit)
            cold = time.perf_counter_ns()
            native = ObservedNative(predecessors["build"][1], selected["build"]["artifact_manifest_sha256"],
                mode="path_qualification", integer_report=predecessors["integer"][1] / "RESULT.json",
                integer_manifest_sha256=selected["integer"]["artifact_manifest_sha256"])
            seed = int(args.actor_id.split("_")[1])
            generator, controller, modules = load_pair(native, args.bundle / f"run/training/seed_{seed}/joint.npz")
            observed = ObservedGenerator(generator)
            record["load_pair_and_native_wall_ns"] = time.perf_counter_ns() - cold
            record["native_setup_wall_ns"] = native.setup_wall_ns
            record["generator_decode_scope"] = "every checkpoint NPZ array, including unused original actor layers; promoted to F64"
            record["loaded_arrays"] = {n: dict(shape=list(v.shape), dtype=str(v.dtype), bytes=int(v.nbytes), read_only=not v.flags.writeable)
                                      for n, v in generator.weights.items()}
            inputs, ids, record["input_headers"] = first_rows(args.prepared / "train_inputs.npz", np)
            record["request_attempted_count"], record["route_counts"] = 0, {}
            def serializable(value):
                if isinstance(value, np.ndarray):
                    return value.tolist()
                if isinstance(value, np.generic):
                    return value.item()
                if isinstance(value, dict):
                    return {k: serializable(v) for k, v in value.items()}
                if isinstance(value, (list, tuple)):
                    return [serializable(v) for v in value]
                return value
            for index, input_id in enumerate(ids):
                sample_seed = int(np.random.SeedSequence([20261220, seed, int(input_id)]).generate_state(1, dtype=np.uint64)[0])
                for coordinate in PLAN["coordinates"]:
                    for budget in BUDGETS:
                        record["request_attempted_count"] += 1
                        current = dict(index=record["request_attempted_count"], input_id=int(input_id),
                            seed=seed, sample_seed=sample_seed, coordinate=coordinate, budget=budget)
                        emit(dict(event="request_started"))
                        observed.calls, observed.image_logits, native.observed = [], None, []
                        rng = TrackedRNG(sample_seed)
                        before_rng = copy.deepcopy(rng.bit_generator.state)
                        require(before_rng == np.random.default_rng(sample_seed).bit_generator.state, "Tracked RNG changed the seed recipe")
                        generated_events = []
                        def sink(event):
                            generated_events.append(event["event"])
                            emit(event)
                        requested = time.perf_counter_ns()
                        try:
                            out = rollout(observed, inputs[index:index + 1], controller, modules, rng,
                                          budget=budget, coordinate=coordinate, event_sink=sink)
                        except PathAdmissionRefused as exc:
                            require(budget < 6368 and not observed.calls and not native.observed
                                    and not generated_events and not rng.draws and rng.bit_generator.state == before_rng,
                                    "Admission refused after doing request work")
                            saved = dict(request=current, refused=True, reason=str(exc), linear_calls=[],
                                         rng_before=before_rng, rng_after=copy.deepcopy(rng.bit_generator.state))
                            record["counts"]["admission_refusals"] += 1
                        else:
                            require(budget >= 6368, "Inadmissible request executed")
                            check_path(out, observed, rng.draws, native.observed, sample_seed, np)
                            trace, counts = out["trace"], record["counts"]
                            counts["actual_paths"] += 1
                            counts["policy_linear_macs"] += out["spent"]
                            counts["generator_linear_calls"] += len(observed.calls)
                            counts["native_policy_calls"] += len(native.observed)
                            counts["policy_f64_macs"] += sum(v["f64_linear_macs"] for v in trace)
                            counts["strict_action_decisions"] += sum(v["strict_action_condition_passed"] for v in trace)
                            counts["ambiguous_f64_decisions"] += sum(v["mode"] == "f64_ambiguous_margin" for v in trace)
                            counts["outside_f64_decisions"] += sum(v["mode"] == "direct_f64_outside_r_domain" for v in trace)
                            counts["legacy_action_differences"] += sum(not v["shadow"]["same_legacy_action"] for v in trace)
                            counts["direct_f64_action_differences"] += sum(v["action"] != v["shadow"]["direct_f64_logit_action"] for v in trace)
                            counts["exact_real_action_differences"] += sum(v["action"] != v["shadow"]["exact_real_action"] for v in trace)
                            for key, original in (("diagnostic_f64_dot_macs", "f64_dot_macs"),
                                    ("diagnostic_integer_oracle_macs", "integer_oracle_macs"),
                                    ("diagnostic_dyadic_products", "exact_dyadic_products")):
                                counts[key] += out["diagnostic_counts"][original]
                            counts["diagnostic_rng_replay_draws"] += len(rng.draws)
                            record["route_counts"][out["route"]] = record["route_counts"].get(out["route"], 0) + 1
                            saved = dict(request=current, refused=False, output=serializable(out),
                                image_f64_le_hex=out["image"].tobytes(order="C").hex(), observed_neural_calls=observed.calls,
                                observed_native_calls=native.observed, categorical_draws=rng.draws)
                        saved["request_including_independent_checks_ns"] = time.perf_counter_ns() - requested
                        rows.write(json.dumps(saved, sort_keys=True, allow_nan=False) + "\n")
                        rows.flush()
                        os.fsync(rows.fileno())
                        record["counts"]["requests"] += 1
                        emit(dict(event="request_completed", refused=saved["refused"]))
            require(record["request_attempted_count"] == record["counts"]["requests"] == 60
                    and record["counts"]["admission_refusals"] == 16 and record["counts"]["actual_paths"] == 44,
                    "Planned requests were not all completed")
            native.check_unchanged()
            catalog_gate(args)
            record["closed_catalog_unchanged"] = True
            code = 0
        except BaseException as exc:
            record["failure"] = traceback.format_exc()
            record["partial"] = getattr(exc, "partial", None)
            print(record["failure"], file=sys.stderr, flush=True)
            emit(dict(event="worker_failed", failure=record["failure"], partial=record["partial"]))
        try:
            record["identity_after"] = verify(args)
            require(record["identity_after"] == record["identity_before"], "Path worker identity changed")
        except BaseException:
            code = 1
            record["identity_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - start)
    dump(args.output / "RESULT.json", record)
    dump(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): identity(p)
         for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps(dict(passed=code == 0, exit_code=code, counts=record["counts"])), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
