"""Same risk atom, magnitude-bounded u32 arithmetic; no native/VM execution."""
from pathlib import Path
import hashlib
import json
import os
from build_inputs import C, BIAS, INVALID, Core, jb

ROOT = Path(__file__).resolve().parent


class TypedCore(Core):
    def product(self, x, coefficient, typ):
        if coefficient == 0:
            return self.constant(0, typ)
        result = x
        for digit in bin(coefficient)[3:]:
            result = self.add(result, result, typ)
            if digit == "1":
                result = self.add(result, x, typ)
        return result


def compile_same_atom():
    p, n, d = 5, 11, 7
    maximum_inner = (2 * d + 3 * n) * C
    maximum_negative = p * maximum_inner
    assert p > 0 and maximum_negative < (1 << 32)
    b = TypedCore("wsp_risk_atom_odd_v1")
    zero, offset, limit = b.constant(0), b.constant(C), b.constant(2 * C)
    failures = [b.gt("loss_code", limit), b.gt("fee", offset), b.gt("eta_code", limit)]
    bad = b.op("bool.or", "bool", b.op("bool.or", "bool", failures[0], failures[1]), failures[2])
    loss = b.op("select", "u32", bad, offset, "loss_code")
    fee = b.op("select", "u32", bad, zero, "fee")
    eta = b.op("select", "u32", bad, offset, "eta_code")
    z = b.add(fee, loss, "u32")
    top = b.op("select", "u32", b.gt(z, eta), z, eta)
    hinge = b.op("int.sub.wrap", "u32", top, eta)
    inner = b.add(b.product(loss, d, "u32"), b.product(hinge, n, "u32"), "u32")
    negative = b.op("int.cast", "u64", b.product(inner, p, "u32"), mode="wrap")
    score = b.op("int.sub.wrap", "u64", b.constant(BIAS + p * d * C, "u64"), negative)
    answer = b.op("select", "u64", bad, b.constant(INVALID, "u64"), score)
    core, asm = b.finish(answer)
    return core, asm, {"maximum_inner": maximum_inner, "maximum_negative": maximum_negative,
                       "maximum_u32": (1 << 32) - 1, "runtime_multiplication": False,
                       "factoring": "p * (d * loss_code + n * hinge)", "all_prefixes_nonnegative": True}


def main():
    core, assembly, bounds = compile_same_atom()
    outputs = {"odd_v2.core.json": jb(core), "odd_v2.hia": assembly.encode()}
    pins = {}
    for name, raw in outputs.items():
        with (ROOT / name).open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        pins[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    for name in ("build_odd_v2.py", "build_inputs.py", "odd.workload.json", "odd.expected.json",
                 "PROTOCOL_FROZEN.json", "live/odd_native_evidence_completed.json"):
        raw = (ROOT / name).read_bytes()
        pins[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    protocol = {"schema": "wsp.risk-hinge-odd-native-revision.v2", "status": "FROZEN_NOT_EXECUTED",
                "reason": "Completed v1 refinement UNKNOWN at final return/abort query after 60.010922977s; no counterexample or admitted native/VM evaluation.",
                "v1_native_execution_calls": 0,
                "v1_core_sha256": "4d8bb6e4717337c8c65464875fd9d92009bc166b34a4cab69636310da89ccd77",
                "change": "Analytic u32 bound and common-p factoring; identical arguments, accepted domain, output and sentinel.",
                "cases": 111, "workload_reused_unchanged": True, "expected_values_recomputed": False,
                "operations": len(core["functions"][0]["blocks"][0]["ops"]), "bounds": bounds,
                "baseline_equals_candidate_for_new_qualification": True,
                "old_to_new_all_input_equivalence_claimed": False,
                "required_proofs": ["core_admission", "behavior_equivalence", "encoding_check", "lowering_refinement"],
                "per_context_budget": {"max_candidates": 2, "max_model_tokens": 0, "max_total_wall_ms": 1800000,
                                       "max_native_wall_ms": 30000, "max_memory_bytes": "268435456"},
                "expected_native_calls": 222, "expected_vm_calls": 222,
                "adoption_requested": False, "model_execution": False, "source_pins": pins,
                "no_budget_or_acceptance_relaxation": True}
    raw = jb(protocol)
    with (ROOT / "PROTOCOL_ODD_V2.json").open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({"protocol_sha256": hashlib.sha256(raw).hexdigest(), "operations": protocol["operations"],
                      "bounds": bounds, "pins": pins}))


if __name__ == "__main__":
    main()
