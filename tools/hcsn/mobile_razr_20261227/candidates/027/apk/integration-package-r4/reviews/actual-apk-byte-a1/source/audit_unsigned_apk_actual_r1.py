#!/usr/bin/env python3
"""Read the fixed actual unsigned 027 build and preserve private audit evidence.

No model, Java class, native library, APK, SDK, phone, or Git ref is modified.
The only writes are a new explicit audit directory and its sibling archive.
An actual byte audit is distinct from Android execution or business admission.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import tarfile
import zipfile

RESULT_PIN = (218690, "8490d168ea093fe3117bafb8cff07bcd8f90e8bdc38a04b66d4350b5520d1d1a")
PACKAGER_PIN = (51687, "97672c7074204fa5611770465a1f1e850135bface105675409ae7694e7e89dab")
PARENT_APK_PIN = (58918768, "7f6ede0756bab4a3efd980ee90527cff41b1c3821bdc9367b70ddd3b52f59265")
PARENT_JAR_PIN = (8343561, "860d6402e95fa6de28ab1eaa8920c7c3d9541521663afc017ac9318b699cec91")
JAVA_JAR_PIN = (8339718, "eaf20805756393237e3ea4f7bf63b92552cf2997a3b6259e5dbdea518fb486a4")
JAVA_RESULT_PIN = (54607, "28000d74c87a69ceb1d8241a8d8544c0f8ac285439b71d972ead25860732cab2")
JAVA_MANIFEST_PIN = (12298, "905a6b40961e24f033f76a058271b5b067230bf1375ae3b799b21bf29bf941af")
NATIVE_COMPLETE_PIN = (1256, "f41cbc39c8de403750e19588872e6d1d4502898e5a744b42b2ac12add8fb961a")
NATIVE_RESULT_PIN = (55950, "3f85a5ae790469b9eae98a60143a1c58c085514a62e31582bfd079e03057bd1f")
NATIVE_MANIFEST_PIN = (7925, "daaad3a3c8896caf4a1ff4159fe4ad65579855d0b6fab2d7f0a71067e9d1f6dc")
NATIVE_SOURCE_PIN = (81994, "381960e6e919350d1215362204335e4f174c4a95fbe0aae24c2b4acc7530b6a3")
JNI_PIN = (229560, "5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca")
STEM = "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
HEAD = "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
JNI = "lib/arm64-v8a/libhepta_leased316_htp.so"
ARTIFACT = "assets/hcsn/leased316-htp-artifacts.v1.json"
LEGACY = {
    "libhepta_model_import.so": (7576, "56aa0a9b2d993c37e84aae9586369efaf2830d678f6e15bad3fcfe8a51d82908"),
    "libhepta_mini47_lease_probe.so": (33480, "147653ad86bc17314d093e9d78a860893867d231f79b77ddc95b500909eb7c34"),
    "libhepta_mini47_retire.so": (64656, "5d3071d10245e63121242ef8f1c94b5174a848561fcbfe3d18442d53e0233a2b"),
}
COMMANDS = ["actual-original-class-gates", "json-abi-jar", "d8", "aapt-link", "zipalign", "alignment", "badging", "json-abi-apk", "actual-original-apk-gates"]


def need(value, why):
    if not value:
        raise ValueError(why)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def matches(value, expected):
    return (value["bytes"], value["sha256"]) == expected


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()


def pairs(rows):
    d = {}
    for key, value in rows:
        need(key not in d, "DUPLICATE_JSON_KEY")
        d[key] = value
    return d


def parse(raw):
    return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=pairs,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))


class Audit:
    def __init__(self, out):
        self.out, self.records, self.observed = out, [], {}

    def checked_path(self, name, maximum):
        p = Path(name)
        need(p.is_absolute() and p.is_file() and not p.is_symlink()
             and p.resolve(strict=True) == p, "CANONICAL_REGULAR_INPUT:" + str(p))
        s = p.stat()
        need(stat.S_ISREG(s.st_mode) and 0 <= s.st_size <= maximum,
             "INPUT_SIZE_EXCEEDS_BOUND:" + str(p) + ":" + str(s.st_size) + ":" + str(maximum))
        return p, (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

    def checked_end(self, path, before, value):
        s = path.stat()
        after = (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(before == after and value["bytes"] == s.st_size, "INPUT_CHANGED_DURING_READ:" + str(path))
        row = {"path": str(path), **value}
        need(str(path) not in self.observed or self.observed[str(path)] == row, "INPUT_CHANGED_BETWEEN_READS")
        self.observed[str(path)] = row
        return row

    def raw(self, path, expected=None, maximum=64 * 1024 * 1024):
        path, before = self.checked_path(path, maximum)
        raw = path.read_bytes()
        value = pin(raw)
        need(expected is None or matches(value, expected), "INPUT_PIN_MISMATCH:" + str(path))
        self.checked_end(path, before, value)
        return raw

    def file_hash(self, path, expected=None, maximum=512 * 1024 * 1024):
        path, before = self.checked_path(path, maximum)
        h = hashlib.sha256()
        n = 0
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                n += len(chunk)
                need(n <= maximum, "INPUT_GREW_OVER_BOUND")
                h.update(chunk)
        value = {"bytes": n, "sha256": h.hexdigest()}
        need(expected is None or matches(value, expected), "INPUT_PIN_MISMATCH:" + str(path))
        return self.checked_end(path, before, value)

    def save(self, name, raw, source=None):
        rel = PurePosixPath(name)
        need(not rel.is_absolute() and all(x not in ("", ".", "..") for x in rel.parts), "OUTPUT_NAME")
        path = self.out.joinpath(*rel.parts)
        need(not any(x["name"] == name for x in self.records), "DUPLICATE_EVIDENCE_NAME")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        row = {"name": name, **pin(raw)}
        if source is not None:
            row["source"] = str(source)
        self.records.append(row)
        return row

    def reference(self, ref, name=None, maximum=64 * 1024 * 1024):
        raw = self.raw(ref["path"], (ref["bytes"], ref["sha256"]), maximum)
        if name is not None:
            self.save(name, raw, ref["path"])
        return raw

    def zip_index(self, path, expected):
        self.file_hash(path, expected)
        path, before = self.checked_path(path, 512 * 1024 * 1024)
        entries, layout = {}, {}
        total = 0
        with zipfile.ZipFile(path) as archive, path.open("rb") as physical:
            for entry in archive.infolist():
                name = entry.filename
                rel = PurePosixPath(name)
                need(name not in entries and not rel.is_absolute() and "\\" not in name
                     and all(x not in ("", ".", "..") for x in rel.parts), "UNSAFE_OR_DUPLICATE_ZIP_ENTRY")
                need(not entry.is_dir() and not entry.flag_bits & 1 and not stat.S_ISLNK(entry.external_attr >> 16), "ZIP_ENTRY_KIND")
                need(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                     and entry.file_size <= 256 * 1024 * 1024, "ZIP_ENTRY_BOUND")
                h, count = hashlib.sha256(), 0
                with archive.open(entry) as member:
                    for chunk in iter(lambda: member.read(1024 * 1024), b""):
                        count += len(chunk)
                        total += len(chunk)
                        need(count <= entry.file_size and total <= 1024 * 1024 * 1024, "ZIP_EXPANSION_BOUND")
                        h.update(chunk)
                need(count == entry.file_size, "ZIP_DECLARED_SIZE")
                entries[name] = {"bytes": count, "sha256": h.hexdigest()}
                if name.endswith(".so"):
                    physical.seek(entry.header_offset)
                    head = physical.read(30)
                    need(len(head) == 30 and head[:4] == b"PK\x03\x04", "ZIP_LOCAL_HEADER")
                    nl, el = struct.unpack_from("<HH", head, 26)
                    offset = entry.header_offset + 30 + nl + el
                    layout[name] = {"compression": entry.compress_type, "data_offset": offset,
                                    "aligned_4k": offset % 4096 == 0, "aligned_16k": offset % 16384 == 0}
        self.checked_end(path, before, {"bytes": expected[0], "sha256": expected[1]})
        return entries, layout


def inspect(audit, result_path, report):
    result_raw = audit.raw(result_path, RESULT_PIN)
    audit.save("build/BUILD-RESULT.json", result_raw, result_path)
    result, root = parse(result_raw), result_path.parent
    need(result["schema"] == "hepta.027-unsigned-apk-build.v1" and result["passed"] is True
         and result["unsigned_apk_built"] is True and result["signed"] is False
         and result["installed"] is False and result["phone_operations"] == 0, "FIXED_UNSIGNED_RESULT")
    for key in ("htp_executed", "app_integration_qualified", "business_phone_qualified", "final_old_llm_retirement_complete"):
        need(result[key] is False, "UNEXPECTED_RUNTIME_CLAIM:" + key)
    complete_raw = audit.raw(root / "BUILD-COMPLETE.json")
    audit.save("build/BUILD-COMPLETE.json", complete_raw, root / "BUILD-COMPLETE.json")
    complete = parse(complete_raw)
    need(complete["schema"] == "hepta.027-unsigned-apk-complete.v1" and complete["passed"] is True
         and complete["apk"] == result["apk"] and complete["signed"] is False, "COMPLETION_BINDING")
    need(audit.reference(complete["result"]) == result_raw, "COMPLETION_RESULT_BYTES")
    need(matches(result["builder"], PACKAGER_PIN), "FROZEN_PACKAGER")
    audit.reference(result["builder"], "source/package027.py")
    cfg = parse(audit.reference(result["inputs"], "build/INPUTS.json"))
    parent = parse(audit.reference(result["parent026_result"], "parent026/BUILD-RESULT.json"))
    need(matches(parent["apk"], PARENT_APK_PIN) and matches(parent["compiled_jar"], PARENT_JAR_PIN), "FIXED_PARENT")
    captured = {}
    fields = ("class_delta", "class_abi_closure", "dex_hia_closure", "json_abi_jar", "json_abi_apk", "jni_qnn_payloads",
              "apk_payload_delta", "source_manifest", "manifest_source", "manifest_delta")
    for key in fields:
        ref = result[key]
        raw = audit.reference(ref, "build/" + Path(ref["path"]).name)
        captured[key] = raw if key == "manifest_source" else parse(raw)
    for relative in ("gates/class-plan.json", "gates/apk-plan.json", "BUILD-IDENTITY.json"):
        audit.save("build/" + relative, audit.raw(root / relative), root / relative)
    need([c["name"] for c in result["commands"]] == COMMANDS, "EXACT_BUILD_COMMAND_SEQUENCE")
    for command in result["commands"]:
        need(command["returncode"] == 0 and command["timed_out"] is False, "BUILD_COMMAND_INCOMPLETE")
        for stream in ("stdout", "stderr"):
            audit.reference(command[stream], "build/commands/" + command["name"] + "." + stream)
    d8 = next(c["argv"] for c in result["commands"] if c["name"] == "d8")
    need(d8[d8.index("--min-api") + 1] == "31" and "--release" in d8, "D8_NATIVE_MINIMUM_API")
    badging = next(c["stdout"] for c in result["commands"] if c["name"] == "badging")
    badge = audit.reference(badging).decode("utf-8", "strict")
    need("versionCode='568766027'" in badge and re.search(r"(?m)^sdkVersion:'31'$", badge)
         and re.search(r"(?m)^targetSdkVersion:'35'$", badge) and "android.permission.INTERNET" not in badge,
         "COMPILED_MANIFEST_BADGING")
    cg, dg = captured["class_abi_closure"], captured["dex_hia_closure"]
    need(cg["passed"] is True and cg["exemptions"] == [] and cg["strict_abi"]["pass"] is True
         and cg["accessor_closure"]["pass"] is True, "CLASS_GATE_NOT_PASSED")
    need(dg["passed"] is True and dg["dex_accessor_closure"]["pass"] is True and dg["native_hia"]["pass"] is True, "DEX_HIA_GATE_NOT_PASSED")
    for key in ("json_abi_jar", "json_abi_apk"):
        value = captured[key]
        need(value["passed"] is True and value["candidate"]["passed"] is True
             and (key != "json_abi_apk" or value["apk"]["passed"] is True), "JSON_ABI_NOT_PASSED")
    overlay_raw = audit.reference(result["overlay_result"], "java/RESULT.json")
    need(matches(pin(overlay_raw), JAVA_RESULT_PIN), "FIXED_JAVA_RESULT")
    overlay = parse(overlay_raw)
    source_root = Path(result["overlay_result"]["path"]).parent
    source_raw = audit.raw(source_root / "sources/APP-INTEGRATION-SOURCE-r7.json", JAVA_MANIFEST_PIN)
    audit.save("java/APP-INTEGRATION-SOURCE-r7.json", source_raw, source_root / "sources/APP-INTEGRATION-SOURCE-r7.json")
    need(captured["source_manifest"]["fixed_java_source_manifest"] == parse(source_raw)
         and captured["source_manifest"]["compiled_jar"] == result["compiled_jar"], "JAVA_LINEAGE")
    old_classes, _ = audit.zip_index(parent["compiled_jar"]["path"], PARENT_JAR_PIN)
    new_classes, _ = audit.zip_index(result["compiled_jar"]["path"], JAVA_JAR_PIN)
    class_delta = captured["class_delta"]
    changed = {n for n in set(old_classes) | set(new_classes) if old_classes.get(n) != new_classes.get(n)}
    need(changed == {r["name"] for r in class_delta["entries"]} and len(old_classes) == 2806 and len(new_classes) == 2828, "ACTUAL_JAR_DELTA")
    for row in class_delta["entries"]:
        need(row["parent"] == old_classes.get(row["name"]) and row["candidate"] == new_classes.get(row["name"]), "ACTUAL_CLASS_BYTES")
    for row in cg["accessor_closure"]["accessor_method_mapping"]:
        name = row["old_target"][0] + ".class"
        need(old_classes[name]["sha256"] == row["old_class_sha256"]
             and new_classes[name]["sha256"] == row["actual_target"]["class_sha256"], "ACTUAL_ACCESSOR_CLASS_BYTES")
    for key in ("original_queue_entries", "original_session_nested_entries"):
        need(all(old_classes[name] == new_classes[name] == p for name, p in overlay["preservation"][key].items()), "ACTUAL_PRESERVED_NESTED_CLASS_BYTES")
    native_complete_raw = audit.reference(result["native_complete"], "native/BUILD-COMPLETE.json")
    need(matches(pin(native_complete_raw), NATIVE_COMPLETE_PIN), "FIXED_NATIVE_COMPLETION")
    native_complete = parse(native_complete_raw)
    native_raw = audit.reference(native_complete["result"], "native/BUILD-RESULT.json")
    artifact_raw = audit.reference(native_complete["manifest"], "native/BUILD-MANIFEST.json")
    need(matches(pin(native_raw), NATIVE_RESULT_PIN) and matches(pin(artifact_raw), NATIVE_MANIFEST_PIN), "FIXED_NATIVE_RESULT_MANIFEST")
    native, artifact = parse(native_raw), parse(artifact_raw)
    native_source_raw = audit.reference(artifact["source_manifest"], "native/NATIVE-SOURCE-MANIFEST.json")
    need(matches(pin(native_source_raw), NATIVE_SOURCE_PIN), "FIXED_NATIVE_SOURCE")
    need(native["jni"] == native_complete["jni"] and artifact["target"] == "aarch64-none-linux-android31"
         and artifact["model_sha256"] == STEM and artifact["phone_head_sha256"] == HEAD, "NATIVE_IDENTITY")
    actual_jni = audit.reference(native_complete["jni"], "native/libhepta_leased316_htp.so")
    need(matches(pin(actual_jni), JNI_PIN), "FIXED_ACTUAL_LINKED_JNI")
    old_apk, _ = audit.zip_index(parent["apk"]["path"], PARENT_APK_PIN)
    apk_ref = result["apk"]
    new_apk, layout = audit.zip_index(apk_ref["path"], (apk_ref["bytes"], apk_ref["sha256"]))
    need(not any(re.match(r"(?i)^META-INF/.*\.(SF|RSA|DSA|EC)$", n) or n.upper() == "META-INF/MANIFEST.MF" for n in new_apk), "UNEXPECTED_JAR_SIGNATURE")
    additions = captured["jni_qnn_payloads"]["entries"]
    delta = captured["apk_payload_delta"]
    replacements = {"AndroidManifest.xml", "classes.dex", "assets/hepta-build-identity.json"}
    need(len(additions) == 10 and set(old_apk) <= set(new_apk)
         and set(new_apk) == set(old_apk) | set(additions), "EXACT_APK_ENTRY_SET")
    need({n for n in old_apk if old_apk[n] != new_apk[n]} == replacements, "EXACT_APK_REPLACEMENTS")
    need(delta["removed"] == [] and delta["preserved"] == {n: old_apk[n] for n in old_apk if n not in replacements}, "ACTUAL_PRESERVED_PAYLOADS")
    need(delta["added"] == {n: new_apk[n] for n in set(new_apk) - set(old_apk)}
         and delta["replaced"] == {n: {"parent": old_apk[n], "candidate": new_apk[n]} for n in replacements}, "ACTUAL_PAYLOAD_DELTA")
    need(all(new_apk.get(n) == p for n, p in additions.items()) and matches(new_apk[JNI], JNI_PIN), "ACTUAL_ADDITION_BYTES")
    need(len(old_apk) == delta["parent_entry_count"] and len(new_apk) == delta["candidate_entry_count"] == result["actual_apk_entry_count"], "APK_ENTRY_COUNTS")
    with zipfile.ZipFile(apk_ref["path"]) as apk:
        need(apk.read(JNI) == actual_jni, "PACKAGED_JNI_IS_ACTUAL_LINK_OUTPUT")
        app_raw = apk.read(ARTIFACT)
        audit.save("payload/leased316-htp-artifacts.v1.json", app_raw, apk_ref["path"] + "!" + ARTIFACT)
        app = parse(app_raw)
        need(app["model_sha256"] == STEM and app["phone_head_sha256"] == HEAD
             and app["jni"] == {"name": Path(JNI).name, **pin(actual_jni), "source_manifest_sha256": NATIVE_SOURCE_PIN[1]}, "PACKAGED_ARTIFACT_IDENTITY")
        need(len(app["sdk"]) == 8 and app["sdk"] == [{k: r[k] for k in ("domain", "name", "bytes", "sha256")} for r in artifact["sdk"]], "FIXED_EIGHT_RUNTIME_INVENTORY")
        for row in app["sdk"]:
            name = ("lib/arm64-v8a/" if row["domain"] == "arm64" else "assets/hcsn/leased316-htp/qnn237/dsp/") + row["name"]
            need(new_apk[name] == {"bytes": row["bytes"], "sha256": row["sha256"]}, "PACKAGED_RUNTIME_BYTES:" + name)
        for row in artifact["sdk"]:
            audit.file_hash(row["path"], (row["bytes"], row["sha256"]))
        for name, expected in LEGACY.items():
            full = "lib/arm64-v8a/" + name
            raw = apk.read(full)
            need(matches(pin(raw), expected) and new_apk[full] == old_apk[full], "LEGACY_ELF_IDENTITY")
            audit.save("legacy-elf/" + name, raw, apk_ref["path"] + "!" + full)
    dex_rows = dg["dex_accessor_closure"]["dex"]
    need({r["name"] for r in dex_rows} == {n for n in new_apk if re.fullmatch(r"classes(?:\d+)?\.dex", n)}, "DEX_GATE_PARTITIONS")
    need(all(new_apk[r["name"]] == {"bytes": r["bytes"], "sha256": r["sha256"]} for r in dex_rows), "DEX_GATE_ACTUAL_BYTES")
    need(all(layout[n]["compression"] == 0 and layout[n]["aligned_4k"] for n in additions if n.startswith("lib/")), "ADDED_NATIVE_ZIP_ALIGNMENT")
    need(new_apk["classes.dex"] == {k: result["production_dex"][k] for k in ("bytes", "sha256")}, "PRODUCTION_DEX_BINDING")
    audit.save("observations/ACTUAL-APK-ENTRIES.json", encode(new_apk))
    audit.save("observations/NATIVE-ZIP-LAYOUT.json", encode(layout))
    report.update(actual_unsigned_apk=apk_ref, actual_jar=result["compiled_jar"], actual_class_count=len(new_classes),
                  changed_class_count=len(changed), accessor_class_identities_checked=len(cg["accessor_closure"]["accessor_method_mapping"]),
                  apk_entries=len(new_apk), preserved_payloads=len(delta["preserved"]), additions=len(delta["added"]),
                  exact_replacements=sorted(replacements), runtime_library_bytes_rehashed=8,
                  actual_linked_jni_and_packaged_jni_identical=True, legacy_elf_originals_extracted=3,
                  actual_commands_with_raw_streams_verified=len(result["commands"]),
                  raw_json_abi_sizes={k: result[k]["bytes"] for k in ("json_abi_jar", "json_abi_apk")},
                  prior_four_mib_capture_limit_exceeded_by=[{"name": k, "bytes": result[k]["bytes"]} for k in fields if result[k]["bytes"] > 4 * 1024 * 1024],
                  verification_passed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result_path, out = args.result.absolute(), args.out.absolute()
    need(out.parent.is_dir() and out.parent.resolve(strict=True) == out.parent and not out.exists(), "FRESH_CANONICAL_AUDIT_OUTPUT")
    need(not (out == result_path.parent or out in result_path.parents or result_path.parent in out.parents), "OUTPUT_BUILD_TREE_OVERLAP")
    archive = out.with_suffix(".tar.xz")
    need(not archive.exists(), "FRESH_AUDIT_ARCHIVE")
    out.mkdir(mode=0o700)
    audit = Audit(out)
    report = {"schema": "hepta.027-actual-unsigned-byte-audit.v1", "verification_passed": False,
              "scope": "ACTUAL_HOST_FILES_AND_RAW_BUILD_EVIDENCE", "phone_operations": 0,
              "apk_signed": False, "apk_installed": False, "android_executed": False,
              "htp_executed": False, "business_qualified": False, "old_llm_retirement_complete": False,
              "vendor_elf_16k_qualification_inferred": False, "production_inputs_modified": False}
    try:
        source = globals().get("__audit_source_bytes__")
        if source is None:
            source = Path(__file__).read_bytes()
        audit.save("audit-source.py", source)
        report["audit_source"] = pin(source)
        inspect(audit, result_path, report)
        # Rehash every admitted source once more before completing the audit.
        for row in list(audit.observed.values()):
            audit.file_hash(row["path"], (row["bytes"], row["sha256"]))
        report["original_inputs_unchanged"] = True
    except Exception as exc:
        report.update(verification_passed=False, error_type=type(exc).__name__, error=str(exc))
    audit.save("OBSERVED-INPUTS.private.json", encode(list(audit.observed.values())))
    audit.save("VERIFICATION.json", encode(report))
    index_raw = encode(audit.records)
    (out / "INDEX.json").write_bytes(index_raw)
    with tarfile.open(archive, "x:xz", preset=6) as bundle:
        for path in sorted(out.rglob("*")):
            if path.is_file():
                bundle.add(path, arcname=str(path.relative_to(out)), recursive=False)
    print(json.dumps({"verification_passed": report["verification_passed"], "error": report.get("error"),
                      "out": str(out), "archive": {"path": str(archive), **pin(archive.read_bytes())},
                      "index": pin(index_raw), "evidence_files": len(audit.records), "phone_operations": 0}, sort_keys=True))
    return 0 if report["verification_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
