"""One finite new-caller qualification; no external input or target arrays."""
import argparse
from collections import Counter
import copy
import ctypes as C
import gzip
import json
from pathlib import Path
import resource
import sys
import time
import traceback

from common import (CONFIGS, PARENT, PLAN, SEEDS, finish, frozen_generator, read_inputs,
                    read_plan, require, write_json)
sys.path.insert(0, str(PARENT))
import numpy as np
from single_path import rollout as old_rollout
from controller import Controller, liability_menu, reserve_for
from environment import snapshot
from fixtures import ABI_CASES, VECTOR_GROUPS, VECTOR_STATUSES, action_fixtures, exact_reference, menu_fixtures, vectors
from identity import verify
from native_loader import NativeActor, QualifiedProfile
from numeric import numpy_scores, strict_action
from path import run_path, semantic_record


def reference_path(generator, x, profile, seed_value, static_route):
    rng = np.random.Generator(np.random.PCG64(seed_value))
    original, captured = generator.features, []
    def observe(*args):
        answer = original(*args)
        captured.append(answer[0].astype("<f8", copy=False).tobytes().hex())
        return answer
    generator.features = observe
    try:
        result = old_rollout(generator, x, (profile.weight, profile.bias), "confidence",
                             rng, True, static_route)
    finally:
        generator.features = original
    result["image"] = result["image"].astype("<f8", copy=False).tobytes().hex()
    return result, copy.deepcopy(rng.bit_generator.state), captured


def component_checks(profile, native, emit, counts):
    groups, statuses = Counter(), Counter()
    for case in vectors(profile.scale):
        x = case["x"]
        status, scores, integers = exact_reference(x.tobytes(), profile)
        require(status == case["expected_status"], "Predeclared fixture status differs from independent reference")
        emit(dict(kind="vector_attempt", seed=profile.seed, name=case["name"], group=case["group"],
            features_hex=x.tobytes().hex(), expected_status=status, expected_scores=scores, expected_integers=integers))
        nstatus, nscores = numpy_scores(x, profile)
        hstatus, hscores = native.scores(x)
        emit(dict(kind="vector_return", seed=profile.seed, name=case["name"], numpy_status=nstatus,
            numpy_scores=nscores, native_status=hstatus, native_scores=hscores, owned=native.last_call))
        require((nstatus, nscores) == (hstatus, hscores) == (status, scores), "Independent exact/NumPy/HIA mismatch")
        if status == 0:
            actual = tuple(int(v) for v in np.rint(np.ldexp(x, profile.scale)).astype(np.int64))
            require(actual == integers, "Every NumPy RNE coordinate must equal independent Fraction")
            counts["native_component_macs"] += 288
            counts["numpy_component_macs"] += 288
        groups[case["group"]] += 1
        statuses[status] += 1
        counts["vector_cases"] += 1
        counts["fixed_component_native_calls"] += 1
    require(dict(groups) == VECTOR_GROUPS and dict(statuses) == VECTOR_STATUSES, "Complete finite vector inventory")
    for name, expected in ABI_CASES:
        buffers = [(C.c_ubyte * 1024)() for _ in range(2)]
        for buffer in buffers:
            C.memset(C.addressof(buffer), 165, 1024)
        x = np.zeros(96, dtype="<f8")
        x[16], x[92] = 1.0, .5
        C.memmove(C.addressof(buffers[0]), x.ctypes.data, 768)
        source, output = C.addressof(buffers[0]), C.addressof(buffers[1])
        source_len, output_len = 768, 24
        if name == "source_oversize": source_len = 769
        if name == "source_null": source = None
        if name == "output_null": output = None
        if name == "overlap": output = C.addressof(buffers[0]) + 32
        if name == "short_source": source_len = 760
        if name == "short_output": output_len = 16
        before = [bytes(value).hex() for value in buffers]
        emit(dict(kind="abi_attempt", seed=profile.seed, name=name, before_hex=before,
                  source_len=source_len, output_len=output_len, expected_u64=expected))
        returned = int(native.function(source, source_len, output, output_len))
        after = [bytes(value).hex() for value in buffers]
        emit(dict(kind="abi_return", seed=profile.seed, name=name, returned_u64=returned, after_hex=after))
        require(returned == expected and after == before, "New caller full-u64 or whole owned allocation mismatch")
        counts["abi_cases"] += 1
        counts["fixed_component_native_calls"] += 1
    for case in action_fixtures(profile):
        action, passed = strict_action(case["scores"], case["legal"], profile)
        emit(dict(kind="strict_logic", seed=profile.seed, fixture=case, action=action, strict=passed))
        require((action, passed) == (case["expected_action"], case["expected_strict"]), "Strict boundary fixture")
        counts["strict_cases"] += 1
    x = np.zeros(96, dtype="<f8")
    x[16], x[92] = 1.0, 1025.0
    budget = 5792 + 18000 * 1025
    compared = []
    for config in ("guarded_NumPy", "guarded_HIA_fused"):
        control = Controller(config, profile, native if config.endswith("fused") else None)
        emit(dict(kind="remaining_attempt", seed=profile.seed, config=config, features_hex=x.tobytes().hex(), budget=budget))
        result = control.choose(x, (False, False), 5792, budget)
        emit(dict(kind="remaining_return", seed=profile.seed, result=result))
        require(result["mode"] == "f64_remaining" and result["actual_actor_macs"] == 288
                and result["integer_dot_calls"] == 0 and result["f64_dot_calls"] == 1, "Actual finite-r fallback responsibility")
        compared.append(semantic_record(result))
        counts["remaining_decisions"] += 1
        counts["fixed_component_native_calls"] += result["implementation"]["native_calls"]
        counts["remaining_f64_macs"] += 288
    require(compared[0] == compared[1], "Full two-implementation remaining fallback parity")


