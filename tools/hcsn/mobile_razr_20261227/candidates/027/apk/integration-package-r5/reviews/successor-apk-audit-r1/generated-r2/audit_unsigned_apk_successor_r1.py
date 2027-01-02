#!/usr/bin/env python3
"""Audit the explicit Fence/import successor of the audited unsigned 027 build.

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

RESULT_PIN = None
PACKAGER_PIN = (51687, '51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524')
PARENT_APK_PIN = (58918768, "7f6ede0756bab4a3efd980ee90527cff41b1c3821bdc9367b70ddd3b52f59265")
PARENT_JAR_PIN = (8343561, "860d6402e95fa6de28ab1eaa8920c7c3d9541521663afc017ac9318b699cec91")
JAVA_JAR_PIN = None
JAVA_RESULT_PIN = None
JAVA_MANIFEST_PIN = (14912, 'f8f37b14ed4f8d53b8df05a64824553cd37c1300ac50cdafad5e7375d9becd42')
JAVA_ENTRY_PIN = (19722, '58856c96ff180f4e13ea55093d72eca4b7bd0856e42d99ac003f9914a81e8e1f')
JAVA_MANIFEST_SCHEMA = 'hepta.027-app-owner-integration-source.v8'
EXPECTED_PRODUCTION_SOURCES = {'source/org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence.java': {'bytes': 164943, 'sha256': 'efffbdfc1243e420748fcdd1e0b925443e770c61c7f00032b3e507b2a182f863'}, 'source/org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpDense.java': {'bytes': 20700, 'sha256': '7f9f788702f470b4c2f416cad4d9372c603ea50161544876f82fe8683bf2e278'}, 'source/org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpNative.java': {'bytes': 1619, 'sha256': '73fd24cd9ae921e920416b02bcc7d7309cf125dfad5945f740b10d88cece5ec4'}, 'source/org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpReceipts.java': {'bytes': 8536, 'sha256': '71f08e45d5e675a30e7b317cb77102900db0c5f3cbcd4dab3af09a4e6f260b99'}, 'source/org/trillionnium/hepta/hcsn/renewal/LeasedStemPhoneGlesMixed.java': {'bytes': 28016, 'sha256': '4d4509d401c9785c5f3bc62f48079ada4d66a36cd3e3c52b17d28953dc87e154'}, 'source/org/trillionnium/hepta/hcsn/renewal/LeasedStemScopedDenseKernel.java': {'bytes': 486, 'sha256': '715bfa0432de5e66f5022d74b8a8f534c26b0aa16f84d2f322983a879c56ca8f'}, 'source/org/trillionnium/hepta/local/GeneralAppHcsnNoteProposal.java': {'bytes': 40506, 'sha256': '113d0462d7e63299eb06148884c394437e7912095db4a58eeb7012d306422286'}, 'source/org/trillionnium/hepta/local/GeneralAppHtpOwnerLoop.java': {'bytes': 7826, 'sha256': '2c7a60b4245dd8647bfebdfc9d2363371dd916f71266d763e3cc1cfcb10d415a'}, 'source/org/trillionnium/hepta/local/GeneralAppLeasedStemState.java': {'bytes': 24441, 'sha256': 'bc2d7ffb94422194251baf57792d7fbc4072721f8042ef31503caff212826f27'}, 'source/org/trillionnium/hepta/local/HcsnBackendPresentation.java': {'bytes': 3575, 'sha256': '08b461adc901bf0bddd5ec36b9503576c9322c7f81b2c323abb31c3a6212a07f'}, 'source/org/trillionnium/hepta/local/HcsnLocalInferenceAdapter.java': {'bytes': 52197, 'sha256': '1b97dcede494f01f3631d712d218ece4852a7f1c4f91020fa8bec686c2ae8f20'}, 'source/org/trillionnium/hepta/local/HcsnNpuBackendPicker.java': {'bytes': 3302, 'sha256': 'a95a313fcad3e7544824133bbd7d307c29603154ca525dddb41b39eb0d35b3d0'}, 'source/org/trillionnium/hepta/local/HcsnQnnAppArtifacts.java': {'bytes': 18942, 'sha256': 'd3000c27bf088df9856e363954e22972863d5d29db829324087d8541d48ecccd'}, 'source/org/trillionnium/hepta/local/LeasedStemHtpArtifacts.java': {'bytes': 10682, 'sha256': 'd9ad8188b55deaf63e006dedbc2b5bdc25697ee754cc6f2bd6e86a0b441aa5c8'}, 'source/org/trillionnium/hepta/local/LeasedStemHtpConfig.java': {'bytes': 3685, 'sha256': '210666774fd23cd56dabd0844b1749a2bfd6e41d45059c5f0b05679ea6d158b5'}, 'source/org/trillionnium/hepta/local/LeasedStemOwnedTrace.java': {'bytes': 4835, 'sha256': '3c2dd642e920713dd8e8a8facb0b3d708d7a775876de1b63afdd5a9451078f60'}, 'source/org/trillionnium/hepta/local/LeasedStemPhoneConfig.java': {'bytes': 3334, 'sha256': '365d86ef88100c818bfdd5048919d8ee3f3de70a0ad5bf989f68203e60cbfb41'}, 'source/org/trillionnium/hepta/local/LeasedStemStartAssets.java': {'bytes': 2723, 'sha256': '012adebd167e03225eb4b92d8f929d1d74aef6e198e63a7a016d851af38b1054'}, 'source/org/trillionnium/hepta/local/LocalModelEngine.java': {'bytes': 156180, 'sha256': 'd83c70bc8e730636c1ccbee61633e08ee347b218b5fd4022f2885b5fd71408c9'}, 'source/org/trillionnium/hepta/local/LocalModelImport.java': {'bytes': 18057, 'sha256': 'ce1b90e14676a5bbd1ef0669757fd6174f3745df1a16b1514b7b69b203ebed50'}, 'source/org/trillionnium/hepta/local/LocalRuntimeConfig.java': {'bytes': 8824, 'sha256': 'a8254c225ce27f297dc9f3401389ee4d203008e4f9c882806b41403532a88d2f'}, 'source/org/trillionnium/hepta/local/ModelProfile.java': {'bytes': 19371, 'sha256': '827462153b6a7bb1bc1653fc93cf96b66ac110584acb8d77b2e8b6aa49dea809'}, 'source/org/trillionnium/hepta/local/RuntimeConfigTransaction.java': {'bytes': 27360, 'sha256': 'f4744b4081d6ab7d48e37c1c5a5f95170f9b29c41694039aabf8a8e17de4d03d'}}
EXPECTED_BUILD_TOOLS = {'tools/PatchHtpOwnerLoop.java': {'bytes': 13803, 'sha256': '694f71ffe507f74e93dfa0351eb94497e3767260192508cf7751ac768a4d6da4'}, 'tools/prepare_htp_artifact_bundle.py': {'bytes': 7995, 'sha256': 'e9e9d2156e8ec735655990a43ae93efcb7c9172035fb79fd8a15ba314b1a98fe'}}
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


"""Additional checks for the explicit Fence/import successor of audited 027.

