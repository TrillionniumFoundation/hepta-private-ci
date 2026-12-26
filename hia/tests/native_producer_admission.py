"""Admission of actual source-CLI artifacts; no native execution or receipt synthesis."""
import hashlib
import json
import re
from pathlib import Path
import sys

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
from native_source_producer import EVIDENCE, MODE, SCHEMA, SOURCES, unpack
from native_source_batches import COMMON, SCHEMA as BATCH_SCHEMA
from native_producer_budget import LIMITS, PROFILE
from native_archive_backend import AUXILIARY, MODE as ARCHIVE_MODE, SCHEMA as ARCHIVE_SCHEMA, LEGACY as ARCHIVE_LEGACY
from native_elf_naming_backend import AUXILIARY as NAMING_AUXILIARY, MODE as NAMING_MODE, SCHEMA as NAMING_SCHEMA, LEGACY as NAMING_LEGACY
from native_elf_shared_backend import AUXILIARY as SHARED_AUXILIARY, MODE as SHARED_MODE, SCHEMA as SHARED_SCHEMA


def require(value, message):
    if not value:
        raise RuntimeError(message)


def native_mode(build):
    pair = (build.get("schema"), build.get("build_mode"))
    if pair[0] == SHARED_SCHEMA:
        require(pair[1] in ("native-selfhost", MODE) and build.get("shared_linking") == SHARED_MODE and
                build.get("object_naming") in (NAMING_MODE, NAMING_LEGACY) and
                build.get("archive_backend") in (ARCHIVE_LEGACY, ARCHIVE_MODE),
                "v6 requires exact shared linker and independent native producer/archive/naming choices")
    elif pair[0] == NAMING_SCHEMA:
        require(pair[1] in ("native-selfhost", MODE) and build.get("object_naming") == NAMING_MODE and
                build.get("archive_backend") in (ARCHIVE_LEGACY, ARCHIVE_MODE),
                "v5 requires exact native naming, archive choice and native compiler mode")
    elif pair[0] == ARCHIVE_SCHEMA:
        require(pair[1] in ("native-selfhost", MODE) and build.get("archive_backend") == ARCHIVE_MODE,
                "archive build requires its exact backend and native compiler mode")
    else:
        require(pair in {("codex.hia.native-build.v1", "native-selfhost"), (SCHEMA, MODE)},
                "native build schema/mode is not admitted")
    return pair[1] == MODE


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate producer receipt field")
            result[key] = value
        return result
    def finite(value):
        raise RuntimeError("nonfinite producer receipt value: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=finite)


def exact(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(exact(actual[key], value) for key, value in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def source_paths(build):
    names = [*build["toolchain"]["modules"], *build["toolchain"].get("platform_components", [])]
    auxiliary = {}
    if build["archive_backend"] == ARCHIVE_MODE:
        names.append(AUXILIARY)
        auxiliary[AUXILIARY] = "experimental/native_archive/archive_emit.hepta"
    if build["object_naming"] == NAMING_MODE:
        names.append(NAMING_AUXILIARY)
        auxiliary[NAMING_AUXILIARY] = "experimental/native_elf_naming/normalize.hepta"
    if build["schema"] == SHARED_SCHEMA:
        names.append(SHARED_AUXILIARY)
        auxiliary[SHARED_AUXILIARY] = "experimental/native_elf_shared_stream/link_shared_stream.hepta"
    require(names and all(type(name) is str and re.fullmatch(r"[a-z][a-z0-9_]{0,116}", name)
                          for name in names) and len(names) == len(set(names)),
            "locked producer modules, platform and auxiliaries must be distinct")
    return {name: auxiliary.get(name, name + ".hepta") for name in names}


def admit_producer_inputs(directory, build, source_root=HIA):
    """Admit leaf/aggregate source execution without invoking ELF remainders."""
    directory, source_root = Path(directory), Path(source_root)
    require(native_mode(build), "source producer admission requires its distinct build mode")
    inputs = {}

    def bind(path, expected):
        raw = path.read_bytes()
        require(type(expected) is str and re.fullmatch(r"[0-9a-f]{64}", expected) and
                hashlib.sha256(raw).hexdigest() == expected, "producer input changed: " + str(path))
        inputs[path] = expected
        return raw

    require(build["status"] == "built" and build["compiler_fixed_point"] is True and
            build["compiler_sha256"] == build["toolchain"]["bootstrap_sha256"],
            "source producer requires the actual locked fixed point")
    locked = decode(bind(source_root / "toolchain.json", build["toolchain_lock_sha256"]))
    require(exact(locked, build["toolchain"]), "source producer lock differs from current source")
    selected = directory / "native-producer"
    receipt = decode(bind(selected / "producer-receipt.json", build["native_producer_receipt_sha256"]))
    native_launcher = build["object_naming"] == NAMING_MODE
    leaf_schema = "codex.hia.native-source-producer.v4" if native_launcher else "codex.hia.native-source-producer.v2"
    common = {"status": "built", "build_mode": MODE, "compiler_sha256": build["compiler_sha256"],
              "budget_profile": PROFILE, "limits": LIMITS, "inputs_unchanged": True,
              "runtime_python": False, "whole_native_delivery_qualified": False,
              "environment": {"PATH": ""}}
    common.update({"budget_" + key: value for key, value in LIMITS.items()})
    launcher = ("startup_text_backend", "launcher_text_recipe_sha256",
                "entry_packing_backend", "entry_packing_recipe_sha256")

    def evidence(folder, record, aggregate=False):
        fixed = {**common, "schema": BATCH_SCHEMA if aggregate else leaf_schema}
        if aggregate:
            fixed["budget_scope"] = "per-batch"
        else:
            fixed.update(returncode=0, stderr_bytes=0, seals=15)
        require(all(exact(record.get(key), value) for key, value in fixed.items()),
                "native producer execution or resource contract differs")
        for key, file in SOURCES.items():
            bind(source_root / file, record[key])
        if native_launcher:
            require(record.get("startup_text_backend") == "native-hia-elf-remainders-v1" and
                    record.get("entry_packing_backend") == "native-hia-producer-entry-window-v1" and
                    all(type(record.get(key)) is str and re.fullmatch(r"[0-9a-f]{64}", record[key])
                        for key in ("launcher_text_recipe_sha256", "entry_packing_recipe_sha256")),
                    "native producer launcher recipe identity differs")
        else:
            require(all(key not in record for key in launcher), "legacy producer claims native launcher evidence")
        inventory = COMMON if aggregate else EVIDENCE
        return {name: bind(folder / name, record[key]) for key, name in inventory.items()}

    aggregate = receipt.get("schema") == BATCH_SCHEMA
    files = evidence(selected, receipt, aggregate)
    config, manifest, cold = (decode(files[name]) for name in ("selection.json", "manifest.json", "cold.json"))
    require(set(config) == {"schema", "producer", "manifest", "cold_report"} and
            config["schema"] == "codex.hia.native-source-selection.v1", "producer selection differs")
    for key, field in (("producer", "producer_sha256"), ("manifest", "producer_manifest_sha256"),
                       ("cold_report", "cold_report_sha256")):
        require(set(config[key]) == {"path", "sha256"} and
                Path(config[key]["path"]).is_absolute() and config[key]["sha256"] == receipt[field],
                "selected producer hash differs")
    checks = {"export_manifest_matches_qualification", "isolated_python_without_site",
              "nested_full_qualification_pass", "nested_process_exit_zero", "no_ancestor_git_identity",
              "no_bytecode_cache_created", "no_inherited_home_or_python_cache",
              "no_inherited_seed_or_successor_images", "origin_hashes_preserved",
              "owned_process_tree_cleanup_confirmed", "source_export_hashes_preserved"}
    require(cold.get("schema") == "hepta.hia.selfhost-cold-replay.v1" and
            cold.get("status") == "COLD_SELFHOST_REPLAY_PASS" and type(cold.get("returncode")) is int and
            cold["returncode"] == 0 and isinstance(cold.get("source_manifest"), dict) and
            bool(cold["source_manifest"]) and
            set(cold.get("checks", {})) == checks and all(v is True for v in cold["checks"].values()) and
            cold.get("generation_sha256") == [build["compiler_sha256"]] * 3,
            "actual matching cold qualification differs")
    require(manifest.get("schema") == "hepta.hia.source-build-bootstrap.v1" and
            manifest.get("status") == "NATIVE_SOURCE_BUILDER_BUILT" and
            manifest.get("source_manifest") == cold.get("source_manifest") and
            manifest.get("compiler_sha256") == build["compiler_sha256"] and
            manifest.get("executable_sha256") == receipt["producer_sha256"] and
            manifest.get("cold_report_sha256") == receipt["cold_report_sha256"] and
            manifest.get("native_self_repack_equal") is True, "official producer provenance differs")
    names = source_paths(build)
    require(type(receipt.get("sources")) is dict and type(receipt.get("objects")) is dict and
            set(receipt["sources"]) == set(receipt["objects"]) == set(names),
            "native source package inventory differs")
    expected = {}
    for name, source_path in names.items():
        path = source_root / source_path
        source = path.read_bytes()
        inputs[path] = hashlib.sha256(source).hexdigest()
        header, remainder = source.split(b"\n", 1)
        fields = header.split(b" ")
        require(len(fields) == 3 and fields[0] == b"hia-asm.v1" and
                fields[1] in (b"hepta.hia.program.v8", b"hepta.hia.program.v9") and fields[2],
                "invalid original native source header")
        expected[name] = b"hia-asm.v1 " + fields[1] + b" selfhost_elf\n" + remainder

    if aggregate:
        require(all(key not in receipt for key in
                    ("returncode", "seals", "stderr_bytes", "source_package_sha256", "result_sha256")),
                "aggregate cannot claim one native execution or package")
        count = receipt.get("batch_count")
        require(type(count) is int and 2 <= count <= len(names) and
                type(receipt.get("module_count")) is int and receipt["module_count"] == len(names) and
                type(receipt.get("batches")) is dict and
                set(receipt["batches"]) == {format(i, "04d") for i in range(count)},
                "native producer aggregate batch inventory differs")
        leaves = []
        for index in range(count):
            label = format(index, "04d")
            row = receipt["batches"][label]
            require(type(row) is dict and set(row) == {"receipt_sha256"}, "invalid native leaf reference")
            folder = selected / "batches" / label
            leaf = decode(bind(folder / "producer-receipt.json", row["receipt_sha256"]))
            leaf_files = evidence(folder, leaf)
            keys = [*common, *SOURCES, *COMMON, *(launcher if native_launcher else ())]
            require(all(exact(leaf[key], receipt[key]) for key in keys), "native batch common identity differs")
            require(all(leaf_files[name] == files[name] for name in COMMON.values()),
                    "native batch captured common bytes differ")
            leaves.append((leaf, leaf_files))
    else:
        leaves = [(receipt, files)]

    seen = set()
    for leaf, leaf_files in leaves:
        requests, results = unpack(leaf_files["sources.hiapack"]), unpack(leaf_files["result.hiapack"])
        require(1 <= len(requests) <= 128 and len(results) == 2 * len(requests) and
                all(label.endswith(".hepta") for label in requests),
                "native leaf exceeds the original package inventory")
        members = {label[:-6] for label in requests}
        require(type(leaf.get("sources")) is dict and type(leaf.get("objects")) is dict and
                set(leaf["sources"]) == set(leaf["objects"]) == members and
                members <= set(names) and not seen.intersection(members) and
                set(results) == {name + suffix for name in members for suffix in (".hepta", ".hepta.bin")},
                "native leaf source/object inventory differs or repeats")
        for name in members:
            row = leaf["objects"][name]
            require(type(row) is dict and set(row) == {"sha256", "bytes"} and
                    type(row["bytes"]) is int and 64 <= row["bytes"] <= 1 << 20 and
                    exact(row, receipt["objects"][name]) and leaf["sources"][name] == receipt["sources"][name],
                    "native batch object identity differs")
            observed = bind(directory / (name + ".input.bin"), leaf["sources"][name])
            raw = bind(directory / (name + ".o"), row["sha256"])
            require(observed == expected[name] == requests[name + ".hepta"] == results[name + ".hepta"] and
                    raw == results[name + ".hepta.bin"] and len(raw) == row["bytes"] and
                    raw[:7] == b"\x7fELF\x02\x01\x01" and raw[16:20] == b"\x01\x00\x3e\x00",
                    "actual native batch source/object differs: " + name)
        seen.update(members)
    require(seen == set(names), "native batches omit a locked component")
    return inputs, receipt


def admit(directory, build, source_root=HIA):
    inputs, receipt = admit_producer_inputs(directory, build, source_root)
    directory, source_root = Path(directory), Path(source_root)
    if build["object_naming"] == NAMING_MODE:
        from native_elf_remainders_admission import admit as admit_remainders
        def bound(path, expected):
            raw = path.read_bytes()
            require(hashlib.sha256(raw).hexdigest() == expected, "producer remainders input changed")
            inputs[path] = expected
            return decode(raw)
        parent = bound(directory / "native-elf-naming/backend.json", build["native_elf_naming_receipt_sha256"])
        primary = bound(source_root / "native_elf_naming.selection.json", parent["naming_selection_sha256"])
        inputs.update(admit_remainders(directory, build, parent, primary, source_root))
    return inputs


def compilation(build, row, name, directory):
    c = row["compilation"]
    source = (Path(directory) / (name + ".input.bin")).read_bytes()
    obj = (Path(directory) / (name + ".o")).read_bytes()
    expected = {"schema": "codex.hia.native-source-compilation.v1", "case": name,
                "status": "produced", "transport": "sealed-native-source-cli",
                "producer_receipt_sha256": build["native_producer_receipt_sha256"],
                "compiler_sha256": build["compiler_sha256"], "source_unchanged": True,
                "source_sha256": hashlib.sha256(source).hexdigest(),
                "input_sha256": hashlib.sha256(source).hexdigest(), "input_bytes": len(source),
                "produced_sha256": hashlib.sha256(obj).hexdigest(), "produced_bytes": len(obj)}
    require(c == expected, "source-CLI compilation receipt differs: " + name)

def fixture_inputs(artifacts, source, native):
    """Copy only files the actual Cargo admission reads; preserve rejection tests."""
    from native_archive_admission import fixture_inputs as archive_fixture_inputs
    paths = {source / "cargo_native_producer.rs": (HIA / "cargo_native_producer.rs").read_bytes()}
    build = decode((artifacts / "build.json").read_bytes())
    if native_mode(build):
        paths.update({source / name: (HIA / name).read_bytes() for name in SOURCES.values()})
        paths[source / "toolchain.json"] = (HIA / "toolchain.json").read_bytes()
        receipt = decode((artifacts / "native-producer/producer-receipt.json").read_bytes())
        folders = [Path("native-producer")]
        root_files = EVIDENCE if receipt["schema"] != BATCH_SCHEMA else COMMON
        if receipt["schema"] == BATCH_SCHEMA:
            require(type(receipt["batch_count"]) is int and
                    2 <= receipt["batch_count"] <= len(source_paths(build)), "invalid fixture batch count")
            folders.extend(Path("native-producer/batches") / format(i, "04d")
                           for i in range(receipt["batch_count"]))
        for index, folder in enumerate(folders):
            inventory = root_files if index == 0 else EVIDENCE
            for name in [*inventory.values(), "producer-receipt.json"]:
                paths[native / folder / name] = (artifacts / folder / name).read_bytes()
        for name, relative in source_paths(build).items():
            paths[source / relative] = (HIA / relative).read_bytes()
            for suffix in (".input.bin", ".o"):
                paths[native / (name + suffix)] = (artifacts / (name + suffix)).read_bytes()
    paths.update(archive_fixture_inputs(artifacts, source, native))
    return paths
