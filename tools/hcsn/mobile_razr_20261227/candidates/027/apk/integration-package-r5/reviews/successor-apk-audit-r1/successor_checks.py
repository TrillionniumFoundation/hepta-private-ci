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
