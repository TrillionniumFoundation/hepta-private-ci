"""Independent numerical check of all eight frozen heads with Chain's native HRV1."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from moments import matrix, native, shard
from prefix import ACTIONS, DOMAINS, Q, encoded, root
from transfer import training

KERNEL = "396db997536ab629f1def8faa6f788df72bcf55c0146180f6bb28e0e6a4e28f1"
FROZEN = "ec5b241dd7014e63ede94402e15501a33eb94ef732fc3599317bbd9d1891785d"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def cases_for_heads(args, probe):
    weights = json.loads((args.cache / "weights.json").read_bytes())
    freeze = json.loads((args.cache / "freeze.json").read_bytes())
    check(root(freeze) == FROZEN and root(weights) == freeze["weights"], "candidate drift")
    for d in DOMAINS:
        _, gpt, claude = training(args.archive, d)
        both = gpt + claude
        a = len(ACTIONS[d])
        for name, steps in (("parent", gpt), ("reference", both),
                            ("after_tool", [s for s in both if s.x[0]]),
                            ("after_user", [s for s in both if not s.x[0]])):
            x, y = matrix(steps, a)
            moments = native(args.build / "head_contract_merge", [shard(d, steps)])
            check(root(moments) == freeze["audit"][d]["heads"][name]["moments_root"],
                  "local merge differs from central replay")
            gram = (x.T @ x * Q**2).tolist()
            rhs = (y.T @ x * Q**2).tolist()
            w = weights[d][name]
            case = probe.make_case(f"{d}-{name}", gram, rhs, w, [[0]*65 for _ in w],
                                   4*Q, "public historical agent prefix, frozen Q24 head")
            residual = (np.array(w) @ (x.T @ x + 4*np.eye(65, dtype=np.int64)) - Q*(y.T @ x))
            check([int(v) * Q**2 for v in residual.ravel()] == case["residues"], "scaling")
            yield case


def run(args):
    folder = args.chain / "qualification/trajectory-useful-learning"
    sys.path.insert(0, str(folder))
    import hia_residual_probe as loader
    import hia_full_residual_probe as probe
    source = (folder / "head_residual_q72_d65.hepta").read_bytes()
    check(hashlib.sha256(source).hexdigest() == KERNEL, "different HRV1 source")
    _, compiler, provenance = loader.pinned_source(args.chain, args.hepta, args.compiler)
    cases = list(cases_for_heads(args, probe))
    for case in cases.copy():
        # Corrupt just the last claimed coordinate, preserving dimensions and input moments.
        negative = next(c for c in probe.refusal_cases(case)
                        if c["name"] == "last-coordinate-claim-differs")
        negative["name"] = case["name"] + "-wrong-last"
        cases.append(negative)
    with tempfile.TemporaryDirectory() as tmp:
        library, build = loader.build_kernel(source, compiler, Path(tmp))
        request = dict(library=str(library), artifact_sha256=build["artifact_sha256"], cases=[
            dict(name=c["name"], wire_hex=c["wire"].hex(), output_capacity=c["output_capacity"],
                 scratch_capacity=c["scratch_capacity"], coordinate_count=len(c["residues"]))
            for c in cases])
        output = subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(probe.__file__)),
                                 "--native-worker"], input=encoded(request), timeout=45,
                                check=True, capture_output=True)
        result = json.loads(output.stdout)
        check(not output.stderr and result["artifact_sha256"] == build["artifact_sha256"]
              and not result["hepta_modules_loaded"], "worker identity")
    report = []
    for c, out in zip(cases, result["cases"], strict=True):
        check(out["name"] == c["name"] and out["abi_status"] == 0
              and c["expected_status"] == out["status"], "unexpected status")
        expected = probe.pack128(c["residues"]) if not out["status"] else b""
        check(bytes.fromhex(out["output_hex"]) == expected.ljust(c["output_capacity"], b"\xa5"),
              "wrong residual or output mutation")
        # For F=||XW-Y||^2+4||W||^2, H=X'X+4I, exact gap r'H^{-1}r <= ||r||^2/4.
        item = dict(name=c["name"], status=out["status"], wire_sha256=probe.digest(c["wire"]),
                    native_ns=out["native_call_wall_ns"])
        if not out["status"]:
            item.update(coordinates=len(c["residues"]),
                        gap_upper_numerator=str(sum(v*v for v in c["residues"])),
                        gap_upper_denominator=str(4 * Q**6))
        report.append(item)
    return dict(build=build, kernel_sha256=KERNEL, toolchain=provenance["toolchain_revision"],
                compiler_sha256=provenance["compiler_sha256"], frozen=FROZEN, cases=report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("archive", "build", "cache", "chain", "hepta", "compiler"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    args.hepta = args.hepta.resolve()
    print(json.dumps(run(args), sort_keys=True, indent=2))
