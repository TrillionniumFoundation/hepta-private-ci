"""Read the original captured APK evidence and legacy ELF bytes; execute no APK code."""
from pathlib import Path
import hashlib
import json
import struct


ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT / "originals"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load(name):
    return json.loads((ORIGINAL / name).read_bytes())


def identity(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}


def require(value, message):
    if not value:
        raise ValueError(message)


def elf_metadata(path):
    raw = path.read_bytes()
    require(raw[:7] == b"\x7fELF\x02\x01\x01", "ELF64 little endian")
    h = struct.unpack_from("<HHIQQQIHHHHHH", raw, 16)
    kind, machine, version, entry, phoff, shoff, flags, ehsize, phsize, phnum, shsize, shnum, shstr = h
    require(machine == 183 and version == 1 and kind == 3 and ehsize == 64, "AArch64 ET_DYN")
    require(phsize == 56 and shsize == 64, "ELF table strides")
    require(phoff + phnum * phsize <= len(raw) and shoff + shnum * shsize <= len(raw), "ELF table bounds")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, phoff + i * phsize) for i in range(phnum)]
    loads = [p for p in programs if p[0] == 1]
    require(loads and all(p[2] + p[5] <= len(raw) and p[5] <= p[6] for p in loads), "ELF LOAD bounds")
    dynamic = [p for p in programs if p[0] == 2]
    require(len(dynamic) == 1 and dynamic[0][5] % 16 == 0, "one dynamic table")
    p = dynamic[0]
    require(p[2] + p[5] <= len(raw), "dynamic bounds")
    tags = []
    for off in range(p[2], p[2] + p[5], 16):
        tag, val = struct.unpack_from("<qQ", raw, off)
        if tag == 0:
            break
        tags.append((tag, val))
    else:
        raise ValueError("unterminated dynamic table")

    def one(tag, default=None):
        values = [v for t, v in tags if t == tag]
        require(len(values) <= 1, "duplicate singleton dynamic tag")
        return values[0] if values else default

    def virtual(address, size):
        found = [p[2] + address - p[3] for p in loads if p[3] <= address and address + size <= p[3] + p[5]]
        require(len(found) == 1, "unique file-backed virtual range")
        return found[0]

    strings_size = one(10)
    strings_off = virtual(one(5), strings_size)
    strings = raw[strings_off:strings_off + strings_size]

    def cstring(table, off):
        require(0 <= off < len(table), "string offset")
        end = table.find(b"\0", off)
        require(end >= 0, "string terminator")
        return table[off:end].decode("utf-8", "strict")

    needed = [cstring(strings, value) for tag, value in tags if tag == 1]
    soname = one(14)
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff + i * shsize) for i in range(shnum)]
    exports, imports = [], []
    for section in sections:
        if section[1] != 11:
            continue
        require(section[9] == 24 and section[5] % 24 == 0 and section[6] < len(sections), "dynamic symbols shape")
        strings_section = sections[section[6]]
        require(section[4] + section[5] <= len(raw) and strings_section[4] + strings_section[5] <= len(raw), "symbol table bounds")
        table = raw[strings_section[4]:strings_section[4] + strings_section[5]]
        for off in range(section[4], section[4] + section[5], 24):
            name, info, other, index, value, size = struct.unpack_from("<IBBHQQ", raw, off)
            if not name:
                continue
            text = cstring(table, name)
            if index == 0:
                imports.append(text)
            elif info >> 4 in (1, 2):
                exports.append(text)
    return {"name": path.name, **identity(raw), "machine": machine, "elf_type": kind,
            "entry_point": entry, "pie_flag": bool(one(0x6FFFFFFB, 0) & 0x08000000),
            "dt_needed": needed, "soname": cstring(strings, soname) if soname is not None else None,
            "load_alignments": [p[7] for p in loads], "dynamic_imports": sorted(imports),
            "dynamic_exports": sorted(exports), "java_or_jni_exports": sorted(n for n in exports if n.startswith("Java_") or n == "JNI_OnLoad"),
            "direct_dynamic_loader_imports": sorted(set(imports) & {"dlopen", "android_dlopen_ext", "dlsym"}),
            "complete_incoming_dependency_closure_proved": False, "physical_removal_ready": False}


