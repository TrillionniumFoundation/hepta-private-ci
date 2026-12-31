"""Admission of actual source-CLI artifacts; no native execution or receipt synthesis."""
import hashlib
import json
from pathlib import Path
import sys

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
from native_source_producer import EVIDENCE, MODE, SCHEMA, SOURCES, unpack
from native_producer_budget import LIMITS, PROFILE
from native_archive_admission import fixture_inputs as archive_fixture_inputs
from native_archive_backend import AUXILIARY, MODE as ARCHIVE_MODE, SCHEMA as ARCHIVE_SCHEMA, LEGACY as ARCHIVE_LEGACY
from native_elf_naming_backend import AUXILIARY as NAMING_AUXILIARY, MODE as NAMING_MODE, SCHEMA as NAMING_SCHEMA, LEGACY as NAMING_LEGACY
from native_elf_shared_backend import AUXILIARY as SHARED_AUXILIARY, MODE as SHARED_MODE, SCHEMA as SHARED_SCHEMA
from native_source_layout_backend import AUXILIARY as LAYOUT_AUXILIARY, MODE as LAYOUT_MODE
from native_link_receipt_backend import AUXILIARY as RECEIPT_AUXILIARY, MODE as RECEIPT_MODE
from native_fd_link_receipt_backend import AUXILIARY as FD_RECEIPT_AUXILIARY, MODE as FD_RECEIPT_MODE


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


