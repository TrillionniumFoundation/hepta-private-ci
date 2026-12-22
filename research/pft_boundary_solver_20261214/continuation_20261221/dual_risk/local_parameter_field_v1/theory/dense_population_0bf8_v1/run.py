"""One frozen dense G18 finite-population experiment; no fit or retry."""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import secrets
import sys
import time

ENTRY_WALL, ENTRY_CPU = time.monotonic(), time.process_time()
sys.dont_write_bytecode = True
for KEY in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[KEY] = "2"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["MALLOC_ARENA_MAX"] = "2"


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            result.update(block)
    return result.hexdigest()


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model-path", "corpus", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--candidate-dir", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--max-seconds", type=int, default=540)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    family, study = here.parent.parent, here.parent.parent.parent
    candidate_dir = family / "theory/real_dense_v1/run_v1"
    if args.max_seconds != 540 or args.output.resolve() != here / "run_v1":
        raise ValueError("only the frozen 540 second budget and new local run_v1 are accepted")
    if args.candidate_dir is not None and args.candidate_dir.resolve() != candidate_dir:
        raise ValueError("the archived real_dense_v1/run_v1 candidate is fixed")
    args.output.mkdir(parents=False, exist_ok=False)
    out, deadline = args.output, ENTRY_WALL + 540
    state = {"schema": "pft.dense-field.finite-corpus-iid.0bf8.v1", "completed": False,
             "registered_zero_hit_risk_gate_passed": False, "planned_draws": 5391,
             "completed_draws": 0, "support_hits": 0, "failure": None,
             "manifest_sha256": args.manifest_sha256, "finalization_errors": [],
             "candidate_fits": 0, "model_parameter_writes": 0, "automatic_retries": 0,
             "gradient_calls": 0, "replacement_draws": 0, "checks": {},
             "sampler_calls_started": 0, "sampler_calls_completed": 0}
    bound_paths, maps, pending, sampled_positions = {}, {}, {}, []
    runtime = snapshot = before_routes = field = timer = np = rows = None
    array_record = routing_snapshot = routing_summary = None
    field_before, positions, labels = {}, None, None
    profile, protocol, manifest = {}, {}, {}
    model_wall = model_cpu = 0.0
    output_budget, failure_reserve = 536870912, 2097152

    def error_record(exc):
        text = str(exc)
        for path, label in ((study, "<study>"), (args.model_path, "<model>"),
                            (args.corpus, "<corpus>"), (out, "<output>")):
            text = text.replace(str(path), label)
        return {"type": type(exc).__name__, "message": text}

    def bind(label, path, expected):
        if not path.is_file() or digest(path) != expected:
            raise ValueError("frozen file identity mismatch: " + label)
        bound_paths[label] = (path, expected)

    def verify_group(name, base, mapping):
        if not isinstance(mapping, dict) or not mapping:
            raise ValueError("nonempty manifest group required: " + name)
        for relative, expected in mapping.items():
            path = Path(relative)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("manifest path must remain relative")
            bind(name + "/" + relative, base / path, expected)

    def check_time():
        if time.monotonic() > deadline:
            raise TimeoutError("fixed observation deadline; retain original draws and prefix")

    def save_arrays(name, values, reserve=True):
        limit = output_budget - (failure_reserve if reserve else 0)
        used = sum(p.stat().st_size for p in out.iterdir() if p.is_file())
        if used + sum(v.nbytes for v in values.values()) + 16384 > limit:
            raise OSError("fixed output budget; preserve available prefix without retry")
        with (out / name).open("xb") as stream:
            np.savez(stream, **values)
            stream.flush()
            os.fsync(stream.fileno())

    def memory_identity():
        return {k: dict(array_record(getattr(field, k)), writeable=bool(getattr(field, k).flags.writeable))
                for k in ("centers", "radii2", "coefficients", "norms2")}

    try:
        write_new(out / "RUNNING.json", dict(state, run_policy="single fixed-n run; no retry"))
        manifest_path = here / "MANIFEST.json"
        bind("manifest", manifest_path, args.manifest_sha256)
        manifest = json.loads(manifest_path.read_text())
        verify_group("source", study, manifest["source_sha256"])
        verify_group("input", study, manifest["input_sha256"])
        verify_group("candidate", candidate_dir, manifest["candidate_sha256"])
        prefix = here.relative_to(study).as_posix()
        required = {prefix + "/" + n for n in ("run.py", "PROTOCOL.json", "DESIGN_ZH.md")}
        required.update({"fresh64/runtime.py", "fresh64/evidence.py", "fresh64/RUNTIME_PROFILE.json",
                         "local_parameter_field_v1/actual_v1/observations.py",
                         "local_parameter_field_v1/theory/dense_field_amplitude_v1/dense_field.py"})
        if not required.issubset(manifest["source_sha256"]):
            raise ValueError("manifest omitted an executed source or frozen protocol")
        protocol = json.loads((here / "PROTOCOL.json").read_text())
        if (protocol["sample_size"] != 5391 or protocol["global_bound"] != 18
                or protocol["context_tokens"] != 128 or protocol["replacement"] is not True
                or protocol["alpha"] != {"numerator": 1, "denominator": 20}
                or protocol["risk_budget"] != {"numerator": 1, "denominator": 100}):
            raise ValueError("registered statistical constants differ")
        spec = protocol["candidate"]
        bind("profile", study / "fresh64/RUNTIME_PROFILE.json", protocol["arithmetic_profile"]["sha256"])
        profile = json.loads((study / "fresh64/RUNTIME_PROFILE.json").read_text())
        if (platform.python_version() != profile["python"] or any(
                importlib.metadata.version(k) != v for k, v in profile["packages"].items())):
            raise ValueError("pinned Python or package version differs")
        for key, value in profile["environment_overrides"].items():
            os.environ[key] = value
        verify_group("model", args.model_path, profile["model_files"])
        amplitude = family / "theory/dense_field_amplitude_v1"
        bind("bound_manifest", amplitude / "SOURCE_MANIFEST.json", spec["amplitude_bound_manifest_sha256"])
        for item in json.loads((amplitude / "SOURCE_MANIFEST.json").read_text())["files"]:
            relative = Path(item["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("bound manifest path escapes")
            bind("bound_source/" + item["path"], amplitude / relative, item["sha256"])
        bind("bound_result", amplitude / "run_v1/RESULTS.json", spec["amplitude_bound_result_sha256"])
        bind("support_bank", family / "cloud_fit_v1/run_v1/FIELD.npz", spec["support_bank_sha256"])
        bind("dense_source", amplitude / "dense_field.py", spec["dense_field_source_sha256"])
        bind("candidate_array_file", candidate_dir / "CANDIDATES.npz", spec["candidate_npz_sha256"])
        bind("candidate_result", candidate_dir / "RESULTS.json", spec["candidate_result_sha256"])
        bound = json.loads((amplitude / "run_v1/RESULTS.json").read_text())
        fit = json.loads((candidate_dir / "RESULTS.json").read_text())
        if (bound["completed"] is not True or bound["all_exact_arithmetic_checks_passed"] is not True
                or bound["global_native_oscillation_integer_upper"] != 18
                or bound["candidate_key"] != "dense_mixed"
                or bound["source_manifest_sha256"] != spec["amplitude_bound_manifest_sha256"]
                or bound["source_before"] != bound["source_after"]
                or bound["input_before"] != bound["input_after"]
                or fit["complete"] is not True or fit["scientific_success"] is not False
                or fit["arms"]["dense_mixed"]["all_checks"] is not True):
            raise ValueError("reviewed G18 or archived candidate prerequisites fail")
        bind("head_bound", family / "theory/fitted_neighborhood_v1/HEAD_NORM_BOUNDS_V2.json",
             bound["input_before"]["head_bound"])
        sys.path[:0] = [str(amplitude), str(family / "actual_v1"), str(study / "fresh64")]
        import numpy as np
        from tokenizers import Tokenizer
        from evidence import array_record
        from dense_field import DenseLocalParameterField
        from observations import FieldTiming, routing_snapshot, routing_summary
        from runtime import load_model
        with np.load(candidate_dir / "CANDIDATES.npz", allow_pickle=False) as archive:
            coefficients = archive["dense_mixed"]
        if (coefficients.shape != (33, 50304) or coefficients.dtype != np.float64
                or not np.isfinite(coefficients).all()
                or array_record(coefficients)["sha256"] != spec["coefficient_array_sha256"]
                or bound["candidate_array_sha256"] != spec["coefficient_array_sha256"]):
            raise ValueError("fixed full-vocabulary F64 candidate differs")
        with np.load(family / "cloud_fit_v1/run_v1/FIELD.npz", allow_pickle=False) as archive:
            centers, radii2 = archive["centers"], archive["radii2"]
            if centers.shape != (33, 128) or centers.dtype != np.float32 or radii2.shape != (33,):
                raise ValueError("frozen geometry shape or dtype differs")
            field = DenseLocalParameterField(centers, radii2, coefficients)
        field_before, timer = memory_identity(), FieldTiming()
        corpus = protocol["corpus"]
        bind("corpus", args.corpus, corpus["sha256"])
        raw = args.corpus.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if len(raw) != corpus["bytes"] or blob != corpus["github_blob_sha"]:
            raise ValueError("corpus bytes or git blob identity differs")
        tokens = np.asarray(Tokenizer.from_file(str(args.model_path / "tokenizer.json")).encode(
            raw.decode("utf-8", errors="strict"), add_special_tokens=False).ids, dtype=np.int64)
        if tokens.ndim != 1 or len(tokens) <= 128 or np.any(tokens < 0) or np.any(tokens >= 50304):
            raise ValueError("finite corpus token domain differs")
        tokens.setflags(write=False)
        check_time()
        for _ in range(5391):
            state["sampler_calls_started"] += 1
            sampled_positions.append(128 + secrets.randbelow(len(tokens) - 128))
            state["sampler_calls_completed"] += 1
        positions = np.asarray(sampled_positions, dtype=np.int64)
        labels = tokens[positions].copy()
        write_new(out / "SAMPLES.json", {
            "schema": "pft.dense-field.iid5391.samples.v1", "positions": sampled_positions,
            "sample_size": 5391, "population_size": len(tokens) - 128,
            "first_eligible_label": 128, "last_eligible_label": len(tokens) - 1,
            "duplicates_retained": 5391 - len(set(sampled_positions)),
            "sampling_with_replacement": True, "prior_panel_exclusion": False,
            "support_conditioning": False, "corpus_sha256": corpus["sha256"],
            "tokens": array_record(tokens), "tokenizer_sha256": profile["model_files"]["tokenizer.json"],
            "manifest_sha256": args.manifest_sha256, "model_loaded_before_samples_durable": False})
        state["samples_durable"] = True
        save_arrays("POSITIONS_LABELS.npz", {"positions": positions, "labels": labels})
        for name, dtype, shape, fill in (
                ("HIDDEN", np.float32, (5391, 128), np.nan),
                ("ACTIVE", np.uint8, (5391, 33), 255),
                ("DISTANCES2", np.float64, (5391, 33), np.nan),
                ("GAIN", np.float64, (5391, 33), np.nan),
                ("GATES", np.float64, (5391, 33), np.nan)):
            maps[name] = np.lib.format.open_memmap(out / (name + ".npy"), mode="w+", dtype=dtype, shape=shape)
            maps[name][:] = fill
            maps[name].flush()
        rows = (out / "ROWS.jsonl").open("x", encoding="utf-8")
        check_time()
        runtime, snapshot, head = load_model(args.model_path, profile, deadline)
        before_routes = routing_snapshot(runtime)
        state["parent_state_before"] = runtime.state_digest()
        state["backbone_state_before"] = runtime.state_digest(exclude_head=True)
        state["head_before"] = array_record(head)
        state["software"] = {"python": platform.python_version(), "packages": profile["packages"],
            "torch_threads": runtime.torch.get_num_threads(), "interop_threads": runtime.torch.get_num_interop_threads(),
            "deterministic_algorithms": runtime.torch.are_deterministic_algorithms_enabled(),
            "device": str(runtime.model.embed_out.weight.device), "attention": "eager", "use_cache": False}
        if (state["software"]["torch_threads"] != 2 or state["software"]["interop_threads"] != 1
                or not state["software"]["deterministic_algorithms"] or state["software"]["device"] != "cpu"):
            raise ValueError("actual deterministic CPU arithmetic runtime differs")
        for draw, position in enumerate(sampled_positions):
            check_time()
            pending = {"draw": draw, "position": position, "stage": "before_observation", "arrays": {}}
            wall, cpu = time.monotonic(), time.process_time()
            try:
                hidden, old = runtime.observation(tokens[position - 128:position])
            finally:
                model_wall += time.monotonic() - wall
                model_cpu += time.process_time() - cpu
            pending["arrays"] = {"hidden": hidden, "parent_logits": old}
            pending["stage"] = "observation_returned"
            maps["HIDDEN"][draw] = hidden[0]
            new, info = timer.apply(field, hidden, old)
            pending["arrays"].update(candidate_logits=new, **{"field_" + k: v for k, v in info.items()})
            pending["stage"] = "field_returned"
            if (info["active"].shape != (1, 33) or info["active"].dtype != np.bool_
                    or any(info[k].shape != (1, 33) or not np.isfinite(info[k]).all()
                           for k in ("distances2", "gain", "gates"))):
                raise ValueError("returned routing shape/dtype/finiteness differs")
            cells = np.flatnonzero(info["active"][0])
            if len(cells) > 1:
                raise AssertionError("multiple active supports")
            hit = bool(len(cells))
            words_equal = bool(np.array_equal(new.view(np.uint32), old.view(np.uint32)))
            alias = new is old
            if not hit and (not alias or not words_equal):
                raise AssertionError("inactive row did not preserve exact parent alias and words")
            oscillation = loss_change = 0.0
            if hit:
                state["support_hits"] += 1
                delta = new.astype(np.float64) - old.astype(np.float64)
                oscillation = float(delta.max() - delta.min())
                save_arrays("HIT_%05d.npz" % draw, dict(pending["arrays"],
                    context=tokens[position - 128:position].copy(), target_label=labels[draw:draw + 1]))
                if not 0.0 <= oscillation <= 18.0:
                    raise AssertionError("observed dense oscillation exceeds frozen G18")
                losses = []
                for logits in (old, new):
                    vector = logits[0].astype(np.float64)
                    peak = float(vector.max())
                    losses.append(peak + math.log(float(np.exp(vector - peak).sum())) - float(vector[labels[draw]]))
                loss_change = losses[1] - losses[0]
            for name, key in (("ACTIVE", "active"), ("DISTANCES2", "distances2"), ("GAIN", "gain"), ("GATES", "gates")):
                maps[name][draw] = info[key][0]
            old_hash = hashlib.sha256(old.tobytes(order="C")).hexdigest()
            row = {"draw": draw, "label_position": position, "target_label": int(labels[draw]),
                   "support_hit": hit, "active_cells": cells.tolist(), "parent_alias_returned": alias,
                   "all_logit_words_equal": words_equal, "effective_logit_oscillation": oscillation,
                   "nll_change_f64_descriptive": loss_change,
                   "minimum_distance2_over_radius2": float((info["distances2"][0] / field.radii2).min()),
                   "hidden_sha256": hashlib.sha256(hidden.tobytes(order="C")).hexdigest(),
                   "parent_logits_sha256": old_hash,
                   "candidate_logits_sha256": old_hash if alias else hashlib.sha256(new.tobytes(order="C")).hexdigest(),
                   "active_sha256": hashlib.sha256(maps["ACTIVE"][draw].tobytes()).hexdigest(),
                   "gain_sha256": hashlib.sha256(maps["GAIN"][draw].tobytes()).hexdigest(),
                   "distance2_sha256": hashlib.sha256(maps["DISTANCES2"][draw].tobytes()).hexdigest()}
            encoded = json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)
            row["payload_sha256"] = hashlib.sha256(encoded.encode()).hexdigest()
            rows.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            rows.flush()
            state["completed_draws"] = draw + 1
            pending = {}
            if (draw + 1) % 128 == 0:
                for array in maps.values():
                    array.flush()
                os.fsync(rows.fileno())
                print(json.dumps({"completed_draws": draw + 1, "support_hits": state["support_hits"]}), flush=True)
        check_time()
        state["completed"] = state["completed_draws"] == 5391
    except Exception as exc:
        state["failure"] = error_record(exc)
    finally:
        def audit(name, operation):
            try:
                return operation()
            except Exception as exc:
                state["finalization_errors"].append(dict(error_record(exc), stage=name))
                return None

        if sampled_positions and not state.get("samples_durable", False):
            audit("partial_draws", lambda: write_new(out / "PARTIAL_SAMPLES.json", {
                "positions": sampled_positions, "sampler_calls_started": state["sampler_calls_started"],
                "sampler_calls_completed": state["sampler_calls_completed"],
                "new_draws_or_retry_allowed": False, "complete_sample_list": len(sampled_positions) == 5391}))
        if pending:
            returned = dict(pending.get("arrays", {}))
            if timer is not None:
                returned.update({"timer_" + k: v for k, v in timer.failure_arrays.items()})
            record = {k: v for k, v in pending.items() if k != "arrays"}
            record["returned_array_names"] = sorted(returned)
            record["unreturned_api_arrays"] = "unavailable; not reconstructed"
            if returned and np is not None:
                audit("failed_returned_arrays", lambda: save_arrays("FAILED_ATTEMPT.npz", returned, reserve=False))
            audit("failed_attempt_record", lambda: write_new(out / "FAILED_ATTEMPT.json", record))
        if rows is not None:
            audit("rows_flush", rows.flush)
            audit("rows_fsync", lambda: os.fsync(rows.fileno()))
            audit("rows_close", rows.close)
        for name, array in maps.items():
            audit("flush_" + name, array.flush)
            def sync_file(key=name):
                with (out / (key + ".npy")).open("rb") as stream:
                    os.fsync(stream.fileno())
            audit("fsync_" + name, sync_file)
        checks = state["checks"]
        checks["model_loaded_and_snapshotted"] = runtime is not None and snapshot is not None and before_routes is not None
        checks["parent_unchanged"] = checks["routes_and_gradients_unchanged"] = False
        if runtime is not None:
            state["model_counts"] = audit("model_counts", lambda: dict(runtime.counter)) or {}
            after = audit("parent_state", runtime.state_digest)
            state["parent_state_after"] = after
            checks["parent_unchanged"] = after is not None and after == state.get("parent_state_before")
            if before_routes is not None:
                audit("routes_before_save", lambda: write_new(out / "ROUTES_BEFORE.json", before_routes))
                route_after = audit("routing_snapshot", lambda: routing_snapshot(runtime))
                if route_after is not None:
                    audit("routes_after_save", lambda: write_new(out / "ROUTES_AFTER.json", route_after))
                    state["routing"] = audit("routing_summary", lambda: routing_summary(before_routes, route_after))
                    checks["routes_and_gradients_unchanged"] = bool(state["routing"] and state["routing"]["all_equal"])
        else:
            state["model_load_returned"] = False
            state["unreturned_model_internal_state"] = "unavailable after failed load; no invariance claim"
        checks["field_unchanged"] = False
        if field is not None and field_before:
            after = audit("field_identity", memory_identity)
            state["field_before"], state["field_after"] = field_before, after
            checks["field_unchanged"] = after is not None and after == field_before
        file_checks = {}
        state["frozen_files_before"] = {name: expected for name, (_, expected) in bound_paths.items()}
        state["frozen_files_after"] = {}
        for name, (path, expected) in bound_paths.items():
            observed = audit("file/" + name, lambda p=path: digest(p))
            state["frozen_files_after"][name] = observed
            file_checks[name] = observed is not None and observed == expected
        state["frozen_files_unchanged"] = file_checks
        checks["frozen_files_unchanged"] = bool(file_checks) and all(file_checks.values())
        counts = state.get("model_counts", {})
        checks["exact_model_counts"] = (
            all(counts.get(k) == 5391 for k in ("backbone_calls_started", "backbone_calls",
                "head_calls_started", "head_calls", "prompts_started", "prompts"))
            and counts.get("input_tokens_started") == counts.get("input_tokens") == 690048)
        checks["exact_field_counts"] = bool(timer is not None and
            timer.calls_started == timer.calls_completed == timer.rows_started == timer.rows_completed == 5391
            and timer.failed_calls == 0)
        checks["exact_sampling_counts"] = state["sampler_calls_started"] == state["sampler_calls_completed"] == 5391
        checks["exact_integer_design"] = 20 * 1799**5391 <= 1800**5391
        checks["previous_n_insufficient"] = 20 * 1799**5390 > 1800**5390
        checks["saved_rows_complete"] = False
        if np is not None and positions is not None and maps and (out / "ROWS.jsonl").exists():
            def verify_rows():
                if json.loads((out / "SAMPLES.json").read_text())["positions"] != sampled_positions:
                    raise AssertionError("persisted prospective sample order differs")
                with np.load(out / "POSITIONS_LABELS.npz", allow_pickle=False) as archive:
                    if set(archive.files) != {"positions", "labels"} or any(
                            archive[k].dtype != np.int64 or not np.array_equal(archive[k], v)
                            for k, v in (("positions", positions), ("labels", labels))):
                        raise AssertionError("persisted positions/labels differ")
                count = hits = 0
                with (out / "ROWS.jsonl").open() as stream:
                    for index, text in enumerate(stream):
                        row = json.loads(text)
                        saved_hash = row.pop("payload_sha256")
                        canonical = json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)
                        if (hashlib.sha256(canonical.encode()).hexdigest() != saved_hash
                                or row["draw"] != index or row["label_position"] != int(positions[index])
                                or row["target_label"] != int(labels[index])
                                or row["active_cells"] != np.flatnonzero(maps["ACTIVE"][index]).tolist()
                                or row["support_hit"] != bool(maps["ACTIVE"][index].any())):
                            raise AssertionError("persisted ordered row identity differs")
                        for name, key in (("HIDDEN", "hidden"), ("ACTIVE", "active"), ("GAIN", "gain"), ("DISTANCES2", "distance2")):
                            if hashlib.sha256(maps[name][index].tobytes()).hexdigest() != row[key + "_sha256"]:
                                raise AssertionError("persisted per-draw array hash differs")
                        count += 1
                        hits += int(row["support_hit"])
                return count == 5391 and hits == state["support_hits"] and all(
                    np.isfinite(array).all() for array in maps.values()) and bool((maps["ACTIVE"] <= 1).all())
            checks["saved_rows_complete"] = audit("saved_rows", verify_rows) is True
        state["model_cost"] = {"wall_seconds": model_wall, "cpu_seconds": model_cpu}
        state["field_cost"] = audit("field_cost", timer.record) if timer is not None else None
        state["wall_seconds"] = time.monotonic() - ENTRY_WALL
        state["cpu_seconds"] = time.process_time() - ENTRY_CPU
        state["maximum_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        state["resource_contract"] = {"observation_deadline_seconds": 540, "external_timeout_seconds": 600,
            "external_cpu_quota_percent": 200, "external_memory_max_bytes": 2147483648,
            "external_nice": 15, "output_budget_bytes": output_budget,
            "external_controls_verified_by_this_runner": False}
        artifacts = {}
        def inventory():
            for path in out.iterdir():
                if path.is_file():
                    artifacts[path.name] = {"bytes": path.stat().st_size, "sha256": digest(path)}
        audit("artifact_inventory", inventory)
        state["artifacts"] = artifacts
        checks["output_budget"] = sum(x["bytes"] for x in artifacts.values()) + 1048576 <= output_budget
        checks["finalization_complete"] = not state["finalization_errors"]
        passed = bool(state["completed"] and state["completed_draws"] == 5391
                      and state["failure"] is None and all(checks.values()) and state["support_hits"] == 0)
        state["registered_zero_hit_risk_gate_passed"] = passed
        state["delivery_acceptance_requires"] = "Matching COMPLETION.json, external exit 0, complete artifacts; this RESULTS flag alone is provisional."
        state["inference"] = {"gate_passed": passed, "conditional_confidence": "19/20",
            "support_probability_upper": "1/1800" if passed else None,
            "absolute_expected_nll_change_upper": "1/100" if passed else None,
            "scope": "Frozen finite Shakespeare token-position distribution; conditional arithmetic and IID assumptions.",
            "global_familywise_confidence_claim": False, "candidate_refit_or_promotion": False}
        audit("results_save", lambda: write_new(out / "RESULTS.json", state))
        if any(e["stage"] == "results_save" for e in state["finalization_errors"]):
            state["registered_zero_hit_risk_gate_passed"] = False
        receipt = {"schema": state["schema"], "completed": state["completed"],
                   "gate_passed": state["registered_zero_hit_risk_gate_passed"],
                   "completed_draws": state["completed_draws"], "support_hits": state["support_hits"],
                   "manifest_sha256": args.manifest_sha256, "finalization_errors": state["finalization_errors"]}
        receipt["results_sha256"] = audit("results_hash", lambda: digest(out / "RESULTS.json"))
        receipt["gate_passed"] = bool(receipt["gate_passed"] and not state["finalization_errors"])
        audit("completion_save", lambda: write_new(out / "COMPLETION.json", receipt))
        if state["finalization_errors"]:
            state["registered_zero_hit_risk_gate_passed"] = receipt["gate_passed"] = False
        print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    return 0 if state["registered_zero_hit_risk_gate_passed"] and not state["finalization_errors"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
