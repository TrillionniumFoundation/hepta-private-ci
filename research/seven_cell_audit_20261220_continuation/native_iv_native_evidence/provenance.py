"""Read-only source/build evidence checks; no native or project-code import."""

import hashlib
import json
from pathlib import Path

from review_math import require

NATIVE_NAMES = {
    "CONTRACT.md",
    "README.md",
    "build.py",
    "compiler_gate.py",
    "emitter_ops.py",
    "generate_source.py",
    "iv_entry.py",
    "native_runtime.py",
    "protocol.json",
    "small_limbs.py",
    "source_capsule.py",
    "temporal_iv_w_q8.hepta",
    "verify_native.py",
    "wide_products.py",
}
REFERENCE_NAMES = {
    "CONTRACT_ZH.md",
    "README.md",
    "fixture_cases.py",
    "fraction_oracle.py",
    "freeze.py",
    "protocol.json",
    "reference_iv.py",
    "verify_reference.py",
}
COMPILER_REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
B3_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
DRIVER_SHA = "09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"
HIA_SHA = "d2b2d79b7452c02bd170ecafed3c581b6298ea100741a6f87d4ab958a08a37eb"
EMITTER_SHA = "1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189"


class Reader:
    def __init__(self):
        self.watches = {}

    def raw(self, path):
        path = Path(path).resolve()
        raw = path.read_bytes()
        self.watches[str(path)] = {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
        }
        return raw

    def json(self, path, expected=None):
        raw = self.raw(path)
        if expected is not None:
            require(
                hashlib.sha256(raw).hexdigest() == expected,
                "external pin: " + str(path),
            )
        return json.loads(raw)

    def check(self, path, entry):
        raw = self.raw(path)
        require(
            len(raw) == entry["bytes"]
            and hashlib.sha256(raw).hexdigest() == entry["sha256"],
            "artifact bytes: " + str(path),
        )

    def unchanged(self):
        for path, entry in self.watches.items():
            raw = Path(path).read_bytes()
            require(
                len(raw) == entry["bytes"]
                and hashlib.sha256(raw).hexdigest() == entry["sha256"],
                "changed evidence: " + path,
            )


def source_capsule(reader, directory, pin, names, snapshots):
    manifest_path = directory / "SOURCE_MANIFEST.json"
    manifest = reader.json(manifest_path, pin)
    require(set(manifest["files"]) == names, "complete closed source set")
    commit = manifest["publication_commit"]
    require(
        len(commit) == 40 and all(c in "0123456789abcdef" for c in commit),
        "publication commit",
    )
    for name, entry in manifest["files"].items():
        for root in [directory / "source", *snapshots]:
            reader.check(root / name, entry)
    return manifest


def check_all(args, reader):
    source = source_capsule(
        reader,
        args.source_capsule,
        args.source_pin,
        NATIVE_NAMES,
        [args.build / "source_snapshot", args.native_result / "SOURCE_SNAPSHOT"],
    )
    reference = source_capsule(
        reader,
        args.reference_capsule,
        args.reference_pin,
        REFERENCE_NAMES,
        [args.native_result / "REFERENCE_SNAPSHOT"],
    )
    build = reader.json(args.build / "BUILD_RESULT.json", args.build_pin)
    result = reader.json(args.native_result / "RESULT.json", args.result_pin)
    require(build["status"] == result["status"] == "PASS", "actual stage status")
    require(
        build["source_pin"] == result["source_pin"] == args.source_pin,
        "native source binding",
    )
    require(
        result["reference_pin"] == args.reference_pin
        and result["build_result_pin"] == args.build_pin,
        "external stage binding",
    )
    require(
        build["publication_commit"]
        == result["source_publication"]
        == source["publication_commit"],
        "native publication binding",
    )
    require(
        result["reference_publication"] == reference["publication_commit"],
        "reference publication binding",
    )
    require(
        build["source_unchanged"] and build["compiler_sources_unchanged"],
        "build postcheck",
    )
    require(
        result["native_source_unchanged"]
        and result["reference_source_unchanged"]
        and result["build_inputs_unchanged"],
        "qualification postcheck",
    )
    require(
        not build["postcheck_errors"] and not result["postcheck_errors"],
        "postcheck errors retained",
    )
    require(
        build["compiler_revision"] == COMPILER_REVISION
        and build["compiler_sha256"] == B3_SHA,
        "qualified B3",
    )
    require(
        build["driver_sha256"] == DRIVER_SHA and build["emitter_sha256"] == EMITTER_SHA,
        "driver/emitter",
    )
    require(build["generated_sha256"] == HIA_SHA, "published HIA identity")
    require(build["library"] == "libtemporal_iv_w_q8.so", "separate-W native library")
    library = reader.raw(args.build / build["library"])
    require(
        hashlib.sha256(library).hexdigest()
        == build["library_sha256"]
        == result["library_sha256"],
        "actual library bytes",
    )
    require(
        len(library) == build["library_bytes"] and library[:4] == b"\x7fELF",
        "library size/format",
    )
    require(
        hashlib.sha256(reader.raw(args.build / "B3.image.bin")).hexdigest() == B3_SHA,
        "actual bootstrap snapshot",
    )
    require(
        hashlib.sha256(reader.raw(args.build / "pinned_emitter.py")).hexdigest()
        == EMITTER_SHA,
        "actual emitter snapshot",
    )
    for path, entry in build["compiler_module_sources"].items():
        reader.check(args.build / "compiler_source_snapshot" / path, entry)
    child = build["compiler_child_source"]
    reader.check(args.build / "compiler_source_snapshot" / child["path"], child)
    require(
        build["compiler_receipt"]["runner_sha256"] == child["sha256"],
        "actual compiler runner",
    )
    for directory in (args.build, args.native_result):
        require(
            reader.raw(directory / "SOURCE_MANIFEST.json")
            == reader.raw(args.source_capsule / "SOURCE_MANIFEST.json"),
            "copied native manifest",
        )
    require(
        reader.raw(args.native_result / "REFERENCE_MANIFEST.json")
        == reader.raw(args.reference_capsule / "SOURCE_MANIFEST.json"),
        "copied reference manifest",
    )
    require(
        reader.raw(args.native_result / "BUILD_RESULT.json")
        == reader.raw(args.build / "BUILD_RESULT.json"),
        "copied build result",
    )
    protocol = json.loads(reader.raw(args.source_capsule / "source/protocol.json"))
    ref_protocol = json.loads(
        reader.raw(args.reference_capsule / "source/protocol.json")
    )
    compile_intent = reader.json(args.build / "COMPILER_INTENT.json")
    compile_outcome = reader.json(args.build / "COMPILER_OUTCOME.json")
    link = reader.json(args.build / "LINK_OUTCOME.json")
    require(
        compile_intent["child_runner_sha256"] == child["sha256"],
        "compiler intent origin",
    )
    require(
        compile_outcome["status"] == "PASS"
        and compile_outcome["driver_returned_successfully"],
        "actual compiler completion",
    )
    require(link["returned"] and link["returncode"] == 0, "actual linker completion")
    for name, entry in compile_outcome["retained_driver_artifacts"].items():
        reader.check(args.build / name, entry)
    require(not compile_outcome["artifact_read_errors"], "compiler artifact retention")
    return (
        source,
        reference,
        build,
        result,
        protocol,
        ref_protocol,
        compile_outcome,
        link,
    )
