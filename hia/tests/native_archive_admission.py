"""Admit captured HIA archive calls without executing or reconstructing outputs."""
import hashlib
import json
from pathlib import Path
import struct
import sys

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
from native_archive_backend import AUXILIARY, CAPACITY, INPUTS, LEGACY, LIMITS, MODE, SCHEMA, link_fields
from native_elf_naming_admission import admit as admit_naming, fixture_inputs as naming_fixture_inputs
from native_elf_naming_backend import MODE as NAMING_MODE, SCHEMA as NAMING_SCHEMA
from native_elf_shared_backend import MODE as SHARED_MODE, SCHEMA as SHARED_SCHEMA
from native_elf_shared_admission import admit as admit_shared, fixture_inputs as shared_fixture_inputs


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def selected(build):
    if build.get("schema") == SHARED_SCHEMA:
        require(build.get("shared_linking") == SHARED_MODE, "v6 requires native shared linking")
        if build.get("archive_backend") == MODE:
            return True
        require(build.get("archive_backend") == LEGACY and "native_archive_receipt_sha256" not in build,
                "v6 legacy archive claims native archive evidence")
        return False
    if build.get("schema") == NAMING_SCHEMA:
        require(build.get("object_naming") == NAMING_MODE, "v5 requires native ELF naming")
        if build.get("archive_backend") == MODE:
            return True
        require(build.get("archive_backend") == LEGACY and "native_archive_receipt_sha256" not in build,
                "v5 legacy archive claims native archive evidence")
        return False
    if build.get("schema") == SCHEMA:
        require(build.get("archive_backend") == MODE, "v3 requires the selected HIA archive backend")
        return True
    require(build.get("schema") in ("codex.hia.native-build.v1", "codex.hia.native-build.v2"),
            "unknown archive build schema")
    require(build.get("archive_backend") == LEGACY and "native_archive_receipt_sha256" not in build,
            "legacy archive build claims native evidence")
    return False


