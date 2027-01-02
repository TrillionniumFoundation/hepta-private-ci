#!/usr/bin/env python3
"""Source identity and textual anchors only; no HIA execution or numeric tests."""
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import sys


def identity(data):
    return {
        "bytes": len(data),
        "sha256": sha256(data).hexdigest(),
        "git_blob": sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
    }


def functions(data):
    matches = list(re.finditer(rb"(?m)^fn ([A-Za-z0-9_]+)\(", data))
    found = {}
    for match in matches:
        name = match[1].decode("ascii")
        if name in found:
            raise ValueError("duplicate function: " + name)
        end = data.find(b"\nend\n", match.start())
        if end < 0:
            raise ValueError("unterminated function: " + name)
        body = data[match.start():end + 5]
        found[name] = body
    return found


def main():
    root = Path(__file__).resolve().parent
    destination = root / "STATIC_SOURCE_AUDIT_R0.json"
    if len(sys.argv) != 1 or destination.exists():
        raise ValueError("no arguments; result must be create-only")
    checks = []

    def require(label, condition):
        checks.append({"label": label, "pass": bool(condition)})
        if not condition:
            raise ValueError(label)

    manifest_bytes = (root / "SOURCE_INPUTS_R0.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    sources = manifest["sources"]
    require("exactly_nine_source_inputs", len(sources) == 9)
    require("unique_source_paths", len({r["path"] for r in sources}) == len(sources))
    saved = {}
    source_rows = []
    for row in sources:
        rel = Path(row["path"])
        require("relative_input:" + row["path"], not rel.is_absolute() and ".." not in rel.parts)
        path = root / rel
        require("regular_not_symlink:" + row["path"], path.is_file() and not path.is_symlink())
        data = path.read_bytes()
        actual = identity(data)
        require("bytes:" + row["path"], actual["bytes"] == row["bytes"])
        require("sha256:" + row["path"], actual["sha256"] == row["sha256"])
        require("git_blob:" + row["path"], actual["git_blob"] == row["origin"]["git_blob"])
        saved[row["path"]] = data
        source_rows.append({"path": row["path"], **actual, "origin": row["origin"]})

    gaussian_path = "sources/original_gaussian_pairwise_frame.hepta"
    prior_path = "sources/gaussian_prior_migration_words_r0.hepta"
    gaussian = functions(saved[gaussian_path])
    prior = functions(saved[prior_path])
    reuse = json.loads(saved["sources/ORIGINAL_HELPER_REUSE_R0.json"])["functions"]
    expected_names = {
        "add64", "mish_log32_shrjam_r46_v1", "mul64", "multiply_high", "pack64",
        "shrjam", "gp_div_normal", "gp_pairwise", "gp_scan_range", "gp_equal_words",
        "gp_copy_words", "gp_model_valid",
    }
    require("exact_twelve_reused_functions", {r["name"] for r in reuse} == expected_names and len(reuse) == 12)
    helpers = []
    for row in reuse:
        name = row["name"]
        require("function_present:" + name, name in gaussian and name in prior)
        a, b = gaussian[name], prior[name]
        require("exact_body_reuse:" + name, a == b)
        actual = identity(a)
        require("body_bytes:" + name, actual["bytes"] == row["bytes"])
        require("body_sha256:" + name, actual["sha256"] == row["sha256"])
        operations = Counter(re.findall(rb"(?m)^  [^\n=]+ = ([a-zA-Z0-9_.]+)\(", a))
        helpers.append({
            "name": name, **actual,
            "block_names": [x.decode("ascii") for x in re.findall(rb"(?m)^block ([A-Za-z0-9_]+)\(", a)],
            "operation_counts": {k.decode("ascii"): v for k, v in sorted(operations.items())},
            "callees": [x.decode("ascii") for x in re.findall(rb'"function":"([A-Za-z0-9_]+)"', a)],
        })

    # Each anchor is checked only as text. It is not evaluated or emulated.
    anchors = [
        ("division_52_digits", gaussian["gp_div_normal"], b'v35:u64 = const() {"value":52}'),
        ("division_normal_edge", gaussian["gp_div_normal"], b'branch v51 minimum_normal(normal_edge_q) round('),
        ("division_tie_integer", gaussian["gp_div_normal"], b'v52:u64 = const() {"value":9007199254740991}'),
        ("division_min_normal", gaussian["gp_div_normal"], b'v54:u64 = const() {"value":4503599627370496}'),
        ("division_full_remainder", gaussian["gp_div_normal"], b'v63:bool = compare.gt(v58,round_mb)'),
        ("division_tie_even", gaussian["gp_div_normal"], b'v65:bool = bool.and(v64,v62)'),
        ("pack_three_bits", gaussian["pack64"], b'v53:u64 = const() {"value":7}'),
        ("pack_half_even", gaussian["pack64"], b'v64:bool = bool.and(v59,v63)'),
        ("pack_subnormal_scale", gaussian["pack64"], b'v47:u64 = const() {"value":3074}'),
        ("mul_low_word", gaussian["mul64"], b'v200:u64 = int.mul.wrap(v194,v195)'),
        ("mul_49_sticky_bits", gaussian["mul64"], b'v206:u64 = const() {"value":562949953421311}'),
        ("model_weight_floor", gaussian["gp_model_valid"], b'v45:u64 = const() {"value":4517110426252607488}'),
        ("prior_weight_ratio_lower", prior["gm_weight"], b'v35:u64 = const() {"value":4598175219545276416}'),
        ("prior_weight_ratio_upper", prior["gm_weight"], b'v37:u64 = const() {"value":4616189618054758400}'),
        ("prior_metadata_final_division", prior["gm_calculate"], b'v57:u64 = call(v54,v52) {"function":"gp_div_normal"}'),
        ("first_observation_skips_hazard", gaussian["gp_predict_minus"], b'block first(first_minus:u64)\n  ret(first_minus)'),
    ]
    runtime = saved["official/hepta/hia_program_runtime.py"]
    native = saved["official/hepta/hia_program_native.py"]
    anchors.extend([
        ("runtime_shift_count_only", runtime, b'if not 0 <= b < WIDTHS[typ]:'),
        ("runtime_left_shift_wrap", runtime, b'result = [_wrap(a << b, typ) if op == "int.shl.checked" else a >> b]'),
        ("runtime_select_defined_values", runtime, b'result = [args[1] if args[0] else args[2]]'),
        ("native_wrap_multiply_low", native, b'c.imul_rr("rax", "rcx")'),
        ("native_checked_unsigned_high", native, b'c.test("rdx", "rdx"); self.fail_if("ne")'),
        ("native_shift_kind", native, b'c.shift_cl("shl" if op == "int.shl.checked" else "sar" if typ.startswith("i") else "shr", "rax")'),
        ("native_parallel_edges", native, b'# All sources are staged first. Backedges may permute their own slots.'),
    ])
    for name, data, anchor in anchors:
        require("text_anchor:" + name, anchor in data)

    for rel, before in saved.items():
        require("source_unchanged:" + rel, (root / rel).read_bytes() == before)
    proof = (root / "RNE_HELPER_PROOF_R0_ZH.md").read_bytes()
    result = {
        "schema": "hepta.gaussian.rne-helper.static-source-audit.r0",
        "status": "PASS_SOURCE_IDENTITY_ONLY",
        "check_count": len(checks),
        "checks": checks,
        "original_inputs": source_rows,
        "source_inputs_manifest": identity(manifest_bytes),
        "proof": identity(proof),
        "checker": identity(Path(__file__).read_bytes()),
        "reused_helpers": helpers,
        "function_names": {"gaussian": list(gaussian), "prior": list(prior)},
        "execution_counts": {
            "candidate_import": 0, "official_parse": 0, "compile": 0, "vm": 0,
            "native": 0, "reference_model": 0, "numeric_sampling": 0,
            "mathematical_control": 0, "owner": 0,
        },
        "qualification_limit": "Checks byte identity and textual anchors only; the written mathematical proof is not machine-verified by this script.",
    }
    with destination.open("xb") as stream:
        stream.write((json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps({"status": result["status"], "check_count": len(checks), "result": identity(destination.read_bytes())}, sort_keys=True))


if __name__ == "__main__":
    main()
