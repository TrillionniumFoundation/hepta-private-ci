"""Execute frozen e891 profile helpers with the original standard hash crate."""
from pathlib import Path
import hashlib
import json

from intuition_encoding_dependencies import build_sha2
from intuition_profile_encoding_cases import cases, pack_blob, records, word
from intuition_request_admission_dependencies import LIMIT, command, identity, track, write_json
from intuition_request_admission_oracle import original_toolchain_snapshot

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/intuition_profile_encoding"
MANIFEST = FIXTURE / "manifest.json"
REVISION = "e89169b3154d62a3798496eb8aa608229952c8a0"
TREE = "e88aa092bf7bdcd1d806144efc1ea43152a84fea"
MANIFEST_SHA = "aa8ec396138cbb4339742853b6f512cfb530c956823ce9c68e500eaa49614abf"
CORPUS_CASES = 904
CORPUS_BYTES = 549_632
CORPUS_SHA = "5654e2d72dcf84afdd6fe99954156a7a4986b702ab8ecfb3f6cf3cbae5fc8885"
LABELS_SHA = "80f77626fbda52c401b914cc91c34e0d212e6d1f76f47e82fab1f0c989032231"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def fixture_path(name):
    if Path(name).name != name:
        raise ValueError("oracle fixture path is not a single file name")
    return FIXTURE / name


def admit_originals(report):
    if track(report, MANIFEST)["sha256"] != MANIFEST_SHA:
        raise ValueError("frozen profile authority manifest differs")
    manifest = json.loads(MANIFEST.read_bytes())
    if (manifest["schema"] != "codex.hia.intuition-profile-encoding-originals.v1"
            or manifest["source_commit"] != REVISION or manifest["source_tree"] != TREE
            or manifest["historical_qualification_transferred"] is not False):
        raise ValueError("profile original source identity differs")
    originals = {}
    for row in manifest["files"]:
        path = fixture_path(row["fixture"])
        raw = path.read_bytes()
        track(report, path, row)
        if git_blob(raw) != row["git_blob"] or row["source_path"] in originals:
            raise ValueError("full original source bytes or Git blob differ")
        originals[row["source_path"]] = raw
    for row in manifest["slices"]:
        path = fixture_path(row["fixture"])
        raw = originals[row["source_path"]][row["byte_start"]:row["byte_end"]]
        track(report, path, row)
        if path.read_bytes() != raw:
            raise ValueError("byte-exact original helper/type slice differs")
    lock = manifest["original_cargo_lock"]
    path = fixture_path(lock["fixture"])
    track(report, path, lock)
    if lock["source_commit"] != REVISION or git_blob(path.read_bytes()) != lock["git_blob"]:
        raise ValueError("full original dependency lock identity differs")
    if b"pub const ZERO: Self = Self([0; 32]);" not in originals["codex-rs/hepta-types/src/digest.rs"]:
        raise ValueError("original digest zero constructor differs")
    report["original_authority"] = {
        "revision": REVISION, "tree": TREE, "manifest_sha256": MANIFEST_SHA,
        "source_files": len(originals), "exact_functions": 5, "exact_slices": len(manifest["slices"]),
        "value_type_sources": 4, "live_hia_reference": False,
        "standard_sha2_used": True, "historical_results_reused": False,
    }
    return manifest


def compose_driver(work, manifest, report):
    template = HERE / "intuition_profile_encoding_oracle_driver.rs.txt"
    track(report, template)
    admitted = {row["fixture"] for row in manifest["slices"]}
    text = template.read_text()

    def fragments(names):
        paths = [name + ".rs.txt" for name in names]
        if not all(name in admitted for name in paths):
            raise ValueError("unadmitted original driver fragment")
        return "\n".join(fixture_path(name).read_text() for name in paths)

    replacements = {
        "BOUNDED_PATH": json.dumps(str(fixture_path("original_types_bounded.rs.txt"))),
        "FIXED_PATH": json.dumps(str(fixture_path("original_types_fixed.rs.txt"))),
        "IDENTITY_PATH": json.dumps(str(fixture_path("original_types_identity.rs.txt"))),
        "DIGEST_METHODS": fragments(("digest_of_bytes", "digest_from_array", "digest_as_array", "digest_is_zero")),
        "CALIBRATED_TYPES": fragments(("calibrated_types",)),
        "QUALIFIED_TYPES": fragments(("qualified_types",)),
        "RUNTIME_TYPES": fragments(("runtime_types",)),
        "ORIGINAL_FUNCTIONS": fragments((
            "canonical_policy_profile_digest_v1", "validate_profile_shape", "risk_rule_code", "push_id",
            "canonical_profile_qualification_payload_v1")),
    }
    for name, value in replacements.items():
        marker = "@" + name + "@"
        if text.count(marker) != 1:
            raise ValueError("original scaffold placeholder differs")
        text = text.replace(marker, value)
    if "@" in text:
        raise ValueError("unsubstituted original scaffold placeholder")
    path = work / "exact-original-profile-driver.rs"
    with path.open("x") as stream:
        stream.write(text)
    track(report, path)
    return path


