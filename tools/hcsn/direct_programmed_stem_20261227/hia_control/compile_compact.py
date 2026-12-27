#!/usr/bin/env python3
"""Compress the frozen integer upper envelope to its three winning policies."""
import argparse
import hashlib
import json
from pathlib import Path

if __package__:
    from .compile_selector import SB, SW, GENERATION, ALPHA
    from .native_selector import canonical, read_snapshot
else:
    from compile_selector import SB, SW, GENERATION, ALPHA
    from native_selector import canonical, read_snapshot


def build(bundle, output):
    bundle, output = Path(bundle).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError("use a fresh output directory")
    binding = json.loads(read_snapshot(bundle / "binding.json", 16384))
    identity = binding.pop("identity")
    if hashlib.sha256(canonical(binding)).hexdigest() != identity:
        raise ValueError("baseline binding differs")
    raw = read_snapshot(bundle / "weights.json", 65536)
    if hashlib.sha256(raw).hexdigest() != binding["files"]["weights.json"]:
        raise ValueError("baseline weights differ")
    metadata = json.loads(raw)
    if (metadata["numeric_digest"] != GENERATION or metadata["alpha_tensor_digest"] != ALPHA
            or metadata["belief_scale"] != SB or metadata["weight_scale"] != SW):
        raise ValueError("unsupported frozen profile")
    review_raw = read_snapshot(bundle / "quantization_review.json", 65536)
    review = json.loads(review_raw)
    if review["source"]["file_sha256"] != metadata["source_parameters_sha256"]:
        raise ValueError("envelope evidence belongs to another source")
    intervals = [(row["R_min"], row["R_max"], row["policy_index"])
                 for row in review["integer_specification_envelope"]["intervals"]]
    if intervals != [(0, 55658492, 9), (55658493, 899875193, 13), (899875194, SB, 77)]:
        raise ValueError("unsupported envelope")
    weights = metadata["unsigned_weights"]
    if len(weights) != 128 or any(len(row) != 2 for row in weights):
        raise ValueError("invalid coefficient dimensions")
    if any(type(x) is not int or not 0 <= x < 3 * SW for row in weights for x in row):
        raise ValueError("invalid unsigned coefficient")
    checks = 0
    for lower, upper, winner in intervals:
        for ready in (lower, upper):
            scores = [a * (SB - ready) + b * ready for a, b in weights]
            for index, value in enumerate(scores):
                if index != winner:
                    if scores[winner] <= value:
                        raise ValueError("strict envelope endpoint proof failed")
                    checks += 1
    # Affine score differences and contiguous intervals lift these checks to all R.
    lines = ["hia-asm.v1 hepta.hia.program.v8 hcsn_h3_compact_q30_q32_v1",
        "exports(choose_h3)",
        "fn choose_h3(ready:u64) -> (u64) effects(trap) entry(entry)",
        "block entry(ready:u64)", f'  limit:u64 = const() {{"value":{SB}}}',
        "  valid:bool = compare.le(ready,limit)",
        "  branch valid route(ready) invalid()", "block route(p:u64)",
        '  cut0:u64 = const() {"value":55658492}',
        "  first:bool = compare.le(p,cut0)",
        "  branch first policy9(p) next(p)", "block next(q:u64)",
        '  cut1:u64 = const() {"value":899875193}',
        "  second:bool = compare.le(q,cut1)",
        "  branch second policy13(q) policy77(q)"]
    for _, _, index in intervals:
        a, b = weights[index]
        s = str(index)
        lines += [f"block policy{s}(p{s}:u64)",
            f'  scale{s}:u64 = const() {{"value":{SB}}}',
            f"  n{s}:u64 = int.sub.checked(scale{s},p{s})",
            f'  a{s}:u64 = const() {{"value":{a}}}',
            f'  b{s}:u64 = const() {{"value":{b}}}',
            f'  i{s}:u64 = const() {{"value":{index}}}',
            f"  l{s}:u64 = int.mul.checked(a{s},n{s})",
            f"  r{s}:u64 = int.mul.checked(b{s},p{s})",
            f"  score{s}:u64 = int.add.checked(l{s},r{s})",
            f'  half{s}:u64 = const() {{"value":{SB // 2}}}',
            f'  shift{s}:u64 = const() {{"value":30}}',
            f'  bits{s}:u64 = const() {{"value":7}}',
            f"  rounded{s}:u64 = int.add.checked(score{s},half{s})",
            f"  value{s}:u64 = int.shr.checked(rounded{s},shift{s})",
            f"  high{s}:u64 = int.shl.checked(value{s},bits{s})",
            f"  packed{s}:u64 = bit.or(high{s},i{s})", f"  ret(packed{s})"]
    lines += ["block invalid()", "  trap bounds", "end"]
    source = "\n".join(lines) + "\n"
    proof = {"schema": "hcsn.hia.h3-exact-envelope-compression.v1",
        "baseline_binding_identity": identity,
        "baseline_native_sha256": binding["files"]["artifacts/selector.so"],
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
        "review_sha256": hashlib.sha256(review_raw).hexdigest(),
        "weights_sha256": hashlib.sha256(raw).hexdigest(),
        "strict_endpoint_checks": checks, "covered_integer_inputs": SB + 1,
        "intervals": intervals, "executable_alpha_components_before": 256,
        "executable_alpha_components_after": 6,
        "selection": "two unsigned threshold branches, then one policy score",
        "scope": "exact integer source specification; emitted machine validation is separate",
        "fp64_disagreements_preserved": 2, "production_adoption": False}
    output.mkdir(parents=True)
    (output / "selector.hiaasm").write_text(source)
    (output / "weights.json").write_bytes(raw)
    (output / "compression.json").write_text(json.dumps(proof, indent=2) + "\n")
    print(json.dumps({"source_bytes": len(source.encode()), **proof}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    build(arguments.bundle, arguments.output)
