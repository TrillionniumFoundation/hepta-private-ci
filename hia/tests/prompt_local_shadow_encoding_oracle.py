"""Run the unchanged bf2 LocalShadow helpers with the real original SHA-256."""
from pathlib import Path
import hashlib
import json
import tomllib

from prompt_local_shadow_encoding_cases import cases, pack_blob, pack_case, records
from prompt_local_shadow_encoding_dependencies import ORIGINAL_PACKAGES, REGISTRY, prepare_sha2
from intuition_request_admission_dependencies import LIMIT, command, identity, track, write_json
from intuition_request_admission_oracle import original_toolchain_snapshot

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = ROOT / "hia/oracles/prompt_local_shadow_encoding"
REVISION = "bf2a4dcaccf34248cd1da43606d7b14b2b3bf6d4"
TREE = "17bea794b8fe9e3c3551036877563f9312558910"
MANIFEST_SHA = "315c0cd00d5d1c2d282a15266980f09d23b08f95a567a748d84ec461a214ce04"
RAW_MANIFEST_SHA = "5b40bf2e5c09fcfe0b47a61c22093704ec95f20ed01fe08d69ad86c7732bba44"
CORPUS_CASES = 1_368
CORPUS_FRAMES = 7_931
CORPUS_BYTES = 34_439_120
CORPUS_SHA = "c139a85e509abf298cbbd4b505704d285d00c027cb4135812cb51bde94bead6c"
LABELS_SHA = "2e6f3ca620caa8b8aa5a1e577e4cd1cdcc4e6419b707198b33fb46e06da65cb5"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def retained(name):
    relative = Path(name)
    prefix = Path("hia/oracles/prompt_local_shadow_encoding")
    if relative.is_absolute() or ".." in relative.parts or not relative.is_relative_to(prefix):
        raise ValueError("original path escapes the frozen oracle")
    path = ROOT / relative
    if path.is_symlink() or path.resolve(strict=True).parent != FIXTURE.resolve(strict=True):
        raise ValueError("original oracle must be a direct regular file")
    return path


def admit_originals(report):
    full_path, raw_path = FIXTURE / "manifest.json", FIXTURE / "raw_source_manifest.json"
    if track(report, full_path)["sha256"] != MANIFEST_SHA:
        raise ValueError("full frozen source manifest differs")
    if track(report, raw_path)["sha256"] != RAW_MANIFEST_SHA:
        raise ValueError("raw frozen source manifest differs")
    full, raw = json.loads(full_path.read_bytes()), json.loads(raw_path.read_bytes())
    if (full["schema"] != "hia.prompt-local-shadow-encoding.original-oracle.v1"
            or raw["schema"] != "codex.hia.prompt-local-shadow-encoding.raw-original.v1"
            or any(m["original_commit"] != REVISION or m["original_tree"] != TREE
                   for m in (full, raw))
            or raw["original_manifest_sha256"] != MANIFEST_SHA
            or raw["historical_qualification_transferred"] is not False):
        raise ValueError("original source authority differs")
    originals = {}
    for row in [*full["files"], *raw["files"]]:
        path = retained(row["retained_path"])
        track(report, path, row)
        data = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if blob != row["git_blob"] or row["retained_path"] in originals:
            raise ValueError("original Git blob or source inventory differs")
        originals[row["retained_path"]] = data
    for row in raw["slices"]:
        source = originals[row["source_path"]]
        if not 0 <= row["start"] <= row["end"] <= len(source):
            raise ValueError("original byte range is invalid")
        expected = row["prefix"].encode() + source[row["start"]:row["end"]] + row["suffix"].encode()
        path = retained(row["retained_path"])
        track(report, path, row)
        if path.read_bytes() != expected:
            raise ValueError("original typed declaration or Digest32 method was altered")
    lock_row = next(row for row in raw["files"] if row["original_path"] == "codex-rs/Cargo.lock")
    locked = tomllib.loads(retained(lock_row["retained_path"]).read_text())["package"]
    packages = []
    for name, version in ORIGINAL_PACKAGES.items():
        matches = [row for row in locked if (row["name"], row["version"]) == (name, version)]
        if len(matches) != 1 or matches[0].get("source") != REGISTRY:
            raise ValueError("original SHA-256 package closure differs")
        packages.append({"name": name, "version": version, "checksum": matches[0]["checksum"]})
    report["original_authority"] = {
        "revision": REVISION, "tree": TREE, "manifest_sha256": MANIFEST_SHA,
        "raw_manifest_sha256": RAW_MANIFEST_SHA, "full_original_sources": len(originals),
        "unchanged_complete_helpers": 4, "exact_source_slices": len(raw["slices"]),
        "standard_sha2_used": True, "historical_results_reused": False,
    }
    return {**raw, "original_cargo_lock": lock_row, "sha2_packages": packages}


