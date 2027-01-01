# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Fail-closed provenance and saved-row contract; no model, RNG or native import."""
from fractions import Fraction
from hashlib import sha256
import gzip
import io
import json
import math
from pathlib import Path
import re
import struct
import zipfile

HERE = Path(__file__).resolve().parent
OWN_FILES = ("PROTOCOL_ZH.md", "RULE_FREEZE.json", "NATIVE_REQUIREMENTS.json",
             "shadow_contract.py", "shadow_native.py", "run_shadow.py",
             "freeze_shadow.py", "INPUTS_TEMPLATE.json", "README_ZH.md")
PROTOCOL_SHA = "4f1a684d8ad9f3f9d025f7642a47bafb8f5dc7852e6843e4c7a0cfc76611e73f"
RULE_SHA = "27bca2c225b7c0882e46bbd4164eff0b57a3149e0d16601e0e29bf477ef80cdf"
FRESH_MODULE_PATH = "tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/"
FRESH_PROTOCOL_SHA = "f7441e8631c5f774ec13dd8219af0ff285c639c3fb600b1a3ee187c8d6eacaa4"
FRESH_PREDECLARED_SHA = "dd3cef65b4ae16aeb397dc4babc3ef97ba9abe2bf5bfb3ad0523dde2b9b63886"
ADMISSION_SHA = "6d4206f747ea2537ce7978923bb42d2023605ebab42e12935866fa5b497b3425"
REPRESENTATIONS = ("hcsn", "ewma")
FAMILIES = ("static_iid", "markov_iid", "forced_iid", "static_long_shift",
            "markov_high_hazard", "double_switch")
MAX_FILE = 32 * 1024 * 1024
GAMMA99 = Fraction(99, 2**53 - 99)
UNDERFLOW = Fraction(196, 2**1074)
ARRAYS = {
    "hcsn_parent": ("old_fields", "hcsn_prior", "e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5"),
    "ewma_parent": ("old_fields", "ewma_prior", "34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c"),
    "hcsn_mixed_sign_control": ("old_fields", "hcsn_posterior_probe", "d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd"),
    "ewma_mixed_sign_control": ("old_fields", "ewma_posterior_probe", "0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7"),
    "hcsn_nonnegative_residual": ("hcsn_fields", "hcsn_joint_candidate", "3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff"),
    "ewma_nonnegative_residual": ("ewma_fields", "ewma_joint_candidate", "8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e"),
}
ARCHIVE_KEYS = {
    "old_fields": {"hcsn_prior", "hcsn_posterior_probe", "ewma_prior", "ewma_posterior_probe"},
    "hcsn_fields": {"hcsn_prior", "hcsn_joint_candidate"},
    "ewma_fields": {"ewma_prior", "ewma_joint_candidate"},
}
FIXED_ASSET_SHA = {
    "old_fields": "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade",
    "hcsn_fields": "2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee",
    "ewma_fields": "22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261",
    "hcsn_qualification": "1dffabd57ef13895019ec3f790645689165c9f943f471781757e81cc1f2eec8e",
    "ewma_qualification": "ef997fcdeaf0c88562ef22b57c72023291049b0438084cf184eb3341c9cd95e6",
    "candidate_independent_review": "b69151163ae7531edb8fdf2f74efb8fb3dc9b0afad01fe81a290b4e54aa2d504",
    "fresh_protocol": FRESH_PROTOCOL_SHA,
    "fresh_predeclared_protocol": FRESH_PREDECLARED_SHA,
    "fresh_admission": ADMISSION_SHA,
}
ZIP_MEMBERS = {
    "fresh_results": "results/science/RESULTS.json",
    "fresh_episodes": "results/science/EPISODES.jsonl.gz",
    "fresh_check": "results/INDEPENDENT_CHECK.json",
    "fresh_execution": "results/EXECUTION_IDENTITY.json",
    "fresh_source_freeze": "sources/" + FRESH_MODULE_PATH + "SOURCE_FREEZE.json",
    "fresh_protocol": "sources/" + FRESH_MODULE_PATH + "PROTOCOL_ZH.md",
    "fresh_predeclared_protocol": "sources/" + FRESH_MODULE_PATH + "PREDECLARED_PROTOCOL_ZH.md",
    "fresh_admission": "results/science/inputs/ADMISSION.json",
    "old_fields": "results/science/inputs/fields/POSTERIOR_FIELDS.npz",
    "hcsn_fields": "results/science/inputs/fields/HCSN_FIELDS.npz",
    "ewma_fields": "results/science/inputs/fields/EWMA_FIELDS.npz",
    "hcsn_qualification": "results/science/inputs/evidence/HCSN_QUALIFICATION.json",
    "ewma_qualification": "results/science/inputs/evidence/EWMA_QUALIFICATION.json",
    "candidate_independent_review": "results/science/inputs/evidence/INDEPENDENT_RECOVERY_REVIEW.json",
}
REVIEW_BOUND = ("fresh_artifact", "fresh_results", "fresh_episodes", "fresh_check",
                "fresh_execution", "fresh_source_freeze", "fresh_protocol",
                "fresh_predeclared_protocol", "fresh_outer_freeze", "fresh_transport_terminal")


