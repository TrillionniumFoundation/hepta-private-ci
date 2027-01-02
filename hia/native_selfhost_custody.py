"""Capture the declared native-selfhost/GNU build and its separate cold preparation.

The prepared source CLI is retained as preparation evidence. It is not the
component producer on this allocator-compatible route. All native admission
continues through the existing current-build and FD consumers.
"""
from pathlib import Path
import sys

import native_source_preparation as preparation

HIA = Path(__file__).resolve().parent
sys.path.insert(0, str(HIA / "tests"))
import fd_admission
from test_network_host_abi import native_inputs


def admit(artifacts):
    artifacts = Path(artifacts).resolve(strict=True)
    build = preparation.decode((artifacts / "build.json").read_bytes())
    preparation.require(
        build.get("schema") == "codex.hia.native-build.v1"
        and build.get("build_mode") == "native-selfhost"
        and build.get("archive_backend") == "gnu-ar-crsD"
        and build.get("object_naming") == "gnu-objcopy-f0"
        and build.get("shared_linking") == "gnu-ld-shared"
        and "native_producer_receipt_sha256" not in build
        and "source_package_framing" not in build,
        "selfhost custody requires the explicit GNU route without a source-CLI claim")
    report = {}
    native_inputs(artifacts / "network_host.so", HIA / "network_host.hepta",
                  "current-locked", report)
    inputs = {Path(path): digest for path, digest in report["inputs"].items()}
    for name in build["toolchain"]["platform_components"]:
        for path, digest in fd_admission.admit(artifacts, name).items():
            preparation.require(path not in inputs or inputs[path] == digest,
                                "conflicting native admission identity")
            inputs[path] = digest
    for path in (Path(__file__).resolve(), Path(fd_admission.__file__).resolve(),
                 Path(preparation.__file__).resolve()):
        inputs[path] = preparation.sha(path.read_bytes())
    return build, report["native_build"], inputs


def capture(prepared, hepta, artifacts, output):
    """Retain and re-admit the actual B1/B2/B3, all locked modules and both FDs."""
    prepared = Path(prepared).resolve(strict=True)
    artifacts = Path(artifacts).resolve(strict=True)
    output = Path(output).absolute()
    preparation.require(not output.exists() and not output.is_symlink()
                        and output.resolve() == output
                        and not any(output.is_relative_to(root) for root in (prepared, artifacts, HIA)),
                        "selfhost custody requires a fresh unlinked directory")
    cold = preparation.admit(prepared, hepta)
    build, admitted, inputs = admit(artifacts)
    preparation.require(build["compiler_sha256"] == cold["identity"]["compiler_sha256"],
                        "actual component compiler differs from the cold preparation")
    inputs.update(cold["inputs"])
    output.mkdir(parents=True, mode=0o700)
    evidence = {}
    for path, digest in sorted(inputs.items()):
        preparation.require(path.is_file() and not path.is_symlink(),
                            "custody input is not a regular unlinked file")
        if path.is_relative_to(prepared):
            relative = Path("preparation") / path.relative_to(prepared)
        elif path.is_relative_to(artifacts):
            relative = Path("native") / path.relative_to(artifacts)
        else:
            preparation.require(path.is_relative_to(HIA), "native input outside HIA source")
            relative = Path("source") / path.relative_to(HIA)
        raw = path.read_bytes()
        preparation.require(preparation.sha(raw) == digest, "native input changed before capture")
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
        evidence[str(relative)] = {"sha256": digest, "bytes": len(raw)}
    copied_cold = preparation.admit(output / "preparation", hepta, relocated=True)
    copied_build, copied_admitted, _ = admit(output / "native")
    preparation.require(preparation.exact(copied_cold["identity"], cold["identity"])
                        and preparation.exact(copied_build, build)
                        and preparation.exact(copied_admitted, admitted),
                        "retained preparation or actual native build differs")
    for path, digest in inputs.items():
        preparation.require(preparation.sha(path.read_bytes()) == digest,
                            "native or preparation input changed during capture")
    for relative, identity in evidence.items():
        raw = (output / relative).read_bytes()
        preparation.require(len(raw) == identity["bytes"]
                            and preparation.sha(raw) == identity["sha256"],
                            "retained native evidence changed during admission")
    return {
        "schema": "codex.hia.native-selfhost-custody.v1", "status": "passed",
        "cold_preparation": {
            "identity": cold["identity"], "preparation_sha256": cold["preparation_sha256"],
            "selection_sha256": cold["selection_sha256"],
            "source_cli_prepared": True, "source_cli_used_for_components": False,
        },
        "component_build": {
            "build_report_sha256": inputs[artifacts / "build.json"],
            "mode": build["build_mode"], "compiler_sha256": build["compiler_sha256"],
            "compiler_revision": build["toolchain"]["revision"],
            "postprocessing": {key: build[key] for key in
                               ("archive_backend", "object_naming", "shared_linking")},
        },
        "native_build": admitted,
        "platform_components": list(build["toolchain"]["platform_components"]),
        "compiler_bootstrap_executed_by_capture": False,
        "whole_native_delivery_qualified": False, "evidence": evidence,
    }, inputs