def check_binding(original, bound):
    if word(original, 8) == 1:
        if (len(original) != 616 or len(bound) != 616
                or original[:584] != bound[:584] or original[584:] != bytes(32)):
            raise ValueError("original binder changed a non-profile-digest field")
    elif original != bound:
        raise ValueError("original binder changed an unrelated profile frame")


def original_answer(answer):
    if len(answer) < 8:
        raise ValueError("partial original answer tag")
    kind = word(answer, 0)
    if kind == 0:
        if len(answer) <= 40 or hashlib.sha256(answer[40:]).digest() != answer[8:40]:
            raise ValueError("actual original standard hash or captured preimage differs")
        return "accepted"
    if kind == 1 and len(answer) > 8:
        error = answer[8:].decode("utf-8")
        if not error:
            raise ValueError("empty original semantic error")
        return error
    raise ValueError("unrecognized original answer tag")


def run_admitted(work, rustc, host, manifest, report):
    version = command([rustc, "--version", "--verbose"], work, "01-rustc-version", report, group="original").read_text()
    if not version.startswith("rustc 1.96.0 ") or f"host: {host}\n" not in version:
        raise ValueError("original profile qualification requires explicit Rust 1.96 on Linux")
    sha2, closure = build_sha2(work, rustc, host, FIXTURE, manifest, report)
    driver = compose_driver(work, manifest, report)
    inputs = work / "original-unbound.bin"
    labels = []
    with inputs.open("xb") as stream:
        for case in cases():
            labels.append(case.label)
            stream.write(pack_blob(case.source))
    if inputs.stat().st_size > LIMIT:
        raise ValueError("original corpus exceeds the unchanged byte limit")
    report["original_unbound_input"] = track(report, inputs)
    labels_sha = sha(json.dumps(labels, separators=(",", ":")).encode())
    if (len(labels) != CORPUS_CASES or labels_sha != LABELS_SHA
            or report["original_unbound_input"]["bytes"] != CORPUS_BYTES
            or report["original_unbound_input"]["sha256"] != CORPUS_SHA):
        raise ValueError("complete fixed canonical-profile corpus differs")
    write_json(work / "case-inventory.json", {"labels": labels, "count": len(labels)})
    track(report, work / "case-inventory.json")
    observed = []
    original_outcomes = None
    for index, (name, optimization, overflow) in enumerate((("o0_checked", "0", "yes"), ("o3_unchecked", "3", "no"))):
        binary = work / f"original-{name}"
        number = 2 + index * 3
        command([rustc, "--edition=2024", "--crate-name", "frozen_intuition_profile_oracle",
                 "-C", f"opt-level={optimization}", "-C", f"overflow-checks={overflow}",
                 "--extern", f"sha2={sha2}", "-L", f"dependency={closure}", "-L", f"native={closure}",
                 driver, "-o", binary], work, f"{number:02}-compile-{name}", report, group="original")
        track(report, binary)
        bound = command([binary, "bind"], work, f"{number + 1:02}-bind-{name}", report, group="original", stdin=inputs)
        seen = 0
        for original, current in zip(records(inputs), records(bound), strict=True):
            check_binding(original, current)
            seen += 1
        if seen != len(labels):
            raise ValueError("original binding case count differs")
        expected = command([binary, "encode"], work, f"{number + 2:02}-encode-{name}", report, group="original", stdin=bound)
        outcomes = [original_answer(answer) for answer in records(expected)]
        if len(outcomes) != len(labels) or outcomes.count("accepted") != 768:
            raise ValueError("complete original accepted/rejected case inventory differs")
        if original_outcomes is not None and original_outcomes != outcomes:
            raise ValueError("original semantic error order differs between profiles")
        original_outcomes = outcomes
        observed.append((bound, expected))
    for index in (0, 1):
        if identity(observed[0][index])["sha256"] != identity(observed[1][index])["sha256"]:
            raise ValueError("original overflow/optimization profiles disagree")
    if len(report["original_commands"]) != 7 or len(report["dependency_commands"]) != 2:
        raise ValueError("original process inventory differs")
    write_json(work / "original-outcomes.json", dict(zip(labels, original_outcomes, strict=True)))
    report["original_outcomes"] = track(report, work / "original-outcomes.json")
    report.update(original_cases=len(labels), original_accepted=768, original_rejected=136,
                  original_rust_oracle_executed=True, original_profiles_equal=True,
                  original_preimages_captured=True, original_errors_preserved=True)
    return observed[0]


def run_originals(work, rustc, report):
    manifest = admit_originals(report)
    rustc = Path(rustc).resolve(strict=True)
    if rustc.name != "rustc":
        raise ValueError("actual compiler executable required")
    host = "x86_64-unknown-linux-gnu"
    before = original_toolchain_snapshot(rustc, host, report, record_inputs=True)
    write_json(work / "original-toolchain-before.json", before)
    report["original_toolchain"] = {"before": track(report, work / "original-toolchain-before.json"), "unchanged": False}
    try:
        return run_admitted(work, rustc, host, manifest, report)
    finally:
        after = original_toolchain_snapshot(rustc, host, report, record_inputs=False)
        write_json(work / "original-toolchain-after.json", after)
        report["original_toolchain"].update(after=track(report, work / "original-toolchain-after.json"), unchanged=before == after)
        if before != after:
            raise ValueError("original compiler or complete standard-library file set changed")