class ContractError(RuntimeError):
    pass


def need(condition, message):
    if not condition:
        raise ContractError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def strict_json(raw):
    def constant(value):
        raise ContractError("Nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def create(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)


def sha_string(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def source_identity():
    result = {name: dict(sha256=digest((HERE / name).read_bytes()),
                         bytes=(HERE / name).stat().st_size) for name in OWN_FILES}
    need(result["PROTOCOL_ZH.md"]["sha256"] == PROTOCOL_SHA
         and result["RULE_FREEZE.json"]["sha256"] == RULE_SHA,
         "The pre-data decision/protocol freeze changed")
    return result


def read_asset(item):
    need(type(item) is dict and set(item) == {"path", "sha256", "bytes"}
         and sha_string(item["sha256"]) and type(item["bytes"]) is int
         and 0 < item["bytes"] <= MAX_FILE, "Exact bounded asset descriptor required")
    path = Path(item["path"])
    need(path.is_absolute() and not path.is_symlink() and path.is_file(),
         "A regular absolute asset path is required")
    need(path.stat().st_size == item["bytes"], "Asset length differs from frozen descriptor")
    raw = path.read_bytes()
    need(len(raw) == item["bytes"] and digest(raw) == item["sha256"],
         "Frozen asset content changed: " + str(path))
    return raw


def load_inputs(path):
    """Read the completed external review before any raw-record or ZIP bytes.

    The review pins are supplied only after the fresh panel ends. The local
    loader independently checks the original execution/checker identity chain.
    This function hashes but does not decode or consume an episode record.
    """
    raw = Path(path).read_bytes()
    need(len(raw) <= 65536, "Small explicit input manifest required")
    manifest = strict_json(raw)
    need(set(manifest) == {"schema", "run_id", "execution_provider", "assets"}
         and manifest["schema"] == "hepta.posterior-shadow.inputs.v1"
         and manifest["execution_provider"] in ("LOCAL_OFFLINE_CPU", "ROG_OFFLINE_CPU")
         and type(manifest["run_id"]) is str
         and re.fullmatch("[a-zA-Z0-9_.-]{1,96}", manifest["run_id"]),
         "Invalid isolated shadow input identity")
    assets = manifest["assets"]
    native = strict_json((HERE / "NATIVE_REQUIREMENTS.json").read_bytes())
    required = set(native) | set(ZIP_MEMBERS) | {"fresh_artifact", "fresh_review",
                                               "fresh_outer_freeze", "fresh_transport_terminal"}
    need(type(assets) is dict and set(assets) == required, "All and only the fixed inputs required")
    review_raw = read_asset(assets["fresh_review"])
    review = strict_json(review_raw)
    need(review.get("review_pass") is True, "Fresh independent review has not admitted valid records")
    expected_bindings = {name + "_sha256": assets[name]["sha256"] for name in REVIEW_BOUND}
    need(review.get("shadow_bindings") == expected_bindings,
         "External review does not bind every fresh input required for shadow")
    for name, expected in FIXED_ASSET_SHA.items():
        need(assets[name]["sha256"] == expected, "Selected candidate/protocol identity changed")
    for name, expected in native.items():
        need(assets[name]["sha256"] == expected["sha256"]
             and assets[name]["bytes"] == expected["bytes"], "Qualified native asset changed")
    payloads = {"fresh_review": review_raw}
    # Review passed first. No model, generator or decompression of EPISODES here.
    for name in sorted(required - {"fresh_review"}):
        payloads[name] = read_asset(assets[name])
    meta = validate_original_chain(manifest, payloads)
    meta["input_manifest_sha256"] = digest(raw)
    return manifest, payloads, meta


def validate_original_chain(manifest, raw):
    r, c, e, f = (strict_json(raw[n]) for n in
                  ("fresh_results", "fresh_check", "fresh_execution", "fresh_source_freeze"))
    source_sha = digest(raw["fresh_source_freeze"])
    need(r["status"] == c["status"] == e["status"] == "completed"
         and r["completed_episodes"] == 1536 and r["seed_pairs_started"] == 768
         and r["input_generation_attempts"] == r["inputs_generated"] == 1536,
         "Original unique panel did not complete")
    need(c["mechanical_checks_pass"] is True and c["q_reference_tolerance_pass"] is True
         and all(c["field_qualification"][x]["ideal_q_decision_stability_pass"] is True
                 for x in REPRESENTATIONS), "Original numerical qualification did not pass")
    need(all(e[k] == 0 for k in ("main_exit_code", "cold_exit_code", "checker_exit_code",
                                 "scientific_resubmissions")) and e["counts_finalized"] is True,
         "Original execution/cold/checker did not finish normally")
    need(r["source_freeze_sha256"] == c["source_freeze_sha256"] == e["source_freeze_sha256"] == source_sha
         and r["source_identity"] == c["source_identity"] == e["source_identity"]
         and r["source_identity"]["source_freeze_sha256"] == source_sha
         and c["science_execution_id"] == e["science_execution_id"] == r["execution_id"]
         and c["result_sha256"] == digest(raw["fresh_results"]), "Fresh execution identity chain differs")
    need(r["admission_identity"] == c["admission_identity"] == e["admission_identity"] == f["admission_identity"]
         and r["admission_identity"]["admission_manifest_sha256"] == ADMISSION_SHA
         and r["source_sha256"] == e["source_sha256"] == f["source_sha256"],
         "Source/admission identity does not match completed execution")
    need(all(r[k] == 0 for k in ("lp_calls", "optimizer_calls", "calibration_calls",
                                 "new_candidate_materializations")) and r["field_selection"] is False
         and all(r[k] is True for k in ("source_unchanged", "field_unchanged", "freeze_unchanged")),
         "Immutable candidate execution contract changed")
    task = r["task_admission"]
    need(set(task) == set(REPRESENTATIONS), "Two task gate groups required")
    for rep in REPRESENTATIONS:
        gate = task[rep]
        need(set(gate["gates"]) == set(FAMILIES)
             and all(type(v) is bool for v in gate["gates"].values())
             and gate["finite_panel_budget_pass"] is all(gate["gates"].values())
             and gate["deployment_adopted"] is False
             and gate["population_noninferiority_claimed"] is False,
             "Original 12 finite-panel gate record changed")
    need(strict_json(raw["candidate_independent_review"])["review_pass"] is True,
         "Frozen stored-field guard independent review missing")
    for rep in REPRESENTATIONS:
        q = strict_json(raw[rep + "_qualification"])
        need(q["status"] == "completed" and q["accepted"] is True and q["guard_completed"] is True
             and q["head_readout_rows_completed"] == 354
             and q["candidate_array_sha256"] == ARRAYS[rep + "_nonnegative_residual"][2],
             "Actual F32 field qualification does not bind candidate")
    with zipfile.ZipFile(io.BytesIO(raw["fresh_artifact"])) as z:
        names = z.namelist()
        need(len(names) == len(set(names)), "Duplicate artifact members are forbidden")
        for role, member in ZIP_MEMBERS.items():
            need(z.getinfo(member).file_size == len(raw[role]) and z.read(member) == raw[role],
                 "Fresh artifact/extracted input disagreement: " + role)
        for relative, expected in f["source_sha256"].items():
            p = Path(relative)
            need(not p.is_absolute() and ".." not in p.parts and sha_string(expected),
                 "Relative original source identity required")
            member = "sources/" + relative
            need(z.getinfo(member).file_size <= MAX_FILE and digest(z.read(member)) == expected,
                 "Archived original source differs from its source freeze")
        need(z.read("results/science/SOURCE_FREEZE.json") == raw["fresh_source_freeze"],
             "Science snapshot does not match archived source freeze")
    return dict(original_task_gates={rep: task[rep]["gates"] for rep in REPRESENTATIONS},
                all_original_task_gates=all(task[rep]["finite_panel_budget_pass"] for rep in REPRESENTATIONS),
                original_numeric_qualification=True, science_execution_id=r["execution_id"],
                original_fresh_provider=r["provider"],
                fresh_source_freeze_sha256=source_sha, fresh_protocol_sha256=FRESH_PROTOCOL_SHA,
                source_identity=f["source_sha256"], summaries=r["summaries"])


def load_fields(np, raw):
    arrays = {}
    for archive, inventory in ARCHIVE_KEYS.items():
        with np.load(io.BytesIO(raw[archive]), allow_pickle=False) as z:
            need(set(z.files) == inventory, "Exact old/H/E archive inventories 4/2/2 required")
            for name in z.files:
                a = z[name]
                need(a.dtype == np.dtype("<f4") and a.shape == (2, 48) and np.isfinite(a).all(),
                     "Stored finite two-by-48 little-endian F32 required")
                arrays[(archive, name)] = a.tobytes(order="C")
    selected = {}
    for role, (archive, name, expected) in ARRAYS.items():
        value = arrays[(archive, name)]
        need(len(value) == 384 and digest(value) == expected, "Stored field array identity changed")
        selected[role] = value
    for rep in REPRESENTATIONS:
        need(arrays[(rep + "_fields", rep + "_prior")] == selected[rep + "_parent"],
             "The new archive's attached parent is not byte-identical")
    return selected


def saved_rows(raw):
    """Consume only admitted saved rows, never reconstruct a state or a seed."""
    rows, total = [], 0
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        while True:
            line = stream.readline(131073)
            if not line:
                break
            total += len(line)
            need(len(line) <= 131072 and total <= MAX_FILE and len(rows) < 1536,
                 "Saved-row stream exceeds fixed bounds")
            row = strict_json(line)
            k = len(rows)
            g, pair, mirror = k // 256, (k % 256) // 2, (1 if k % 2 == 0 else -1)
            seed = 2026123100 + 100000 * g + pair
            need((row["scenario"], row["scenario_index"], row["pair"], row["seed"], row["mirror"], row["row_id"])
                 == (FAMILIES[g], g, pair, seed, mirror, 2 * seed + int(mirror == -1)),
                 "Only the fixed ordered saved mirror rows may be consumed")
            need(type(row["row_id"]) is int and type(row["label"]) is int and row["label"] in (-1, 1),
                 "Integer row identity and signed latent label required")
            need(set(row["features"]) == set(REPRESENTATIONS), "Both fixed representations required")
            for values in [row["joint"], *row["features"].values()]:
                need(type(values) is list and len(values) == 24
                     and all(type(x) in (int, float) and math.isfinite(float(x)) for x in values),
                     "Finite stored F64 design, exactly 24+24 coordinates required")
            need(all(x > 0 for x in row["joint"]) and abs(sum(row["joint"]) - 1) <= 1e-12,
                 "Stored interior joint posterior is invalid")
            for role in ARRAYS:
                value = row["scores"][role]
                need(type(value) in (int, float) and math.isfinite(float(value)),
                     "Finite saved role score required")
            if mirror == -1:
                need(row["label"] == -rows[-1]["label"], "Mirror pair labels disagree")
            rows.append(row)
    need(len(rows) == 1536, "All 1536 fixed rows are required")
    return rows


def exact_readout(field, design):
    """Read the same target-backed field; no full Core/state enclosure claimed."""
    h = [Fraction.from_float(float(x)) for x in design]
    w = [[Fraction.from_float(float(x)) for x in line] for line in field]
    score = sum((x * (b - a) for x, a, b in zip(h, w[0], w[1])), Fraction())
    bound = GAMMA99 * sum((abs(x) * (abs(a) + abs(b)) for x, a, b in zip(h, w[0], w[1])), Fraction()) + UNDERFLOW
    return score, bound


def make_law(correct_counts, denominator):
    need(len(correct_counts) == 128 and denominator in (2, 12)
         and all(type(c) is int and 0 <= c <= denominator for c in correct_counts),
         "Fixed 128 pair-count law required")
    # Deliberately preserve the predeclared division then subtraction order.
    values = [float(c / denominator) - 1.25 for c in correct_counts]
    rational = [Fraction(c, denominator) - Fraction(5, 4) for c in correct_counts]
    errors = [Fraction.from_float(y) - exact for y, exact in zip(values, rational)]
    need(all(-1.25 <= y <= -.25 and math.isfinite(y) for y in values), "Law outside qualified subdomain")
    raw = struct.pack("<128d", *values)
    return dict(correct_counts=correct_counts, denominator=denominator,
                values=values, binary64_hex=[y.hex() for y in values],
                ideal_rational=[str(x) for x in rational], stored_minus_ideal_exact=[str(x) for x in errors],
                maximum_absolute_rounding_error_exact=str(max(abs(x) for x in errors)),
                f64le_sha256=digest(raw), f64le_hex=raw.hex(), bytes=1024,
                oracle_scope="Stored binary64 atoms only; no sign transfer to ideal rational law")
