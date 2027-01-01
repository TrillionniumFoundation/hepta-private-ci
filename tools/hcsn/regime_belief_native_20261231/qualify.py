"""Finite new-image qualification. Integer reference is an oracle, never a fallback."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

import numpy as np

from ..numeric_belief_native_20261231.native_bayes_q30 import integer_reference as old_reference
from ..regime_belief_20261231.compiler import edit_reset
from ..regime_belief_20261231.model import RegimeBelief
from .binding import BoundRegime, BoundState, digest, runtime_identity
from .native_regime import NativeRegime, Q16, Q30, decode_state, encode_config, encode_state, integer_reference


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def retain_build(work, output):
    output.mkdir()
    for path in work.iterdir():
        if path.is_file() and path.suffix in (".json", ".hepta", ".so"):
            shutil.copyfile(path, output/path.name)


def raw_cases():
    cases = []
    for k in (1, 2, 12, 64):
        for rho in (0, 512, 65535):
            p = [39322+(i % 3)*8192 for i in range(k)]
            h = [(i % 4)*8192 for i in range(k)]
            config = encode_config(p, h, rho)
            a = [Q30//(4*k)]*k
            b = [3*Q30//(4*k)]*k
            for cursor in (0, 7):
                cases.append((f"valid-k{k}-rho{rho}-cursor{cursor}", config,
                              encode_state(a, b, cursor), cursor % 2))
    c = encode_config([49152, 58982], [0, 16384], 512)
    s = encode_state([Q30//3, Q30//6], [Q30//6, Q30//3], 5)
    def changed(raw, offset, value):
        result = bytearray(raw)
        struct.pack_into("<I", result, offset, value)
        return bytes(result)
    cases.extend([
        ("short-config", c[:8], s, 1), ("short-state", c, s[:8], 1),
        ("config-magic", b"bad!"+c[4:], s, 1), ("state-magic", c, b"bad!"+s[4:], 1),
        ("observation-domain", c, s, 2), ("extent-extra", c+b"\0", s, 1),
        ("dimension-mismatch", changed(c, 4, 1), s, 1),
        ("zero-dimension", encode_config([], [], 0), encode_state([], []), 1),
        ("over-dimension", encode_config([49152]*65, [0]*65, 512),
         encode_state([1]*65, [1]*65), 1),
        ("rho-domain", changed(c, 8, Q16), s, 1),
        ("zero-reliability", changed(c, 12, 0), s, 1),
        ("unit-reliability", changed(c, 12, Q16), s, 1),
        ("hazard-domain", changed(c, 16, Q16//2+1), s, 1),
        ("component-overflow", c, changed(s, 12, Q30+1), 1),
        ("total-overflow", c, encode_state([Q30, Q30], [0, 0], 5), 1),
        ("zero-evidence", c, encode_state([0, 0], [0, 0], 5), 1),
        ("cursor-overflow", c, changed(s, 8, 0xffffffff), 1)])
    return cases


def qualify(hepta_root, frozen, output, work):
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    work.mkdir(parents=True, exist_ok=False)
    expected = {"zero_reset_control.npz": "31d4d2fd20fe24928562aeed4f61c537e48df5657b5e09442c5ded56e336c877",
                "regime_rho_1_128.npz": "e4ec15b17cbf6d7bcb3faf75b98c696e8ce8c916ed06bd8762e12d278f21c4fd"}
    models, weights = {}, {}
    for name, wanted in expected.items():
        raw = (frozen/name).read_bytes()
        if digest(raw) != wanted:
            raise ValueError("exact originally frozen weight bytes required")
        weights[name] = raw
        models[name] = RegimeBelief.loads(raw)
        (output/name).write_bytes(raw)
    here = Path(__file__).parent
    sources = {p.name: digest(p.read_bytes()) for p in here.iterdir() if p.suffix in (".py", ".hepta")}
    cases = raw_cases()
    observations = (1, 1, 1, -1, 1, -1, 1, -1, -1, -1, 1, 1, -1, 1, -1, -1)*2
    protocol = dict(schema="hepta.regime-native-qualification.v1", sources=sources,
        frozen_weights=expected, observations=observations, f64_abs_error_gate=2e-6,
        raw_cases=[dict(label=label, config_hex=c.hex(), state_hex=s.hex(), observed=o)
                   for label, c, s, o in cases], previous_native_calls_inherited=0,
        scope="new uniform-redraw HIA integer image; finite numeric and state qualification",
        source_only_compiler_root=str(hepta_root), scientific_task_samples=0,
        frozen_utc=datetime.now(timezone.utc).isoformat(), production_adoption=False)
    save(output/"PROTOCOL.json", protocol)
    raw_results, traces, rejections = [], {}, []
    with NativeRegime(hepta_root, work/"main") as native:
        runtime_id, runtime_record = runtime_identity(native)
        for label, config, state, observed in cases:
            code, wanted = integer_reference(config, state, observed)
            actual_code, actual, _ = native.step(config, state, observed, label)
            if (actual_code, actual) != (code, wanted):
                raise AssertionError("native/reference mismatch: "+label)
            if code and actual != state:
                raise AssertionError("rejected call mutated state")
            raw_results.append(dict(label=label, status=code, byte_equal=True,
                before_sha256=digest(state), after_sha256=digest(actual)))
            if not code and struct.unpack_from("<I", config, 8)[0] == 0:
                old_c = b"BQ16"+config[4:8]+config[12:]
                old_s = b"BQ30"+state[4:]
                old_code, old_out = old_reference(old_c, old_s, observed)
                if old_code or old_out[4:] != actual[4:]:
                    raise AssertionError("zero-redraw integer reduction failed")
        bindings, final = {}, {}
        for name, raw in weights.items():
            bound = BoundRegime(raw, runtime_id)
            bindings[name] = bound
            state, float_state, rows = bound.initial(), models[name].initial(), []
            for sign in observations:
                _, wanted = integer_reference(bound.config, state.payload, (sign+1)//2)
                state, _ = bound.step(native, sign, state)
                if state.payload != wanted:
                    raise AssertionError("bound reference mismatch")
                float_state, _ = models[name].step(sign, float_state)
                values = decode_state(state.payload)
                flat = [x for pair in zip(values["a"], values["b"]) for x in pair]
                errors = [abs(x/Q30-y) for x, y in zip(flat, float_state.joint.ravel())]
                deficit = Q30-sum(flat)
                if not 0 <= deficit < 24 or max(errors) > protocol["f64_abs_error_gate"]:
                    raise AssertionError("finite numeric error/mass gate failed")
                outputs = [sum(values["a"])/Q30, sum(values["b"])/Q30]
                reference = models[name].outputs(float_state).tolist()
                rows.append(dict(cursor=values["cursor"], observation=sign,
                    state_hex=state.payload.hex(), max_f64_abs_error=max(errors),
                    f64_l1_error=math.fsum(errors), mass_deficit_units=deficit,
                    outputs=outputs, f64_outputs=reference,
                    sign_equal=(outputs[0] > outputs[1]) == (reference[0] > reference[1])))
            final[name], traces[name] = state, rows
            (output/(name+".state.json")).write_bytes(bound.checkpoint(state))
        candidate_name, control_name = "regime_rho_1_128.npz", "zero_reset_control.npz"
        changed, _ = edit_reset(models[candidate_name], 1/64)
        changed_binding = BoundRegime(changed.dumps(), runtime_id)
        before = len(native.calls)
        for label, action in (
            ("candidate-rejects-control", lambda: bindings[candidate_name].step(native, 1, final[control_name])),
            ("edited-rho-rejects-candidate", lambda: changed_binding.restore(bindings[candidate_name].checkpoint(final[candidate_name]))),
            ("runtime-relabel-rejected", lambda: bindings[candidate_name].step(native, 1,
                BoundState(final[candidate_name].model_id, final[candidate_name].config_id, "0"*64,
                           final[candidate_name].payload)))):
            try:
                action()
            except ValueError as error:
                rejections.append(dict(label=label, error=str(error)))
            else:
                raise AssertionError("stale identity admitted")
        if len(native.calls) != before:
            raise AssertionError("stale identity reached native kernel")
        build, calls = native.receipt, native.calls
    retain_build(work/"main", output/"native_main")
    save(output/"RAW_RESULTS.json", raw_results)
    save(output/"TRACES.json", traces)
    save(output/"NATIVE_CALLS.json", calls)
    save(output/"RUNTIME.json", dict(runtime_id=runtime_id, record=runtime_record))
    cold_command = [sys.executable, "-B", "-m", "tools.hcsn.regime_belief_native_20261231.cold_worker",
        "--hepta-root", str(hepta_root), "--output", str(output), "--work", str(work/"cold")]
    process = subprocess.run(cold_command, text=True, capture_output=True, timeout=90)
    (output/"cold.stdout").write_text(process.stdout)
    (output/"cold.stderr").write_text(process.stderr)
    if process.returncode:
        raise RuntimeError("cold native continuation failed; diagnostics retained")
    cold = json.loads((output/"COLD_RESULT.json").read_text())
    if sources != {p.name: digest(p.read_bytes()) for p in here.iterdir() if p.suffix in (".py", ".hepta")}:
        raise RuntimeError("qualified sources changed during execution")
    all_rows = [row for rows in traces.values() for row in rows]
    result = dict(schema="hepta.regime-native-result.v1", status="passed",
        completed_utc=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.perf_counter()-started,
        owned_native_calls=len(calls)+cold["owned_native_calls"], main_owned_native_calls=len(calls),
        cold_owned_native_calls=cold["owned_native_calls"], raw_kernel_cases=len(cases),
        rejection_cases=sum(row["status"] != 0 for row in raw_results),
        rejected_state_byte_changes=0, integer_reference_mismatches=0,
        floating_forward_calls=len(all_rows), max_f64_abs_error=max(r["max_f64_abs_error"] for r in all_rows),
        max_f64_l1_error=max(r["f64_l1_error"] for r in all_rows),
        max_mass_deficit_units=max(r["mass_deficit_units"] for r in all_rows),
        sign_disagreements=sum(not r["sign_equal"] for r in all_rows), state_binding_rejections=rejections,
        native_source=build["source"], native_image=build["native_image"], runtime_id=runtime_id,
        cold_native_continuation=cold, previous_native_calls_inherited=0,
        protocol_sha256=digest((output/"PROTOCOL.json").read_bytes()), sources=sources,
        scientific_task_samples=0, gpu_training=False, production_adoption=False)
    save(output/"RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    qualify(args.hepta_root, args.frozen, args.output, args.work)