Embedded into a frozen auditor only after the exact new source manifest, Java
recipe and packager have been reviewed. No Android or device code is executed.
"""

REQUEST_SCHEMA = "hepta.027-successor-unsigned-audit-request.v1"
REQUEST_KEYS = {"schema", "result", "java_result", "java_jar", "previous_jar", "out"}
PREVIOUS_JAR_PIN = (8339718, "eaf20805756393237e3ea4f7bf63b92552cf2997a3b6259e5dbdea518fb486a4")
SOURCE_PREFIX = "tools/hcsn/mobile_razr_20261227/candidates/027/java/"
SUCCESSOR_FAMILIES = (
    "org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence",
    "org/trillionnium/hepta/local/LocalModelImport",
)
SESSION_FAMILY = "org/trillionnium/hepta/local/GeneralAppSession"
JAVA_COMMANDS = ["java-version", "javac-version", "original-queue-javap",
                 "compile-original-amendment-tool", "amend-original-worker",
                 "compile-java8-bootstrap-probe", "execute-java8-bootstrap-probe",
                 "compile-production-overlay", "actual-overlay-javap"]


def core_ref(value):
    need(type(value) is dict and {"path", "bytes", "sha256"} <= set(value), "FILE_REFERENCE_SHAPE")
    need(type(value["bytes"]) is int and value["bytes"] > 0
         and type(value["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", value["sha256"]),
         "FILE_REFERENCE_IDENTITY")
    need(type(value["path"]) is str and Path(value["path"]).is_absolute(), "ABSOLUTE_REFERENCE")
    if "resolved_path" in value:
        need(value["resolved_path"] == value["path"], "CANONICAL_REFERENCE")
    return {k: value[k] for k in ("path", "bytes", "sha256")}


def request_value(raw, expected_sha256):
    need(type(expected_sha256) is str and re.fullmatch("[0-9a-f]{64}", expected_sha256)
         and hashlib.sha256(raw).hexdigest() == expected_sha256, "FIXED_AUDIT_REQUEST_BYTES")
    value = parse(raw)
    need(type(value) is dict and set(value) == REQUEST_KEYS and value["schema"] == REQUEST_SCHEMA,
         "CLOSED_SUCCESSOR_REQUEST")
    for name in ("result", "java_result", "java_jar", "previous_jar"):
        need(core_ref(value[name]) == value[name], "CLOSED_REQUEST_REFERENCE:" + name)
    need(matches(value["previous_jar"], PREVIOUS_JAR_PIN), "EXACT_AUDITED_R4_PREDECESSOR_JAR")
    need(type(value["out"]) is str and Path(value["out"]).is_absolute(), "ABSOLUTE_AUDIT_OUTPUT")
    return value


def source_identities(rows):
    result = {}
    need(type(rows) is list, "SOURCE_ROWS")
    for row in rows:
        name = row["path"]
        need(type(name) is str and name.startswith(SOURCE_PREFIX), "EXPLICIT_SOURCE_PREFIX")
        relative = name[len(SOURCE_PREFIX):]
        need(relative and not relative.startswith("/") and "\\" not in relative
             and all(part not in ("", ".", "..") for part in relative.split("/"))
             and relative not in result, "UNIQUE_SOURCE_PATH")
        result[relative] = {k: row[k] for k in ("bytes", "sha256")}
    return result


def verify_successor_java(audit, result, overlay, manifest, report):
    need(core_ref(result["overlay_result"]) == audit.request["java_result"]
         and core_ref(result["compiled_jar"]) == audit.request["java_jar"], "REQUEST_ACTUAL_JAVA_JOIN")
    need(overlay["schema"] == "hepta.027-java-overlay-build.v1"
         and overlay["passed"] is True and overlay["complete_java_overlay_compiled"] is True
         and overlay["original_inputs_unchanged"] is True and overlay["original_026_jar_amended"] is True
         and overlay["phone_operations"] == 0
         and overlay["target_bytecode_major"] == 52 and overlay["language_source"] == 8,
         "ACTUAL_COMPLETE_SUCCESSOR_JAVA")
    for key in ("android_executed", "apk_built", "apk_signed", "apk_installed", "htp_executed",
                "app_integration_qualified"):
        need(overlay[key] is False, "JAVA_NO_DEVICE_OR_APK_EXECUTION:" + key)
    need(matches(overlay["output_jar"], JAVA_JAR_PIN)
         and matches(overlay["inputs"]["entry"], JAVA_ENTRY_PIN)
         and matches(overlay["inputs"]["source_manifest"], JAVA_MANIFEST_PIN)
         and matches(overlay["inputs"]["original_026_jar"], PARENT_JAR_PIN), "EXACT_JAVA_LINEAGE_PINS")
    need(manifest["schema"] == JAVA_MANIFEST_SCHEMA, "EXPLICIT_SUCCESSOR_MANIFEST_SCHEMA")
    production = source_identities(manifest["files"])
    build_tools = source_identities(manifest["build_tools"])
    need(not set(production) & set(build_tools), "SOURCE_TOOL_SETS_DISJOINT")
    need(production == EXPECTED_PRODUCTION_SOURCES and build_tools == EXPECTED_BUILD_TOOLS,
         "EXACT_REVIEWED_23_SOURCE_AND_TOOL_BYTES")
    need(overlay["production_sources_compiled"] == len(production)
         and overlay["inputs"]["sources"] == {**production, **build_tools}, "COMPILED_SOURCE_SET")
    root = Path(result["overlay_result"]["path"]).parent
    recipe = audit.raw(root / "inputs/build_java_overlay.py", JAVA_ENTRY_PIN)
    audit.save("source/build_java_overlay.py", recipe, root / "inputs/build_java_overlay.py")
    complete_raw = audit.raw(root / "BUILD-COMPLETE.json")
    need(parse(complete_raw) == {"result": {"bytes": JAVA_RESULT_PIN[0], "sha256": JAVA_RESULT_PIN[1]},
                                 "jar": overlay["output_jar"]}, "ACTUAL_JAVA_COMPLETE_MARKER")
    audit.save("java/BUILD-COMPLETE.json", complete_raw, root / "BUILD-COMPLETE.json")
    for relative, identity in sorted({**production, **build_tools}.items()):
        path = root / "sources" / relative
        raw = audit.raw(path, (identity["bytes"], identity["sha256"]))
        audit.save("java/sources/" + relative, raw, path)
    need([row["name"] for row in overlay["commands"]] == JAVA_COMMANDS, "EXACT_JAVA_COMMAND_SEQUENCE")
    for row in overlay["commands"]:
        need(row["exit_code"] == 0 and row["timed_out"] is False, "COMPLETE_JAVA_COMMAND")
        for stream in ("stdout", "stderr"):
            path = root / "commands" / (row["name"] + "." + stream)
            expected = row[stream]
            raw = audit.raw(path, (expected["bytes"], expected["sha256"]))
            audit.save("java/commands/" + row["name"] + "." + stream, raw, path)
    report["successor_java_source_count"] = len(production)
    report["successor_java_source_bytes_verified"] = True
    report["java_commands_with_raw_streams_verified"] = len(overlay["commands"])
    return sorted(name[len("source/"):-5] for name in production)


def member_family(name, families):
    return next((family for family in families
                 if name == family + ".class" or name.startswith(family + "$") and name.endswith(".class")), None)


def verify_successor_class_inventory(audit, old_classes, new_classes, report):
    previous = audit.request["previous_jar"]
    previous_classes, unused_layout = audit.zip_index(previous["path"], PREVIOUS_JAR_PIN)
    changed = sorted(name for name in set(previous_classes) | set(new_classes)
                     if previous_classes.get(name) != new_classes.get(name))
    need(set(previous_classes) <= set(new_classes), "NO_AUDITED_PREDECESSOR_CLASS_REMOVAL")
    need(changed and all(member_family(name, SUCCESSOR_FAMILIES) for name in changed),
         "ONLY_REVIEWED_FENCE_AND_IMPORT_FAMILIES_CHANGED")
    need({member_family(name, SUCCESSOR_FAMILIES) for name in changed} == set(SUCCESSOR_FAMILIES),
         "BOTH_REVIEWED_CHANGES_PRESENT_IN_ACTUAL_JAR")
    need(set(old_classes) <= set(new_classes), "NO_ORIGINAL_026_CLASS_REMOVAL")
    rows = [{"name": name, "previous": previous_classes.get(name), "candidate": new_classes.get(name)}
            for name in changed]
    audit.save("observations/R4-TO-SUCCESSOR-CLASS-DELTA.json", encode(rows))
    report["audited_predecessor_jar"] = previous
    report["successor_class_delta"] = {"previous_entries": len(previous_classes),
        "candidate_entries": len(new_classes), "changed_entries": len(rows),
        "added_entries": len(set(new_classes) - set(previous_classes)), "removed_entries": 0,
        "unchanged_entries": sum(previous_classes.get(n) == new_classes[n] for n in previous_classes),
        "allowed_families": list(SUCCESSOR_FAMILIES)}


def verify_gate_coverage(captured, old_classes, new_classes, source_roots, result, report):
    cg = captured["class_abi_closure"]
    modified = {name for name in old_classes if old_classes[name] != new_classes.get(name)}
    added = set(new_classes) - set(old_classes)
    strict = cg["strict_abi"]
    rows = strict["rows"]
    need(cg["exemptions"] == [] and strict["member_exemptions"] == 0
         and len(rows) == len({r["class"] for r in rows})
         and {r["class"] for r in rows} == modified
         and all(r["all_old_nonprivate_members_preserved"] is True
                 and r["old_synthetic_accessors_checked"] is True for r in rows),
         "EXACT_COMPLETE_STRICT_ABI_COVERAGE_WITHOUT_EXEMPTIONS")
    ac = cg["accessor_closure"]
    for key in ("changed_old_accessor_targets", "declared_delta_mismatches", "deleted_classes",
                "missing_old_accessor_targets", "non_synthetic_accessor_targets",
                "retained_class_byte_differences", "unresolved_merged_accessor_calls", "unsupported_removals"):
        need(ac[key] == [], "ACCESSOR_ERROR:" + key)
    need(ac["accessor_renaming_allowed"] is False and ac["accessor_semantic_changes_allowed"] is False
         and ac["ordinary_member_or_field_exemptions"] == 0, "NO_ACCESSOR_SEMANTIC_EXEMPTIONS")
    need(ac["old_class_count"] == len(old_classes) and ac["merged_class_count"] == len(new_classes)
         and ac["changed_or_added_class_count"] == len(modified) + len(added)
         and ac["retained_class_count"] == len(old_classes) - len(modified), "DERIVED_CLASS_GATE_COUNTS")
    need(ac["compiled_outer_families"] == sorted(set(source_roots) | {SESSION_FAMILY}),
         "EXACT_DECLARED_COMPILED_FAMILIES")
    mappings = ac["accessor_method_mapping"]
    need(ac["checked_old_accessor_count"] == len(mappings)
         and len(mappings) == len({tuple(row["old_target"]) for row in mappings}), "UNIQUE_ACCESSOR_ROW_COUNT")
    for row in mappings:
        need(row["same_target_and_semantics"] is True
             and row["old_normalized"] == row["actual_target"]["normalized"]
             and row["old_access"] == row["actual_target"]["access"] == ac["allowed_flags"],
             "ACTUAL_ACCESSOR_SEMANTIC_EQUIVALENCE")
        for caller in row["old_callers"]:
            name = caller["class"]
            need(old_classes[name]["sha256"] == caller["sha256"]
                 and caller["changed_by_overlay"] == (name in modified), "ACTUAL_OLD_ACCESSOR_CALLER")
            if caller["retained_byte_identical"]:
                need(old_classes[name] == new_classes[name], "ACTUAL_RETAINED_ACCESSOR_CALLER")
    for key in ("json_abi_jar", "json_abi_apk"):
        value = captured[key]
        need(value["application"]["sha256"] == result["compiled_jar"]["sha256"]
             and value["candidate"]["bad_reference_count"] == 0
             and value["candidate"]["bad_references"] == []
             and value["candidate"]["unavailable_class_references"] == [], "ACTUAL_JSON_ABI_CLOSURE")
        if key == "json_abi_apk":
            need(value["apk"]["bad_references"] == []
                 and value["apk"]["sha256"] == result["apk"]["sha256"], "ACTUAL_APK_JSON_ABI")
    report["actual_strict_abi_rows"] = len(rows)
    report["actual_accessor_rows"] = len(mappings)
    report["class_and_accessor_counts_derived_from_actual_inventories"] = True
    report["strict_abi_or_accessor_exemptions"] = 0


def verify_actual_dex(apk, gate, report):
    import zlib
    rows = gate["dex_accessor_closure"]["dex"]
    need(len(rows) == len({row["name"] for row in rows}), "UNIQUE_DEX_GATE_ROWS")
    total = 0
    for row in rows:
        raw = apk.read(row["name"])
        need(len(raw) >= 112 and re.fullmatch(b"dex\\n[0-9]{3}\\x00", raw[:8])
             and struct.unpack_from("<I", raw, 32)[0] == len(raw)
             and struct.unpack_from("<I", raw, 36)[0] == 112
             and struct.unpack_from("<I", raw, 40)[0] == 0x12345678, "STANDARD_ACTUAL_DEX_HEADER")
        need(hashlib.sha1(raw[32:]).digest() == raw[12:32]
             and zlib.adler32(raw[12:]) & 0xffffffff == struct.unpack_from("<I", raw, 8)[0],
             "ACTUAL_DEX_INTERNAL_SIGNATURE_AND_CHECKSUM")
        method_count, method_offset = struct.unpack_from("<II", raw, 88)
        need(method_count == row["method_id_count"]
             and method_offset + method_count * 8 <= len(raw), "ACTUAL_DEX_METHOD_TABLE_COUNT")
        total += method_count
    closure = gate["dex_accessor_closure"]
    need(closure["unresolved_accessor_ids"] == [] and closure["scanned_method_ids"] == total
         and closure["dex_checksum_and_sha1_verified"] is True, "COMPLETE_ACTUAL_DEX_GATE_COVERAGE")
    report["actual_dex_method_ids"] = total
    report["actual_dex_partition_count"] = len(rows)


def verify_unsigned_tail(audit, apk_ref, report):
    path, before = audit.checked_path(apk_ref["path"], 512 * 1024 * 1024)
    with path.open("rb") as stream:
        size = path.stat().st_size
        length = min(size, 65557)
        stream.seek(size - length)
        tail = stream.read(length)
        candidates = []
        for offset in range(len(tail) - 22, -1, -1):
            if tail[offset:offset + 4] == b"PK\x05\x06":
                fields = struct.unpack_from("<4s4H2IH", tail, offset)
                if offset + 22 + fields[-1] == len(tail):
                    candidates.append((offset, fields))
        need(len(candidates) == 1, "UNIQUE_STANDARD_ZIP_END")
        offset, fields = candidates[0]
        unused_sig, disk, cd_disk, entries_disk, entries, cd_size, cd_offset, comment = fields
        need(disk == cd_disk == 0 and entries_disk == entries and entries < 65535
             and cd_offset + cd_size == size - length + offset and cd_offset >= 24,
             "STANDARD_SINGLE_DISK_ZIP_DIRECTORY")
        stream.seek(cd_offset - 24)
        footer = stream.read(24)
        need(len(footer) == 24 and footer[-16:] != b"APK Sig Block 42", "ACTUAL_APK_SIGNING_BLOCK_ABSENT")
    audit.checked_end(path, before, {"bytes": apk_ref["bytes"], "sha256": apk_ref["sha256"]})
    result = {"schema": "hepta.027-unsigned-apk-tail.v1", "apk_sha256": apk_ref["sha256"],
              "apk_bytes": apk_ref["bytes"], "central_directory_offset": cd_offset,
              "central_directory_bytes": cd_size, "zip_entry_count": entries,
              "eocd_comment_bytes": comment, "apk_signing_block_magic_absent_at_required_footer": True}
    audit.save("observations/APK-UNSIGNED-TAIL.json", encode(result))
    report["actual_unsigned_tail_verified"] = True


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
    source_raw = audit.raw(source_root / "sources/APP-INTEGRATION-SOURCE-r8.json", JAVA_MANIFEST_PIN)
    audit.save("java/APP-INTEGRATION-SOURCE-r8.json", source_raw, source_root / "sources/APP-INTEGRATION-SOURCE-r8.json")
    need(captured["source_manifest"]["fixed_java_source_manifest"] == parse(source_raw)
         and captured["source_manifest"]["compiled_jar"] == result["compiled_jar"], "JAVA_LINEAGE")
    source_roots = verify_successor_java(audit, result, overlay, parse(source_raw), report)
    old_classes, _ = audit.zip_index(parent["compiled_jar"]["path"], PARENT_JAR_PIN)
    new_classes, _ = audit.zip_index(result["compiled_jar"]["path"], JAVA_JAR_PIN)
    verify_successor_class_inventory(audit, old_classes, new_classes, report)
    verify_gate_coverage(captured, old_classes, new_classes, source_roots, result, report)
    class_delta = captured["class_delta"]
    changed = {n for n in set(old_classes) | set(new_classes) if old_classes.get(n) != new_classes.get(n)}
    need(len(class_delta["entries"]) == len({r["name"] for r in class_delta["entries"]})
         and changed == {r["name"] for r in class_delta["entries"]}, "ACTUAL_JAR_DELTA")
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
    verify_unsigned_tail(audit, apk_ref, report)
    with zipfile.ZipFile(apk_ref["path"]) as apk:
        verify_actual_dex(apk, dg, report)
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
    global RESULT_PIN, JAVA_JAR_PIN, JAVA_RESULT_PIN
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    request_path = args.request.absolute()
    preflight = Audit(request_path.parent)
    request_raw = preflight.raw(request_path, maximum=1048576)
    request = request_value(request_raw, args.request_sha256)
    result_path, out = Path(request["result"]["path"]), Path(request["out"])
    RESULT_PIN = tuple(request["result"][k] for k in ("bytes", "sha256"))
    JAVA_RESULT_PIN = tuple(request["java_result"][k] for k in ("bytes", "sha256"))
    JAVA_JAR_PIN = tuple(request["java_jar"][k] for k in ("bytes", "sha256"))
    need(out.resolve() == out and request_path != out and out not in request_path.parents, "AUDIT_REQUEST_OUTPUT_SEPARATION")
    for key in ("result", "java_result", "java_jar", "previous_jar"):
        protected = Path(request[key]["path"]).parent
        need(out != protected and out not in protected.parents and protected not in out.parents, "AUDIT_INPUT_TREE_SEPARATION")
    need(out.parent.is_dir() and out.parent.resolve(strict=True) == out.parent and not out.exists(), "FRESH_CANONICAL_AUDIT_OUTPUT")
    need(not (out == result_path.parent or out in result_path.parents or result_path.parent in out.parents), "OUTPUT_BUILD_TREE_OVERLAP")
    archive = out.with_suffix(".tar.xz")
    need(not archive.exists(), "FRESH_AUDIT_ARCHIVE")
    out.mkdir(mode=0o700)
    audit = Audit(out)
    audit.request = request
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
        audit.raw(request_path, (len(request_raw), args.request_sha256))
        audit.save("AUDIT-REQUEST.private.json", request_raw, request_path)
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
