"""Read-only exact factor aggregates for the two frozen original adapters.

No SVD, rebalancing, candidate, base/model read, forward, or training.
"""
import argparse
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import types


def frozen(args):
    raw = args.protocol.read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != args.protocol_sha256:
        raise ValueError("PROTOCOL_SHA_OR_SIZE")
    p = json.loads(raw)
    root = Path(__file__).resolve().parent
    sources = {}
    for name, digest in p["sources"].items():
        value = (root/name).read_bytes()
        if len(value) > 65536 or hashlib.sha256(value).hexdigest() != digest:
            raise ValueError("FROZEN_SOURCE_SHA_OR_SIZE")
        sources[name] = value
    design = (root/p["design_file"]).read_bytes()
    if hashlib.sha256(design).hexdigest() != p["design_sha256"]:
        raise ValueError("FROZEN_MATHEMATICS_SHA")
    c = types.ModuleType("bounded_io")
    exec(compile(sources["bounded_io.py"], str(root/"bounded_io.py"), "exec"), c.__dict__)
    return p, c


def number(n, d):
    value = Fraction(n, d)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def aggregates(a, b, rank, cols, rows, c):
    c.need(len(a) == rank*cols and len(b) == rows*rank, "FIXED_FACTOR_SHAPES")
    na, nb = sum(x*x for x in a), sum(x*x for x in b)
    product = [sum(b[i*rank+t]*a[t*cols+j] for t in range(rank))
               for i in range(rows) for j in range(cols)]
    nab = sum(x*x for x in product)
    numerator = na*nb
    c.need(nab >= 0 and numerator >= nab, "EXACT_FROBENIUS_SUBMULTIPLICATIVITY")
    if nab > 0:
        status, ratio = "FINITE_DEFINED_RATIO", number(numerator, nab)
    elif numerator > 0:
        status, ratio = "ZERO_EXACT_PRODUCT_WITH_NONZERO_FACTORS", None
    else:
        status, ratio = "ZERO_FACTOR_NORM_PRODUCT_RATIO_UNDEFINED", None
    return {"status": status, "factor_rank_parameter": rank, "A_shape": [rank, cols],
            "B_shape": [rows, rank], "A_frobenius_squared": number(na, 1 << (2*c.Q)),
            "B_frobenius_squared": number(nb, 1 << (2*c.Q)),
            "exact_BA_frobenius_squared": number(nab, 1 << (4*c.Q)),
            "factor_amplification_squared": ratio,
            "positive_numerator_zero_denominator": nab == 0 and numerator > 0,
            "exact_product_inequality_passed": True,
            "factor_scalar_count": len(a)+len(b), "BA_scalar_count": rows*cols,
            "exact_BA_multiplications": rows*cols*rank}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--learning-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    p, c = frozen(args)
    os.umask(0o077)
    args.output.mkdir(mode=0o700, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    result = {"schema": "hepta.actual-factor-amplification.v1",
              "protocol_sha256": args.protocol_sha256, "sources": p["sources"],
              "base_reads": 0, "model_forwards": 0, "SVD_calls": 0, "training_steps": 0,
              "candidate_count": 0, "weight_edits": 0, "rebalance_operations": 0, "records": []}
    checks, hashes = [], {}
    try:
        result["initial_cgroup"] = c.isolated_process()
        c.need(list(sys.version_info[:3]) == p["runtime"]["python_version"], "PYTHON_VERSION_PIN")
        def read(path, key):
            spec = p["input_pins"][key]
            raw = c.read_bound(path, spec["sha256"], spec["cap"])
            c.need(len(raw) == spec["bytes"], "ORIGINAL_INPUT_EXACT_LENGTH")
            hashes[key] = spec["sha256"]
            checks.append((path, spec))
            return raw
        job = c.parsed(read(args.learning_root/"wsp-feature-capture-20261205-30796-v1/capture-v1/ORIGINAL_JOB.json", "original_job"))
        child_path = Path(job["output_directory"])/"adapter.safetensors"
        manifest = c.parsed(read(child_path.with_name("candidate.json"), "child_manifest"))
        raws = {"parent": read(args.learning_root/"laya-candidates/resume-real-v3/adapter.safetensors", "parent_adapter"),
                "child": read(child_path, "child_adapter")}
        c.need(manifest["adapter_sha256"] == hashes["child_adapter"], "CHILD_MANIFEST_BINDING")
        for role, raw in raws.items():
            stream = io.BytesIO(raw)
            table, start, _ = c.tensor_table(stream, len(raw))
            c.need(set(table) == set(p["adapter_keys"][role]), "ORIGINAL_ADAPTER_KEY_INVENTORY")
            for layer in ("scorer.1", "scorer.3", "act_head.2"):
                key_a, key_b = "model."+layer+".A", "model."+layer+".B"
                if role == "parent" and layer == "act_head.2":
                    c.need(key_a not in table and key_b not in table, "PARENT_ACT_ADAPTER_ABSENT")
                    result["records"].append({"checkpoint": role, "layer": layer,
                                              "status": "ADAPTER_ABSENT", "factor_amplification_squared": None})
                    continue
                shape = p["factor_shapes"][layer]
                c.need(table[key_a]["dtype"] == table[key_b]["dtype"] == "F32"
                       and table[key_a]["shape"] == shape["A"]
                       and table[key_b]["shape"] == shape["B"], "FIXED_FACTOR_DTYPE_SHAPE")
                raw_a, raw_b = c.tensor_bytes(stream, start, table[key_a]), c.tensor_bytes(stream, start, table[key_b])
                a, b = c.decode_exact(raw_a, "F32"), c.decode_exact(raw_b, "F32")
                values = aggregates(a, b, shape["A"][0], shape["A"][1], shape["B"][0], c)
                values.update(checkpoint=role, layer=layer, A_sha256=c.sha(raw_a), B_sha256=c.sha(raw_b))
                result["records"].append(values)
        present = [r for r in result["records"] if r["status"] != "ADAPTER_ABSENT"]
        c.need(len(present) == 5 and len(result["records"]) == 6, "FIVE_PRESENT_ONE_ABSENT")
        counters = {name: sum(r[name] for r in present)
                    for name in ("factor_scalar_count", "BA_scalar_count", "exact_BA_multiplications")}
        c.need(counters == p["analytic_counts"], "PREDECLARED_EXACT_OPERATION_COUNTS")
        for path, spec in checks:
            c.read_bound(path, spec["sha256"], spec["cap"])
        result.update(status="PASS_READ_ONLY_FACTOR_AGGREGATES", input_sha256=hashes,
                      original_inputs_unchanged=True, analytic_counts=counters,
                      pathological_or_safe_threshold_applied=False, checkpoint_quality_claimed=False,
                      native_roundoff_bound_claimed=False, final_cgroup=c.resources())
    except Exception as exc:
        result.update(status="FAILED_FACTOR_DIAGNOSTIC_RETAINED", error_type=type(exc).__name__, error=str(exc))
    result.update(wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu_started,
                  python=sys.version)
    c.write_json(args.output/"RESULT.public.json", result)
    print(json.dumps({name: result[name] for name in ("status", "protocol_sha256", "wall_seconds", "cpu_seconds")}, sort_keys=True))
    return 0 if result["status"] == "PASS_READ_ONLY_FACTOR_AGGREGATES" else 1


if __name__ == "__main__":
    raise SystemExit(main())
