"""Complete source inventories across unchanged bounded native CLI invocations.

The aggregate is a distinct receipt. Each child keeps its original receipt and
wire bytes. A failed or over-budget aggregate never exposes a component stage.
This is host orchestration; it does not claim a native host or a native linker.
"""
import hashlib
import json
import math
from pathlib import Path
import re
import resource
import struct
import time

import native_producer_budget as budget

SCHEMA = "codex.hia.native-source-producer-batches.v1"
NATIVE_SCHEMA = "codex.hia.native-source-producer-batches.v2"
SCHEMAS = (SCHEMA, NATIVE_SCHEMA)
POLICY = "ordered-contiguous-original-package-bounds-v1"
SCOPE = "one cumulative CPU and wall admission; original per-child and per-member bounds unchanged"
COMMON = {"config_sha256": "selection.json", "producer_sha256": "producer.elf",
          "producer_manifest_sha256": "manifest.json", "cold_report_sha256": "cold.json"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def exact(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(exact(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def decode(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate batch receipt field")
            result[key] = value
        return result
    def finite(value):
        raise ValueError("nonfinite batch receipt number: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=finite)


def partition(sources):
    """Use the original wire limits; preserve the entire input order."""
    from native_source_producer import LIMIT, MEMBER_LIMIT
    require(bool(sources), "requires at least one source module")
    result, current, extent = [], {}, 24
    for name, raw in sources.items():
        require(isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,116}", name),
                "invalid module name")
        require(type(raw) is bytes and 0 < len(raw) <= MEMBER_LIMIT,
                "source exceeds original 1 MiB bound")
        member = 24 + len(name) + len(".hepta") + len(raw)
        if len(current) == 128 or extent + member > LIMIT:
            result.append(current)
            current, extent = {}, 24
        current[name] = raw
        extent += member
    if current:
        result.append(current)
    return result


def batch_directory(index):
    return Path("batches") / f"{index:06d}" / "native-producer"


def batch_key(index):
    return f"batch_{index:06d}_receipt_sha256"


def evidence_paths(receipt):
    from native_source_producer import EVIDENCE
    count = receipt.get("batch_count")
    require(type(count) is int and 2 <= count <= receipt.get("module_count", 0),
            "invalid complete source batch count")
    result = [Path(name) for name in COMMON.values()]
    native = receipt.get("schema") == NATIVE_SCHEMA
    if native:
        from native_source_startup import FILES
        result.extend(Path(name) for name in [*FILES.values(), "shared-startup.json"])
    for index in range(count):
        base = batch_directory(index)
        result.extend(base / name for name in [*EVIDENCE.values(), "producer-receipt.json", "stderr.log"])
        if native:
            result.extend(base / name for name in [*FILES.values(), "shared-startup.json"])
    return list(dict.fromkeys(result))


def expected_names(build):
    from native_archive_backend import AUXILIARY as archive, MODE as archive_mode
    from native_elf_shared_backend import AUXILIARY as shared, SCHEMA as shared_schema
    from native_elf_naming_backend import AUXILIARY as naming, MODE as naming_mode
    from native_source_layout_backend import AUXILIARY as layout, MODE as layout_mode
    names = [*build["toolchain"]["modules"], *build["toolchain"].get("platform_components", [])]
    if build["archive_backend"] == archive_mode:
        names.append(archive)
    if build["object_naming"] == naming_mode:
        names.append(naming)
    if build["schema"] == shared_schema:
        names.append(shared)
    if "source_package_framing" in build:
        require(build["source_package_framing"] == layout_mode and build["object_naming"] == naming_mode,
                "native batch layout requires its explicit native startup selection")
        names.append(layout)
    if "link_receipt_backend" in build:
        from native_link_receipt_backend import AUXILIARY as receipt, MODE as receipt_mode
        require(build["link_receipt_backend"] == receipt_mode, "unknown native link receipt selection")
        names.append(receipt)
    if "fd_link_receipt_backend" in build:
        from native_fd_link_receipt_backend import AUXILIARY as fd_receipt, MODE as fd_receipt_mode
        require(build["fd_link_receipt_backend"] == fd_receipt_mode, "unknown native FD receipt selection")
        names.append(fd_receipt)
    require(len(names) == len(set(names)), "duplicate locked source batch member")
    return names


def source_path(name):
    return {"native_link_receipt_kernel": "experimental/native_link_receipt/emit.hepta",
            "native_fd_link_receipt_kernel": "experimental/native_fd_link_receipt/emit.hepta",
            "native_archive_kernel": "experimental/native_archive/archive_emit.hepta",
            "native_elf_naming_kernel": "experimental/native_elf_naming/normalize.hepta",
            "native_source_layout_kernel": "experimental/native_source_package_layout/layout.hepta",
            "native_elf_shared_kernel": "experimental/native_elf_shared_stream/link_shared_stream.hepta"}.get(
                name, name + ".hepta")


def admit(directory, receipt, *, compiler_sha256, source_root, names=None, layout_directory=None):
    """Replay all actual leaf wire bytes and enforce complete, ordered custody."""
    from native_source_producer import EVIDENCE, MODE, SOURCES, package, unpack
    directory, source_root = Path(directory), Path(source_root)
    schema = receipt.get("schema")
    require(schema in SCHEMAS, "unknown complete source batch schema")
    native, native_layout = schema == NATIVE_SCHEMA, "source_package_framing" in receipt
    inputs = {}
    def bind(path, expected):
        require(not path.is_symlink() and path.is_file(), "missing or linked source batch evidence")
        raw = path.read_bytes()
        require(sha(raw) == expected, "source batch input changed: " + str(path))
        inputs[path] = expected
        return raw
    fixed = {"schema": schema, "status": "built", "build_mode": MODE,
             "compiler_sha256": compiler_sha256, "budget_profile": budget.PROFILE,
             "limits": budget.LIMITS, "budget_scope": SCOPE, "batching_policy": POLICY,
             "returncode": 0, "stderr_bytes": 0, "seals": 15, "inputs_unchanged": True,
             "runtime_python": False, "whole_native_delivery_qualified": False,
             "environment": {"PATH": ""}}
    fixed.update({"budget_" + key: value for key, value in budget.LIMITS.items()})
    require(all(exact(receipt.get(k), v) for k, v in fixed.items()),
            "complete source batch execution or original resource contract differs")
    for field, limit in (("cumulative_cpu_nanoseconds", budget.LIMITS["cpu_seconds"]),
                         ("cumulative_wall_nanoseconds", budget.LIMITS["wall_seconds"])):
        value = receipt.get(field)
        require(type(value) is int and 0 <= value <= limit * 1_000_000_000,
                "complete source batch cumulative budget differs")
    count, total = receipt.get("batch_count"), receipt.get("module_count")
    require(type(count) is int and type(total) is int and 2 <= count <= total,
            "complete source batch count differs")
    require({k for k in receipt if k.startswith("batch_") and k.endswith("_receipt_sha256")} ==
            {batch_key(i) for i in range(count)}, "source batch receipt inventory differs")
    require(not any(k in receipt for k in ("source_package_sha256", "result_sha256", "command")),
            "aggregate cannot claim one package or one child execution")
    if not native:
        require(not any(k.startswith(("startup_", "entry_packing_", "source_layout_")) or k in
                ("source_package_framing", "execution_image_sha256", "legacy_package_called",
                 "shared_startup_receipt_sha256") for k in receipt),
                "GNU source batches cannot claim a native startup or layout")
    else:
        import native_source_startup as startup
        startup.admit(directory, receipt, compiler_sha256, source_root, bind)
        if native_layout:
            require(receipt["source_package_framing"] == "native-hia-source-package-layout-v1" and
                    receipt.get("legacy_package_called") is False,
                    "native source batch layout selection differs")
        else:
            require(not any(k.startswith("source_layout_") or k == "legacy_package_called" for k in receipt),
                    "unselected source batches claim native layout")
    bind(source_root / "native_source_batches.py", receipt["batch_driver_sha256"])
    for key, file in SOURCES.items():
        bind(source_root / file, receipt[key])
    common = {name: bind(directory / name, receipt[key]) for key, name in COMMON.items()}
    config, manifest, cold = (decode(common[name]) for name in ("selection.json", "manifest.json", "cold.json"))
    require(set(config) == {"schema", "producer", "manifest", "cold_report"} and
            config["schema"] == "codex.hia.native-source-selection.v1", "batch selection differs")
    for role, field in (("producer", "producer_sha256"), ("manifest", "producer_manifest_sha256"),
                         ("cold_report", "cold_report_sha256")):
        require(set(config[role]) == {"path", "sha256"} and
                Path(config[role]["path"]).is_absolute() and config[role]["sha256"] == receipt[field],
                "batch selected source identity differs")
    checks = {"export_manifest_matches_qualification", "isolated_python_without_site",
              "nested_full_qualification_pass", "nested_process_exit_zero", "no_ancestor_git_identity",
              "no_bytecode_cache_created", "no_inherited_home_or_python_cache",
              "no_inherited_seed_or_successor_images", "origin_hashes_preserved",
              "owned_process_tree_cleanup_confirmed", "source_export_hashes_preserved"}
    require(cold.get("schema") == "hepta.hia.selfhost-cold-replay.v1" and
            cold.get("status") == "COLD_SELFHOST_REPLAY_PASS" and type(cold.get("returncode")) is int and
            cold["returncode"] == 0 and isinstance(cold.get("source_manifest"), dict) and
            bool(cold["source_manifest"]) and set(cold.get("checks", {})) == checks and
            all(v is True for v in cold["checks"].values()) and
            cold.get("generation_sha256") == [compiler_sha256] * 3,
            "complete source batch cold qualification differs")
    require(manifest.get("schema") == "hepta.hia.source-build-bootstrap.v1" and
            manifest.get("status") == "NATIVE_SOURCE_BUILDER_BUILT" and
            manifest.get("source_manifest") == cold["source_manifest"] and
            manifest.get("compiler_sha256") == compiler_sha256 and
            manifest.get("executable_sha256") == receipt["producer_sha256"] and
            manifest.get("cold_report_sha256") == receipt["cold_report_sha256"] and
            manifest.get("native_self_repack_equal") is True,
            "complete source batch official producer provenance differs")
    combined, objects, observed_groups, leaves = {}, {}, [], []
    for index in range(count):
        base = directory / batch_directory(index)
        leaf = decode(bind(base / "producer-receipt.json", receipt[batch_key(index)]))
        leaf_fixed = {**fixed, "schema": ("codex.hia.native-source-producer.v6" if native_layout else
                                          "codex.hia.native-source-producer.v5" if native else
                                          "codex.hia.native-source-producer.v2")}
        for key in ("budget_scope", "batching_policy"):
            leaf_fixed.pop(key)
        require(all(exact(leaf.get(k), v) for k, v in leaf_fixed.items()),
                "source batch child execution or original limits differ")
        if native:
            require(leaf.get("shared_startup_receipt_sha256") == receipt["shared_startup_receipt_sha256"],
                    "source child does not bind the same native startup")
            startup.admit(base, leaf, compiler_sha256, source_root, bind)
            require(all(exact(leaf.get(k), receipt[k]) for k in [*startup.FIXED, *startup.FILES, *startup.RECIPES]),
                    "source child uses a different native startup")
            if native_layout:
                require(all(exact(leaf.get(k), receipt[k]) for k in
                        ("source_package_framing", "source_layout_kernel_receipt_sha256",
                         "source_layout_image_sha256", "legacy_package_called")),
                        "source child uses a different native layout kernel")
        else:
            require(not any(k in leaf for k in ("source_package_framing", "startup_object_backend",
                                                "entry_packing_backend", "legacy_package_called")),
                    "source batch child claims an unsupported backend")
        require(all(leaf[key] == receipt[key] for key in [*COMMON, *SOURCES]),
                "source batch child used a different producer or local source")
        raw = {name: bind(base / name, leaf[key]) for key, name in EVIDENCE.items()}
        require(all(raw[name] == value for name, value in common.items()), "source batch roles differ")
        require(bind(base / "stderr.log", sha(b"")) == b"", "source batch stderr is not empty")
        requests, results = unpack(raw["sources.hiapack"]), unpack(raw["result.hiapack"])
        require(1 <= len(requests) <= 128 and all(n.endswith(".hepta") for n in requests),
                "source batch request inventory exceeds original bound")
        group = {n[:-6]: value for n, value in requests.items()}
        if not native_layout:
            require(package(group) == raw["sources.hiapack"], "source batch framing differs from original oracle")
        require(set(leaf["sources"]) == set(leaf["objects"]) == set(group) and
                set(results) == {n + suffix for n in group for suffix in (".hepta", ".hepta.bin")},
                "source batch result inventory differs")
        for name, source in group.items():
            require(name not in combined, "duplicate source across native batches")
            obj = results[name + ".hepta.bin"]
            require(results[name + ".hepta"] == source and leaf["sources"][name] == sha(source) and
                    leaf["objects"][name] == {"sha256": sha(obj), "bytes": len(obj)} and
                    len(obj) >= 64 and obj[:7] == b"\x7fELF\x02\x01\x01" and
                    struct.unpack_from("<HH", obj, 16) == (1, 62), "source batch object custody differs")
            combined[name], objects[name] = source, obj
        observed_groups.append(list(group))
        leaves.append(leaf)
    require(total == len(combined) and receipt["module_order"] == list(combined) and
            (names is None or list(combined) == names), "complete source batch locked inventory differs")
    require(observed_groups == [list(group) for group in partition(combined)],
            "source batch partition is not the complete deterministic original-bound partition")
    require(receipt["sources"] == {name: sha(raw) for name, raw in combined.items()} and
            receipt["objects"] == {name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in objects.items()},
            "complete source batch aggregate differs from child bytes")
    if names is not None:
        for name, observed in combined.items():
            path = source_root / source_path(name)
            raw = path.read_bytes()
            header, remainder = raw.split(b"\n", 1)
            require(header.rsplit(b" ", 1)[0] + b" selfhost_elf\n" + remainder == observed,
                    "complete source batch differs from the current HIA source: " + name)
            inputs[path] = sha(raw)
    if native_layout:
        from native_source_layout_batches import admit_packages
        selected = directory.parent / "native-source-layout" if layout_directory is None else Path(layout_directory)
        inputs.update(admit_packages(selected, directory, receipt, leaves, source_root))
    return {"inputs": inputs, "sources": combined, "objects": objects}


def compile_components(config_path, compiler, sources, output, groups, *, compile_one,
                       text_builder=None, source_framer=None):
    from native_source_producer import MODE, SOURCES, unpack
    output, compiler = Path(output), Path(compiler)
    root = Path(__file__).resolve().parent
    directory = output / "native-producer"
    directory.mkdir(mode=0o700)
    captured = {root / "native_source_batches.py": (root / "native_source_batches.py").read_bytes()}
    captured.update({root / file: (root / file).read_bytes() for file in SOURCES.values()})
    compiler_raw, original = compiler.read_bytes(), list(sources.items())
    source_bytes = dict(original)
    native = text_builder is not None
    require(source_framer is None or native, "native source layout requires the explicit native startup backend")
    receipt = {"schema": NATIVE_SCHEMA if native else SCHEMA, "status": "running", "build_mode": MODE,
               "compiler_sha256": sha(compiler_raw), "budget_profile": budget.PROFILE,
               "limits": budget.LIMITS, "budget_scope": SCOPE, "batching_policy": POLICY,
               "batch_count": len(groups), "module_count": len(sources), "module_order": list(sources),
               "sources": {name: sha(raw) for name, raw in original},
               "batch_driver_sha256": sha(captured[root / "native_source_batches.py"]),
               "runtime_python": False, "whole_native_delivery_qualified": False,
               "environment": {"PATH": ""},
               "host_owner": "Python deterministic partitioning, cumulative budget admission, custody and receipts; GNU startup adapter",
               "native_owner": "HIA source package admission and object compilation in every child"}
    receipt.update({key: sha(captured[root / file]) for key, file in SOURCES.items()})
    receipt.update({"budget_" + key: value for key, value in budget.LIMITS.items()})
    started = time.monotonic_ns()
    deadline = started + budget.LIMITS["wall_seconds"] * 1_000_000_000
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    initial_cpu = usage.ru_utime + usage.ru_stime
    def account():
        current = resource.getrusage(resource.RUSAGE_CHILDREN)
        consumed = current.ru_utime + current.ru_stime - initial_cpu
        require(consumed >= 0, "source batch child CPU accounting moved backwards")
        receipt["cumulative_cpu_nanoseconds"] = math.ceil(consumed * 1_000_000_000)
        receipt["cumulative_wall_nanoseconds"] = time.monotonic_ns() - started
        require(receipt["cumulative_cpu_nanoseconds"] <= budget.LIMITS["cpu_seconds"] * 1_000_000_000 and
                receipt["cumulative_wall_nanoseconds"] <= budget.LIMITS["wall_seconds"] * 1_000_000_000,
                "complete source batch original cumulative budget exhausted")
    objects = {}
    try:
        shared_startup = None
        if native:
            import native_source_startup as startup
            shared_startup = startup.prepare(config_path, compiler, directory, text_builder)
            captured.update(shared_startup["inputs"])
            receipt.update({key: shared_startup["record"][key]
                            for key in [*COMMON, *startup.FIXED, *startup.FILES, *startup.RECIPES]})
            receipt["shared_startup_receipt_sha256"] = shared_startup["sha256"]
            receipt["host_owner"] = "Python ordered custody and receipts; one captured HIA startup image shared by all bounded children"
            receipt["native_owner"] = "HIA startup object, launcher text, entry packing and every bounded source compilation"
            if source_framer is not None:
                source_framer.begin_batches(list(sources))
            account()
        for index, group in enumerate(groups):
            account()
            parent = (directory / batch_directory(index)).parent
            parent.mkdir(parents=True, mode=0o700)
            options = {"deadline_ns": deadline}
            if native:
                options.update(text_builder=text_builder, source_framer=source_framer,
                               shared_startup=shared_startup, layout_batch_index=index)
            _, digest, inputs = compile_one(config_path, compiler, group, parent, **options)
            account()
            captured.update(inputs)
            child = parent / "native-producer"
            raw = (child / "producer-receipt.json").read_bytes()
            require(sha(raw) == digest, "source child receipt changed before aggregate capture")
            leaf = decode(raw)
            receipt[batch_key(index)] = digest
            for key, name in COMMON.items():
                data = (child / name).read_bytes()
                require(sha(data) == leaf[key], "source child common evidence changed")
                if index == 0 and not native:
                    (directory / name).write_bytes(data)
                    receipt[key] = leaf[key]
                else:
                    require(receipt[key] == leaf[key] and (directory / name).read_bytes() == data,
                            "source child selected producer changed between batches")
            result = unpack((child / "result.hiapack").read_bytes())
            objects.update({name: result[name + ".hepta.bin"] for name in group})
        account()
        if source_framer is not None:
            source_framer.complete_batches()
            captured.update(source_framer.inputs)
            receipt.update(source_package_framing="native-hia-source-package-layout-v1",
                           source_layout_recipe_sha256=source_framer.recipe_sha256,
                           source_layout_kernel_receipt_sha256=source_framer.kernel_sha256,
                           source_layout_image_sha256=source_framer.config["kernel_image_sha256"],
                           legacy_package_called=False)
        require(list(sources.items()) == original and compiler.read_bytes() == compiler_raw and
                all(path.read_bytes() == raw for path, raw in captured.items()),
                "complete source batch input changed")
        receipt.update(status="built", returncode=0, stderr_bytes=0, seals=15, inputs_unchanged=True,
                       objects={name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in objects.items()})
        admitted = admit(directory, receipt, compiler_sha256=sha(compiler_raw), source_root=root)
        require(admitted["sources"] == sources and admitted["objects"] == objects,
                "complete source batch admission changed produced bytes")
        account()
        require(all(sha(path.read_bytes()) == digest for path, digest in admitted["inputs"].items()) and
                all(path.read_bytes() == raw for path, raw in captured.items()),
                "complete source batch custody changed during final admission")
    except BaseException as error:
        receipt.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        receipt_path = directory / "producer-receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    digest = sha(receipt_path.read_bytes())
    def stage(directory, name, actual_compiler, source, *, output_extension):
        require(directory == output and output_extension == ".o" and source_bytes.get(name) == source and
                Path(actual_compiler).read_bytes() == compiler_raw, "complete source batch component differs")
        obj = objects.pop(name)
        path = output / (name + ".o")
        path.write_bytes(obj)
        (output / (name + ".input.bin")).write_bytes(source)
        return path, {"schema": "codex.hia.native-source-compilation.v1", "case": name,
                      "status": "produced", "transport": "sealed-native-source-cli",
                      "producer_receipt_sha256": digest, "compiler_sha256": sha(compiler_raw),
                      "source_unchanged": True, "source_sha256": sha(source),
                      "input_sha256": sha(source), "input_bytes": len(source),
                      "produced_sha256": sha(obj), "produced_bytes": len(obj)}
    return stage, digest, captured
