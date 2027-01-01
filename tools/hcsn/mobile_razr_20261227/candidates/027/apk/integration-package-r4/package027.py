#!/usr/bin/env python3
"""Unsigned 027 transition package from actual pinned build outputs.

Never signs, installs, contacts a device or grants runtime admission.
Preserved prior payload is an integration baseline, not final LLM retirement.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import signal
import stat
import struct
import subprocess
import sys
import time
import types
import xml.etree.ElementTree as ET
import zipfile

SCHEMA = "hepta.027-unsigned-apk-inputs.v1"
RESULT_SCHEMA = "hepta.027-unsigned-apk-build.v1"
PARENT_RECORD = (9854, "4306751177509fc35f144a1cbc2b62abc51698f7e2adde479bd361cd5346d2ca")
PARENT_JAR = (8343561, "860d6402e95fa6de28ab1eaa8920c7c3d9541521663afc017ac9318b699cec91")
PARENT_APK = (58918768, "7f6ede0756bab4a3efd980ee90527cff41b1c3821bdc9367b70ddd3b52f59265")
PARENT_MANIFEST = (4894, "ca2c5d17a20275b3677c82f43ca643883fdee16e770877ecbce71f50ae767c63")
PARENT_BUILDER = (27958, "beccf3d2958785e2dd3b0d8635fe3b47ff5118e76be2e481809ec573f07444d7")
TOOLCHAIN_SHA = "80b1602869141549f43f2038be756c0fef3a627e2a5e6c94dde6b10fcfdc0b5a"
SUPPORT018_SHA = "54c82cfa2753a8eb9462c66494f1bd530b5c6b409ed82359a32cf7290cf287cf"
OVERLAY_ENTRY = (19722, "450b7cb5bef143c4608399adcd4fef4e621cef8a02aac703eb5dacc6d6b67a87")
NATIVE_ENTRY = (37407, "1fc711429d388f088030c3f3ca6a3a6a56794892d230ade04efa0420a54f5791")
NATIVE_TARGET = "aarch64-none-linux-android31"
MIN_ANDROID_API = 31
SOURCE_MANIFEST = (12298, "905a6b40961e24f033f76a058271b5b067230bf1375ae3b799b21bf29bf941af")
SOURCE_PREFIX = "tools/hcsn/mobile_razr_20261227/candidates/027/java/"
VERSION_CODE = 568766027
VERSION_NAME = "0.568766027.0-hcsn-local-bg"
NS = "{http://schemas.android.com/apk/res/android}"
SESSION = "org/trillionnium/hepta/local/GeneralAppSession"
QUEUE = "org/trillionnium/hepta/local/TaskCancellationQueue"
JNI_NAME = "libhepta_leased316_htp.so"
SDK_BUILD = "v2.37.0.250724175447_124859"
STEM = "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
HEAD = "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
PROTECTED_PAYLOADS = {
    "assets/hcsn/leased-stem/leased-stem-java-f64.bin": (151768, STEM),
    "assets/hcsn/leased-stem/phone-readout-edited.f32le": (7952, HEAD),
    "lib/arm64-v8a/libhepta_hia_leased316.so": (12312, "3bd6d71f607ff5fa3a66b1332ef7c2675a9ba6fcec299062ab1a8e959ac9fa96"),
}
APK_REPLACEMENTS = {"AndroidManifest.xml", "classes.dex", "assets/hepta-build-identity.json"}
REQUIRED_TOOLS = ("java", "android_jar", "d8_jar", "aapt2", "base_resources", "zipalign")
SUPPORT_KEYS = ("builder016", "synthetic_closure", "json_abi_scanner", "hia_checker")
QNN_ARM64_NAMES = ("libQnnHtp.so", "libQnnHtpPrepare.so", "libQnnHtpV79Stub.so", "libQnnSystem.so", "libHeptaFp32Prepare.so")
QNN_DSP_NAMES = ("libQnnHtpV79.so", "libQnnHtpV79Skel.so", "libHeptaFp32Htp.so")
ALLOWED_NEW_PAYLOADS = ({"lib/arm64-v8a/" + name for name in (*QNN_ARM64_NAMES, JNI_NAME)}
                        | {"assets/hcsn/leased316-htp/qnn237/dsp/" + name for name in QNN_DSP_NAMES}
                        | {"assets/hcsn/leased316-htp-artifacts.v1.json"})


def need(value, why):
    if not value:
        raise RuntimeError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(RuntimeError("nonfinite JSON")))


def same_pin(value, expected):
    return isinstance(value, dict) and type(value.get("bytes")) is int and value["bytes"] == expected[0] and value.get("sha256") == expected[1]


def file_id(path):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "absolute ordinary input path required")
    resolved = path.resolve(strict=True)
    fd = os.open(resolved, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= 1024 * 1024 * 1024, "bounded regular file required")
        digest = hashlib.sha256()
        count = 0
        while True:
            block = stream.read(1024 * 1024)
            if not block:
                break
            count += len(block)
            digest.update(block)
        after = os.fstat(stream.fileno())
    fields = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    need(fields(before) == fields(after) and count == before.st_size and path.resolve(strict=True) == resolved,
         "input changed while reading")
    return {"path": str(path), "resolved_path": str(resolved), "bytes": count, "sha256": digest.hexdigest()}


class Inputs:
    def __init__(self):
        self.observed = {}

    def check(self, ref, expected=None):
        need(isinstance(ref, dict) and isinstance(ref.get("path"), str)
             and isinstance(ref.get("sha256"), str) and re.fullmatch("[0-9a-f]{64}", ref["sha256"]), "complete file hash pin required")
        need("bytes" not in ref or type(ref["bytes"]) is int and ref["bytes"] >= 0, "ordinary optional historical byte count required")
        actual = file_id(ref["path"])
        need(actual["sha256"] == ref["sha256"] and ("bytes" not in ref or actual["bytes"] == ref["bytes"]), "input pin differs: " + ref["path"])
        if expected is not None:
            need(same_pin(actual, expected), "fixed original identity differs: " + ref["path"])
        if actual["path"] in self.observed:
            need(self.observed[actual["path"]] == actual, "input identity changed")
        self.observed[actual["path"]] = actual
        return Path(actual["resolved_path"])

    def read(self, ref, maximum=16 * 1024 * 1024, expected=None):
        path = self.check(ref, expected)
        observed = self.observed[ref["path"]]
        need(observed["bytes"] <= maximum, "bounded input required: " + str(path))
        raw = path.read_bytes()
        need(pin(raw) == {key: observed[key] for key in ("bytes", "sha256")}, "input changed after pin check")
        return raw

    def sibling(self, parent, name, ref, maximum=16 * 1024 * 1024):
        need(name and "/" not in name and "\\" not in name and name not in (".", ".."), "ordinary sibling name")
        return self.read({"path": str(parent / name), "bytes": ref["bytes"], "sha256": ref["sha256"]}, maximum)

    def recheck(self):
        for expected in self.observed.values():
            need(file_id(expected["path"]) == expected, "input changed during build: " + expected["path"])


def zip_items(raw):
    need(len(raw) <= 512 * 1024 * 1024, "bounded archive required")
    result = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(len(archive.infolist()) <= 20000, "bounded archive inventory")
        for item in archive.infolist():
            name = item.filename
            need(name and not name.startswith("/") and ".." not in name.split("/") and "\\" not in name
                 and name not in result and "\0" not in name, "ordinary unique archive member required")
            mode = item.external_attr >> 16
            need(not stat.S_ISLNK(mode) and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and not item.flag_bits & 1 and 0 <= item.file_size <= 128 * 1024 * 1024,
                 "ordinary bounded archive member required")
            total += item.file_size
            need(total <= 768 * 1024 * 1024, "bounded inflated archive required")
            result[name] = archive.read(item)
    return result


def family(name, roots):
    return next((root for root in roots if name == root + ".class" or name.startswith(root + "$") and name.endswith(".class")), None)


def class_delta(old, new, roots):
    need(roots and len(roots) == len(set(roots)) and SESSION not in roots and QUEUE not in roots, "exact distinct candidate class families required")
    need(all(name.endswith(".class") for name in old) and all(name.endswith(".class") for name in new), "class-only application archives required")
    need(all(root + ".class" in new for root in roots), "declared production class missing")
    need(SESSION + ".class" in old and SESSION + "$Run.class" in old and QUEUE + ".class" in old, "original Session/Run/Queue required")
    delta = []
    for name in sorted(set(old) | set(new)):
        before, after = old.get(name), new.get(name)
        if before == after:
            continue
        need(name == SESSION + ".class" or family(name, roots), "class delta outside declared families: " + name)
        if after is not None and name != SESSION + ".class":
            need(len(after) >= 8 and after[:4] == b"\xca\xfe\xba\xbe" and struct.unpack_from(">H", after, 6)[0] == 52,
                 "new candidate class must target Java 8")
        need(not (name == SESSION + ".class" and (before is None or after is None)), "existing Session must be amended in place")
        delta.append({"name": name, "kind": "added" if before is None else "removed" if after is None else "modified",
                      "parent": None if before is None else pin(before), "candidate": None if after is None else pin(after)})
    need(any(row["name"] == SESSION + ".class" for row in delta), "actual original owner-loop amendment missing")
    protected = [name for name in old if name.startswith(SESSION + "$") or family(name, [QUEUE])]
    need(all(new.get(name) == old[name] for name in protected), "original Session nested / Queue family changed")
    return {"schema": "hepta.027-actual-class-delta.v1", "parent_class_count": len(old), "candidate_class_count": len(new),
            "added": sum(row["kind"] == "added" for row in delta), "modified": sum(row["kind"] == "modified" for row in delta),
            "removed": sum(row["kind"] == "removed" for row in delta), "unchanged": len(old) - sum(row["kind"] != "added" for row in delta),
            "entries": delta, "original_session_nested_and_queue_preserved": True}


def manifest_version(raw):
    text = raw.decode("utf-8", "strict")
    before = ET.fromstring(text)
    need(before.get(NS + "versionCode") == "568766026"
         and before.get(NS + "versionName") == "0.568766026.0-hcsn-local-bg", "original manifest version differs")
    sdk = before.findall("uses-sdk")
    need(len(sdk) == 1 and sdk[0].get(NS + "minSdkVersion") == "30"
         and sdk[0].get(NS + "targetSdkVersion") == "35", "fixed parent Android API boundary required")
    need(text.count('android:minSdkVersion="30"') == 1, "unique explicit parent minSdk required")
    for name in ("versionCode", "versionName"):
        need(text.count('android:' + name + '="' + before.get(NS + name) + '"') == 1, "unique literal manifest version required")
    updated = text.replace('android:versionCode="568766026"', 'android:versionCode="' + str(VERSION_CODE) + '"')
    updated = updated.replace('android:versionName="0.568766026.0-hcsn-local-bg"', 'android:versionName="' + VERSION_NAME + '"')
    updated = updated.replace('android:minSdkVersion="30"', 'android:minSdkVersion="31"')
    after = ET.fromstring(updated)
    need(after.get(NS + "versionCode") == str(VERSION_CODE) and after.get(NS + "versionName") == VERSION_NAME, "candidate manifest version differs")
    for name in ("versionCode", "versionName"):
        after.set(NS + name, before.get(NS + name))
    after_sdk = after.findall("uses-sdk")
    need(len(after_sdk) == 1 and after_sdk[0].get(NS + "minSdkVersion") == str(MIN_ANDROID_API), "native minimum API not declared")
    after_sdk[0].set(NS + "minSdkVersion", "30")
    need(ET.tostring(before) == ET.tostring(after), "manifest changed outside version and explicit native minimum API")
    need(not any(node.get(NS + "name") == "android.permission.INTERNET" for node in before.iter()), "INTERNET permission forbidden")
    return updated.encode()


def manifest_changes(original, updated):
    need(manifest_version(original) == updated, "manifest delta does not match declared transformation")
    before, after = ET.fromstring(original), ET.fromstring(updated)
    return {"schema": "hepta.027-explicit-manifest-delta.v1", "parent": pin(original), "candidate": pin(updated),
            "changes": [{"element": "manifest", "attribute": name, "before": before.get(NS + name), "after": after.get(NS + name)}
                        for name in ("versionCode", "versionName")]
                       + [{"element": "uses-sdk", "attribute": "minSdkVersion", "before": "30", "after": str(MIN_ANDROID_API)}],
            "native_target": NATIVE_TARGET, "target_sdk_unchanged": 35,
            "permissions_queries_components_and_other_attributes_unchanged": True,
            "phone_api_and_runtime_compatibility_verified": False}


def combine_payloads(base, additions, replacements):
    need(set(additions) == ALLOWED_NEW_PAYLOADS, "exact declared JNI/QNN payload names required")
    need(set(replacements) == APK_REPLACEMENTS, "exact manifest / application DEX / build identity replacement set required")
    need(not set(additions) & APK_REPLACEMENTS, "native addition cannot replace an application entry")
    need(APK_REPLACEMENTS <= set(base), "original application entries missing")
    result = dict(base)
    retained_requested = []
    for name, raw in additions.items():
        if name in base:
            need(base[name] == raw, "existing native/model payload would be replaced: " + name)
            retained_requested.append(name)
        else:
            result[name] = raw
    result.update(replacements)
    need(set(base) <= set(result) and all(result[name] == raw for name, raw in base.items() if name not in APK_REPLACEMENTS),
         "existing model, native, HIA, dependency DEX or resource changed")
    changed = {name for name in base if base[name] != result[name]}
    need(changed == APK_REPLACEMENTS, "unexpected application replacement delta")
    return result, {"schema": "hepta.027-actual-apk-payload-delta.v1",
                    "parent_entry_count": len(base), "candidate_entry_count": len(result),
                    "added": {name: pin(result[name]) for name in sorted(set(result) - set(base))},
                    "replaced": {name: {"parent": pin(base[name]), "candidate": pin(result[name])} for name in sorted(changed)},
                    "requested_native_entries_already_identical": retained_requested,
                    "preserved": {name: pin(base[name]) for name in sorted(base) if name not in APK_REPLACEMENTS},
                    "removed": [], "all_prior_model_hia_and_dependency_dex_bytes_preserved": True,
                    "final_old_llm_retirement_complete": False}


def load_module(path, name, source):
    # Execute precisely the already pinned source, never a timestamp-valid .pyc.
    need(isinstance(source, bytes), "verified support source bytes required")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def load_overlay(cfg, parent, inputs):
    raw = inputs.read(cfg["overlay_result"])
    root = Path(cfg["overlay_result"]["path"]).resolve(strict=True).parent
    report = parse(raw)
    need(report.get("schema") == "hepta.027-java-overlay-build.v1" and report.get("passed") is True
         and report.get("original_026_jar_amended") is True and report.get("complete_java_overlay_compiled") is True
         and report.get("target_bytecode_major") == 52 and report.get("production_sources_compiled") == 21
         and report.get("jdk_release_platform") == 8 and report.get("android_jar_is_java_bootstrap") is False
         and report.get("source_encoding") == "UTF-8" and report.get("empty_sourcepath_verified") is True
         and report.get("original_inputs_unchanged") is True, "actual complete fixed Java overlay build required")
    need(same_pin(report["inputs"]["entry"], OVERLAY_ENTRY) and same_pin(report["inputs"]["original_026_jar"], PARENT_JAR)
         and same_pin(report["inputs"]["source_manifest"], SOURCE_MANIFEST), "overlay fixed source / parent binding differs")
    marker_ref = file_id(root / "BUILD-COMPLETE.json")
    marker = parse(inputs.read(marker_ref))
    need(marker == {"result": pin(raw), "jar": report["output_jar"]}, "overlay completion marker differs")
    inputs.sibling(root / "inputs", "build_java_overlay.py", report["inputs"]["entry"])
    probe = report["java8_bootstrap_probe"]
    need(probe.get("host_jvm_executed") is True and probe.get("included_in_production_jar") is False,
         "actual Java8 bootstrap probe completion required")
    inputs.sibling(root / "bootstrap-probe", "HtpJava8BootstrapProbe.java", probe["source"])
    inputs.sibling(root / "bootstrap-probe-classes", "HtpJava8BootstrapProbe.class", probe["class"])
    need(inputs.sibling(root / "commands", "execute-java8-bootstrap-probe.stdout", probe["stdout"]) == b"JDK8_BOOTSTRAP_UTF8_OK\n",
         "actual bootstrap runtime assertion output differs")
    source_raw = inputs.sibling(root / "sources", "APP-INTEGRATION-SOURCE-r7.json", report["inputs"]["source_manifest"])
    source_manifest = parse(source_raw)
    need(source_manifest.get("schema") == "hepta.027-app-owner-integration-source.v7" and len(source_manifest["files"]) == 21,
         "fixed 21-source manifest required")
    sources = {}
    for row in source_manifest["files"] + source_manifest["build_tools"]:
        need(row["path"].startswith(SOURCE_PREFIX), "production source prefix differs")
        relative = row["path"][len(SOURCE_PREFIX):]
        need(".." not in relative.split("/") and relative not in sources, "unique ordinary source path")
        source = inputs.read({"path": str(root / "sources" / relative), "bytes": row["bytes"], "sha256": row["sha256"]})
        need(report["inputs"]["sources"].get(relative) == pin(source), "compiled source binding differs")
        sources[relative] = source
    jar = inputs.sibling(root, "hepta-027-classes.jar", report["output_jar"], 128 * 1024 * 1024)
    old = zip_items(inputs.read(parent["compiled_jar"], 128 * 1024 * 1024, PARENT_JAR))
    new = zip_items(jar)
    roots = sorted(name[len("source/"):-5] for name in sources if name.startswith("source/") and name.endswith(".java"))
    delta = class_delta(old, new, roots)
    preservation = report["preservation"]
    need(preservation["original_entries"] == len(old) and preservation["output_entries"] == len(new)
         and preservation["original_session_nested_bytes_preserved"] is True and preservation["original_queue_bytes_preserved"] is True,
         "overlay class preservation record differs")
    compiled = {name: pin(data) for name, data in new.items() if family(name, roots)}
    need(compiled == preservation["compiled_entries"], "actual candidate class bytes differ from compiled output")
    for key in ("original_session_nested_entries", "original_queue_entries"):
        need(all(name in old and old[name] == new.get(name) and pin(old[name]) == declared for name, declared in preservation[key].items()),
             "preserved original class differs from build record")
    commands = report["commands"]
    need(commands and all(row.get("exit_code") == 0 and row.get("timed_out") is False for row in commands)
         and all(sum(row.get("name") == name for row in commands) == 1 for name in
                 ("compile-production-overlay", "compile-java8-bootstrap-probe", "execute-java8-bootstrap-probe")),
         "actual overlay command completion required")
    return {"root": root, "report": report, "jar": jar, "jar_path": root / "hepta-027-classes.jar",
            "source_manifest": source_manifest, "sources": sources, "delta": delta, "roots": roots}


def load_native_build(cfg, inputs):
    complete = parse(inputs.read(cfg["native_complete"]))
    need(complete.get("schema") == "hepta.htp316.android-build-complete.v1" and complete.get("passed") is True,
         "completed baseline native build required; model candidates need separate integration")
    native_result = parse(inputs.read(complete["result"]))
    artifact = parse(inputs.read(complete["manifest"]))
    need(native_result.get("schema") == "hepta.htp316.android-native-build.v1" and native_result.get("passed") is True
         and native_result.get("original_sdk_descriptor_reverified") is True
         and native_result.get("model_sha256") == STEM and native_result.get("phone_head_sha256") == HEAD,
         "actual baseline native result required")
    need(artifact.get("schema") == "hepta.htp316.android-native-build.v1" and artifact.get("passed") is True
         and artifact.get("model_sha256") == STEM and artifact.get("phone_head_sha256") == HEAD
         and artifact.get("sdk_build") == SDK_BUILD and artifact.get("target") == NATIVE_TARGET
         and artifact.get("actual_android_target_link") is True and artifact.get("actual_javac_header_generation") is True
         and artifact.get("actual_readelf_observation") is True and artifact.get("new_jni_loads_16k_verified") is True,
         "native compiler / model / Android target binding differs")
    need("scoped_candidate" not in artifact and "candidate_build_input" not in artifact,
         "edited candidate cannot enter fixed baseline package")
    need(native_result["artifact_manifest"] == complete["manifest"] and native_result["jni"] == complete["jni"],
         "native completion result bindings differ")
    jni = inputs.read(complete["jni"], 8 * 1024 * 1024)
    need(pin(jni) == {"bytes": artifact["jni"]["bytes"], "sha256": artifact["jni"]["sha256"]}
         and artifact["jni"]["name"] == JNI_NAME, "actual built JNI differs")
    need(len(jni) >= 64 and jni[:7] == b"\x7fELF\x02\x01\x01" and struct.unpack_from("<HHI", jni, 16) == (3, 183, 1),
         "actual AArch64 shared JNI required")
    for marker in (b"HOST_FIXTURE_", b"HtpJavaHostTests", b"libhepta_host_failures_only", b"host_test_failure_fixture_only"):
        need(marker not in jni, "HOST failure JNI forbidden")
    methods = ("nativeAllocate", "nativeOpen", "nativeBeginEvent", "nativeDense", "nativeRetire", "nativeClose")
    exports = sorted("Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_" + name for name in methods)
    need(artifact["jni"]["exports"] == exports and artifact.get("receipt_schema") == "hepta.htp-dense-jni.receipt.v1",
         "actual JNI export / receipt inventory differs")
    native_source = inputs.read(artifact["source_manifest"])
    source_record = parse(native_source)
    need(native_result["source_manifest"] == artifact["source_manifest"]
         and artifact["jni"]["source_manifest_sha256"] == sha(native_source)
         and source_record.get("schema") == "hepta.htp316.native-source-manifest.v1"
         and source_record.get("model_sha256") == STEM and source_record.get("phone_head_sha256") == HEAD
         and source_record.get("target") == NATIVE_TARGET and source_record.get("sdk_build") == SDK_BUILD
         and source_record.get("runtime_weights_edited") is False and source_record.get("jni_host_test_sources_included") is False
         and "scoped_candidate" not in source_record, "native source evidence differs")
    need(native_result["commands"] and all(row.get("rc") == 0 and not row.get("timed_out", False) for row in native_result["commands"])
         and sum(row.get("name") == "link-android-jni" for row in native_result["commands"]) == 1, "actual Android link completion required")
    native_root = Path(complete["result"]["path"]).resolve(strict=True).parent
    descriptor_ref = file_id(native_root / "INPUT-DESCRIPTOR.json")
    descriptor = parse(inputs.read(descriptor_ref, 128 * 1024 * 1024))
    need(descriptor_ref["sha256"] == artifact.get("descriptor_sha256") == source_record.get("descriptor_sha256")
         and descriptor.get("schema") == "hepta.htp316.android-build-inputs.v1"
         and descriptor.get("target") == NATIVE_TARGET and descriptor.get("sdk_build") == SDK_BUILD
         and descriptor.get("model_sha256") == STEM and descriptor.get("phone_head_sha256") == HEAD,
         "native completion must bind the current explicit API31 baseline descriptor")
    recipe_ref = {"path": str(native_root / "recipe/build_android_jni.py"), "bytes": NATIVE_ENTRY[0], "sha256": NATIVE_ENTRY[1]}
    inputs.check(recipe_ref, NATIVE_ENTRY)
    need(source_record["original_inputs"] == native_result["source_inputs"]
         and sum(same_pin(row, NATIVE_ENTRY) for row in native_result["source_inputs"]) == 1,
         "exact frozen baseline native recipe entry missing")
    return {"complete": complete, "result": native_result, "artifact": artifact, "source": source_record,
            "jni": jni, "source_sha256": sha(native_source)}


def load_prepared_payloads(cfg, overlay, native, inputs):
    preparation = parse(inputs.read(cfg["prepared_payloads"]))
    prepared_root = Path(cfg["prepared_payloads"]["path"]).resolve(strict=True).parent
    jni = native["jni"]
    need(preparation.get("schema") == "hepta.027-htp-apk-input-preparation.v1" and preparation.get("prepared") is True
         and preparation.get("actual_jni_sha256") == sha(jni)
         and preparation.get("native_source_evidence_sha256") == native["source_sha256"]
         and preparation.get("elf_inspection_input_sha256") == sha(jni), "prepared payloads not bound to actual native build")
    java_artifacts = overlay["sources"]["source/org/trillionnium/hepta/local/LeasedStemHtpArtifacts.java"].decode()
    rows = re.findall(r'\{"(arm64|dsp)","([A-Za-z0-9_.]+)","([0-9]+)","([0-9a-f]{64})"\}', java_artifacts)
    need(len(rows) == 8 and len({row[1] for row in rows}) == 8, "fixed Java eight-library runtime inventory required")
    inventory = {("lib/arm64-v8a/" if domain == "arm64" else "assets/hcsn/leased316-htp/qnn237/dsp/") + name:
                 {"bytes": int(size), "sha256": digest} for domain, name, size, digest in rows}
    inventory["lib/arm64-v8a/" + JNI_NAME] = pin(jni)
    app_manifest_name = "assets/hcsn/leased316-htp-artifacts.v1.json"
    need(set(preparation["outputs"]) == set(inventory) | {app_manifest_name}, "prepared payload set differs from explicit JNI/QNN inventory")
    additions = {}
    for name, ref in preparation["outputs"].items():
        need(name == app_manifest_name or ref == inventory[name], "prepared runtime identity differs: " + name)
        additions[name] = inputs.read({"path": str(prepared_root / name), "bytes": ref["bytes"], "sha256": ref["sha256"]}, 128 * 1024 * 1024)
    need(additions["lib/arm64-v8a/" + JNI_NAME] == jni, "prepared JNI differs from actual link output")
    app_manifest = parse(additions[app_manifest_name])
    expected_sdk = [{"domain": domain, "name": name, "bytes": int(size), "sha256": digest} for domain, name, size, digest in rows]
    need(app_manifest.get("schema") == "hepta.leased316-htp-app-artifacts.v1" and app_manifest.get("sdk_build") == SDK_BUILD
         and app_manifest.get("model_sha256") == STEM and app_manifest.get("phone_head_sha256") == HEAD
         and app_manifest.get("receipt_schema") == "hepta.htp-dense-jni.receipt.v1"
         and app_manifest.get("sdk") == expected_sdk
         and app_manifest.get("jni") == {"name": JNI_NAME, **pin(jni), "source_manifest_sha256": native["source_sha256"]},
         "App runtime manifest differs from native/source/runtime bytes")
    observed_sdk = native["artifact"]["sdk"]
    need(len(observed_sdk) == len(expected_sdk) and [{key: row[key] for key in ("domain", "name", "bytes", "sha256")} for row in observed_sdk] == expected_sdk,
         "native build and App runtime SDK inventories differ")
    for row in observed_sdk:
        inputs.check(row)
    native.update(preparation=preparation, additions=additions, manifest=app_manifest)
    return native


def preflight(cfg, inputs):
    need(cfg.get("schema") == SCHEMA and cfg.get("package_scope") == "TRANSITION_INTEGRATION_ONLY",
         "explicit 027 transition package input schema required")
    inputs.check(cfg["builder"])
    need(Path(cfg["builder"]["path"]).resolve(strict=True) == Path(__file__).resolve(strict=True), "exact executing packager entry required")
    parent = parse(inputs.read(cfg["parent026_result"], expected=PARENT_RECORD))
    need(parent.get("schema") == "hepta026.qualified-jar-unsigned-build.v1" and parent.get("pass") is True
         and parent.get("version_code") == 568766026 and parent.get("signed") is False, "fixed unsigned parent026 build required")
    inputs.check(parent["builder"], PARENT_BUILDER)
    inputs.check(parent["compiled_jar"], PARENT_JAR)
    parent_apk_raw = inputs.read(parent["apk"], 512 * 1024 * 1024, PARENT_APK)
    parent_manifest_raw = inputs.read(parent["manifest_source"], expected=PARENT_MANIFEST)
    inputs.check(parent["source_manifest"])
    base = zip_items(parent_apk_raw)
    need(not any(name.upper().startswith("META-INF/") and name.upper().endswith((".SF", ".RSA", ".DSA", ".EC", "MANIFEST.MF")) for name in base), "unsigned parent APK required")
    need("classes2.dex" in base and all(name in base and same_pin(pin(base[name]), expected) for name, expected in PROTECTED_PAYLOADS.items()),
         "original protected model/HIA/dependency DEX payloads required")
    identity = parse(base["assets/hepta-build-identity.json"])
    need(identity.get("version_code") == 568766026, "actual parent build identity differs")
    tc_raw = inputs.read(cfg["toolchain"])
    need(sha(tc_raw) == TOOLCHAIN_SHA, "original toolchain descriptor differs")
    tc = parse(tc_raw)
    need(cfg["legacy_builder018"]["sha256"] == SUPPORT018_SHA, "original strict ABI support differs")
    inputs.check(cfg["legacy_builder018"])
    tools = {name: inputs.check(tc["pins"][name]) for name in REQUIRED_TOOLS}
    for ref in tc["jdk_files"] + tc["dependencies"]:
        inputs.check(ref)
    support = {name: tc["support"][name] for name in SUPPORT_KEYS}
    for ref in support.values():
        inputs.check(ref)
    overlay = load_overlay(cfg, parent, inputs)
    sdk_observation = inputs.observed[tc["pins"]["android_jar"]["path"]]
    need(overlay["report"]["inputs"]["android_jar"] == {key: sdk_observation[key] for key in ("bytes", "sha256")},
         "Java and APK build Android platform differ")
    native = load_prepared_payloads(cfg, overlay, load_native_build(cfg, inputs), inputs)
    for name, raw in native["additions"].items():
        need(name not in base or base[name] == raw, "native inventory would replace an existing library: " + name)
    need(type(cfg.get("zipalign_page_kib", 4)) is int and cfg.get("zipalign_page_kib", 4) in (4, 16, 64),
         "explicit supported ZIP page alignment required")
    manifest = manifest_version(parent_manifest_raw)
    return {"parent": parent, "base": base, "identity": identity, "manifest": manifest,
            "manifest_changes": manifest_changes(parent_manifest_raw, manifest),
            "tc": tc, "tools": tools, "support": support, "overlay": overlay, "native": native}


class Run:
    def __init__(self, out, protected):
        self.root = Path(os.path.abspath(out))
        need(not self.root.exists() and self.root == self.root.resolve(strict=False), "fresh non-aliased package output required")
        for path in protected:
            path = Path(path).resolve(strict=True)
            need(self.root != path and path not in self.root.parents and self.root not in path.parents, "output overlaps protected input location")
        self.root.mkdir(parents=True, mode=0o700, exist_ok=False)
        self.commands = []

    def write(self, name, raw):
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        need(target.read_bytes() == raw, "output readback differs")
        return target

    def command(self, name, argv, timeout=180):
        row = {"name": name, "argv": [str(value) for value in argv], "returncode": None, "timed_out": False,
               "started_monotonic_ns": time.monotonic_ns()}
        self.commands.append(row)
        command_dir = self.root / "commands"
        command_dir.mkdir(exist_ok=True)
        stdout, stderr = command_dir / (name + ".stdout"), command_dir / (name + ".stderr")
        process = None
        try:
            with stdout.open("xb") as out, stderr.open("xb") as err:
                process = subprocess.Popen(row["argv"], stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                           cwd=self.root, env={"PATH": os.defpath, "LANG": "C", "LC_ALL": "C"}, start_new_session=True)
                try:
                    row["returncode"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    row["timed_out"] = True
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    row["returncode"] = process.wait(timeout=10)
        finally:
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                row["returncode"] = process.wait(timeout=10)
            row["finished_monotonic_ns"] = time.monotonic_ns()
            if stdout.is_file():
                row["stdout"] = file_id(stdout)
            if stderr.is_file():
                row["stderr"] = file_id(stderr)
        need(row["returncode"] == 0 and not row["timed_out"], "original command failed: " + name)
        need(stdout.stat().st_size <= 32 * 1024 * 1024, "bounded command output required")
        return stdout.read_bytes()


def support_gate(plan):
    need(sys.flags.optimize == 0, "original assertion-based support gates require non-optimized Python")
    inputs = Inputs()
    reader = load_module(plan["reader"]["path"], "hepta027_actual_class_reader", inputs.read(plan["reader"]))
    closure = load_module(plan["closure"]["path"], "hepta027_actual_accessor_closure", inputs.read(plan["closure"]))
    if plan["kind"] == "classes":
        helper = load_module(plan["helper018"]["path"], "hepta027_original_strict_abi", inputs.read(plan["helper018"]))
        parent = zip_items(inputs.read(plan["parent_jar"], 128 * 1024 * 1024))
        candidate = zip_items(inputs.read(plan["candidate_jar"], 128 * 1024 * 1024))
        delta = {name for name in set(parent) | set(candidate) if parent.get(name) != candidate.get(name)}
        try:
            abi = helper.strict_abi(parent, candidate, reader.class_info)
        except Exception as exc:
            abi = {"pass": False, "error_type": type(exc).__name__, "error": str(exc)}
        try:
            accessors = closure.verify(parent, candidate, delta, [])
        except Exception as exc:
            accessors = {"pass": False, "error_type": type(exc).__name__, "error": str(exc)}
        value = {"passed": abi.get("pass") is True and accessors.get("pass") is True,
                 "strict_abi": abi, "accessor_closure": accessors, "exemptions": []}
    elif plan["kind"] == "apk":
        apk = inputs.check(plan["apk"])
        accessors = parse(inputs.read(plan["class_gate"]))["accessor_closure"]
        try:
            dex = closure.verify_apk(apk, accessors)
        except Exception as exc:
            dex = {"pass": False, "error_type": type(exc).__name__, "error": str(exc)}
        hia = load_module(plan["hia"]["path"], "hepta027_actual_hia_checker", inputs.read(plan["hia"]))
        try:
            native_hia = hia.verify_apk(zip_items(inputs.read(plan["apk"], 512 * 1024 * 1024)))
        except Exception as exc:
            native_hia = {"pass": False, "error_type": type(exc).__name__, "error": str(exc)}
        value = {"passed": dex.get("pass") is True and native_hia.get("pass") is True,
                 "dex_accessor_closure": dex, "native_hia": native_hia}
    else:
        raise RuntimeError("unknown support gate")
    inputs.recheck()
    return value


def build(cfg, frozen, inputs, run, report, entry_raw):
    parent, tc, tools = frozen["parent"], frozen["tc"], frozen["tools"]
    overlay, native, base = frozen["overlay"], frozen["native"], frozen["base"]
    jar = overlay["jar_path"]
    entry = run.write("inputs/package027.py", entry_raw)
    run.write("inputs/INPUTS.json", encoded(cfg))
    delta_file = run.write("CLASS-DELTA.json", encoded(overlay["delta"]))
    additions_file = run.write("JNI-QNN-PAYLOADS.json", encoded({"schema": "hepta.027-actual-jni-qnn-payloads.v1",
        "native_complete": cfg["native_complete"], "native_source_manifest_sha256": native["source_sha256"],
        "prepared_payloads": cfg["prepared_payloads"], "entries": {name: pin(raw) for name, raw in sorted(native["additions"].items())},
        "runtime_model_weights_replaced": False, "phone_execution_qualified": False}))
    common = {"reader": frozen["support"]["builder016"], "closure": frozen["support"]["synthetic_closure"]}
    class_plan = {**common, "kind": "classes", "helper018": cfg["legacy_builder018"],
                  "parent_jar": parent["compiled_jar"], "candidate_jar": file_id(jar)}
    class_plan_path = run.write("gates/class-plan.json", encoded(class_plan))
    class_gate_path = run.root / "CLASS-ABI-CLOSURE.json"
    run.command("actual-original-class-gates", [sys.executable, "-I", "-B", entry, "gate", "--plan", class_plan_path, "--out", class_gate_path])
    class_gate = parse(class_gate_path.read_bytes())
    need(class_gate.get("passed") is True and class_gate.get("exemptions") == [], "original class gates did not pass")

    def json_gate(apk=None):
        label = "json-abi-apk" if apk is not None else "json-abi-jar"
        dest = run.root / (label.upper() + ".json")
        argv = [sys.executable, "-I", "-B", frozen["support"]["json_abi_scanner"]["path"],
                "--android-jar", tools["android_jar"], "--android-sha", tc["pins"]["android_jar"]["sha256"],
                "--jar", jar, "--jar-sha", sha(overlay["jar"]), "--baseline", parent["compiled_jar"]["path"],
                "--baseline-sha", PARENT_JAR[1], "--report", dest, "--compact"]
        if apk is not None:
            argv += ["--apk", apk, "--apk-sha", file_id(apk)["sha256"]]
        run.command(label, argv)
        value = parse(dest.read_bytes())
        need(value.get("passed") is True and value["candidate"].get("passed") is True
             and (apk is None or value["apk"].get("passed") is True), "actual Android JSON ABI failed")
        return file_id(dest)

    report["json_abi_jar"] = json_gate()
    dex_dir = run.root / "dex"
    dex_dir.mkdir()
    argv = [tools["java"], "-Xmx768m", "-cp", tools["d8_jar"], "com.android.tools.r8.D8", "--release", "--min-api", str(MIN_ANDROID_API),
            "--lib", tools["android_jar"], "--output", dex_dir]
    for ref in tc["dependencies"]:
        if Path(ref["path"]).name != "json-20240303.jar":
            argv += ["--classpath", inputs.check(ref)]
    run.command("d8", [*argv, jar])
    need(sorted(path.name for path in dex_dir.glob("*.dex")) == ["classes.dex"], "application DEX partition collides with preserved dependency DEX")
    dex_raw = (dex_dir / "classes.dex").read_bytes()
    need(dex_raw[:4] == b"dex\n", "actual D8 DEX output required")
    manifest_path = run.write("AndroidManifest.xml", frozen["manifest"])
    manifest_delta_path = run.write("MANIFEST-DELTA.json", encoded(frozen["manifest_changes"]))
    resources_path = run.root / "resources.apk"
    run.command("aapt-link", [tools["aapt2"], "link", "-I", tools["android_jar"], "--manifest", manifest_path,
                "-o", resources_path, "--debug-mode", tools["base_resources"]])
    linked = zip_items(resources_path.read_bytes())
    need("AndroidManifest.xml" in linked and all(name == "AndroidManifest.xml" or base.get(name) == raw for name, raw in linked.items()),
         "AAPT changed a resource outside manifest version")
    identity = dict(frozen["identity"])
    identity.update(version_code=VERSION_CODE, version_name=VERSION_NAME,
                    source_mode="fixed027_htp_owner_transition_overlay_over_actual026",
                    build_configuration={**identity["build_configuration"], "manifest_source_sha256": sha(frozen["manifest"])})
    identity["parent026"] = {"build_result": cfg["parent026_result"], "compiled_jar": parent["compiled_jar"],
                            "apk": parent["apk"], "identity_sha256": sha(base["assets/hepta-build-identity.json"])}
    identity["incremental027"] = {"overlay_result": cfg["overlay_result"], "class_delta": file_id(delta_file),
        "native_complete": cfg["native_complete"], "jni_qnn_payloads": file_id(additions_file),
        "original_source_manifest": {"bytes": SOURCE_MANIFEST[0], "sha256": SOURCE_MANIFEST[1]},
        "strict_abi_and_accessor_closure": file_id(class_gate_path), "existing_model_and_hia_payloads_preserved": True,
        "actual027_application_regressions_run_by_this_entry": False, "automatic_provider_fallback": False,
        "phone_qualified": False, "app_uid_admission_qualified": False, "htp_executed": False,
        "package_scope": "TRANSITION_INTEGRATION_ONLY", "final_old_llm_retirement_complete": False}
    source_inputs = {row["path"]: dict(row) for row in identity["source_inputs"]}
    source_inputs["AndroidManifest.xml"] = {"path": "AndroidManifest.xml", "sha256": sha(frozen["manifest"])}
    for relative, raw in overlay["sources"].items():
        if relative.startswith("source/") and relative.endswith(".java"):
            name = "src/" + relative[len("source/"):]
            source_inputs[name] = {"path": name, "sha256": sha(raw)}
    identity["source_inputs"] = [source_inputs[name] for name in sorted(source_inputs)]
    replacements = {"AndroidManifest.xml": linked["AndroidManifest.xml"], "classes.dex": dex_raw,
                    "assets/hepta-build-identity.json": encoded(identity)}
    payload, payload_delta = combine_payloads(base, native["additions"], replacements)
    payload_delta_file = run.write("APK-PAYLOAD-DELTA.json", encoded(payload_delta))
    run.write("BUILD-IDENTITY.json", replacements["assets/hepta-build-identity.json"])
    source_lineage = {"schema": "hepta.027-distributed-source-lineage.v1", "parent026_source_manifest": parent["source_manifest"],
                      "fixed_java_source_manifest": overlay["source_manifest"], "native_complete": cfg["native_complete"],
                      "compiled_jar": file_id(jar), "source_complete": False, "source_restoration_claimed": False}
    source_file = run.write("FINAL-SOURCE-MANIFEST-027.json", encoded(source_lineage))
    with zipfile.ZipFile(parent["apk"]["path"]) as archive:
        stored = {item.filename for item in archive.infolist() if item.compress_type == zipfile.ZIP_STORED}
    stored.update(name for name in native["additions"] if name.startswith("lib/"))
    unaligned = run.root / "unaligned-unsigned.apk"
    with zipfile.ZipFile(unaligned, "x") as archive:
        for name, raw in sorted(payload.items()):
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_STORED if name in stored else zipfile.ZIP_DEFLATED
            item.external_attr = 0o644 << 16
            archive.writestr(item, raw)
    unsigned = run.root / ("hepta-local-" + VERSION_NAME + "-unsigned.apk")
    page = cfg.get("zipalign_page_kib", 4)
    page_args = ["-p"] if page == 4 else ["-P", str(page)]
    run.command("zipalign", [tools["zipalign"], *page_args, "-f", "4", unaligned, unsigned])
    run.command("alignment", [tools["zipalign"], "-c", *page_args, "4", unsigned])
    badging = run.command("badging", [tools["aapt2"], "dump", "badging", unsigned]).decode("utf-8", "strict")
    need("versionCode='" + str(VERSION_CODE) + "'" in badging and "versionName='" + VERSION_NAME + "'" in badging,
         "actual APK version differs")
    need("android.permission.INTERNET" not in badging, "compiled INTERNET permission forbidden")
    need(re.search(r"(?m)^sdkVersion:'31'\r?$", badging) is not None
         and re.search(r"(?m)^targetSdkVersion:'35'\r?$", badging) is not None,
         "compiled manifest minimum/native API or preserved target API differs")
    need(zip_items(unsigned.read_bytes()) == payload, "aligned APK payload differs")
    report["json_abi_apk"] = json_gate(unsigned)
    apk_plan = {**common, "kind": "apk", "apk": file_id(unsigned), "class_gate": file_id(class_gate_path), "hia": frozen["support"]["hia_checker"]}
    apk_plan_path = run.write("gates/apk-plan.json", encoded(apk_plan))
    apk_gate_path = run.root / "DEX-HIA-CLOSURE.json"
    run.command("actual-original-apk-gates", [sys.executable, "-I", "-B", entry, "gate", "--plan", apk_plan_path, "--out", apk_gate_path])
    need(parse(apk_gate_path.read_bytes()).get("passed") is True, "actual APK DEX / HIA gates did not pass")
    inputs.recheck()
    report.update(passed=True, unsigned_apk_built=True, apk={**file_id(unsigned), "signed": False},
                  compiled_jar=file_id(jar), production_dex=file_id(dex_dir / "classes.dex"), class_delta=file_id(delta_file),
                  class_abi_closure=file_id(class_gate_path), dex_hia_closure=file_id(apk_gate_path),
                  jni_qnn_payloads=file_id(additions_file), apk_payload_delta=file_id(payload_delta_file),
                  source_manifest=file_id(source_file), manifest_source=file_id(manifest_path), manifest_delta=file_id(manifest_delta_path),
                  minimum_android_api=MIN_ANDROID_API, native_target=NATIVE_TARGET, phone_api_compatibility_verified=False,
                  actual_candidate_class_count=overlay["delta"]["candidate_class_count"], actual_apk_entry_count=len(payload),
                  zipalign_native_page_kib=page, vendor_elf_16k_qualification_inferred=False,
                  original_inputs_unchanged=True, source_restoration_claimed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    capture = sub.add_parser("capture")
    for name in ("parent026-result", "toolchain", "legacy-builder018", "overlay-result", "native-complete", "prepared-payloads", "out"):
        capture.add_argument("--" + name, type=Path, required=True)
    capture.add_argument("--zipalign-page-kib", type=int, choices=(4, 16, 64), default=4)
    package = sub.add_parser("build")
    package.add_argument("--inputs", type=Path, required=True)
    package.add_argument("--inputs-sha256", required=True)
    package.add_argument("--out", type=Path, required=True)
    package.add_argument("--preflight", action="store_true")
    gate = sub.add_parser("gate")
    gate.add_argument("--plan", type=Path, required=True)
    gate.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "capture":
        cfg = {"schema": SCHEMA, "package_scope": "TRANSITION_INTEGRATION_ONLY",
               "capture_stage": "REFERENCES_ONLY_NOT_PACKAGE_QUALIFICATION", "builder": file_id(Path(__file__).resolve(strict=True)),
               "zipalign_page_kib": args.zipalign_page_kib}
        for name in ("parent026_result", "toolchain", "legacy_builder018", "overlay_result", "native_complete", "prepared_payloads"):
            cfg[name] = file_id(getattr(args, name).resolve(strict=True))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("xb") as stream:
            stream.write(encoded(cfg))
        print(json.dumps({"captured": True, "inputs": file_id(args.out.resolve(strict=True)), "package_qualified": False, "phone_operations": 0}))
        return 0
    if args.action == "gate":
        need(not args.out.exists(), "fresh original support gate output required")
        value = support_gate(parse(args.plan.read_bytes()))
        with args.out.open("xb") as stream:
            stream.write(encoded(value))
        print(json.dumps({"passed": value["passed"], "original_supports_executed": True}))
        return 0 if value["passed"] else 1
    inputs = Inputs()
    report = {"schema": RESULT_SCHEMA, "passed": False, "unsigned_apk_built": False,
              "version_code": VERSION_CODE, "version_name": VERSION_NAME,
              "signed": False, "installed": False, "phone_operations": 0, "htp_executed": False,
              "app_integration_qualified": False, "business_phone_qualified": False,
              "actual027_application_regressions_run": False, "inherited_test_counts_used_as_pass": False,
              "package_scope": "TRANSITION_INTEGRATION_ONLY", "final_old_llm_retirement_complete": False}
    run = None
    try:
        entry_ref = file_id(Path(__file__).resolve(strict=True))
        entry_raw = inputs.read(entry_ref)
        config_ref = file_id(args.inputs.resolve(strict=True))
        need(config_ref["sha256"] == args.inputs_sha256, "frozen input descriptor hash differs")
        cfg = parse(inputs.read(config_ref))
        frozen = preflight(cfg, inputs)
        if args.preflight:
            inputs.recheck()
            print(json.dumps({"passed": True, "stage": "INPUT_PREFLIGHT_ONLY", "apk_built": False, "phone_operations": 0}))
            return 0
        protected = {Path(row["resolved_path"]) for row in inputs.observed.values()}
        protected.update([Path(__file__).resolve(strict=True).parent, frozen["overlay"]["root"],
                          Path(cfg["native_complete"]["path"]).resolve(strict=True).parent,
                          Path(cfg["prepared_payloads"]["path"]).resolve(strict=True).parent,
                          frozen["tools"]["java"].parent.parent, frozen["tools"]["android_jar"].parent,
                          Path(frozen["parent"]["compiled_jar"]["path"]).resolve(strict=True).parent])
        run = Run(args.out, protected)
        report.update(builder=entry_ref, inputs=config_ref, parent026_result=cfg["parent026_result"],
                      overlay_result=cfg["overlay_result"], native_complete=cfg["native_complete"])
        build(cfg, frozen, inputs, run, report, entry_raw)
    except Exception as exc:
        report.update(error_type=type(exc).__name__, error=str(exc))
    if run is not None:
        report["commands"] = run.commands
        report["observed_inputs"] = list(inputs.observed.values())
        result_path = run.write("BUILD-RESULT.json", encoded(report))
        if report["passed"]:
            run.write("BUILD-COMPLETE.json", encoded({"schema": "hepta.027-unsigned-apk-complete.v1", "passed": True,
                "result": file_id(result_path), "apk": report["apk"], "signed": False,
                "installed": False, "phone_operations": 0, "app_integration_qualified": False,
                "package_scope": "TRANSITION_INTEGRATION_ONLY", "final_old_llm_retirement_complete": False}))
    print(json.dumps({"passed": report["passed"], "output": str(args.out), "error": report.get("error"),
                      "signed": False, "phone_operations": 0}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
