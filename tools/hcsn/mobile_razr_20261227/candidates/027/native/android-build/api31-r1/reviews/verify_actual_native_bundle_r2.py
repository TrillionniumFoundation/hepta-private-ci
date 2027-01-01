#!/usr/bin/env python3
"""Independent readback audit of the actual API31 JNI and collected build files.

Uses already captured local GNU readelf/nm observations plus direct ELF parsing.
No compiler, Android library, SDK backend, or phone is executed by this audit.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import posixpath
import re
import shlex
import struct

RESULT = (55950, "3f85a5ae790469b9eae98a60143a1c58c085514a62e31582bfd079e03057bd1f")
PRODUCER = (37407, "1fc711429d388f088030c3f3ca6a3a6a56794892d230ade04efa0420a54f5791")
INDEX = (33124, "efefc7e548383b42bbb3bb9bb4c0b19fe1aca96cebca368843f8b0bc0dd6d355")
UNITS = ["htpa_scope.c", "htpa_bridge.c", "htpa_backend_qnn.c", "htpa_jni.c", "lsq_qnn_bank.c",
         "probe_runtime.c", "lsq_parameters.c", "lsq_precision.c", "lsq_output_guard.c", "probe_integrity.c", "jni_abi_guard.c"]


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def pin(item):
    return item["bytes"], item["sha256"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "static-observation", "historical-inputs", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    need(not args.out.exists(), "fresh audit output required")
    root = args.bundle.resolve()
    raw = {}

    def read(relative, expected=None):
        path = root / relative
        need(path.is_file() and not path.is_symlink(), "regular collected file required")
        data = path.read_bytes()
        if expected is not None:
            need((len(data), sha(data)) == tuple(expected), "collected byte identity: " + relative)
        raw[relative] = data
        return data

    def parse(relative, expected=None):
        def unique(items):
            out = {}
            for key, item in items:
                need(key not in out, "duplicate JSON key")
                out[key] = item
            return out
        return json.loads(read(relative, expected), object_pairs_hook=unique)

    index = parse("REVIEW-INDEX.json", INDEX)
    need(index["schema"] == "hepta.htp316.actual-native-review-bundle.v1" and index["file_count"] == len(index["files"]) == 92,
         "actual collection inventory")
    remote = {}
    names = set()
    for item in index["files"]:
        name = item["archive_name"]
        need(not Path(name).is_absolute() and ".." not in Path(name).parts and name not in names, "unique contained collection member")
        names.add(name)
        read(name, pin(item))
        remote.setdefault(item["remote_path"], []).append(name)
    need({str(x.relative_to(root)) for x in root.rglob("*") if x.is_file()} == names | {"REVIEW-INDEX.json"},
         "all and only collected files present")
    result = parse("build/BUILD-RESULT.json", RESULT)
    marker = parse("build/BUILD-COMPLETE.json")
    manifest = parse("build/BUILD-MANIFEST.json", pin(result["artifact_manifest"]))
    source = parse("build/NATIVE-SOURCE-MANIFEST.json", pin(result["source_manifest"]))
    descriptor = parse("capture/INPUT-DESCRIPTOR.json", pin(result["source_inputs"][0]))
    producer = read("build/recipe/build_android_jni.py", PRODUCER)
    constants = {}
    for node in ast.parse(producer).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                constants[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    need(result["schema"] == constants["BUILD_SCHEMA"] and result["passed"] is True, "successful baseline result")
    need(marker["schema"] == "hepta.htp316.android-build-complete.v1" and marker["passed"] is True,
         "actual completion schema")
    need(pin(marker["result"]) == RESULT and marker["manifest"] == result["artifact_manifest"]
         and marker["jni"] == result["jni"], "marker binds actual result/manifest/JNI")
    need(manifest["source_manifest"] == result["source_manifest"]
         and manifest["jni"]["source_manifest_sha256"] == sha(raw["build/NATIVE-SOURCE-MANIFEST.json"]), "source/JNI identity chain")
    for data in (result, manifest, source, descriptor):
        need(data["model_sha256"] == constants["STEM"] and data["phone_head_sha256"] == constants["HEAD"], "unchanged STEM and HEAD")
    for data in (manifest, source, descriptor):
        need(data["target"] == constants["TARGET"] == "aarch64-none-linux-android31"
             and data["sdk_build"] == constants["SDK_BUILD"], "API31 and fixed SDK identity")
    need(manifest["descriptor_sha256"] == source["descriptor_sha256"] == sha(raw["capture/INPUT-DESCRIPTOR.json"]),
         "actual descriptor identity")
    need(raw["build/INPUT-DESCRIPTOR.json"] == raw["capture/INPUT-DESCRIPTOR.json"], "exact descriptor snapshot")
    need(source["original_inputs"] == result["source_inputs"] and len(source["original_inputs"]) == 23
         and source["compiled_translation_units"] == UNITS, "original inputs and compile units")
    need(pin(result["source_inputs"][1]) == PRODUCER, "actual build consumed frozen producer")
    for data, fields in ((result, ("actual_qnn_execution", "app_integration_qualified", "binary_executed")),
                         (marker, ("device_execution", "app_integration_qualified")),
                         (manifest, ("actual_qnn_execution", "app_uid_admission_qualified", "app_integration_qualified",
                          "all_vendor_libraries_16k_qualified", "vendor_libraries_modified", "android_app_java_compiled")),
                         (source, ("cpu_dense_fallback", "java_f64_state_replaced", "runtime_weights_edited", "jni_host_test_sources_included"))):
        need(all(data[field] is False for field in fields), "original scope flags remain false")
    build = Path(result["jni"]["path"]).parent
    staged = {row["path"]: row for row in source["staged_sources"]}
    need(len(staged) == len(source["staged_sources"]) == 23, "unique staged source inventory")
    for remote_path, item in staged.items():
        relative = str(Path(remote_path).relative_to(build))
        read("build/" + relative, pin(item))
    for relative, expected in constants["NATIVE_PINS"].items():
        read("build/source/" + Path(relative).name, expected)
    for name, expected in constants["FROZEN_PINS"].items():
        read("build/source/" + name, expected)
    read("build/source/lsq_parameters.c", constants["PARAMETERS"])
    read("build/java/LeasedStemHtpNative.java", constants["JAVA_PIN"])
    draft = raw["build/source/htpa_jni.c"]
    need(hashlib.sha1(b"blob " + str(len(draft)).encode() + b"\0" + draft).hexdigest() == constants["JNI_GIT"], "original JNI implementation bytes")
    guards = [ast.literal_eval(node.value) for node in ast.walk(ast.parse(producer))
              if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "guard" for t in node.targets)]
    need(len(guards) == 1 and raw["build/source/jni_abi_guard.c"] == guards[0], "actual API31 C/JNI compile guard")
    read("build/source/custom_package_pins.h", (249, "c70774b022948190ef65fa0132541f64daee5afc0e8eb1b32ae61b49da4cabe1"))
    read("build/headers/jni.h", pin(descriptor["files"]["jni_header"]))
    generated = source["generated_jni_header"]
    need(generated == staged[generated["path"]], "actual generated header staged for C compilation")
    actual_abi, previous = {}, None
    for line in raw["build/javap-native.stdout"].decode().splitlines():
        found = re.search(r'\b(native[A-Z]\w*)\(', line)
        if found:
            previous = found.group(1)
        elif line.strip().startswith("descriptor:") and previous is not None:
            need(previous not in actual_abi, "unique native Java declaration")
            actual_abi[previous] = line.split("descriptor:", 1)[1].strip()
            previous = None
    need(actual_abi == result["actual_java_descriptors"] == source["java_declaration_abi"] == constants["DESCRIPTORS"], "six actual Java ABI descriptors")
    exports = sorted(constants["JNI_PREFIX"] + name for name in constants["DESCRIPTORS"])
    generated_raw = raw["build/headers/org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative.h"]
    need(sorted(re.findall(rb'JNICALL\s+(Java_\w+)\s*\(', generated_raw)) == [x.encode() for x in exports], "six javac-h exports")
    files = descriptor["files"]
    trees = descriptor["trees"]
    known = descriptor["known_pins"]
    history_raw = args.historical_inputs.read_bytes()
    need(sha(history_raw) == known["historical_manifest"]["sha256"], "original historical manifest identity")
    history = json.loads(history_raw)
    need(hashlib.sha1(b"blob " + str(len(history_raw)).encode() + b"\0" + history_raw).hexdigest() == constants["HISTORICAL_GIT"], "historical Git object identity")
    for role, old_role in (("android_clang", "clang"), ("android_ld", "lld")):
        need(pin(files[role]) == pin(history["external_arm64_tool_pins"][old_role]), "original actual Android tool pin")
    need(files["jni_header"]["sha256"] == history["jni_header_sha256"], "original real JNI header pin")
    runtime = [(x["domain"], x["name"], x["bytes"], x["sha256"]) for x in known["runtime"]]
    need(runtime == [tuple(row) for row in constants["RUNTIME_PINS"]] and manifest["sdk"] == known["runtime"], "exact eight SDK identity records")
    sdk_files, symlinks, tree_counts = {}, [], {}
    for role, tree in trees.items():
        need(sha(encoded(tree["entries"])) == tree["inventory_sha256"], "captured SDK inventory digest")
        need(len({x["relative"] for x in tree["entries"]}) == len(tree["entries"]), "SDK inventory unique paths")
        tree_counts[role] = len(tree["entries"])
        for item in tree["entries"]:
            path = str(Path(tree["root"]) / item["relative"])
            if item["kind"] == "file" or item.get("directory") is False:
                sdk_files[path] = item
            if item["kind"] == "symlink":
                symlinks.append((path, str(Path(tree["root"]) / item["resolved_relative"])))
    qnn_root = Path(trees["qnn_headers"]["root"])
    for item in history["qnn_headers"]:
        need(pin(sdk_files[str(qnn_root / item["path"])]) == pin(item), "historical QNN header pins")
    crt_records = []
    for name in ("crtbegin_so.o", "crtend_so.o", "libc.so", "libm.so", "libdl.so"):
        remote_path = str(Path(trees["android_sysroot"]["root"]) / "usr/lib/aarch64-linux-android/31" / name)
        item = sdk_files[remote_path]
        payload = read("sdk-api31/" + name, pin(item))
        need(payload[:7] == b"\x7fELF\x02\x01\x01" and struct.unpack_from("<H", payload, 18)[0] == 183, "actual API31 AArch64 object")
        if name.startswith("crt"):
            need(pin(item) == pin(history["external_arm64_tool_pins"][name]), "original 018 CRT bytes retained")
            need(remote_path in raw["build/android-link.map"].decode(), "link map selected actual API31 CRT")
        crt_records.append({"name": name, "remote_path": remote_path, "bytes": len(payload), "sha256": sha(payload)})
    need("/aarch64-linux-android/21/" not in raw["build/android-link.map"].decode(), "no API21 object in actual link map")
    dependencies = {x["path"]: x for x in source["compiler_observed_dependencies"]}
    need(len(dependencies) == len(source["compiler_observed_dependencies"]) == 157, "unique observed compiler dependencies")
    for path, item in dependencies.items():
        need(item["resolved_path"] == path and path in staged | sdk_files
             and pin(item) == pin((staged | sdk_files)[path]), "dependency belongs to exact captured source/SDK bytes")
    observed_dependencies = set()
    for unit in UNITS:
        text = raw["build/objects/" + unit + ".d"].decode().replace("\\\n", " ")
        target, contents = text.split(": ", 1)
        need(target == str(build / "objects" / (unit + ".o")), "actual dependency-file output target")
        for path in shlex.split(contents):
            path = posixpath.normpath(path if path.startswith("/") else str(build / path))
            for original, replacement in sorted(symlinks, key=lambda x: len(x[0]), reverse=True):
                if path == original or path.startswith(original + "/"):
                    path = replacement + path[len(original):]
            observed_dependencies.add(path)
    need(observed_dependencies == set(dependencies), "all eleven actual .d files equal recorded dependency closure")
    java = files["java"]["path"]
    javac = [java, "-m", "jdk.compiler/com.sun.tools.javac.Main"]
    javap = [java, "-m", "jdk.jdeps/com.sun.tools.javap.Main"]
    clang, linker = files["android_clang"]["path"], files["android_ld"]["path"]
    common = ["--target=" + constants["TARGET"], "--sysroot=" + trees["android_sysroot"]["root"],
        "-resource-dir=" + trees["android_resource"]["root"], "-std=c11", "-O2", "-fno-fast-math", "-ffp-contract=off",
        "-fPIC", "-fvisibility=hidden", "-Wall", "-Wextra", "-Werror", "-Wno-misleading-indentation",
        "-I", str(build / "source"), "-I", str(build / "headers"), "-I", trees["qnn_headers"]["root"]]
    expected_commands = [("java-version", [java, "-version"]), ("javac-version", javac + ["-version"]),
        ("javac-jni-header", javac + ["-encoding", "UTF-8", "-proc:none", "-implicit:none", "-Xlint:all", "-Werror", "-h", str(build / "headers"), "-d", str(build / "classes"), str(build / "java/org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpNative.java")]),
        ("javap-native", javap + ["-private", "-s", "-classpath", str(build / "classes"), constants["PACKAGE"]]),
        ("javap-dense", javap + ["-private", "-s", "-classpath", str(build / "classes"), constants["PACKAGE"] + "$NativeDense"]),
        ("clang-version", [clang, "--version"]), ("linker-version", [linker, "--version"])]
    for unit in UNITS:
        expected_commands.append(("compile-" + unit, [clang, *common, "-MD", "-MF", str(build / "objects" / (unit + ".d")), "-c", str(build / "source" / unit), "-o", str(build / "objects" / (unit + ".o"))]))
    expected_commands += [("link-android-jni", [clang, *common, "--ld-path=" + linker,
        *[str(build / "objects" / (unit + ".o")) for unit in UNITS], "-shared", "-Wl,--no-undefined",
        "-Wl,-z,relro,-z,now,-z,noexecstack", "-Wl,-z,max-page-size=16384", "-Wl,-z,common-page-size=16384",
        "-Wl,-soname," + constants["SONAME"], "-Xlinker", "--version-script=" + str(build / "jni-exports.map"),
        "-Xlinker", "-Map=" + str(build / "android-link.map"), "-ldl", "-lm", "-pthread", "-o", str(build / constants["SONAME"])]),
        ("readelf-jni", [files["readelf"]["path"], "-h", "-l", "-d", "--wide", str(build / constants["SONAME"])]),
        ("nm-jni", [files["nm"]["path"], "-D", "--defined-only", str(build / constants["SONAME"])])]
    need(len(result["commands"]) == len(expected_commands) == 21, "actual command count")
    for command, (name, argv) in zip(result["commands"], expected_commands):
        need(command["name"] == name and command["argv"] == argv and command["rc"] == 0, "exact successful compile/link command: " + name)
        need(command["started_monotonic_ns"] <= command["finished_monotonic_ns"], "actual command clock ordering")
        for stream in ("stdout", "stderr"):
            read("build/" + name + "." + stream, pin(command[stream]))
    library = read("build/" + constants["SONAME"], pin(result["jni"]))
    need(pin(manifest["jni"]) == pin(result["jni"]), "actual ELF bound by artifact manifest")
    eh = struct.unpack_from("<16sHHIQQQIHHHHHH", library)
    need(eh[0][:7] == b"\x7fELF\x02\x01\x01" and (eh[1], eh[2], eh[3], eh[4]) == (3, 183, 1, 0), "ELF64 little-endian AArch64 DYN entry0")
    need(eh[8] == 64 and eh[9] == 56 and eh[5] + eh[9] * eh[10] <= len(library), "bounded ELF program headers")
    programs = [struct.unpack_from("<IIQQQQQQ", library, eh[5] + i * eh[9]) for i in range(eh[10])]
    loads = []
    for kind, flags, offset, vaddr, paddr, filesz, memsz, align in programs:
        if kind == 1:
            need(filesz <= memsz and offset + filesz <= len(library) and align == 16384
                 and (vaddr - offset) % align == 0 and flags & 3 != 3, "16K bounded non-WX LOAD")
            loads.append({"offset": offset, "vaddr": vaddr, "filesz": filesz, "memsz": memsz, "flags": flags, "alignment": align})
    need(len(loads) == 4 and loads == result["native_architecture"]["load_segments"] == manifest["jni"]["elf"]["load_segments"], "actual four LOADs agree")
    need(not any(x[0] == 3 for x in programs) and any(x[0] == 0x6474e552 for x in programs), "no interpreter and actual RELRO")
    stacks = [x for x in programs if x[0] == 0x6474e551]
    need(len(stacks) == 1 and stacks[0][1] & 1 == 0, "actual nonexecutable stack")
    notes = []
    for item in programs:
        if item[0] != 4:
            continue
        pos, end = item[2], item[2] + item[5]
        while pos + 12 <= end:
            name_len, desc_len, kind = struct.unpack_from("<III", library, pos)
            pos += 12
            name = library[pos:pos + name_len].rstrip(b"\0")
            pos += (name_len + 3) & ~3
            desc = library[pos:pos + desc_len]
            pos += (desc_len + 3) & ~3
            need(pos <= end, "bounded ELF note")
            if name == b"Android" and kind == 1:
                need(len(desc) == 132, "actual Android note layout")
                notes.append({"api": struct.unpack_from("<I", desc)[0], "ndk": desc[4:68].split(b"\0")[0].decode(),
                              "ndk_build": desc[68:132].split(b"\0")[0].decode()})
    need(notes == [{"api": 31, "ndk": "r26c", "ndk_build": "11394342"}], "ELF itself identifies Android31/NDKr26c")
    static_root = args.static_observation.resolve()
    static = json.loads((static_root / "STATIC-COMMANDS.json").read_bytes())
    need(pin(static["jni"]) == pin(result["jni"]) and static["android_library_executed"] is False, "independent static tool input bytes")
    texts = {}
    for command in static["commands"]:
        need(command["rc"] == 0, "independent GNU tool execution succeeded")
        for stream in ("stdout", "stderr"):
            data = (static_root / (command["name"] + "." + stream)).read_bytes()
            need((len(data), sha(data)) == pin(command[stream]), "independent GNU raw output identity")
            if stream == "stdout":
                texts[command["name"]] = data.decode()
    tool_exports = sorted(line.split()[-1] for line in texts["gnu-nm-jni"].splitlines() if line.strip())
    original_exports = sorted(line.split()[-1] for line in raw["build/nm-jni.stdout"].decode().splitlines() if line.strip())
    need(tool_exports == original_exports == manifest["jni"]["exports"] == exports, "two real ELF tools find only exact six exports")
    text = texts["gnu-readelf-jni"]
    need(re.findall(r'\(NEEDED\).*\[([^]]+)\]', text) == ["libdl.so", "libm.so", "libc.so"], "actual dependency names")
    need(re.findall(r'\(SONAME\).*\[([^]]+)\]', text) == [constants["SONAME"]]
         and "BIND_NOW" in text and "Flags: NOW" in text
         and not any("(" + tag + ")" in text for tag in ("RPATH", "RUNPATH", "TEXTREL")), "SONAME, immediate binding and no path/text relocations")
    defined = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 8 and re.fullmatch(r'\d+:', fields[0]) and fields[6] != "UND":
            need(fields[3:6] == ["FUNC", "GLOBAL", "DEFAULT"], "JNI export must be callable GLOBAL DEFAULT")
            defined.append(fields[7])
    need(sorted(defined) == exports, "dynamic symbols exactly six callable JNI functions")
    for name, data in raw.items():
        need((root / name).read_bytes() == data, "collected input changed during audit")
    report = {"schema": "hepta.htp316.actual-native-byte-verification.v1", "passed": True,
        "scope": "ACTUAL_ANDROID_BUILD_AND_ELF_READBACK_ONLY", "jni": result["jni"],
        "producer": {"bytes": PRODUCER[0], "sha256": PRODUCER[1]},
        "completion_marker": {"bytes": len(raw["build/BUILD-COMPLETE.json"]), "sha256": sha(raw["build/BUILD-COMPLETE.json"])},
        "marker_result_manifest_source_descriptor_elf_chain_verified": True,
        "collection_files_verified": 92, "collection_index_verified": True,
        "actual_command_logs_verified": 42, "actual_successful_commands": 21,
        "exact_compile_and_link_argv_verified": True, "strict_binary32_flags": ["-fno-fast-math", "-ffp-contract=off"],
        "staged_sources_and_headers_verified": 23, "original_source_pins_and_generated_guard_verified": True,
        "compiled_translation_units": UNITS, "compiler_dependency_closure": 157,
        "all_dependencies_bound_to_captured_sources_or_sdk_inventory": True, "sdk_inventory_entry_counts": tree_counts,
        "sdk_runtime_pins_match_original_eight": True, "sdk_runtime_payloads_downloaded_by_this_review": False,
        "sdk_crt_and_platform_objects_directly_read": crt_records, "link_map_selected_original_crts_at_real_api31_paths": True,
        "link_map_and_dependency_files_are_current_collected_auxiliary_readbacks": True,
        "android_elf_note": notes[0], "elf_load_segments": loads, "exact_jni_exports": exports,
        "needed": ["libdl.so", "libm.so", "libc.so"], "soname": constants["SONAME"],
        "new_jni_16k_loads": True, "relro_now_nonexec_stack": True, "writable_executable_load": False,
        "vendor_library_16k_qualification": False, "original_input_bytes_unchanged": True,
        "independent_static_tools": {"path": str(static_root / "STATIC-COMMANDS.json"),
            "bytes": (static_root / "STATIC-COMMANDS.json").stat().st_size,
            "sha256": sha((static_root / "STATIC-COMMANDS.json").read_bytes())},
        "new_android_compile_by_auditor": False, "android_library_executed_by_auditor": False,
        "actual_qnn_execution_qualified": False, "app_uid_admission_qualified": False,
        "business_qualified": False, "device_operations": 0,
        "next_gate": "APK Java/ABI/DEX/signing/deployment chain, then App UID affine/full11-dense/owner-close on the protected background display"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("xb") as stream:
        stream.write(encoded(report))
    data = args.out.read_bytes()
    print(json.dumps({"passed": True, "scope": report["scope"], "result": str(args.out), "bytes": len(data), "sha256": sha(data)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
