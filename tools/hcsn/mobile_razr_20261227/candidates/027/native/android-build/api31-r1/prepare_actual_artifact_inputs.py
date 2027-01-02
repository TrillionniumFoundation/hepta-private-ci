#!/usr/bin/env python3
"""Gather the frozen eight runtimes and execute the original APK-input preparer.

The preparer invokes readelf only. No build, signing, installation, phone access,
Android library execution, or application/HTP qualification is performed here.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import types

COLLECTOR = (11483, "4fe2813f5dd83b693a75ef0dc0d5e78cef30a40c5f121d720219c247531e7b88")
PREPARER = (7995, "e9e9d2156e8ec735655990a43ae93efcb7c9172035fb79fd8a15ba314b1a98fe")
JAVA = {
    "LeasedStemHtpArtifacts.java": (10682, "d9ad8188b55deaf63e006dedbc2b5bdc25697ee754cc6f2bd6e86a0b441aa5c8"),
    "LeasedStemHtpConfig.java": (3685, "210666774fd23cd56dabd0844b1749a2bfd6e41d45059c5f0b05679ea6d158b5"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("collector", "preparer", "source-root", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    helper_raw = args.collector.read_bytes()
    if (len(helper_raw), hashlib.sha256(helper_raw).hexdigest()) != COLLECTOR:
        raise ValueError("fixed collector helper identity differs")
    h = types.ModuleType("fixed_native_readback_helpers")
    h.__file__ = str(args.collector.resolve())
    exec(compile(helper_raw, h.__file__, "exec"), h.__dict__)
    out = args.out.absolute()
    h.need(out.parent == h.R and out.name.startswith("continuation028-htp-artifact-inputs-")
           and not out.exists() and not out.is_symlink(), "fresh dedicated artifact-input directory required")
    before = {}

    def retain(path, expected, maximum=128*1024*1024):
        path = Path(path).absolute()
        raw = h.read(path, expected, maximum)
        before[str(path)] = {"path": str(path), "bytes": len(raw), "sha256": h.sha(raw)}
        return raw

    def emit(path, raw):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        h.read(path, (len(raw), h.sha(raw)), max(8*1024*1024, len(raw)))
        return {"path": str(path), "bytes": len(raw), "sha256": h.sha(raw)}

    native = h.unique_json(retain(h.BUILD / "BUILD-RESULT.json", h.RESULT_PIN))
    h.need(native["schema"] == "hepta.htp316.android-native-build.v1" and native["passed"] is True
           and native["model_sha256"] == h.STEM and native["phone_head_sha256"] == h.HEAD
           and native["actual_qnn_execution"] is False and native["app_integration_qualified"] is False,
           "fixed successful baseline build required")
    manifest = h.unique_json(retain(h.BUILD / "BUILD-MANIFEST.json", h.pin(native["artifact_manifest"])))
    evidence = retain(h.BUILD / "NATIVE-SOURCE-MANIFEST.json", h.pin(native["source_manifest"]))
    source = h.unique_json(evidence)
    jni = retain(h.BUILD / h.SONAME, h.pin(native["jni"]))
    marker_raw = h.read(h.BUILD / "BUILD-COMPLETE.json", maximum=65536)
    marker = h.unique_json(retain(h.BUILD / "BUILD-COMPLETE.json", (len(marker_raw), h.sha(marker_raw))))
    h.need(marker["schema"] == "hepta.htp316.android-build-complete.v1" and marker["passed"] is True
           and h.pin(marker["result"]) == h.RESULT_PIN and marker["manifest"] == native["artifact_manifest"]
           and marker["jni"] == native["jni"] and marker["device_execution"] is False,
           "actual native completion linkage")
    h.need(manifest["target"] == source["target"] == h.TARGET and manifest["model_sha256"] == h.STEM
           and manifest["phone_head_sha256"] == h.HEAD and manifest["source_manifest"] == native["source_manifest"]
           and manifest["jni"]["sha256"] == h.sha(jni), "API31 baseline manifest linkage")
    descriptor_id = native["source_inputs"][0]
    descriptor = h.unique_json(retain(Path(descriptor_id["path"]), h.pin(descriptor_id)))
    h.need(descriptor["target"] == h.TARGET and manifest["descriptor_sha256"] == descriptor_id["sha256"]
           == source["descriptor_sha256"] and descriptor["known_pins"]["runtime"] == manifest["sdk"],
           "actual descriptor/runtime linkage")
    preparer_raw = retain(args.preparer, PREPARER)
    java = {name: retain(args.source_root / "org/trillionnium/hepta/local" / name, expected)
            for name, expected in JAVA.items()}
    retain(args.collector, COLLECTOR)
    inventory = re.findall(r'\{"(arm64|dsp)","([A-Za-z0-9_.]+)","([0-9]+)","([0-9a-f]{64})"\}',
                           java["LeasedStemHtpArtifacts.java"].decode())
    current = {item["name"]: item for item in manifest["sdk"]}
    h.need(len(inventory) == len(current) == len(manifest["sdk"]) == 8
           and set(current) == {row[1] for row in inventory}, "exact eight frozen libraries")
    for domain, name, length, digest in inventory:
        h.need(current[name]["domain"] == domain and h.pin(current[name]) == (int(length), digest),
               "current runtime must equal fixed App source pin: " + name)
    out.mkdir(mode=0o700)
    record = {"schema": "hepta.htp316.actual-artifact-input-preparation-wrapper.v1",
              "passed": False, "scope": "HOST_APK_INPUT_PREPARATION_ONLY", "device_operations": 0,
              "actual_android_execution": False, "actual_qnn_execution": False,
              "apk_built": False, "apk_signed": False, "apk_installed": False,
              "business_adoption_allowed": False, "commands": []}
    try:
        script = out / "source/prepare_htp_artifact_bundle.py"
        emit(script, preparer_raw)
        source_root = out / "source/java"
        for name, raw in java.items():
            emit(source_root / "org/trillionnium/hepta/local" / name, raw)
        snapshot_jni = out / "native" / h.SONAME
        snapshot_evidence = out / "native/NATIVE-SOURCE-MANIFEST.json"
        emit(snapshot_jni, jni)
        emit(snapshot_evidence, evidence)
        gathered = []
        for domain, name, length, digest in inventory:
            original = Path(current[name]["path"])
            raw = retain(original, (int(length), digest))
            copied = emit(out / "gathered" / domain / name, raw)
            gathered.append({"domain": domain, "name": name, "original": before[str(original)], "snapshot": copied})
        emit(out / "GATHERED-INPUTS.json", h.encoded({"schema": "hepta.htp316.exact-runtime-gather.v1", "inputs": gathered}))
        artifact = out / "artifact-bundle"
        argv = [sys.executable, "-I", "-B", str(script), "--source-root", str(source_root),
                "--jni", str(snapshot_jni), "--jni-sha256", h.sha(jni),
                "--native-source-manifest", str(snapshot_evidence), "--native-source-manifest-sha256", h.sha(evidence),
                "--arm64-dir", str(out / "gathered/arm64"), "--dsp-dir", str(out / "gathered/dsp"), "--out", str(artifact)]
        started = time.monotonic_ns()
        process = subprocess.run(argv, capture_output=True, timeout=180, check=False)
        record["commands"].append({"argv": argv, "rc": process.returncode, "started_monotonic_ns": started,
            "finished_monotonic_ns": time.monotonic_ns(), "timeout_seconds": 180,
            "stdout": emit(out / "prepare-original.stdout", process.stdout),
            "stderr": emit(out / "prepare-original.stderr", process.stderr)})
        h.need(process.returncode == 0, "original preparer failed; raw logs retained")
        report_raw = h.read(artifact / "PACKAGING-INPUTS.json", maximum=1024*1024)
        report = h.unique_json(report_raw)
        h.need(report["schema"] == "hepta.027-htp-apk-input-preparation.v1" and report["prepared"] is True
               and report["actual_jni_sha256"] == h.sha(jni) and report["native_source_evidence_sha256"] == h.sha(evidence)
               and report["apk_built"] is False and report["android_executed"] is False and report["htp_executed"] is False,
               "original preparer scope and linkage")
        expected_outputs = {"lib/arm64-v8a/" + h.SONAME: h.pin(native["jni"])}
        for domain, name, length, digest in inventory:
            prefix = "lib/arm64-v8a/" if domain == "arm64" else "assets/hcsn/leased316-htp/qnn237/dsp/"
            expected_outputs[prefix + name] = (int(length), digest)
        app_manifest_name = "assets/hcsn/leased316-htp-artifacts.v1.json"
        h.need(set(report["outputs"]) == set(expected_outputs) | {app_manifest_name}, "exact ten APK input assets")
        for relative, expected in expected_outputs.items():
            h.need(h.pin(report["outputs"][relative]) == expected, "reported APK input identity")
            h.read(artifact / relative, expected, maximum=128*1024*1024)
        app_manifest = h.unique_json(h.read(artifact / app_manifest_name, h.pin(report["outputs"][app_manifest_name])))
        h.need(app_manifest["model_sha256"] == h.STEM and app_manifest["phone_head_sha256"] == h.HEAD
               and app_manifest["jni"]["sha256"] == h.sha(jni)
               and app_manifest["jni"]["source_manifest_sha256"] == h.sha(evidence), "App artifact manifest linkage")
        for path, identity in before.items():
            h.read(Path(path), h.pin(identity), maximum=128*1024*1024)
        removed = []
        for item in gathered:
            identity = item["snapshot"]
            path = Path(identity["path"])
            h.read(path, h.pin(identity), maximum=128*1024*1024)
            path.unlink()
            removed.append(identity)
        for domain in ("arm64", "dsp"):
            (out / "gathered" / domain).rmdir()
        (out / "gathered").rmdir()
        record.update(passed=True, original_inputs_unchanged=True,
            original_packaging_inputs={"path": str(artifact / "PACKAGING-INPUTS.json"), "bytes": len(report_raw), "sha256": h.sha(report_raw)},
            artifact_bundle=str(artifact), apk_input_count=10, redundant_gather_snapshots_removed=removed,
            reclaimed_bytes=sum(item["bytes"] for item in removed))
    except Exception as error:
        record.update(error_type=type(error).__name__, error=str(error))
    record["inputs"] = list(before.values())
    result = emit(out / "RESULT.json", h.encoded(record))
    if record["passed"]:
        emit(out / "PREPARATION-COMPLETE.json", h.encoded({"passed": True, "result": result,
             "artifact_bundle": record["artifact_bundle"], "business_qualification": False}))
    print(json.dumps({"passed": record["passed"], "result": result,
                      "artifact_bundle": record.get("artifact_bundle"), "device_operations": 0}, sort_keys=True))
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
