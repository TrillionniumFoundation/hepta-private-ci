"""Qualify proposed weights using retained HIA artifacts and a Boolean oracle.

This reuses artifacts only after the unchanged cold loader checks their complete
identities and their weights match the proposed model. No compilation is claimed.
"""
import argparse
import hashlib
import importlib
import importlib.util
import itertools
import json
from pathlib import Path
import platform
import sys
import time


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def run(args):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    source = Path(args.source).resolve(strict=True)
    oracle_path = Path(args.oracle).resolve(strict=True)
    protocol_path = Path(args.protocol).resolve(strict=True)
    lock = json.loads(protocol_path.read_bytes())
    paths = {"parent": Path(args.parent), "candidate": Path(args.candidate),
             "oracle": oracle_path, "qualifier": Path(__file__), "protocol": protocol_path}
    for arm, directory in (("parent", args.parent_native), ("candidate", args.candidate_native)):
        for name in ("build.json", "program.hepta", "program.so", "weights.json"):
            paths[arm + "/" + name] = Path(directory) / name
    for relative in lock["runtime_sources"]:
        paths[relative] = source / relative
    before = {name: digest(path.read_bytes()) for name, path in paths.items()}
    result = dict(schema="hepta.object-task.trace-repair.native-qualification.v2",
        status="rejected", input_sha256=before, newly_compiled_artifacts=0,
        reused_artifacts=2, gpu_used=False, application_runs=0, live_adoptions=0,
        python=sys.version, platform=platform.platform())
    started = time.perf_counter()
    try:
        if {k: v for k, v in before.items() if k != "protocol"} != lock["input_sha256"]:
            raise ValueError("qualification input bytes differ from frozen protocol")
        sys.path.insert(0, str(source))
        policy = importlib.import_module("tools.hcsn.program_cell_20261231.object_tasks.policy")
        native = importlib.import_module("tools.hcsn.program_cell_20261231.object_tasks.hia_integer")
        for module in (policy, native):
            if not Path(module.__file__).resolve().is_relative_to(source):
                raise ValueError("runtime module resolved outside frozen source")
        spec = importlib.util.spec_from_file_location("frozen_boolean_oracle", oracle_path)
        oracle = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(oracle)
        arms, owners = [], []
        for label, path, directory in (
                ("parent", args.parent, args.parent_native),
                ("candidate", args.candidate, args.candidate_native)):
            raw = Path(path).read_bytes()
            model = policy.Model.loads(raw)
            interpreted, _ = oracle.model(raw)
            kernel = native.NativeIntegerCell(directory)
            if kernel.weights != model.program:
                raise ValueError(label + " kernel differs from proposed weights")
            vectors = []
            for state in itertools.product((0, 1), repeat=4):
                for event in range(9):
                    actual = kernel.forward(model.program, state, event)
                    observed = (actual.state, actual.output, actual.guards, actual.active)
                    if observed != oracle.step(interpreted["program"], state, event):
                        raise AssertionError(label + " native/oracle mismatch")
                    vectors.append(dict(state=state, event=event, result=observed))
            invalid_states = (16, 17, 2**32, 2**64 - 1)
            invalid_events = (9, 10, 2**32, 2**64 - 1)
            invalids = list(itertools.product(invalid_states, range(9)))
            invalids += list(itertools.product(range(16), invalid_events))
            invalids += list(itertools.product(invalid_states, invalid_events))
            for state, event in invalids:
                if int(kernel.entry(state, event)) != native.INVALID:
                    raise AssertionError(label + " native ABI accepted invalid input")
            vector_raw = canonical(vectors)
            (output / (label.upper() + "_NATIVE_VECTORS.json")).write_bytes(vector_raw)
            arms.append(dict(arm=label, model_id=model.identity,
                program_id=model.program.identity, valid_native_calls=kernel.calls,
                raw_invalid_native_calls=len(invalids), output_mismatches=0,
                invalid_acceptances=0, vector_sha256=digest(vector_raw),
                artifact_sha256=kernel.receipt["artifact_sha256"],
                compiler_commit=kernel.receipt["compiler_commit"], cold_identity_checked=True))
            owners.append((model, kernel))
        for index in (0, 1):
            model = owners[index][0]
            other = owners[1 - index][1]
            calls = other.calls
            try:
                other.forward(model.program, (0, 0, 0, 0), 0)
            except ValueError:
                if other.calls != calls:
                    raise AssertionError("mismatched weights reached native entry")
            else:
                raise AssertionError("kernel accepted the other model")
        result.update(status="verified", arms=arms, rejected_cross_model_calls=2,
            total_valid_native_calls=sum(a["valid_native_calls"] for a in arms),
            total_raw_invalid_native_calls=sum(a["raw_invalid_native_calls"] for a in arms),
            native_profile=native.PROFILE, reference="independent Boolean conjunction interpreter")
    except Exception as error:
        result.update(error_type=type(error).__name__, error=str(error))
    result["after_sha256"] = {name: digest(path.read_bytes()) for name, path in paths.items()}
    if result["after_sha256"] != before:
        result.update(status="rejected", error="qualification inputs changed")
    result["elapsed_seconds"] = time.perf_counter() - started
    (output / "RESULT.json").write_bytes(canonical(result))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("source", "oracle", "protocol", "parent", "candidate", "parent-native",
                 "candidate-native", "output"):
        parser.add_argument("--" + name, required=True)
    raise SystemExit(run(parser.parse_args()))