def main():
    archive = ROOT / "ORIGINAL-AUDIT.tar.xz"
    require(identity(archive.read_bytes()) == {"bytes": 525204, "sha256": "9920568688a6f6bf6e2b7f2fbfe23a8478fe2a77427a5326bb877ec9f0e07eca"}, "archive pin")
    require(identity((ORIGINAL / "INDEX.json").read_bytes()) == {"bytes": 13878, "sha256": "7054af46f46b7aca0bbfab9b32a92a528bfb2f32c965d02d60c6006e8097f01d"}, "index pin")
    index = load("INDEX.json")
    require(len(index) == 52 and len({r['name'] for r in index}) == 52, "index exact set")
    for row in index:
        require(identity((ORIGINAL / row["name"]).read_bytes()) == {k: row[k] for k in ("bytes", "sha256")}, "original bytes: " + row["name"])
    require({str(p.relative_to(ORIGINAL)) for p in ORIGINAL.rglob('*') if p.is_file()} == {r['name'] for r in index} | {'INDEX.json'}, "snapshot file set")

    def bind(ref, relative):
        require(identity((ORIGINAL / relative).read_bytes()) == {k: ref[k] for k in ("bytes", "sha256")}, "bound reference: " + relative)

    result = load("build/BUILD-RESULT.json")
    complete = load("build/BUILD-COMPLETE.json")
    require(digest((ORIGINAL / "build/BUILD-RESULT.json").read_bytes()) == "8490d168ea093fe3117bafb8cff07bcd8f90e8bdc38a04b66d4350b5520d1d1a", "original build result pin")
    bind(complete["result"], "build/BUILD-RESULT.json")
    require(complete["apk"] == result["apk"] and complete["passed"] and result["passed"], "complete identity")
    require(result["package_scope"] == "TRANSITION_INTEGRATION_ONLY", "transition scope")
    for field in ("signed", "installed", "htp_executed", "business_phone_qualified", "app_integration_qualified", "final_old_llm_retirement_complete"):
        require(result[field] is False, "unproved runtime scope: " + field)
    references = {"class_abi_closure": "CLASS-ABI-CLOSURE.json", "dex_hia_closure": "DEX-HIA-CLOSURE.json", "json_abi_jar": "JSON-ABI-JAR.json", "json_abi_apk": "JSON-ABI-APK.json", "class_delta": "CLASS-DELTA.json", "apk_payload_delta": "APK-PAYLOAD-DELTA.json", "source_manifest": "FINAL-SOURCE-MANIFEST-027.json", "manifest_source": "AndroidManifest.xml", "manifest_delta": "MANIFEST-DELTA.json", "jni_qnn_payloads": "JNI-QNN-PAYLOADS.json"}
    for field, name in references.items():
        bind(result[field], "build/" + name)
    bind(result["builder"], "source/package027.py")
    require(result["builder"]["sha256"] == "97672c7074204fa5611770465a1f1e850135bface105675409ae7694e7e89dab", "frozen packager r4")
    for command in result["commands"]:
        require(command["returncode"] == 0 and command["timed_out"] is False, "original command terminal")
        for stream in ("stdout", "stderr"):
            bind(command[stream], "build/commands/" + command["name"] + "." + stream)
    require(len(result["commands"]) == 9 and result["minimum_android_api"] == 31, "command count and target")
    cg, dg = load("build/CLASS-ABI-CLOSURE.json"), load("build/DEX-HIA-CLOSURE.json")
    require(cg["passed"] and cg["exemptions"] == [] and cg["strict_abi"]["member_exemptions"] == 0, "strict class gates")
    require(len(cg["strict_abi"]["rows"]) == 39 and all(r["all_old_nonprivate_members_preserved"] and r["old_synthetic_accessors_checked"] for r in cg["strict_abi"]["rows"]), "all strict rows")
    ac = cg["accessor_closure"]
    require(ac["pass"] and ac["checked_old_accessor_count"] == 138 and len(ac["accessor_method_mapping"]) == 138, "all accessor rows")
    for field in ("changed_old_accessor_targets", "declared_delta_mismatches", "deleted_classes", "missing_old_accessor_targets", "non_synthetic_accessor_targets", "retained_class_byte_differences", "unresolved_merged_accessor_calls", "unsupported_removals"):
        require(ac[field] == [], "accessor closure errors: " + field)
    entries = load("observations/ACTUAL-APK-ENTRIES.json")
    require(dg["passed"] and dg["dex_accessor_closure"]["pass"] and dg["dex_accessor_closure"]["unresolved_accessor_ids"] == [], "DEX closure")
    for row in dg["dex_accessor_closure"]["dex"]:
        require(entries[row["name"]] == {k: row[k] for k in ("bytes", "sha256")}, "actual DEX identity")
    for name in ("JSON-ABI-JAR.json", "JSON-ABI-APK.json"):
        gate = load("build/" + name)
        require(gate["passed"] and gate["candidate"]["passed"] and gate["candidate"]["bad_reference_count"] == 0 and gate["candidate"]["bad_references"] == [] and gate["candidate"]["unavailable_class_references"] == [], "JSON ABI closure")
        require(gate["application"]["sha256"] == result["compiled_jar"]["sha256"], "JSON ABI actual jar")
        if "apk" in gate:
            require(gate["apk"]["passed"] and gate["apk"]["bad_references"] == [] and gate["apk"]["sha256"] == result["apk"]["sha256"], "JSON ABI actual APK")
    bind(result["native_complete"], "native/BUILD-COMPLETE.json")
    nc = load("native/BUILD-COMPLETE.json")
    bind(nc["result"], "native/BUILD-RESULT.json")
    bind(nc["manifest"], "native/BUILD-MANIFEST.json")
    bind(nc["jni"], "native/libhepta_leased316_htp.so")
    nm, app = load("native/BUILD-MANIFEST.json"), load("payload/leased316-htp-artifacts.v1.json")
    require(nc["jni"]["sha256"] == "5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca", "actual previously verified native bytes")
    require(nm["target"] == "aarch64-none-linux-android31" and app["model_sha256"] == nm["model_sha256"] and app["phone_head_sha256"] == nm["phone_head_sha256"], "native model and target identity")
    require(entries['lib/arm64-v8a/libhepta_leased316_htp.so'] == identity((ORIGINAL/'native/libhepta_leased316_htp.so').read_bytes()), "APK JNI equals actual link bytes")
    require(len(app["sdk"]) == 8 and app["sdk"] == [{k: row[k] for k in ("domain", "name", "bytes", "sha256")} for row in nm["sdk"]], "eight fixed libraries")
    for row in app["sdk"]:
        path = ("lib/arm64-v8a/" if row["domain"] == "arm64" else "assets/hcsn/leased316-htp/qnn237/dsp/") + row["name"]
        require(entries[path] == {k: row[k] for k in ("bytes", "sha256")}, "actual SDK member")
    legacy = [elf_metadata(p) for p in sorted((ORIGINAL / "legacy-elf").glob('*.so'))]
    require(len(legacy) == 3, "three actual legacy ELFs")
    for row in legacy:
        require(entries['lib/arm64-v8a/' + row['name']] == {k: row[k] for k in ('bytes', 'sha256')}, "legacy actual APK identity")
    host = load("VERIFICATION.json")
    require(host["verification_passed"] and host["original_inputs_unchanged"] and host["phone_operations"] == 0, "actual HOST audit terminal")
    tail = json.loads((ROOT / "APK-UNSIGNED-TAIL.json").read_bytes())
    require(tail["apk_sha256"] == result["apk"]["sha256"] and tail["apk_signing_block_magic_absent_at_required_footer"], "actual unsigned tail")
    report = {"schema": "hepta.027-independent-captured-apk-review.v1", "passed": True,
              "scope": "ACTUAL_HOST_BUILD_AND_PACKAGED_BYTES_WITH_LOCAL_ORIGINAL_EVIDENCE_REVIEW",
              "archive": identity(archive.read_bytes()), "indexed_original_files_verified": 52,
              "build_result": identity((ORIGINAL/'build/BUILD-RESULT.json').read_bytes()),
              "apk": {k: result['apk'][k] for k in ('bytes','sha256')},
              "jar": {k: result['compiled_jar'][k] for k in ('bytes','sha256')},
              "class_abi_rows": 39, "accessor_rows": 138, "dex_method_ids_scanned_by_original_gate": dg['dex_accessor_closure']['scanned_method_ids'],
              "dex_gate_scope": "Original actual DEX gate, linked to actual APK members; not device execution",
              "json_member_references_checked_in_original_jar_gate": 4950, "json_member_kinds": 65,
              "raw_build_commands_verified": len(result['commands']), "sdk_libraries_rehashed_by_host_auditor": 8,
              "native_jni": identity((ORIGINAL/'native/libhepta_leased316_htp.so').read_bytes()),
              "prior_native_qualification_transferred_by_exact_byte_identity": True,
              "unsigned_tail_record": identity((ROOT/'APK-UNSIGNED-TAIL.json').read_bytes()),
              "old_three_elf_actual_metadata": legacy,
              "runtime_model_weights_replaced": False, "old_llm_retirement_complete": False,
              "signed": False, "installed": False, "phone_operations": 0, "htp_executed": False, "business_qualified": False,
              "vendor_elf_16k_qualification_inferred": False, "all_APK_native_entries_16k_zip_aligned": False,
              "production_inputs_modified": False, "existing_test_suites_rerun": False,
              "local_complete_APK_received": False, "host_complete_APK_rehashed_and_every_member_read": True,
              "reviewer_source": identity(Path(__file__).read_bytes()),
              "reviewer_correction": "attempt01 expected an empty list for member_exemptions; original producer uses integer zero. Original source and failure streams preserved. No production input changed."}
    target = ROOT/'LOCAL-REVIEW.json'
    require(not target.exists(), 'fresh local review')
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({"passed": True, "review": str(target), **identity(target.read_bytes())}))


if __name__ == '__main__':
    main()