class RouteProbe:
    """Qualification-only action override after a genuinely executed F64 actor dot."""
    def __init__(self, profile, route):
        self.inner = Controller("legacy_F64_softmax", profile)
        self.profile, self.config, self.reserve = profile, self.inner.config, self.inner.reserve
        self.actions, self.cursor = [{"T": 1, "I": 2}[v] for v in route], 0

    def choose(self, *args):
        record = self.inner.choose(*args)
        action = self.actions[self.cursor] if self.cursor < len(self.actions) else 0
        self.cursor += 1
        require(record["legal"][action], "Prespecified route fixture remains physically feasible")
        record["qualification_route_override"] = dict(original_action=record["action"], prescribed_action=action)
        record.update(action=action, mode="qualification_route_override")
        return record


def path_checks(plan, seed, qualified, native, data, emit, counts, coverage):
    profile = qualified.profile
    generator, decoded = frozen_generator(Path(plan["assets"]) / f"seed_{seed}_joint.npz")
    emit(dict(kind="checkpoint_decoded", seed=seed, arrays=decoded, scope="all joint.npz arrays, including unused old actor"))
    for config in CONFIGS:
        class Forbidden:
            def linear(self, *args):
                raise AssertionError("Inadmissible request reached a generator")
        controller = None if config == "static_T" else Controller(config, profile, native if config.endswith("fused") else None)
        minimum = 8992 if config == "static_T" else 5792 + reserve_for(config)
        try:
            run_path(Forbidden(), data["x"][:1], controller, config, seed, int(data["id"][0]), minimum - 1)
        except ValueError:
            counts["admission_refusals"] += 1
            emit(dict(kind="admission_refused", seed=seed, config=config, budget=minimum - 1,
                      generator_calls=0, native_calls=0))
        else:
            raise ValueError("Declared admission threshold was bypassed")
    for index, sample_id in enumerate(data["id"]):
        actual = {}
        for config in CONFIGS:
            controller = None if config == "static_T" else Controller(config, profile, native if config.endswith("fused") else None)
            emit(dict(kind="path_attempt", seed=seed, input_id=int(sample_id), config=config, scope="real_configuration"))
            record, image = run_path(generator, data["x"][index:index + 1], controller, config, seed, int(sample_id))
            emit(dict(kind="path_return", scope="real_configuration", record=record))
            require(image.astype("<f8", copy=False).tobytes().hex() == record["image_f64_le_hex"], "Returned image byte payload")
            actual[config] = record
            counts["real_paths"] += 1
            counts["real_path_macs"] += record["macs"]
            counts["real_path_native_calls"] += sum(v["implementation"]["native_calls"] for v in record["decisions"])
            coverage[config + "::" + record["route"]] += 1
            for decision in record["decisions"]:
                coverage[config + "::" + decision["mode"]] += 1
        require(semantic_record(actual["guarded_NumPy"]) == semantic_record(actual["guarded_HIA_fused"]),
                "Complete guarded path/RNG/payload/decision parity")
        for config in ("static_T", "legacy_F64_softmax"):
            record = actual[config]
            reference, rng_after, features = reference_path(generator, data["x"][index:index + 1], profile,
                int(record["random_seed"]), "T" if config == "static_T" else None)
            emit(dict(kind="old_reference", scope="real_configuration", seed=seed, input_id=int(sample_id),
                      config=config, result=reference, final_rng=rng_after, features_hex=features))
            require(record["token"] == reference["token"] and record["image_f64_le_hex"] == reference["image"]
                    and record["route"] == (reference["route"] or "STOP") and record["macs"] == reference["macs"]
                    and record["forced_stop"] == reference["forced_stop"] and record["final_rng"] == rng_after,
                    "New caller changed retained generator semantics in the new environment")
            if config != "static_T":
                require(features == [v["features_f64_le_hex"] for v in record["decisions"]]
                        and [v["action"] for v in reference["trace"]] == [v["action"] for v in record["decisions"]],
                        "Old actor feature/action order")
            counts["reference_paths"] += 1
            counts["reference_path_macs"] += reference["macs"]
        for route in ("", "T", "TI", "I", "IT"):
            emit(dict(kind="route_fixture_attempt", seed=seed, input_id=int(sample_id), route=route or "STOP"))
            record, _ = run_path(generator, data["x"][index:index + 1], RouteProbe(profile, route),
                                 "legacy_F64_softmax", seed, int(sample_id))
            reference, rng_after, _ = reference_path(generator, data["x"][index:index + 1], profile,
                                                    int(record["random_seed"]), route)
            emit(dict(kind="route_fixture_return", record=record, old_static=reference, final_rng=rng_after))
            require(record["route"] == (route or "STOP") == (reference["route"] or "STOP")
                    and record["token"] == reference["token"] and record["image_f64_le_hex"] == reference["image"]
                    and record["final_rng"] == rng_after
                    and record["macs"] == reference["macs"] + 288 * len(record["decisions"]),
                    "Selected-branch fixture payload/RNG and actual extra F64 actor costs")
            counts["route_override_paths"] += 1
            counts["route_override_path_macs"] += record["macs"]
            counts["reference_paths"] += 1
            counts["reference_path_macs"] += reference["macs"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "freeze-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    started, counts, coverage, code, qualified = time.monotonic(), Counter(), Counter(), 1, []
    record = dict(schema="hepta.raw96.wholepath.qualification.v1", source_freeze_sha256=args.freeze_sha256,
        automatic_retry=False, targets_read=False, external_inputs_read=False, model_training=False)
    write_json(output / "START.json", record)
    try:
        plan = read_plan(args.plan)
        record["identity_before"] = verify(plan, args.freeze_sha256, "qualification")
        record["environment_before"] = snapshot()
        data = read_inputs(Path(plan["assets"]) / "train_inputs.npz", first_two=True)
        with (output / "records.jsonl.gz").open("xb") as raw, gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0, compresslevel=1) as compressed:
            def emit(value):
                compressed.write((json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode())
                compressed.flush()
                raw.flush()
                counts["trace_rows"] += 1
            for case in menu_fixtures():
                try:
                    actual = liability_menu(case["used"], case["spent"], case["budget"], case["reserve"])
                except ValueError:
                    actual = None
                emit(dict(kind="menu", fixture=case, actual=actual))
                require(actual == case["expected"], "Independent liability menu formula")
                counts["menu_cases"] += 1
            for seed in SEEDS:
                q = QualifiedProfile(plan["audit_root"], plan["audit_terminal"], seed)
                qualified.append(q)
                native = NativeActor(q)
                component_checks(q.profile, native, emit, counts)
                path_checks(plan, seed, q, native, data, emit, counts, coverage)
        expected = dict(vector_cases=240, abi_cases=18, strict_cases=42, remaining_decisions=6,
            fixed_component_native_calls=261, native_component_macs=53568, numpy_component_macs=53568,
            remaining_f64_macs=1728, menu_cases=100, admission_refusals=15, real_paths=30,
            route_override_paths=30, reference_paths=42)
        require(all(counts[k] == v for k, v in expected.items())
                and sum(counts[k] for k in ("real_paths", "route_override_paths", "reference_paths")) == PLAN["qualification_total_paths"],
                "Full finite qualification inventory")
        code = 0
    except BaseException as error:
        record.update(failure=traceback.format_exc(), partial_path=getattr(error, "partial", None))
        print(record["failure"], file=sys.stderr, flush=True)
    try:
        record["identity_after"] = verify(plan, args.freeze_sha256, "qualification")
        record["environment_after"] = snapshot()
        require(record["identity_before"] == record["identity_after"], "Qualification source/environment/asset changed")
        for q in qualified: q.unchanged()
    except BaseException:
        code = 1
        record["postflight_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, counts=dict(counts), natural_coverage=dict(coverage),
                  elapsed_seconds=time.monotonic() - started, source_role="qualification",
                  observed_model_paths=sum(counts[k] for k in ("real_paths", "route_override_paths", "reference_paths")),
                  observed_total_native_calls=counts["fixed_component_native_calls"] + counts["real_path_native_calls"],
                  coverage_scope="Route override fixtures do not count as natural HIA policy visits")
    finish(output, record)
    print(json.dumps(dict(passed=code == 0, exit_code=code, counts=dict(counts))), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
