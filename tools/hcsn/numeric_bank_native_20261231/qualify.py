"""Frozen finite qualification of complete F32 admission, with new native calls."""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np

from ..numeric_belief_20261231.model import Belief
from ..regime_belief_native_20261231.binding import BoundRegime
from ..regime_belief_native_20261231.native_regime import NativeRegime
from .binding import BoundNumericBank, NativeBankState, Q30, decode_state, digest, runtime_identity
from .reference import reference_step

FROZEN_SHA = "377d21750d76ea04e1ac6e82856f2210d4d58d8ae8d402005fd8d161df71d278"
MODEL_ID = "ecd42dad76d0127df1bbaf4de5ffc53c93fde481a3dc71e5b6ddcf20a0c6605a"
WORDS_SHA = "3daf9dbfc9619ded705926d274b54887919a0395dd453db27c931e5780a37650"
HEPTA_HEAD = "4959d90065628ef211531e7272e74d4f980d11b3"
MAIN_NAME = "dyadic_static_spike.npz"


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def retain_build(work, output):
    output.mkdir()
    for path in work.iterdir():
        if path.is_file() and path.suffix in (".json", ".hepta", ".so"):
            shutil.copyfile(path, output/path.name)


def previous_qualification_manifest(root):
    old_source = root/"tools/hcsn/regime_belief_native_20261231"
    old_evidence = root/"evidence/regime-native-run01"
    paths = [p for p in old_source.iterdir() if p.suffix in (".py", ".hepta")]
    paths.extend(p for p in old_evidence.rglob("*") if p.is_file())
    return {str(p.relative_to(root)): digest(p.read_bytes()) for p in sorted(paths)}


def retained_buffers(native):
    payloads, references = {}, 0
    for call in native.calls:
        for item in call["native_receipt"]["buffers"]:
            raw = native.service.store.get(item["artifact"])[0]
            if digest(raw) != item["sha256"] or len(raw) != item["byte_length"]:
                raise RuntimeError("actual returned buffer identity mismatch")
            payloads[item["sha256"]] = raw.hex()
            references += 1
    return dict(schema="hepta.actual-native-returned-buffers.v1",
                owned_calls=len(native.calls), references=references, payloads=payloads)


def weight_fixtures(raw):
    model = Belief.loads(raw)
    prior = np.arange(1, 129, dtype="<f4").reshape(64, 2)
    variant = Belief(prior, model.transition, model.emission, model.readout, parent=model.identity)
    return {MAIN_NAME: raw, "asymmetric_prior_fixture.npz": variant.dumps()}


def reject_before_invocation(native, bindings, final, output, root):
    target = bindings[MAIN_NAME]
    old_directory = root/"evidence/regime-native-run01"
    old_runtime = json.loads((old_directory/"RUNTIME.json").read_text())["runtime_id"]
    old = BoundRegime((old_directory/"regime_rho_1_128.npz").read_bytes(), old_runtime)
    old_state = old.restore((old_directory/"regime_rho_1_128.npz.state.json").read_bytes())
    state = final[MAIN_NAME]
    altered_archive_model = Belief(target.model.prior, target.model.transition, target.model.emission,
                                  target.model.readout, parent=None)
    altered_archive = BoundNumericBank(altered_archive_model.dumps(), target.runtime_id)
    wrong_runtime = BoundNumericBank(target.weights, "0"*64)
    tests = (
        ("prior-edit-rejects-old-state", lambda: bindings["asymmetric_prior_fixture.npz"].restore(target.checkpoint(state))),
        ("same-weights-new-archive-rejects-old-state", lambda: altered_archive.restore(target.checkpoint(state))),
        ("old-regime-state-codec-rejected", lambda: target.step(native, 1, old_state)),
        ("old-config-id-rejected", lambda: target.step(native, 1, replace(state, config_id=old.config_id))),
        ("old-runtime-id-rejected", lambda: target.step(native, 1, replace(state, runtime_id=old_runtime))),
        ("declared-runtime-not-execution-authority", lambda: wrong_runtime.step(native, 1, wrong_runtime.initial())),
    )
    rejections, before = [], len(native.calls)
    for label, action in tests:
        try:
            action()
        except ValueError as error:
            rejections.append(dict(label=label, error=str(error)))
        else:
            raise AssertionError("stale or mismatched identity was admitted: "+label)
    if len(native.calls) != before:
        raise AssertionError("stale identity reached the native kernel")
    save(output/"REJECTED_ARCHIVE_IDENTITIES.json", dict(
        same_numeric_model=altered_archive.model_id, changed_archive_sha256=altered_archive.weights_id,
        original_archive_sha256=target.weights_id, prior_fixture_model=bindings["asymmetric_prior_fixture.npz"].model_id,
        old_regime_runtime=old_runtime, old_regime_model=old.model_id,
        old_checkpoint_sha256=digest((old_directory/"regime_rho_1_128.npz.state.json").read_bytes())))
    return rejections


