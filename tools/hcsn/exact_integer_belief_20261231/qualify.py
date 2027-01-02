"""Freeze and qualify the CPU integer reference on specified existing inputs."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import codec, oracle
from .model import ExactBank, RUNTIME_ID, RUNTIME_RECORD, canonical, sha
from .test_integer import fixture


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False)+"\n")


def sources():
    directory = Path(__file__).parent
    root = directory.parents[2]
    paths = list(directory.glob("*.py"))+[directory.parent/"numeric_belief_20261231/model.py"]
    return {str(path.relative_to(root)): sha(path.read_bytes()) for path in sorted(paths)}


def joint_digest(joint):
    return sha(canonical([str(value) for value in joint]))


def cold(output):
    protocol = json.loads((output/"PROTOCOL.json").read_text())
    if sources() != protocol["sources"] or RUNTIME_ID != protocol["cpu_runtime"]:
        raise ValueError("cold runtime/source identity differs from frozen protocol")
    results = {}
    for name, profile in protocol["profiles"].items():
        bank = ExactBank((output/(name+".npz")).read_bytes(), profile["limbs"], profile["max_steps"])
        state = bank.restore((output/(name+".state.json")).read_bytes())
        expected = json.loads((output/(name+".trace.json")).read_text())[-1]
        assert sha(state.payload) == expected["payload_sha256"]
        assert joint_digest(bank.joint(state)) == expected["fraction_joint_sha256"]
        results[name] = dict(model_id=bank.model_id, weights_id=bank.weights_id, config_id=bank.config_id,
            budget_id=bank.budget_id, runtime_id=bank.runtime_id, payload_sha256=sha(state.payload),
            cursor=bank.validate(state)[0], plus=str(bank.outputs(state)[0]), joint_sha256=joint_digest(bank.joint(state)))
    save(output/"COLD_RESULT.json", dict(schema="hepta.exact-integer-cold-result.v1", status="passed",
        process_id=os.getpid(), runtime_id=RUNTIME_ID, profiles=results, native_calls=0))
    print(json.dumps(dict(status="passed", profiles=len(results), native_calls=0)), flush=True)


def run(output):
    root = Path(__file__).resolve().parents[3]
    original = root/"evidence/numeric-bank-native-run01"
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    original_calls = (original/"NATIVE_CALLS.json").read_bytes()
    original_traces = (original/"TRACES.json").read_bytes()
    calls = json.loads(original_calls)
    old_rows = json.loads(original_traces)["dyadic_static_spike.npz"]
    assert len(old_rows) == 64
    observations = []
    for call, row in zip(calls[:64], old_rows):
        assert type(call["observation"]) is int and call["observation"] in (0, 1)
        assert call["after"]["sha256"] == sha(bytes.fromhex(row["state_hex"]))
        observations.append(2*call["observation"]-1)
    dense_weights = (original/"dyadic_static_spike.npz").read_bytes()
    assert sha(dense_weights) == "377d21750d76ea04e1ac6e82856f2210d4d58d8ae8d402005fd8d161df71d278"
    reversal_weights = fixture().dumps()
    (output/"dense64.npz").write_bytes(dense_weights)
    (output/"reversal.npz").write_bytes(reversal_weights)
    banks = dict(dense64=ExactBank(dense_weights, limbs=66, max_steps=64),
                 reversal=ExactBank(reversal_weights, limbs=50, max_steps=49))
    sequences = dict(dense64=observations, reversal=[1]*24+[-1]*25)
    pins = sources()
    protocol = dict(schema="hepta.exact-integer-cpu-qualification.v1", run_id=output.name,
        frozen_utc=datetime.now(timezone.utc).isoformat(), cpu_runtime=RUNTIME_ID, sources=pins,
        prior_scale="smallest common denominator of complete stored F32 prior; no update gcd",
        raw_abi="EIC1/EIS1; u32 limbs, no floor; exact rejection order 10/14/11/13/12",
        profiles={name: dict(model_id=bank.model_id, weights_sha256=bank.weights_id, config_id=bank.config_id,
            budget_id=bank.budget_id, limbs=bank.limbs, max_steps=bank.max_steps, observations=sequences[name],
            initial_payload_sha256=sha(bank.genesis)) for name, bank in banks.items()},
        original_native_calls_sha256=sha(original_calls), original_traces_sha256=sha(original_traces),
        expected_reversal_final_plus="1/4", planned_prefixes=113, planned_focused_tests=9,
        independent_oracle="normalized Fraction full original F32 T/E matrix; separate source",
        native_calls=0, scientific_samples=0, gradient_steps=0, optimizer_steps=0,
        production_adoption=False)
    save(output/"PROTOCOL.json", protocol)
    save(output/"RUNTIME.json", dict(runtime_id=RUNTIME_ID, record=json.loads(RUNTIME_RECORD)))
    (output/"ORIGINAL_NATIVE_CALLS.json").write_bytes(original_calls)
    process = subprocess.run([sys.executable, "-B", "-m", "unittest",
        "tools.hcsn.exact_integer_belief_20261231.test_integer", "-v"], cwd=root, text=True, capture_output=True)
    (output/"unit.stdout").write_text(process.stdout)
    (output/"unit.stderr").write_text(process.stderr)
    if process.returncode:
        raise RuntimeError("frozen integer unit qualification failed")
    reports = {}
    for name, bank in banks.items():
        save(output/(name+".admission.json"), json.loads(bank.admission_bytes))
        state, joint = bank.initial(), oracle.initial(bank.model)
        assert bank.joint(state) == joint
        trace, evidence_product, max_bits = [], F(1), 0
        for cursor, observation in enumerate(sequences[name]):
            before = bank.checkpoint(state)
            proposed, evidence = bank.step(observation, state)
            joint, expected_evidence = oracle.step(bank.model, joint, cursor, observation)
            assert bank.checkpoint(state) == before
            assert bank.joint(proposed) == joint and evidence == expected_evidence
            _, _, next_cursor, masses = codec.decode_payload(proposed.payload)
            assert next_cursor == cursor+1 and all(value > 0 for value in masses)
            bits = max(value.bit_length() for value in masses)
            max_bits = max(bits, max_bits)
            assert bits <= max(value.bit_length() for value in bank.initial_masses)+16+32*cursor
            evidence_product *= evidence
            assert evidence_product == F(sum(masses), sum(bank.initial_masses)*codec.D**(2*next_cursor-1))
            trace.append(dict(cursor=next_cursor, observation=observation, payload_hex=proposed.payload.hex(),
                payload_sha256=sha(proposed.payload), fraction_joint_sha256=joint_digest(joint),
                conditional_evidence=str(evidence), max_integer_bits=bits,
                plus=str(sum(joint[::2], F(0))), all_components_strictly_positive=True))
            state = proposed
        if name == "reversal":
            assert bank.outputs(state)[0] == F(1, 4)
        save(output/(name+".trace.json"), trace)
        (output/(name+".state.json")).write_bytes(bank.checkpoint(state))
        (output/(name+".config.bin")).write_bytes(bank.config)
        reports[name] = dict(prefixes=len(trace), components=2*bank.k, max_integer_bits=max_bits,
            model_id=bank.model_id, weights_sha256=bank.weights_id, config_id=bank.config_id,
            budget_id=bank.budget_id, final_payload_sha256=sha(state.payload),
            final_plus=str(bank.outputs(state)[0]), final_joint_sha256=joint_digest(bank.joint(state)),
            exact_joint_mismatches=0, exact_conditional_evidence_mismatches=0,
            initial_prior_scale=str(bank.initial_scale), positive_components_preserved=True)
    process = subprocess.run([sys.executable, "-B", "-m", "tools.hcsn.exact_integer_belief_20261231.qualify",
        "--cold", "--output", str(output)], cwd=root, text=True, capture_output=True, timeout=60)
    (output/"cold.stdout").write_text(process.stdout)
    (output/"cold.stderr").write_text(process.stderr)
    if process.returncode:
        raise RuntimeError("cold exact integer checkpoint qualification failed")
    assert sources() == pins
    assert sha((original/"NATIVE_CALLS.json").read_bytes()) == protocol["original_native_calls_sha256"]
    result = dict(schema="hepta.exact-integer-cpu-result.v1", status="passed", run_id=output.name,
        completed_utc=datetime.now(timezone.utc).isoformat(), profiles=reports,
        cpu_runtime=RUNTIME_ID, protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        exact_prefixes=sum(item["prefixes"] for item in reports.values()), focused_tests=9,
        cold_process_passed=True, native_calls=0, scientific_samples=0, gradient_steps=0, optimizer_steps=0,
        production_adoption=False, elapsed_seconds=time.monotonic()-started,
        scope="bounded CPU integer reference and historical input arithmetic; no new task quality or native qualification")
    save(output/"RESULT.json", result)
    save(output/"FROZEN.json", dict(sources=pins, cpu_runtime=RUNTIME_ID,
        files={path.name: dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
               for path in sorted(output.iterdir()) if path.is_file()}))
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cold", action="store_true")
    arguments = parser.parse_args()
    try:
        cold(arguments.output) if arguments.cold else run(arguments.output)
    except BaseException as error:
        if arguments.output.is_dir():
            save(arguments.output/("COLD_FAILURE.json" if arguments.cold else "FAILURE.json"),
                 dict(type=type(error).__name__, error=str(error)))
        raise
