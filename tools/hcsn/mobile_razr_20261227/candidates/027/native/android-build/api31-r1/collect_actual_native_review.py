#!/usr/bin/env python3
"""Read only the exact successful native build and create one private review bundle.

No subprocess, SDK execution, phone access, source modification, or qualification.
The fixed BUILD-RESULT SHA is the trust anchor. Auxiliary compiler output not
hashed by that producer is explicitly marked as a current readback observation.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tarfile

R = Path("/home/qq/hepta-razr-daf91a-20261231/release022")
BUILD = R / "continuation028-native-api31-build-r1"
RESULT_PIN = (55950, "3f85a5ae790469b9eae98a60143a1c58c085514a62e31582bfd079e03057bd1f")
ENTRY_PIN = (37407, "1fc711429d388f088030c3f3ca6a3a6a56794892d230ade04efa0420a54f5791")
TARGET = "aarch64-none-linux-android31"
STEM = "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
HEAD = "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
SONAME = "libhepta_leased316_htp.so"
UNITS = ("htpa_scope.c", "htpa_bridge.c", "htpa_backend_qnn.c", "htpa_jni.c",
         "lsq_qnn_bank.c", "probe_runtime.c", "lsq_parameters.c", "lsq_precision.c",
         "lsq_output_guard.c", "probe_integrity.c", "jni_abi_guard.c")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs)


def read(path, pin=None, maximum=8*1024*1024):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "absolute ordinary input path required")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= maximum, "bounded regular input required")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    fields = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(fields(before) == fields(after) and len(raw) == before.st_size, "input changed during read")
    need(path.resolve(strict=True) == path, "input path has a symlink component")
    if pin is not None:
        need((len(raw), sha(raw)) == tuple(pin), "fixed bytes differ: " + str(path))
    return raw


def pin(identity):
    return identity["bytes"], identity["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.absolute()
    need(out.parent == R and out.name.startswith("continuation028-native-review-bundle-"),
         "fresh dedicated review output directly under release022 required")
    need(not out.exists() and not out.is_symlink(), "new output required")
    payload = {}
    records = []

    def add(path, archive_name, expected=None, binding="fixed producer identity", maximum=8*1024*1024):
        need(archive_name not in payload and not Path(archive_name).is_absolute()
             and ".." not in Path(archive_name).parts, "unique safe archive name")
        raw = read(path, expected, maximum)
        payload[archive_name] = raw
        records.append({"remote_path": str(path), "archive_name": archive_name,
                        "bytes": len(raw), "sha256": sha(raw), "binding": binding})
        return raw

    result = unique_json(add(BUILD / "BUILD-RESULT.json", "build/BUILD-RESULT.json", RESULT_PIN))
    need(result["schema"] == "hepta.htp316.android-native-build.v1" and result["passed"] is True,
         "successful fixed native result required")
    need(result["model_sha256"] == STEM and result["phone_head_sha256"] == HEAD
         and result["actual_qnn_execution"] is False and result["app_integration_qualified"] is False,
         "baseline native-build-only scope required")
    need(len(result["source_inputs"]) == 23 and len(result["commands"]) == 21, "fixed producer inventory")
    for field, name in (("artifact_manifest", "BUILD-MANIFEST.json"),
                        ("source_manifest", "NATIVE-SOURCE-MANIFEST.json"), ("jni", SONAME)):
        identity = result[field]
        need(identity["path"] == identity["resolved_path"] == str(BUILD / name), "fixed output path")
        add(BUILD / name, "build/" + name, pin(identity))
    manifest = unique_json(payload["build/BUILD-MANIFEST.json"])
    source = unique_json(payload["build/NATIVE-SOURCE-MANIFEST.json"])
    need(manifest["source_manifest"] == result["source_manifest"]
         and manifest["jni"]["sha256"] == result["jni"]["sha256"]
         and manifest["target"] == source["target"] == TARGET,
         "manifest/result/API31 linkage")
    need(source["schema"] == "hepta.htp316.native-source-manifest.v1"
         and source["original_inputs"] == result["source_inputs"]
         and source["compiled_translation_units"] == list(UNITS), "exact source-manifest linkage")
    marker_raw = add(BUILD / "BUILD-COMPLETE.json", "build/BUILD-COMPLETE.json", binding="current marker; internal references checked", maximum=65536)
    marker = unique_json(marker_raw)
    need(marker["schema"] == "hepta.htp316.android-build-complete.v1" and marker["passed"] is True
         and pin(marker["result"]) == RESULT_PIN and marker["result"]["path"] == str(BUILD / "BUILD-RESULT.json")
         and marker["manifest"] == result["artifact_manifest"] and marker["jni"] == result["jni"]
         and marker["device_execution"] is False and marker["app_integration_qualified"] is False,
         "actual completion marker linkage")
    descriptor_id, entry_id = result["source_inputs"][:2]
    need(descriptor_id["path"] == str(R / "continuation028-native-api31-inputs-r1.json")
         and pin(entry_id) == ENTRY_PIN, "fixed capture descriptor and producer")
    descriptor_raw = add(Path(descriptor_id["path"]), "capture/INPUT-DESCRIPTOR.json", pin(descriptor_id))
    add(BUILD / "INPUT-DESCRIPTOR.json", "build/INPUT-DESCRIPTOR.json", pin(descriptor_id))
    add(BUILD / "recipe/build_android_jni.py", "build/recipe/build_android_jni.py", ENTRY_PIN)
    descriptor = unique_json(descriptor_raw)
    need(descriptor["target"] == TARGET and manifest["descriptor_sha256"] == source["descriptor_sha256"]
         == descriptor_id["sha256"], "captured descriptor linkage")
    names = ["java-version", "javac-version", "javac-jni-header", "javap-native", "javap-dense",
             "clang-version", "linker-version"] + ["compile-" + name for name in UNITS] + [
             "link-android-jni", "readelf-jni", "nm-jni"]
    need([c["name"] for c in result["commands"]] == names, "exact command sequence")
    for command in result["commands"]:
        need(command["rc"] == 0, "all producer commands succeeded")
        for stream in ("stdout", "stderr"):
            identity = command[stream]
            relative = command["name"] + "." + stream
            need(identity["path"] == identity["resolved_path"] == str(BUILD / relative), "exact command log path")
            add(BUILD / relative, "build/" + relative, pin(identity))
    need(1 <= len(source["staged_sources"]) <= 64, "bounded staged source inventory")
    for identity in source["staged_sources"]:
        path = Path(identity["path"])
        relative = path.relative_to(BUILD)
        need(len(relative.parts) == 2 and relative.parts[0] in ("source", "headers")
             and identity["resolved_path"] == str(path), "exact staged source/header path")
        add(path, "build/" + str(relative), pin(identity))
    generated = source["generated_jni_header"]
    need(generated in source["staged_sources"] and generated["path"] == str(BUILD /
         "headers/org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative.h"), "generated header is staged")
    declaration = [i for i in result["source_inputs"] if i["path"].endswith("/LeasedStemHtpNative.java")]
    need(len(declaration) == 1, "one original Java native declaration")
    add(BUILD / "java/org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpNative.java",
        "build/java/LeasedStemHtpNative.java", pin(declaration[0]))
    auxiliary = ["android-link.map", "jni-exports.map"] + ["objects/" + name + ".d" for name in UNITS]
    for relative in auxiliary:
        add(BUILD / relative, "build/" + relative, binding="current compiler auxiliary; not independently producer-hashed")
    sysroot = descriptor["trees"]["android_sysroot"]
    need(sysroot["root"] == str(R / "continuation028-api31-sdk-r1/sysroot"), "actual independent API31 sysroot")
    for name in ("crtbegin_so.o", "crtend_so.o", "libc.so", "libm.so", "libdl.so"):
        relative = "usr/lib/aarch64-linux-android/31/" + name
        entries = [item for item in sysroot["entries"] if item["relative"] == relative]
        need(len(entries) == 1 and entries[0]["kind"] == "file", "one regular API31 object in actual descriptor")
        add(Path(sysroot["root"]) / relative, "sdk-api31/" + name, pin(entries[0]))
    index = {"schema": "hepta.htp316.actual-native-review-bundle.v1", "scope": "READBACK_ONLY",
             "fixed_result_sha256": RESULT_PIN[1], "files": records,
             "file_count": len(records), "device_operations": 0, "subprocesses_started": 0,
             "android_or_qnn_execution_by_collector": False, "business_qualification": False}
    index_raw = encoded(index)
    payload["REVIEW-INDEX.json"] = index_raw
    need(sum(map(len, payload.values())) <= 32*1024*1024, "bounded review bundle")
    for item in records:
        need(read(Path(item["remote_path"]), (item["bytes"], item["sha256"])) == payload[item["archive_name"]],
             "input changed before bundle publication")
    out.mkdir(mode=0o700)
    with (out / "REVIEW-INDEX.json").open("xb") as stream:
        stream.write(index_raw)
    archive = out / "NATIVE-REVIEW.private.tar.xz"
    with archive.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode="w:xz", format=tarfile.PAX_FORMAT) as tar:
            for name in sorted(payload):
                raw = payload[name]
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(raw), 0o600, 0
                tar.addfile(info, io.BytesIO(raw))
    with tarfile.open(archive, "r:xz") as tar:
        members = tar.getmembers()
        need([m.name for m in members] == sorted(payload) and all(m.isfile() for m in members), "exact archive members")
        for member in members:
            need(tar.extractfile(member).read() == payload[member.name], "archive byte readback")
    archive_raw = read(archive, maximum=32*1024*1024)
    summary = {"collected": True, "scope": "READBACK_ONLY", "file_count": len(records),
               "archive": {"path": str(archive), "bytes": len(archive_raw), "sha256": sha(archive_raw)},
               "index": {"path": str(out / "REVIEW-INDEX.json"), "bytes": len(index_raw), "sha256": sha(index_raw)},
               "device_operations": 0, "subprocesses_started": 0}
    with (out / "COLLECTION-COMPLETE.json").open("xb") as stream:
        stream.write(encoded(summary))
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