def qualify(hepta_root, weights_path, output, work):
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    work.mkdir(parents=True, exist_ok=False)
    raw = weights_path.read_bytes()
    if digest(raw) != FROZEN_SHA:
        raise ValueError("exact frozen dense candidate archive required")
    head = subprocess.check_output(["git", "-C", str(hepta_root), "rev-parse", "HEAD"], text=True).strip()
    if head != HEPTA_HEAD:
        raise ValueError("declared current HIA source pin changed")
    here = Path(__file__).parent
    root = here.parents[2]
    sources = {p.name: digest(p.read_bytes()) for p in here.iterdir() if p.suffix == ".py"}
    previous = previous_qualification_manifest(root)
    kernel_key = "tools/hcsn/regime_belief_native_20261231/regime_q30.hepta"
    if previous[kernel_key] != "2fc92207795454483acd47a00f98c1c401515359ba74adb6d7116136a26e1ec5":
        raise ValueError("previous qualified raw HIA source changed")
    fixtures = weight_fixtures(raw)
    pattern = (1,)*8+(1, -1)*4+(-1,)*8+(-1, 1)*4
    observations = {MAIN_NAME: pattern*2,
                    "asymmetric_prior_fixture.npz": (1, -1, -1, 1, 1, -1, 1, 1, -1, -1, -1, 1, -1, 1, 1, -1)}
    profiles = {}
    for name, payload in fixtures.items():
        (output/name).write_bytes(payload)
        bound = BoundNumericBank(payload, "0"*64)
        profiles[name] = dict(npz_sha256=digest(payload), model_id=bound.model_id,
            raw_f32_sha256=bound.raw_f32_sha256, observations=observations[name],
            config_hex=bound.config.hex(), genesis_hex=bound.genesis.hex(), admission=bound.admission)
    if profiles[MAIN_NAME]["model_id"] != MODEL_ID or profiles[MAIN_NAME]["raw_f32_sha256"] != WORDS_SHA:
        raise ValueError("complete frozen model/word identity mismatch")
    protocol = dict(schema="hepta.numeric-bank-native-qualification.v1", sources=sources,
        frozen_utc=datetime.now(timezone.utc).isoformat(), profiles=profiles,
        component_abs_error_gate=2e-6, l1_error_gate=3e-5, readout_abs_error_gate=1e-5,
        planned_forward_calls=sum(map(len, observations.values())), planned_cold_calls=1,
        scientific_task_samples=0, previous_native_calls_inherited=0, hepta_head=head,
        compiler_route="local Python-hosted HIAAgentService to actual native x86_64",
        scope="complete F32 admission and finite zero-redraw Q30 qualification; no full-model native claim",
        previous_qualification_manifest=previous, production_adoption=False, gpu_training=False)
    save(output/"PROTOCOL.json", protocol)
    unit = subprocess.run([sys.executable, "-B", "-m", "unittest",
        "tools.hcsn.numeric_bank_native_20261231.test_binding", "-v"], cwd=root, text=True, capture_output=True)
    (output/"unit.stdout").write_text(unit.stdout)
    (output/"unit.stderr").write_text(unit.stderr)
    if unit.returncode:
        raise RuntimeError("frozen admission unit gates failed")
    traces, final, bindings = {}, {}, {}
    with NativeRegime(hepta_root, work/"main") as native:
        runtime_id, runtime_record = runtime_identity(native)
        save(output/"RUNTIME.json", dict(runtime_id=runtime_id, record=runtime_record))
        try:
            for name, payload in fixtures.items():
                bound = BoundNumericBank(payload, runtime_id)
                bindings[name] = bound
                state, float_state, rows = bound.initial(), bound.model.initial(), []
                traces[name] = rows
                for observation in observations[name]:
                    status, expected = reference_step(bound.config, state.payload, (observation+1)//2)
                    state, _ = bound.step(native, observation, state)
                    if status or state.payload != expected:
                        raise AssertionError("native/exact-rational integer mismatch")
                    float_state, _ = bound.model.step(observation, float_state)
                    decoded = decode_state(state.payload)
                    words = [value for pair in zip(decoded["a"], decoded["b"]) for value in pair]
                    errors = [abs(value/Q30-float_mass) for value, float_mass in zip(words, float_state.joint.ravel())]
                    values = [sum(decoded["a"])/Q30, sum(decoded["b"])/Q30]
                    expected_values = bound.model.outputs(float_state).tolist()
                    readout_error = max(abs(a-b) for a, b in zip(values, expected_values))
                    deficit = Q30-sum(words)
                    row = dict(cursor=decoded["cursor"], observation=observation, state_hex=state.payload.hex(),
                        max_f64_abs_error=max(errors), f64_l1_error=math.fsum(errors), mass_deficit_units=deficit,
                        raw_readout=values, f64_readout=expected_values, readout_max_abs_error=readout_error,
                        f64_joint=float_state.joint.ravel().tolist(),
                        sign_equal=(values[0] > values[1]) == (expected_values[0] > expected_values[1]))
                    rows.append(row)
                    if (not 0 <= deficit < 2*bound.k or max(errors) > protocol["component_abs_error_gate"]
                            or math.fsum(errors) > protocol["l1_error_gate"]
                            or readout_error > protocol["readout_abs_error_gate"]):
                        raise AssertionError("predeclared finite numerical gate failed")
                final[name] = state
                (output/(name+".state.json")).write_bytes(bound.checkpoint(state))
            rejections = reject_before_invocation(native, bindings, final, output, root)
            build, calls = native.receipt, list(native.calls)
            buffers = retained_buffers(native)
        except BaseException:
            save(output/"FAILED_NATIVE_CALLS.json", native.calls)
            save(output/"FAILED_TRACES.json", traces)
            save(output/"FAILED_BUFFER_PAYLOADS.json", retained_buffers(native))
            raise
    retain_build(work/"main", output/"native_main")
    save(output/"TRACES.json", traces)
    save(output/"NATIVE_CALLS.json", calls)
    save(output/"MAIN_BUFFER_PAYLOADS.json", buffers)
    command = [sys.executable, "-B", "-m", "tools.hcsn.numeric_bank_native_20261231.cold_worker",
               "--hepta-root", str(hepta_root), "--output", str(output), "--work", str(work/"cold")]
    process = subprocess.run(command, cwd=root, text=True, capture_output=True, timeout=90)
    (output/"cold.stdout").write_text(process.stdout)
    (output/"cold.stderr").write_text(process.stderr)
    if process.returncode:
        raise RuntimeError("cold native continuation failed; diagnostics retained")
    cold = json.loads((output/"COLD_RESULT.json").read_text())
    if sources != {p.name: digest(p.read_bytes()) for p in here.iterdir() if p.suffix == ".py"}:
        raise RuntimeError("qualification source changed during the run")
    if previous != previous_qualification_manifest(root):
        raise RuntimeError("previous 106-call qualification or source changed during the run")
    closed = {label: json.loads((output/("native_"+label)/"closed.json").read_text())
              for label in ("main", "cold")}
    if any(not record["closed"] or record["active"] or record["blocked"] for record in closed.values()):
        raise RuntimeError("native lease failed to close completely")
    all_rows = [row for rows in traces.values() for row in rows]
    result = dict(schema="hepta.numeric-bank-native-result.v1", status="passed",
        completed_utc=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.perf_counter()-started,
        owned_native_calls=len(calls)+cold["owned_native_calls"], main_owned_native_calls=len(calls),
        cold_owned_native_calls=cold["owned_native_calls"], integer_reference_mismatches=0,
        qualified_forward_steps=len(all_rows), admitted_weights={name: profiles[name]["npz_sha256"] for name in fixtures},
        max_f64_abs_error=max(row["max_f64_abs_error"] for row in all_rows),
        max_f64_l1_error=max(row["f64_l1_error"] for row in all_rows),
        max_readout_abs_error=max(row["readout_max_abs_error"] for row in all_rows),
        max_mass_deficit_units=max(row["mass_deficit_units"] for row in all_rows),
        sign_disagreements=sum(not row["sign_equal"] for row in all_rows),
        state_binding_rejections=rejections, native_source=build["source"], native_image=build["native_image"],
        runtime_id=runtime_id, cold_native_continuation=cold,
        protocol_sha256=digest((output/"PROTOCOL.json").read_bytes()), sources=sources,
        closures=closed,
        prior_106_call_record_modified=False, previous_native_calls_inherited=0,
        scientific_task_samples=0, gpu_training=False, production_adoption=False)
    save(output/"RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    try:
        qualify(args.hepta_root, args.weights, args.output, args.work)
    except BaseException as error:
        if args.output.is_dir():
            save(args.output/"FAILURE.json", dict(status="failed", error_type=type(error).__name__, error=str(error)))
        raise