def compose_driver(work, report):
    template = HERE / "prompt_local_shadow_encoding_oracle_driver.rs.txt"
    track(report, template)
    text = template.read_text()
    replacements = {
        "BOUNDED_PATH": json.dumps(str(FIXTURE / "types_bounded.rs")),
        "FIXED_PATH": json.dumps(str(FIXTURE / "types_fixed.rs")),
        "IDENTITY_PATH": json.dumps(str(FIXTURE / "types_identity.rs")),
        "DIGEST_METHODS": "\n".join(
            (FIXTURE / f"original_Digest32_{name}.rs.txt").read_text()
            for name in ("from_array", "of_bytes", "as_array")),
        "PROMPT_CANDIDATE": (FIXTURE / "original_PromptCandidate.rs.txt").read_text(),
        "LOCAL_SHADOW_TYPES": (FIXTURE / "original_LocalShadowTypes.rs.txt").read_text(),
        "ORIGINAL_DIGEST_SOURCE": (FIXTURE / "optimizer_local_shadow_digest.rs").read_text(),
    }
    for name, value in replacements.items():
        marker = "@" + name + "@"
        if text.count(marker) != 1:
            raise ValueError("original driver placeholder inventory differs")
        text = text.replace(marker, value)
    if "@" in text:
        raise ValueError("unsubstituted original driver placeholder")
    path = work / "exact-original-driver.rs"
    with path.open("x") as stream:
        stream.write(text)
    track(report, path)
    return path


def run_admitted(work, rustc, host, manifest, report):
    version = command([rustc, "--version", "--verbose"], work, "01-rustc-version",
                      report, group="original").read_text()
    if not version.startswith("rustc 1.96.0 ") or f"host: {host}\n" not in version:
        raise ValueError("original encoder requires explicit Rust 1.96 on Linux x86_64")
    sha2, closure = prepare_sha2(work, rustc, host, FIXTURE, manifest, report)
    driver = compose_driver(work, report)
    inputs = work / "original-input.bin"
    labels = []
    frame_count = 0
    with inputs.open("xb") as stream:
        for case in cases():
            labels.append(case.label)
            frame_count += len(case.frames)
            stream.write(pack_blob(pack_case(case)))
    if inputs.stat().st_size > LIMIT:
        raise ValueError("original corpus exceeds the unchanged byte limit")
    input_identity = track(report, inputs)
    labels_sha = sha(json.dumps(labels, separators=(",", ":")).encode())
    if (len(labels) != CORPUS_CASES or frame_count != CORPUS_FRAMES
            or labels_sha != LABELS_SHA or input_identity["bytes"] != CORPUS_BYTES
            or input_identity["sha256"] != CORPUS_SHA):
        raise ValueError("complete original stream corpus differs")
    inventory = work / "case-inventory.json"
    write_json(inventory, {"labels": labels, "count": len(labels), "frames": frame_count})
    track(report, inventory)
    report["original_input"] = input_identity
    observed = []
    for index, (name, optimization, overflow) in enumerate((
        ("o0_checked", "0", "yes"), ("o3_unchecked", "3", "no")
    )):
        number = 2 + index * 2
        binary = work / f"original-{name}"
        command([rustc, "--edition=2024", "--crate-name", "frozen_prompt_shadow_encoding_oracle",
                 "-C", f"opt-level={optimization}", "-C", f"overflow-checks={overflow}",
                 "--extern", f"sha2={sha2}", "-L", f"dependency={closure}",
                 "-L", f"native={closure}", driver, "-o", binary],
                work, f"{number:02}-compile-{name}", report, group="original")
        track(report, binary)
        expected = command([binary], work, f"{number + 1:02}-encode-{name}",
                           report, group="original", stdin=inputs)
        seen = 0
        for answer in records(expected):
            if len(answer) < 33 or hashlib.sha256(answer[32:]).digest() != answer[:32]:
                raise ValueError("real original digest or captured preimage differs")
            seen += 1
        if seen != len(labels):
            raise ValueError("original stream count differs")
        observed.append(expected)
    if identity(observed[0])["sha256"] != identity(observed[1])["sha256"]:
        raise ValueError("original overflow/optimization profiles disagree")
    dependency_count = 0 if report["sha2_dependency_mode"] == "verified-custody" else 2
    if (len(report["original_commands"]) != 5
            or len(report.get("dependency_commands", [])) != dependency_count):
        raise ValueError("original process inventory differs")
    report.update(original_cases=len(labels), original_frames=frame_count,
                  original_rust_oracle_executed=True, original_profiles_equal=True,
                  original_preimages_captured=True)
    return inputs, observed[0]


def run_originals(work, rustc, report):
    work = Path(work)
    for path in (
        Path(__file__), HERE / "prompt_local_shadow_encoding_cases.py",
        HERE / "prompt_local_shadow_encoding_dependencies.py",
        HERE / "prompt_local_shadow_encoding_dependency_custody.py",
        Path(command.__code__.co_filename),
        Path(original_toolchain_snapshot.__code__.co_filename),
    ):
        track(report, path)
    manifest = admit_originals(report)
    rustc = Path(rustc).resolve(strict=True)
    if rustc.name != "rustc":
        raise ValueError("the actual compiler executable is required")
    host = "x86_64-unknown-linux-gnu"
    before = original_toolchain_snapshot(rustc, host, report, record_inputs=True)
    write_json(work / "original-toolchain-before.json", before)
    report["original_toolchain"] = {
        "before": track(report, work / "original-toolchain-before.json"), "unchanged": False,
    }
    try:
        return run_admitted(work, rustc, host, manifest, report)
    finally:
        after = original_toolchain_snapshot(rustc, host, report, record_inputs=False)
        write_json(work / "original-toolchain-after.json", after)
        report["original_toolchain"].update(
            after=track(report, work / "original-toolchain-after.json"),
            unchanged=before == after,
        )
        if before != after:
            raise ValueError("the original compiler or complete standard library changed")