def admit(directory, build, source_root=HIA):
    directory, source_root = Path(directory), Path(source_root)
    inputs = admit_naming(directory, build, source_root)
    inputs.update(admit_shared(directory, build, source_root))

    def bind(path, expected=None):
        raw = path.read_bytes()
        digest = sha(raw)
        require(expected is None or digest == expected, "archive input changed: " + str(path))
        inputs[path] = digest
        return raw

    def decode(raw):
        def unique(items):
            result = {}
            for key, value in items:
                require(key not in result, "duplicate archive receipt field")
                result[key] = value
            return result
        return json.loads(raw, object_pairs_hook=unique)

    def exact(actual, expected):
        if type(actual) is not type(expected):
            return False
        if isinstance(expected, dict):
            return actual.keys() == expected.keys() and all(exact(actual[k], v) for k, v in expected.items())
        if isinstance(expected, list):
            return len(actual) == len(expected) and all(exact(a, b) for a, b in zip(actual, expected))
        return actual == expected

    def fixed(actual, expected, label):
        require(all(exact(actual.get(key), value) for key, value in expected.items()), label)

    for key in ("archive_driver_sha256", "archive_cargo_helper_sha256"):
        bind(source_root / INPUTS[key], build[key])
    if not selected(build):
        return inputs
    lock = build["toolchain"]
    require(build["status"] == "built" and build["compiler_fixed_point"] is True and
            build["compiler_sha256"] == lock["bootstrap_sha256"], "archive requires locked native fixed point")
    names = [*lock["modules"], *lock.get("platform_components", [])]
    require(AUXILIARY not in names, "archive auxiliary entered product inventory")
    parent = directory / "native-archive"
    backend_raw = bind(parent / "backend.json", build["native_archive_receipt_sha256"])
    backend = decode(backend_raw)
    expected = {"schema": "codex.hia.native-archive-backend.v2", "status": "built", "backend": MODE,
                "revision": lock["revision"], "compiler_sha256": build["compiler_sha256"],
                "module_count": len(names), "modules": names, "inputs_unchanged": True,
                "runtime_python": True, "runtime_ar": False, "whole_native_delivery_qualified": False}
    expected.update({"budget_" + key: value for key, value in LIMITS.items()})
    fixed(backend, expected, "archive backend inventory, custody or original resource budget differs")
    require(build["native_archive_module_count"] == len(names), "archive build inventory differs")
    for key, path in INPUTS.items():
        bind(source_root / path, backend[key])
    canonical = bind(source_root / "native_archive.selection.json", backend["archive_selection_sha256"])
    captured = bind(parent / "selection.json", backend["selection_sha256"])
    require(captured == canonical, "archive selection is not the checked canonical bytes")
    selection = decode(canonical)
    require(set(selection) == {"schema", "backend", "revision", "compiler_sha256", "source_sha256",
                              "contract_sha256", "kernel_object_sha256", "kernel_image_sha256", "image_format",
                              "observer_sha256", "observer_driver_sha256"}, "archive selection inventory differs")
    fixed(selection, {"schema": "codex.hia.native-archive-selection.v2", "backend": MODE, "image_format": "flat-x86-64",
                      "revision": lock["revision"], "compiler_sha256": build["compiler_sha256"],
                      "source_sha256": backend["archive_source_sha256"],
                      "contract_sha256": backend["archive_contract_sha256"]}, "archive selected identities differ")
    for key, path in (("observer_sha256", "observer.py"), ("observer_driver_sha256", "observer-driver.py")):
        require(selection[key] == backend[key], "archive observer identity differs")
        bind(parent / path, selection[key])
    kernel = decode(bind(parent / "kernel.json", backend["kernel_receipt_sha256"]))
    fixed(kernel, {"schema": "codex.hia.native-archive-kernel.v2", "status": "built", "backend": MODE,
                   "image_format": "flat-x86-64", "ld_invoked": False, "image_custody": "Python copies the admitted pinned object's .text unchanged",
                   "compile_mode": build["build_mode"], "compiler_sha256": build["compiler_sha256"],
                   "source_sha256": selection["source_sha256"], "entry_profile": "borrowed-buffers-u32-v1",
                   "auxiliary": AUXILIARY, "source_unchanged": True,
                   "whole_native_delivery_qualified": False}, "archive kernel provenance differs")
    for kind in ("object", "image"):
        key = "kernel_" + kind + "_sha256"
        require(backend[key] == selection[key] == kernel[kind + "_sha256"],
                "archive qualified kernel bytes differ")
    obj = bind(directory / (AUXILIARY + ".o"), selection["kernel_object_sha256"])
    image = bind(parent / "kernel.image.bin", selection["kernel_image_sha256"])
    from build import text_section
    require(image == text_section(obj), "ELF auxiliary image differs from pinned object text")
    fixed(kernel, {"object_bytes": len(obj), "image_bytes": len(image)}, "archive kernel sizes differ")
    source = bind(source_root / INPUTS["archive_source_sha256"], selection["source_sha256"])
    header, remainder = source.split(b"\n", 1)
    require(header == b"hia-asm.v1 hepta.hia.program.v9 codex_native_archive", "archive source header differs")
    prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + remainder
    require(bind(directory / (AUXILIARY + ".input.bin"), kernel["prepared_source_sha256"]) == prepared,
            "archive prepared source differs")
    compilation = decode(bind(parent / "kernel-compilation.json", kernel["compilation_sha256"]))
    common = {"case": AUXILIARY, "input_bytes": len(prepared), "input_sha256": sha(prepared),
              "source_unchanged": True, "produced_sha256": sha(obj), "produced_bytes": len(obj)}
    if build["build_mode"] == "native-selfhost-source-bundle-v1":
        common.update(schema="codex.hia.native-source-compilation.v1", status="produced",
                      transport="sealed-native-source-cli", compiler_sha256=build["compiler_sha256"],
                      source_sha256=sha(prepared), producer_receipt_sha256=build["native_producer_receipt_sha256"])
        require(kernel["native_producer_receipt_sha256"] == build["native_producer_receipt_sha256"],
                "archive kernel producer receipt differs")
    else:
        require(build["build_mode"] == "native-selfhost", "unknown archive native compiler mode")
        common.update(status="returned", abi_status=0, format="flat-x86-64",
                      forbidden_compiler_modules_loaded=[], core_u32=len(obj),
                      artifact_sha256=build["compiler_sha256"], runner_sha256=selection["observer_sha256"],
                      limits={"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                              "core_dumpable": False, "output_capacity": CAPACITY, "workspace_bytes": CAPACITY})
    fixed(compilation, common, "actual archive kernel compilation differs")
    require({key for key in backend if key.startswith("recipe_")} ==
            {"recipe_" + name + "_sha256" for name in names}, "archive recipe inventory differs")
    for name in names:
        platform = name in lock.get("platform_components", [])
        row = build["platform_components" if platform else "modules"][name]
        abi = row["fd_link_abi" if platform else "codex_link_abi"]
        digest = backend["recipe_" + name + "_sha256"]
        require(row["archive_recipe_sha256"] == digest, "archive build recipe differs")
        recipe = decode(bind(parent / (name + ".json"), digest))
        members = ([("adapter.o", abi["adapter_object"], abi["adapter_object_sha256"]),
                    ("policy.o", abi["policy_object"], abi["policy_object_sha256"])] if platform else
                   [("hia.o", abi["object"], abi["object_sha256"])])
        objects = [bind(directory / path, expected) for _, path, expected in members]
        capacity = sum(map(len, objects)) + 512
        require(all(64 <= len(raw) <= CAPACITY for raw in objects) and capacity <= CAPACITY,
                "archive exceeds original observer budget")
        packet = struct.pack("<QQQQ", 1, len(objects), len(objects[0]),
                             len(objects[1]) if platform else 0) + b"".join(objects)
        archive = bind(directory / abi["archive"], abi["archive_sha256"])
        expected = {"schema": "codex.hia.native-archive-emission.v2", "status": "built", "backend": MODE,
                    "module": name, "profile": "fd" if platform else "pure", "member_count": len(members),
                    "kernel_receipt_sha256": backend["kernel_receipt_sha256"],
                    "image_sha256": selection["kernel_image_sha256"], "packet_sha256": sha(packet),
                    "packet_bytes": len(packet), "output_capacity": capacity, "output_bytes": len(archive),
                    "archive_sha256": sha(archive), "abi_status": 0, "workspace_bytes": 0,
                    "ar_invoked": False, "source_unchanged": True}
        for index, ((member, _, _), raw) in enumerate(zip(members, objects)):
            expected.update({f"member{index}_name": member, f"member{index}_sha256": sha(raw),
                             f"member{index}_bytes": len(raw)})
        fixed(recipe, expected, "archive emission recipe differs: " + name)
        calls = parent / "calls"
        require(bind(calls / (name + ".input.bin"), sha(packet)) == packet, "archive input packet differs")
        buffer = bind(calls / (name + ".output.bin"), recipe["output_buffer_sha256"])
        require(buffer == archive + b"\xa5" * (capacity - len(archive)), "archive output/guard differs")
        request = decode(bind(calls / (name + ".request.json"), recipe["request_sha256"]))
        require(set(request) == {"format", "image", "image_sha256", "source", "source_sha256",
                                 "capacity", "workspace_size", "workspace_fill", "output"},
                "archive observer request fields differ")
        fixed(request, {"format": "flat-x86-64", "image_sha256": sha(image),
                        "source_sha256": sha(packet), "capacity": capacity, "workspace_size": 0,
                        "workspace_fill": 0}, "archive observer request budget/input differs")
        for field, suffix in (("image", "/native-archive/kernel.image.bin"),
                              ("source", "/native-archive/calls/" + name + ".input.bin"),
                              ("output", "/native-archive/calls/" + name + ".output.bin")):
            require(isinstance(request[field], str) and Path(request[field]).is_absolute() and
                    request[field].endswith(suffix), "archive observer request path differs")
        invocation = decode(bind(calls / (name + ".receipt.json"), recipe["invocation_sha256"]))
        fixed(invocation, {"status": "returned", "case": name, "abi_status": 0,
                           "return_encoding": "zero-extended-u32", "result_u64": len(archive),
                           "core_u32": len(archive), "source_unchanged": True,
                           "forbidden_compiler_modules_loaded": [], "format": "flat-x86-64",
                           "input_sha256": sha(packet), "source_sha256": sha(packet), "input_bytes": len(packet),
                           "artifact_sha256": sha(image), "image_sha256": sha(image),
                           "runner_sha256": selection["observer_sha256"], "output_sha256": sha(buffer),
                           "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                                      "core_dumpable": False, "output_capacity": capacity, "workspace_bytes": 0}},
              "archive actual observer return/custody/budget differs")
        if platform:
            from fd_build import FIELDS as fields
        else:
            from build import LINK_FIELDS as fields
        link = bind(directory / (name + ".link"))
        rows = link.decode("ascii").splitlines()
        version = build["schema"].rsplit(".", 1)[1]
        prefix = ("codex.hia.fd-static-link." if platform else "codex.hia.static-link.") + version
        extensions = link_fields(build, row)
        require(link.endswith(b"\n") and b"\r" not in link and rows[0] == prefix and
                len(rows) == len(fields) + len(extensions) + 1 and
                [part.split("=", 1)[0] for part in rows[1:]] == [*fields, *extensions],
                "archive link canonical schema/field order differs")
        values = dict(part.split("=", 1) for part in rows[1:])
        require(all(values[key] == value for key, value in extensions.items()) and
                values["build_report_sha256"] == sha(bind(directory / "build.json")) and
                values["archive_sha256"] == sha(archive), "archive link evidence differs")
    return inputs


def fixture_inputs(artifacts, source, native):
    """Preserve the real captured files when the Cargo gate is tested in isolation."""
    build = json.loads((artifacts / "build.json").read_bytes())
    paths = {source / INPUTS[key]: (HIA / INPUTS[key]).read_bytes()
             for key in ("archive_driver_sha256", "archive_cargo_helper_sha256")}
    paths.update(naming_fixture_inputs(artifacts, source, native))
    paths.update(shared_fixture_inputs(artifacts, source, native))
    if not selected(build):
        return paths
    paths.update({source / name: (HIA / name).read_bytes() for name in INPUTS.values()})
    for name in ("backend.json", "selection.json", "kernel.json", "kernel-compilation.json",
                 "kernel.image.bin", "observer.py", "observer-driver.py"):
        paths[native / "native-archive" / name] = (artifacts / "native-archive" / name).read_bytes()
    for suffix in (".input.bin", ".o"):
        paths[native / (AUXILIARY + suffix)] = (artifacts / (AUXILIARY + suffix)).read_bytes()
    for name in [*build["toolchain"]["modules"], *build["toolchain"].get("platform_components", [])]:
        paths[native / "native-archive" / (name + ".json")] = (artifacts / "native-archive" / (name + ".json")).read_bytes()
        for suffix in (".input.bin", ".output.bin", ".request.json", ".receipt.json"):
            path = Path("native-archive/calls") / (name + suffix)
            paths[native / path] = (artifacts / path).read_bytes()
    return paths


def mutation_paths(paths, module):
    """Target shared evidence and the chosen module, after all positive admissions."""
    lock = json.loads((HIA / "toolchain.json").read_bytes())
    names = {*lock["modules"], *lock.get("platform_components", [])}
    for path in paths:
        if "native-elf-shared" in path.parts:
            owners = {name for name in names if any(part.split(".", 1)[0] in
                      (name + "-raw", name + "-namespaced") for part in path.parts)}
            if owners and module not in owners:
                continue
        if any(path.name in (name + ".so", "libcodex_hia_" + name + ".so",
                             name + ".namespaced.o", name + ".link",
                             "libcodex_hia_" + name + ".a") for name in names - {module}):
            continue
        name = path.name.split(".", 1)[0]
        if name in names and name != module and (
                "native-archive" in path.parts or "native-elf-naming" in path.parts or
                "native-link-receipt" in path.parts or
                path.name == name + ".o"):
            continue
        yield path