def admit(directory, build, source_root=HIA):
    directory, source_root = Path(directory), Path(source_root)
    require(native_mode(build), "source producer admission requires its distinct build mode")
    inputs = {}

    def bind(path, expected):
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == expected, "producer input changed: " + str(path))
        inputs[path] = expected
        return raw

    require(build["status"] == "built" and build["compiler_fixed_point"] is True and
            build["compiler_sha256"] == build["toolchain"]["bootstrap_sha256"],
            "source producer requires the actual locked fixed point")
    selected = directory / "native-producer"
    receipt = json.loads(bind(selected / "producer-receipt.json", build["native_producer_receipt_sha256"]))
    import native_source_batches as batches
    if receipt.get("schema") in batches.SCHEMAS:
        native = receipt["schema"] == batches.NATIVE_SCHEMA
        require((build["object_naming"] == NAMING_MODE) is native and
                (build.get("native_producer_batch_schema") == batches.NATIVE_SCHEMA) is native and
                ("source_package_framing" in build) == ("source_package_framing" in receipt),
                "native source batch backend selection differs")
        try:
            admitted = batches.admit(selected, receipt, compiler_sha256=build["compiler_sha256"],
                                     source_root=source_root, names=batches.expected_names(build))
        except ValueError as error:
            raise RuntimeError(str(error)) from error
        inputs.update(admitted["inputs"])
        for name, source in admitted["sources"].items():
            require(bind(directory / (name + ".input.bin"), hashlib.sha256(source).hexdigest()) == source,
                    "complete source batch staged input differs")
            obj = admitted["objects"][name]
            require(bind(directory / (name + ".o"), hashlib.sha256(obj).hexdigest()) == obj,
                    "complete source batch staged object differs")
        if native:
            from native_elf_remainders_admission import admit as admit_remainders, decode
            parent = decode(bind(directory / "native-elf-naming/backend.json", build["native_elf_naming_receipt_sha256"]))
            primary = decode(bind(source_root / "native_elf_naming.selection.json", parent["naming_selection_sha256"]))
            inputs.update(admit_remainders(directory, build, parent, primary, source_root))
            if "source_package_framing" in build:
                from native_source_layout_admission import admit as admit_layout
                inputs.update(admit_layout(directory, build, receipt, source_root))
        return inputs
    native_launcher = build["object_naming"] == NAMING_MODE
    native_layout = "source_package_framing" in build
    if native_layout:
        require(build["source_package_framing"] == LAYOUT_MODE and native_launcher and
                receipt.get("source_package_framing") == LAYOUT_MODE and
                receipt.get("legacy_package_called") is False,
                "explicit native source layout selection differs")
    else:
        require(not any(k == "source_package_framing" or k.startswith("source_layout_") or
                        k == "legacy_package_called" for k in receipt),
                "legacy source producer claims native layout evidence")
    fixed = {"schema": ("codex.hia.native-source-producer.v6" if native_layout else
                        "codex.hia.native-source-producer.v5" if native_launcher else
                        "codex.hia.native-source-producer.v2"), "status": "built",
             "build_mode": MODE, "compiler_sha256": build["compiler_sha256"],
             "budget_profile": PROFILE, "limits": LIMITS, "returncode": 0,
             "stderr_bytes": 0, "seals": 15, "inputs_unchanged": True,
             "runtime_python": False, "whole_native_delivery_qualified": False,
             "environment": {"PATH": ""}}
    fixed.update({"budget_" + key: value for key, value in LIMITS.items()})
    require(all(type(receipt.get(k)) is type(v) and receipt[k] == v for k, v in fixed.items()),
            "native producer execution or resource contract differs")
    for key, file in SOURCES.items():
        bind(source_root / file, receipt[key])
    files = {name: bind(selected / name, receipt[key]) for key, name in EVIDENCE.items()}
    config, manifest, cold = (json.loads(files[name]) for name in ("selection.json", "manifest.json", "cold.json"))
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
    requests, results = unpack(files["sources.hiapack"]), unpack(files["result.hiapack"])
    names = build["toolchain"]["modules"] + build["toolchain"].get("platform_components", [])
    if build["archive_backend"] == ARCHIVE_MODE:
        names = [*names, AUXILIARY]
    if build["object_naming"] == NAMING_MODE:
        names = [*names, NAMING_AUXILIARY]
    if build["schema"] == SHARED_SCHEMA:
        names = [*names, SHARED_AUXILIARY]
    if native_layout:
        names = [*names, LAYOUT_AUXILIARY]
    if "link_receipt_backend" in build:
        require(build["link_receipt_backend"] == RECEIPT_MODE, "unknown native link receipt selection")
        names = [*names, RECEIPT_AUXILIARY]
    if "fd_link_receipt_backend" in build:
        require(build["fd_link_receipt_backend"] == FD_RECEIPT_MODE, "unknown native FD receipt selection")
        names = [*names, FD_RECEIPT_AUXILIARY]
    require(set(receipt["sources"]) == set(receipt["objects"]) == set(names) and
            set(requests) == {n + ".hepta" for n in names} and
            set(results) == {n + suffix for n in names for suffix in (".hepta", ".hepta.bin")},
            "native source package inventory differs")
    for name in names:
        auxiliary_sources = {
            RECEIPT_AUXILIARY: "experimental/native_link_receipt/emit.hepta",
            FD_RECEIPT_AUXILIARY: "experimental/native_fd_link_receipt/emit.hepta",
            AUXILIARY: "experimental/native_archive/archive_emit.hepta",
            NAMING_AUXILIARY: "experimental/native_elf_naming/normalize.hepta",
            SHARED_AUXILIARY: "experimental/native_elf_shared_stream/link_shared_stream.hepta",
            LAYOUT_AUXILIARY: "experimental/native_source_package_layout/layout.hepta",
        }
        source_path = auxiliary_sources.get(name, name + ".hepta")
        source = (source_root / source_path).read_bytes()
        header, remainder = source.split(b"\n", 1)
        expected = header.rsplit(b" ", 1)[0] + b" selfhost_elf\n" + remainder
        input_sha = receipt["sources"][name]
        observed = bind(directory / (name + ".input.bin"), input_sha)
        raw = bind(directory / (name + ".o"), receipt["objects"][name]["sha256"])
        require(observed == expected == requests[name + ".hepta"] == results[name + ".hepta"] and
                raw == results[name + ".hepta.bin"] and len(raw) == receipt["objects"][name]["bytes"],
                "actual native batch source/object differs: " + name)
    if native_launcher:
        require(receipt.get("startup_object_backend") == "native-hia-elf-remainders-v1"
                and receipt.get("runtime_startup_assembler") is False
                and receipt.get("startup_commands") == [],
                "native startup object backend or assembler route differs")
        require(receipt.get("entry_packing_backend") == "native-hia-producer-entry-window-v1" and
                type(receipt.get("entry_packing_recipe_sha256")) is str and
                len(receipt["entry_packing_recipe_sha256"]) == 64 and
                all(c in "0123456789abcdef" for c in receipt["entry_packing_recipe_sha256"]),
                "native producer entry packing identity differs")
        from native_elf_remainders_admission import admit as admit_remainders, decode
        parent = decode(bind(directory / "native-elf-naming/backend.json", build["native_elf_naming_receipt_sha256"]))
        primary = decode(bind(source_root / "native_elf_naming.selection.json", parent["naming_selection_sha256"]))
        inputs.update(admit_remainders(directory, build, parent, primary, source_root))
    else:
        require(all(key not in receipt for key in ("startup_object_backend", "budget_object_recipe_sha256", "budget_object_sha256", "runtime_startup_assembler",
                                                   "startup_text_backend", "launcher_text_recipe_sha256",
                                                   "entry_packing_backend", "entry_packing_recipe_sha256")),
                "legacy producer claims native launcher evidence")
    if native_layout:
        from native_source_layout_admission import admit as admit_layout
        inputs.update(admit_layout(directory, build, receipt, source_root))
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
    paths = {source / name: (HIA / name).read_bytes()
             for name in ("cargo_native_producer.rs", "cargo_native_source_batches.rs", "cargo_native_source_transport.rs", "cargo_native_link_receipt.rs", "cargo_native_fd_link_receipt.rs")}
    if native_mode(json.loads((artifacts / "build.json").read_bytes())):
        paths.update({source / name: (HIA / name).read_bytes() for name in SOURCES.values()})
        import native_source_batches as batches
        receipt = json.loads((artifacts / "native-producer/producer-receipt.json").read_bytes())
        names = (batches.evidence_paths(receipt) if receipt.get("schema") in batches.SCHEMAS
                 else [Path(name) for name in EVIDENCE.values()])
        paths.update({native / "native-producer" / name: (artifacts / "native-producer" / name).read_bytes()
                      for name in [*names, Path("producer-receipt.json")]})
        if receipt.get("schema") in batches.SCHEMAS:
            build = json.loads((artifacts / "build.json").read_bytes())
            for name in batches.expected_names(build):
                relative = batches.source_path(name)
                paths[source / relative] = (HIA / relative).read_bytes()
                for suffix in (".o", ".input.bin"):
                    paths[native / (name + suffix)] = (artifacts / (name + suffix)).read_bytes()
    paths.update(archive_fixture_inputs(artifacts, source, native))
    build = json.loads((artifacts / "build.json").read_bytes())
    if "source_package_framing" in build:
        from native_source_layout_admission import fixture_inputs as layout_fixture_inputs
        paths.update(layout_fixture_inputs(artifacts, source, native))
    return paths
