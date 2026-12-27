"""Recheck independent HIA shared-link receipts against captured actual files."""
import hashlib
import json
import math
from pathlib import Path
import sys

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
from native_elf_shared_backend import AUXILIARY, CAPACITY, FD_BOUNDARY, INPUTS, LEGACY, LIMITS, MODE, SCHEMA


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "duplicate shared receipt field")
            value[key] = item
        return value
    def invalid(value):
        raise RuntimeError("nonfinite shared JSON value: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def exact(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(exact(actual[key], value) for key, value in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(exact(a, b) for a, b in zip(actual, expected))
    return actual == expected


def fixed(actual, expected, message):
    require(all(exact(actual.get(key), value) for key, value in expected.items()), message)


def number(value, maximum, message):
    require(type(value) in (float, int) and math.isfinite(value) and 0 <= value <= maximum, message)


def selected(build):
    if build.get("schema") == SCHEMA:
        require(build.get("shared_linking") == MODE, "v6 requires selected repository HIA shared linker")
        return True
    require(build.get("schema") in ("codex.hia.native-build.v1", "codex.hia.native-build.v2",
                                   "codex.hia.native-build.v3", "codex.hia.native-build.v5"),
            "unknown shared-link build schema")
    require(build.get("shared_linking") == LEGACY and "native_elf_shared_receipt_sha256" not in build,
            "legacy shared link claims native evidence")
    return False


def admit(directory, build, source_root=HIA):
    directory, source_root = Path(directory).resolve(), Path(source_root).resolve()
    inputs = {}
    def bind(path, expected=None):
        raw = path.read_bytes()
        digest = sha(raw)
        require(expected is None or digest == expected, "shared input changed: " + str(path))
        inputs[path] = digest
        return raw
    for key in ("shared_driver_sha256", "shared_cargo_helper_sha256"):
        bind(source_root / INPUTS[key], build[key])
    if not selected(build):
        return inputs
    lock = build["toolchain"]
    names = lock["modules"]
    require(isinstance(names, list) and len(names) == len(set(names)) and names and AUXILIARY not in names,
            "shared pure-module inventory differs")
    fixed(build, {"status": "built", "compiler_fixed_point": True, "compiler_sha256": lock["bootstrap_sha256"]},
          "shared backend requires actual locked fixed point")
    parent = directory / "native-elf-shared"
    backend = decode(bind(parent / "backend.json", build["native_elf_shared_receipt_sha256"]))
    expected = {
        "schema": "codex.hia.native-elf-shared-backend.v1", "status": "built", "backend": MODE,
        "source_repository": "hepta-private-ci", "source_origin_commit": "0509ea45e8a1f13edf43ec715aa3d671ddea5204",
        "revision": lock["revision"], "compiler_sha256": build["compiler_sha256"],
        "module_count": len(names), "recipe_count": 2 * len(names), "modules": names,
        "inputs_unchanged": True, "runtime_python": True, "runtime_ld": False,
        "whole_native_delivery_qualified": False,
        "operation_budget_scope": "one child CPU limit and one cumulative invocation wall deadline for all windows",
        "remaining_ld_boundaries": ["B0 seed", "FD platform libraries"],
    }
    expected.update({"budget_" + key: value for key, value in LIMITS.items()})
    fixed(backend, expected, "shared backend provenance, inventory or original limits differ")
    require(build["native_elf_shared_module_count"] == len(names), "shared build inventory differs")
    require({key for key in backend if key.startswith("recipe_") and key.endswith("_sha256")} ==
            {"recipe_" + name + "_" + kind + "_sha256" for name in names for kind in ("raw", "namespaced")},
            "shared recipe inventory differs")
    for key, file in INPUTS.items():
        bind(source_root / file, backend[key])
    canonical = bind(source_root / INPUTS["shared_selection_sha256"], backend["shared_selection_sha256"])
    require(bind(parent / "selection.json", backend["selection_sha256"]) == canonical,
            "shared selection differs from checked canonical source")
    selection = decode(canonical)
    require(set(selection) == {"schema", "backend", "source_repository", "source_origin_commit", "revision",
                              "compiler_sha256", "source_sha256", "contract_sha256", "kernel_object_sha256",
                              "kernel_image_sha256", "observer_sha256", "observer_driver_sha256",
                              "compiler_observer_sha256", "compiler_observer_driver_sha256"},
            "shared selection inventory differs")
    fixed(selection, {"schema": "codex.hia.native-elf-shared-selection.v1", "backend": MODE,
                      "source_repository": "hepta-private-ci", "source_origin_commit": expected["source_origin_commit"],
                      "revision": lock["revision"], "compiler_sha256": build["compiler_sha256"],
                      "source_sha256": backend["shared_source_sha256"], "contract_sha256": backend["shared_contract_sha256"],
                      "observer_sha256": backend["shared_observer_sha256"],
                      "observer_driver_sha256": backend["shared_observer_driver_sha256"]},
          "shared source/observer/compiler identities differ")
    for key, file in [("observer_sha256", "observer.py"), ("observer_driver_sha256", "observer-driver.py"),
                       ("compiler_observer_sha256", "compiler-observer.py"),
                       ("compiler_observer_driver_sha256", "compiler-observer-driver.py")]:
        bind(parent / file, selection[key])
    for key in ("compiler_observer_sha256", "compiler_observer_driver_sha256"):
        require(backend[key] == selection[key], "compiler observer identity differs")
    kernel = decode(bind(parent / "kernel.json", backend["kernel_receipt_sha256"]))
    fixed(kernel, {"schema": "codex.hia.native-elf-shared-kernel.v1", "status": "built", "backend": MODE,
                   "source_repository": "hepta-private-ci", "source_origin_commit": expected["source_origin_commit"],
                   "compile_mode": build["build_mode"], "compiler_sha256": build["compiler_sha256"],
                   "source_sha256": selection["source_sha256"], "entry_profile": "borrowed-buffers-u32-v1",
                   "auxiliary": AUXILIARY, "source_unchanged": True, "ld_invoked": False,
                   "whole_native_delivery_qualified": False,
                   "image_custody": "Python copies .text from the admitted selected native object without changing bytes"},
          "shared auxiliary provenance differs")
    for kind in ("object", "image"):
        require(selection["kernel_" + kind + "_sha256"] == backend["kernel_" + kind + "_sha256"] == kernel[kind + "_sha256"],
                "shared qualified native bytes differ")
    obj = bind(directory / (AUXILIARY + ".o"), kernel["object_sha256"])
    image = bind(parent / "kernel.image.bin", kernel["image_sha256"])
    from build import text_section, archive_member
    require(text_section(obj) == image, "shared image differs from admitted native object text")
    fixed(kernel, {"object_bytes": len(obj), "image_bytes": len(image)}, "shared kernel extents differ")
    source = bind(source_root / INPUTS["shared_source_sha256"], selection["source_sha256"])
    header, remainder = source.split(b"\n", 1)
    require(header == b"hia-asm.v1 hepta.hia.program.v8 codex_native_elf_shared_stream", "shared HIA header differs")
    prepared = b"hia-asm.v1 hepta.hia.program.v8 selfhost_elf\n" + remainder
    require(bind(directory / (AUXILIARY + ".input.bin"), kernel["prepared_source_sha256"]) == prepared,
            "shared actual prepared source differs")
    compilation = decode(bind(parent / "kernel-compilation.json", kernel["compilation_sha256"]))
    common = {"case": AUXILIARY, "input_bytes": len(prepared), "input_sha256": sha(prepared),
              "source_unchanged": True, "produced_sha256": sha(obj), "produced_bytes": len(obj)}
    if build["build_mode"] == "native-selfhost-source-bundle-v1":
        common.update(schema="codex.hia.native-source-compilation.v1", status="produced",
                      transport="sealed-native-source-cli", compiler_sha256=build["compiler_sha256"],
                      source_sha256=sha(prepared), producer_receipt_sha256=build["native_producer_receipt_sha256"])
        require(kernel["native_producer_receipt_sha256"] == build["native_producer_receipt_sha256"],
                "shared kernel native producer differs")
    else:
        require(build["build_mode"] == "native-selfhost", "unknown shared compiler mode")
        common.update(status="returned", abi_status=0, format="flat-x86-64",
                      forbidden_compiler_modules_loaded=[], core_u32=len(obj),
                      artifact_sha256=build["compiler_sha256"], runner_sha256=selection["compiler_observer_sha256"],
                      limits={"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                              "core_dumpable": False, "output_capacity": CAPACITY, "workspace_bytes": CAPACITY})
    fixed(compilation, common, "shared auxiliary compilation differs")


    for name in names:
        row = build["modules"][name]
        abi = row["codex_link_abi"]
        for kind, row_key in (("raw", "shared_raw_recipe_sha256"), ("namespaced", "shared_named_recipe_sha256")):
            recipe_hash = backend["recipe_" + name + "_" + kind + "_sha256"]
            require(row[row_key] == recipe_hash, "shared recipe/build binding differs")
            call_name = name + "-" + kind
            recipe = decode(bind(parent / (call_name + ".json"), recipe_hash))
            symbol = "f0" if kind == "raw" else "codex_hia_" + name
            source_name = name + (".o" if kind == "raw" else ".namespaced.o")
            library_name = name + ".so" if kind == "raw" else "libcodex_hia_" + name + ".so"
            original = bind(directory / source_name, recipe["source_object_sha256"])
            require(64 <= len(original) <= CAPACITY + 1024 and (kind != "raw" or len(original) <= CAPACITY),
                    "shared object extent differs")
            library_hash = row["library_sha256"] if kind == "raw" else abi["library_sha256"]
            library = bind(directory / library_name, library_hash)
            require(0 < len(library) <= 2 * CAPACITY, "shared total output extent differs")
            expected_recipe = {
                "schema": "codex.hia.native-elf-shared-emission.v1", "status": "built",
                "backend": MODE, "module": name, "kind": kind, "symbol": symbol,
                "kernel_receipt_sha256": backend["kernel_receipt_sha256"], "image_sha256": sha(image),
                "source_object": source_name, "source_object_sha256": sha(original),
                "source_object_bytes": len(original), "source_prefix_bytes": min(CAPACITY, len(original)),
                "source_tail_bytes": max(0, len(original) - CAPACITY),
                "library": library_name, "library_sha256": sha(library), "library_bytes": len(library),
                "source_unchanged": True, "complete_output_only": True, "ld_invoked": False,
                "per_segment_limit_reset": False,
            }
            fixed(recipe, expected_recipe, "shared emission profile or extent differs")
            named = bind(directory / (name + ".namespaced.o"), abi["object_sha256"])
            require(text_section(original) == text_section(named), "shared raw/named text differs")
            if kind == "namespaced":
                require(original == named, "shared namespaced source differs")
                archive = bind(directory / abi["archive"], abi["archive_sha256"])
                require(archive_member(archive) == original, "shared archive member differs")
                expected_archive = {
                    "archive_backend": build["archive_backend"], "archive": abi["archive"],
                    "archive_sha256": sha(archive), "archive_bytes": len(archive),
                    "archive_member": "hia.o", "archive_member_sha256": sha(original),
                    "input_kind": "native-archive-member" if build["archive_backend"] == "native-hia-ar-v1" else "object",
                }
                fixed(recipe, expected_archive, "shared archive input identity differs")
                if build["archive_backend"] == "native-hia-ar-v1":
                    require(recipe["archive_recipe_sha256"] == row["archive_recipe_sha256"],
                            "shared selected archive recipe differs")
                    archive_recipe = decode(bind(directory / "native-archive" / (name + ".json"),
                                                 recipe["archive_recipe_sha256"]))
                    fixed(archive_recipe, {"status": "built", "module": name, "profile": "pure",
                                          "member0_sha256": sha(original), "archive_sha256": sha(archive)},
                          "shared actual native archive input differs")
                else:
                    require("archive_recipe_sha256" not in recipe, "legacy shared archive claims native recipe")
                require("link_command" not in abi and abi["shared_recipe_sha256"] == recipe_hash,
                        "shared named build claims unexecuted ld command")
            else:
                require(recipe["input_kind"] == "object" and not any(k.startswith("archive") for k in recipe),
                        "raw shared link claims archive")
                require("link_command" not in row, "shared raw build claims unexecuted ld command")
            calls = parent / "calls" / call_name
            require(bind(calls / "input.o", sha(original)) == original, "shared captured input differs")
            require(bind(calls / "output.partial.bin", sha(library)) == library,
                    "shared published bytes differ from the complete native stream")
            require(bind(calls / "observer.py", selection["observer_sha256"]) ==
                    bind(source_root / INPUTS["shared_observer_sha256"], selection["observer_sha256"]),
                    "shared actual observer source differs")
            request_raw = bind(calls / "request.json", recipe["request_sha256"])
            request = decode(request_raw)
            require(set(request) == {"schema", "image", "image_sha256", "source", "source_sha256", "output"},
                    "shared request inventory differs")
            fixed(request, {"schema": "codex.hia.shared-stream-request.v1", "image_sha256": sha(image),
                            "source_sha256": sha(original)}, "shared actual request identity differs")
            for key, suffix in [("image", "/native-elf-shared/kernel.image.bin"),
                                ("source", "/native-elf-shared/calls/" + call_name + "/input.o"),
                                ("output", "/native-elf-shared/calls/" + call_name + "/output.partial.bin")]:
                require(type(request[key]) is str and Path(request[key]).is_absolute() and request[key].endswith(suffix),
                        "shared request path differs")
            invocation_raw = bind(calls / "invocation.json", recipe["invocation_sha256"])
            invocation = decode(invocation_raw)
            fixed(invocation, {
                "schema": "codex.hia.shared-stream-invocation.v1", "status": "returned",
                "request_sha256": sha(request_raw), "image_sha256": sha(image), "source_sha256": sha(original),
                "source_bytes": len(original), "output_sha256": sha(library), "output_bytes": len(library),
                "input_unchanged": True, "dumpable": 0, "per_buffer_capacity": CAPACITY,
                "maximum_workspace_bytes": 256 + max(0, len(original) - CAPACITY),
                "one_process_for_complete_operation": True, "per_segment_limit_reset": False,
                "forbidden_compiler_modules_loaded": [], "runtime_python": True, "runtime_linker": False,
                "limits": {"0": [10, 10], "1": [16 << 20, 16 << 20], "3": [8 << 20, 8 << 20],
                           "4": [0, 0], "7": [32, 32], "9": [256 << 20, 256 << 20]},
            }, "shared actual process custody or original limits differ")
            require(type(invocation["pid"]) is int and invocation["pid"] > 0 and
                    type(invocation["process_start_ticks"]) is int and invocation["process_start_ticks"] > 0,
                    "shared process identity differs")
            fixed(recipe, {key: invocation[key] for key in ("pid", "process_start_ticks")},
                  "shared recipe process differs")
            number(invocation["elapsed_ns"], 20_000_000_000, "shared child wall limit differs")
            number(invocation["cpu_user_seconds"], 10, "shared user CPU limit differs")
            number(invocation["cpu_system_seconds"], 10, "shared system CPU limit differs")
            require(invocation["cpu_user_seconds"] + invocation["cpu_system_seconds"] <= 10,
                    "shared total CPU limit differs")
            chunks = invocation["chunks"]
            count = (len(library) + CAPACITY - 1) // CAPACITY
            require(type(chunks) is list and len(chunks) == count and type(recipe["chunk_count"]) is int and
                    recipe["chunk_count"] == count and 1 <= count <= 2, "shared chunk count differs")
            require({key for key in recipe if key.startswith("chunk") and key.endswith("_sha256")} ==
                    {"chunk" + str(index) + "_sha256" for index in range(count)}, "shared chunk inventory differs")
            offset = 0
            for index, chunk in enumerate(chunks):
                captured = decode(bind(calls / ("chunk" + str(index) + ".json"), recipe["chunk" + str(index) + "_sha256"]))
                require(exact(captured, chunk), "shared chunk differs from actual child output")
                length = min(CAPACITY, len(library) - offset)
                expected_chunk = {"offset": offset, "written": length, "total": len(library),
                                  "sha256": sha(library[offset:offset + length]), "pid": invocation["pid"],
                                  "process_start_ticks": invocation["process_start_ticks"],
                                  "input_unchanged": True, "request_tail_guards_unchanged": True}
                require(set(chunk) == {*expected_chunk, "native_elapsed_ns"}, "shared chunk fields differ")
                fixed(chunk, expected_chunk, "shared window bytes/offset/process differs")
                number(chunk["native_elapsed_ns"], 20_000_000_000, "shared native window duration differs")
                offset += length
            require(offset == len(library), "shared windows are truncated")


            driver = decode(bind(calls / "driver.json", recipe["driver_receipt_sha256"]))
            fixed(driver, {
                "schema": "codex.hia.shared-stream-driver.v1", "status": "returned", "returncode": 0,
                "request_sha256": sha(request_raw), "observer_sha256": selection["observer_sha256"],
                "image_sha256": sha(image), "source_sha256": sha(original), "output_sha256": sha(library),
                "output_bytes": len(library), "invocation_sha256": sha(invocation_raw), "chunks": count,
                "budget_wall_seconds": 20, "budget_cpu_seconds": 10, "segments_share_one_process": True,
                "runtime_python": True, "runtime_linker": False, "bounded_host_reads": True,
                "budget_scope": "one child CPU limit for all windows; cumulative invoke wall deadline includes host custody",
            }, "shared driver complete output, provenance or cumulative limits differ")
            number(driver["elapsed_seconds"], 20, "shared complete invocation wall limit differs")
            command = driver["command"]
            require(type(command) is list and len(command) == 4 and all(type(value) is str for value in command),
                    "shared exact command inventory differs")
            executable = Path(command[0])
            require(executable.is_absolute() and executable.name.startswith("python3") and
                    all(char.isdigit() or char == "." for char in executable.name[7:]) and command[1] == "-B" and
                    Path(command[2]).is_absolute() and command[2].endswith("/native-elf-shared/calls/" + call_name + "/observer.py") and
                    Path(command[3]).is_absolute() and command[3].endswith("/native-elf-shared/calls/" + call_name + "/request.json"),
                    "shared actual launcher provenance differs")
            stdout = bind(calls / "stdout", driver["stdout_sha256"])
            require(exact(decode(stdout), invocation), "shared invocation differs from actual child output")
            require(bind(calls / "stderr", driver["stderr_sha256"]) == b"", "shared native child stderr")
    captured_build = bind(directory / "build.json")
    require(exact(decode(captured_build), build), "shared admitted build snapshot differs")
    from native_archive_backend import link_fields
    from build import LINK_FIELDS
    for name in [*names, *lock.get("platform_components", [])]:
        platform = name not in names
        row = build["platform_components" if platform else "modules"][name]
        extensions = link_fields(build, row)
        if platform:
            from fd_build import FIELDS
            fields, prefix = FIELDS, "codex.hia.fd-static-link.v6"
            require(name in ("fd_transfer", "fd_sync") and extensions["shared_backend"] == FD_BOUNDARY,
                    "non-pure linker boundary differs")
        else:
            fields, prefix = LINK_FIELDS, "codex.hia.static-link.v6"
        raw = bind(directory / (name + ".link"))
        parts = raw.decode("ascii").splitlines()
        require(raw.endswith(b"\n") and b"\r" not in raw and parts[0] == prefix and
                len(parts) == len(fields) + len(extensions) + 1 and
                [item.split("=", 1)[0] for item in parts[1:]] == [*fields, *extensions],
                "shared link canonical inventory differs")
        values = dict(item.split("=", 1) for item in parts[1:])
        require(all(values[key] == value for key, value in extensions.items()) and
                values["build_report_sha256"] == sha(captured_build), "shared static link binding differs")
    return inputs


def fixture_inputs(artifacts, source, native):
    """Copy actual custody files for the real Cargo helper's isolated tests."""
    artifacts, source, native = Path(artifacts).resolve(), Path(source), Path(native)
    build = decode((artifacts / "build.json").read_bytes())
    inputs = admit(artifacts, build)
    result = {}
    for path, expected in inputs.items():
        raw = path.read_bytes()
        require(sha(raw) == expected, "shared fixture input changed during capture")
        if path.is_relative_to(HIA):
            target = source / path.relative_to(HIA)
        else:
            require(path.is_relative_to(artifacts), "shared fixture input escaped captured roots")
            target = native / path.relative_to(artifacts)
        result[target] = raw
    return result
