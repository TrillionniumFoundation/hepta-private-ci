"""Isolated recovered native stages; persistent evidence excludes transient logs/DB."""
import argparse
import importlib
import json
import math
from pathlib import Path
import shutil
import sys

from binding import BoundModel, runtime_identity
from native_bayes_q30 import NativeBayesQ30, Q30, decode_state, identity, integer_reference
from native_f32_patch_adapter import NativeF32Patch


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n")


def compact_native(source, target):
    target.mkdir(parents=True, exist_ok=False)
    for path in source.iterdir():
        if path.is_file() and path.suffix in (".json", ".hepta", ".so"):
            shutil.copyfile(path, target/path.name)


def patch_stage(args, manifest):
    out, work = Path(args.output), Path(args.workdir)/"patch_native"
    base = (out/"base.f32").read_bytes()
    expected = (out/"expected_candidate.f32").read_bytes()
    forward, reverse = [(out/name).read_bytes() for name in ("forward.p321", "reverse.p321")]
    calls = []
    candidate = None
    with NativeF32Patch(args.hepta_root, work) as native:
        for label, patch, status, wanted in (
                ("apply_12_changed_words", forward, 0, expected),
                ("reject_stale_preimage", forward, 13, expected),
                ("reverse_exact_restore", reverse, 0, base)):
            payload = base if candidate is None else candidate
            code, actual, receipt = native.invoke(patch, payload)
            if code != status or actual != wanted:
                raise AssertionError("native P321 integration mismatch: "+label)
            if label == "apply_12_changed_words":
                candidate = actual
                (out/"actual_candidate.f32").write_bytes(actual)
            if label == "reverse_exact_restore":
                (out/"actual_restored.f32").write_bytes(actual)
            calls.append(dict(label=label, status=code, before=identity(payload),
                patch=identity(patch), after=identity(actual), receipt=receipt))
        build = native.receipt
        if native.sequence != 3:
            raise AssertionError("unexpected owned P321 call count")
    compact_native(work, out/"patch_native")
    save(out/"PATCH_RESULT.json", dict(status="passed", owned_patch_calls=3,
        changed_f32_words=len(manifest["patch_records"]), calls=calls, build=build))
    return dict(status="passed", owned_patch_calls=3)


def q30_stage(args, manifest):
    out, work = Path(args.output), Path(args.workdir)/"q30_native"
    inputs = json.loads((out/"Q30_INPUTS.json").read_text())
    traces, rejected = {}, []
    with NativeBayesQ30(args.hepta_root, work) as native:
        runtime_id, runtime_record = runtime_identity(native)
        bindings = {name: BoundModel(item["model_id"], bytes.fromhex(item["config_hex"]),
            bytes.fromhex(item["genesis_hex"]), runtime_id) for name, item in inputs["models"].items()}
        final_states = {}
        for name, bound in bindings.items():
            state, rows = bound.initial(), []
            for index, obs in enumerate(inputs["observations"]):
                expected_code, expected = integer_reference(bound.config, state.payload, (obs+1)//2)
                state, receipt = bound.step(native, obs, state)
                if expected_code != 0 or state.payload != expected:
                    raise AssertionError("Q30 native/integer mismatch")
                q = decode_state(state.payload)
                flat = [x for pair in zip(q["a"], q["b"]) for x in pair]
                mass = sum(flat)
                ref = inputs["models"][name]["f64_trace"][index]
                errors = [abs(x/Q30-y) for x, y in zip(flat, ref["joint"])]
                norm_errors = [abs(x/mass-y) for x, y in zip(flat, ref["joint"])]
                deficit = Q30-mass
                if not 0 <= deficit <= 2*q["k"]-1:
                    raise AssertionError("Q30 normalized mass deficit bound failed")
                if max(errors) > inputs["max_f64_abs_error_gate"]:
                    raise AssertionError("finite Q30/F64 error gate failed")
                outputs = [sum(q["a"])/Q30, sum(q["b"])/Q30]
                rows.append(dict(cursor=q["cursor"], observation=obs, state=identity(state.payload),
                    a=q["a"], b=q["b"], mass_deficit_units=deficit,
                    integer_reference_byte_equal=True, max_f64_abs_error=max(errors),
                    f64_l1_error=math.fsum(errors), normalized_f64_max_abs_error=max(norm_errors),
                    normalized_f64_l1_error=math.fsum(norm_errors), outputs=outputs,
                    f64_outputs=ref["outputs"],
                    latent_sign_equal=(outputs[0] >= outputs[1]) == (ref["outputs"][0] >= ref["outputs"][1])))
            if bound.restore(bound.checkpoint(state)) != state:
                raise AssertionError("bound checkpoint round trip failed")
            (out/(name+".q30.checkpoint.json")).write_bytes(bound.checkpoint(state))
            final_states[name], traces[name] = state, rows
        before_reject = len(native.calls)
        base_state = final_states["base"]
        for label, operation in (
                ("candidate_rejects_base_checkpoint", lambda: bindings["candidate"].restore(bindings["base"].checkpoint(base_state))),
                ("candidate_rejects_base_state_before_native", lambda: bindings["candidate"].step(native, 1, base_state))):
            try:
                operation()
            except ValueError as error:
                rejected.append(dict(label=label, error=str(error), native_calls=len(native.calls)))
            else:
                raise AssertionError("cross-model Q30 state was accepted")
        if len(native.calls) != before_reject or len(native.calls) != 2*len(inputs["observations"]):
            raise AssertionError("Q30 owned call count or binding rejection changed")
        build, calls = native.receipt, native.calls
    compact_native(work, out/"q30_native")
    rows = [row for trace in traces.values() for row in trace]
    difference = max(abs(a-b) for x, y in zip(traces["base"], traces["candidate"])
        for a, b in zip(x["outputs"], y["outputs"]))
    result = dict(status="passed", owned_q30_forward_calls=len(calls),
        integer_reference_mismatches=0, max_f64_abs_error=max(row["max_f64_abs_error"] for row in rows),
        max_f64_l1_error=max(row["f64_l1_error"] for row in rows),
        max_mass_deficit_units=max(row["mass_deficit_units"] for row in rows),
        sign_disagreements=sum(not row["latent_sign_equal"] for row in rows),
        max_base_candidate_output_difference=difference,
        state_binding_rejections=rejected, runtime_id=runtime_id, runtime_record=runtime_record,
        traces=traces, build=build)
    save(out/"Q30_NATIVE_CALLS.json", calls)
    save(out/"Q30_RESULT.json", result)
    return {key: result[key] for key in ("status", "owned_q30_forward_calls", "integer_reference_mismatches",
        "max_f64_abs_error", "max_f64_l1_error", "max_mass_deficit_units", "sign_disagreements")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("patch", "q30"))
    parser.add_argument("--hepta-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--workdir", required=True)
    args = parser.parse_args()
    manifest = json.loads(Path(args.output, "MANIFEST.json").read_text())
    sys.path.insert(0, manifest["repo_root"])
    selected = importlib.import_module("tools.hcsn.numeric_belief_20261231.compiler")
    if Path(selected.__file__).resolve() != Path(manifest["repo_root"])/"tools/hcsn/numeric_belief_20261231/compiler.py":
        raise RuntimeError("numeric compiler resolved outside declared root")
    result = patch_stage(args, manifest) if args.phase == "patch" else q30_stage(args, manifest)
    result["tools_namespace_coexistence"] = "owning compiler loaded before isolated Hepta client"
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
