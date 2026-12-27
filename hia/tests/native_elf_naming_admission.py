"""Admit captured HIA ELF naming calls without executing or reconstructing outputs."""
import hashlib
import json
from pathlib import Path
import struct
import sys

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
from native_elf_naming_backend import AUXILIARY, CAPACITY, INPUTS, LEGACY, LIMITS, MODE, SCHEMA
from native_elf_shared_backend import SCHEMA as SHARED_SCHEMA


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def selected(build):
    if build.get("schema") == SHARED_SCHEMA:
        if build.get("object_naming") == MODE:
            return True
        require(build.get("object_naming") == LEGACY and "native_elf_naming_receipt_sha256" not in build,
                "v6 legacy naming claims native naming evidence")
        return False
    if build.get("schema") == SCHEMA:
        require(build.get("object_naming") == MODE, "v5 requires the selected HIA ELF naming backend")
        return True
    require(build.get("schema") in ("codex.hia.native-build.v1", "codex.hia.native-build.v2",
                                   "codex.hia.native-build.v3"), "unknown ELF naming build schema")
    require(build.get("object_naming") == LEGACY and
            "native_elf_naming_receipt_sha256" not in build,
            "legacy ELF naming build claims native evidence")
    return False


def admit(directory, build, source_root=HIA):
    directory, source_root = Path(directory), Path(source_root)
    inputs = {}

    def bind(path, expected=None):
        raw = path.read_bytes()
        digest = sha(raw)
        require(expected is None or digest == expected, "ELF naming input changed: " + str(path))
        inputs[path] = digest
        return raw

    def decode(raw):
        def unique(items):
            result = {}
            for key, value in items:
                require(key not in result, "duplicate ELF naming receipt field")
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

    bind(source_root / "cargo_native_elf_remainders.rs", build["remainder_cargo_helper_sha256"])
    for key in ("naming_driver_sha256", "naming_cargo_helper_sha256"):
        bind(source_root / INPUTS[key], build[key])
    if not selected(build):
        return inputs
    lock = build["toolchain"]
    require(build["status"] == "built" and build["compiler_fixed_point"] is True and
            build["compiler_sha256"] == lock["bootstrap_sha256"], "ELF naming requires locked native fixed point")
    names = [*lock["modules"], *lock.get("platform_components", [])]
    require(AUXILIARY not in names, "ELF naming auxiliary entered product inventory")
    parent = directory / "native-elf-naming"
    backend_raw = bind(parent / "backend.json", build["native_elf_naming_receipt_sha256"])
    backend = decode(backend_raw)
    expected = {"schema": "codex.hia.native-elf-naming-backend.v3", "status": "built", "backend": MODE,
                "revision": lock["revision"], "compiler_sha256": build["compiler_sha256"],
                "module_count": len(names), "modules": names, "inputs_unchanged": True,
                "runtime_python": True, "runtime_objcopy": False, "whole_native_delivery_qualified": False}
    expected.update({"budget_" + key: value for key, value in LIMITS.items()})
    fixed(backend, expected, "ELF naming backend inventory, custody or original resource budget differs")
    require(build["native_elf_naming_module_count"] == len(names), "ELF naming build inventory differs")
    for key, path in INPUTS.items():
        bind(source_root / path, backend[key])
    canonical = bind(source_root / "native_elf_naming.selection.json", backend["naming_selection_sha256"])
    captured = bind(parent / "selection.json", backend["selection_sha256"])
    require(captured == canonical, "ELF naming selection is not the checked canonical bytes")
    selection = decode(canonical)
    require(set(selection) == {"schema", "backend", "revision", "compiler_sha256", "source_sha256",
                              "contract_sha256", "kernel_object_sha256", "kernel_image_sha256", "image_format",
                              "observer_sha256", "observer_driver_sha256", "remainder_selection_sha256"}, "ELF naming selection inventory differs")
    fixed(selection, {"schema": "codex.hia.native-elf-naming-selection.v3", "backend": MODE, "image_format": "flat-x86-64",
                      "revision": lock["revision"], "compiler_sha256": build["compiler_sha256"],
                      "source_sha256": backend["naming_source_sha256"],
                      "contract_sha256": backend["naming_contract_sha256"]}, "ELF naming selected identities differ")
    for key, path in (("observer_sha256", "observer.py"), ("observer_driver_sha256", "observer-driver.py")):
        require(selection[key] == backend[key], "ELF naming observer identity differs")
        bind(parent / path, selection[key])
    kernel = decode(bind(parent / "kernel.json", backend["kernel_receipt_sha256"]))
    fixed(kernel, {"schema": "codex.hia.native-elf-naming-kernel.v2", "status": "built", "backend": MODE,
                   "image_format": "flat-x86-64", "ld_invoked": False, "image_custody": "Python copies the admitted pinned object's .text unchanged",
                   "compile_mode": build["build_mode"], "compiler_sha256": build["compiler_sha256"],
                   "source_sha256": selection["source_sha256"], "entry_profile": "borrowed-buffers-u32-v1",
                   "auxiliary": AUXILIARY, "source_unchanged": True,
                   "whole_native_delivery_qualified": False}, "ELF naming kernel provenance differs")
    for kind in ("object", "image"):
        key = "kernel_" + kind + "_sha256"
        require(backend[key] == selection[key] == kernel[kind + "_sha256"],
                "ELF naming qualified kernel bytes differ")
    obj = bind(directory / (AUXILIARY + ".o"), selection["kernel_object_sha256"])
    image = bind(parent / "kernel.image.bin", selection["kernel_image_sha256"])
    from build import text_section
    require(image == text_section(obj), "ELF auxiliary image differs from pinned object text")
    fixed(kernel, {"object_bytes": len(obj), "image_bytes": len(image)}, "ELF naming kernel sizes differ")
    source = bind(source_root / INPUTS["naming_source_sha256"], selection["source_sha256"])
    header, remainder = source.split(b"\n", 1)
    require(header == b"hia-asm.v1 hepta.hia.program.v9 codex_native_elf_naming", "ELF naming source header differs")
    prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + remainder
    require(bind(directory / (AUXILIARY + ".input.bin"), kernel["prepared_source_sha256"]) == prepared,
            "ELF naming prepared source differs")
    compilation = decode(bind(parent / "kernel-compilation.json", kernel["compilation_sha256"]))
    common = {"case": AUXILIARY, "input_bytes": len(prepared), "input_sha256": sha(prepared),
              "source_unchanged": True, "produced_sha256": sha(obj), "produced_bytes": len(obj)}
    if build["build_mode"] == "native-selfhost-source-bundle-v1":
        common.update(schema="codex.hia.native-source-compilation.v1", status="produced",
                      transport="sealed-native-source-cli", compiler_sha256=build["compiler_sha256"],
                      source_sha256=sha(prepared), producer_receipt_sha256=build["native_producer_receipt_sha256"])
        require(kernel["native_producer_receipt_sha256"] == build["native_producer_receipt_sha256"],
                "ELF naming kernel producer receipt differs")
    else:
        require(build["build_mode"] == "native-selfhost", "unknown ELF naming native compiler mode")
        common.update(status="returned", abi_status=0, format="flat-x86-64",
                      forbidden_compiler_modules_loaded=[], core_u32=len(obj),
                      artifact_sha256=build["compiler_sha256"], runner_sha256=selection["observer_sha256"],
                      limits={"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                              "core_dumpable": False, "output_capacity": CAPACITY, "workspace_bytes": CAPACITY})
    fixed(compilation, common, "actual ELF naming kernel compilation differs")
    require({key for key in backend if key.startswith("recipe_")} ==
            {"recipe_" + name + "_sha256" for name in names}, "ELF naming recipe inventory differs")
    for name in names:
        platform = name in lock.get("platform_components", [])
        row = build["platform_components" if platform else "modules"][name]
        abi = row["fd_link_abi" if platform else "codex_link_abi"]
        platform_symbols = {"fd_transfer": "codex_hia_fd_transfer_policy_v1",
                            "fd_sync": "codex_hia_fd_sync_policy_v1"}
        require(not platform or name in platform_symbols, "ELF naming platform profile differs")
        symbol = platform_symbols[name] if platform else "codex_hia_" + name
        profile = "borrowed-buffers-u32-v1" if platform else row["entry_profile"]
        profiles = {"borrowed-buffers-u32-v1": 1, "u64-pair-to-u64-v1": 2}
        require(profile in profiles and isinstance(symbol, str) and 11 <= len(symbol) <= 127 and
                all(c in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in symbol[10:]),
                "ELF naming entry/name profile differs")
        require(abi["policy_symbol" if platform else "symbol"] == symbol,
                "ELF naming product symbol differs")
        digest = backend["recipe_" + name + "_sha256"]
        require(row["naming_recipe_sha256"] == digest, "ELF naming build recipe differs")
        recipe = decode(bind(parent / (name + ".json"), digest))
        original = bind(directory / (name + ".o"), recipe["input_object_sha256"])
        named = bind(directory / abi["policy_object" if platform else "object"],
                     abi["policy_object_sha256" if platform else "object_sha256"])
        require(64 <= len(original) <= CAPACITY and original.startswith(b"\x7fELF\x02\x01\x01") and
                struct.unpack_from("<HH", original, 16) == (1, 62) and
                struct.unpack_from("<H", original, 60)[0] == 5 + profiles[profile],
                "ELF naming original ELF/profile differs")
        from build import text_section
        require(text_section(original) == text_section(named), "ELF naming changed machine text")
        packet = struct.pack("<QQQQ", 1, profiles[profile], len(original), len(symbol)) + symbol.encode("ascii") + original
        capacity = len(packet)
        require(capacity <= CAPACITY and 64 <= len(named) <= capacity,
                "ELF naming exceeds original observer budget")
        expected = {"schema": "codex.hia.native-elf-naming-emission.v2", "status": "built", "backend": MODE,
                    "module": name, "entry_profile": profile, "symbol": symbol,
                    "kernel_receipt_sha256": backend["kernel_receipt_sha256"],
                    "image_sha256": selection["kernel_image_sha256"],
                    "input_object_sha256": sha(original), "input_object_bytes": len(original),
                    "packet_sha256": sha(packet), "packet_bytes": len(packet),
                    "output_capacity": capacity, "output_bytes": len(named),
                    "object_sha256": sha(named), "abi_status": 0, "workspace_bytes": 0,
                    "objcopy_invoked": False, "source_unchanged": True,
                    "removed_empty_relocation": profile == "u64-pair-to-u64-v1"}
        fixed(recipe, expected, "ELF naming emission recipe differs: " + name)
        calls = parent / "calls"
        require(bind(calls / (name + ".input.bin"), sha(packet)) == packet, "ELF naming input packet differs")
        buffer = bind(calls / (name + ".output.bin"), recipe["output_buffer_sha256"])
        require(buffer == named + b"\xa5" * (capacity - len(named)), "ELF naming output/guard differs")
        request = decode(bind(calls / (name + ".request.json"), recipe["request_sha256"]))
        require(set(request) == {"format", "image", "image_sha256", "source", "source_sha256",
                                 "capacity", "workspace_size", "workspace_fill", "output"},
                "ELF naming observer request fields differ")
        fixed(request, {"format": "flat-x86-64", "image_sha256": sha(image),
                        "source_sha256": sha(packet), "capacity": capacity, "workspace_size": 0,
                        "workspace_fill": 0}, "ELF naming observer request budget/input differs")
        for field, suffix in (("image", "/native-elf-naming/kernel.image.bin"),
                              ("source", "/native-elf-naming/calls/" + name + ".input.bin"),
                              ("output", "/native-elf-naming/calls/" + name + ".output.bin")):
            require(isinstance(request[field], str) and Path(request[field]).is_absolute() and
                    request[field].endswith(suffix), "ELF naming observer request path differs")
        invocation = decode(bind(calls / (name + ".receipt.json"), recipe["invocation_sha256"]))
        fixed(invocation, {"status": "returned", "case": name, "abi_status": 0,
                           "return_encoding": "zero-extended-u32", "result_u64": len(named),
                           "core_u32": len(named), "source_unchanged": True,
                           "forbidden_compiler_modules_loaded": [], "format": "flat-x86-64",
                           "input_sha256": sha(packet), "source_sha256": sha(packet), "input_bytes": len(packet),
                           "artifact_sha256": sha(image), "image_sha256": sha(image),
                           "runner_sha256": selection["observer_sha256"], "output_sha256": sha(buffer),
                           "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                                      "core_dumpable": False, "output_capacity": capacity, "workspace_bytes": 0}},
              "ELF naming actual observer return/custody/budget differs")
        if platform:
            from fd_build import FIELDS as fields
        else:
            from build import LINK_FIELDS as fields
        from native_archive_backend import link_fields
        link = bind(directory / (name + ".link"))
        rows = link.decode("ascii").splitlines()
        version = build["schema"].rsplit(".", 1)[1]
        prefix = ("codex.hia.fd-static-link." if platform else "codex.hia.static-link.") + version
        extensions = link_fields(build, row)
        require(link.endswith(b"\n") and b"\r" not in link and rows[0] == prefix and
                len(rows) == len(fields) + len(extensions) + 1 and
                [part.split("=", 1)[0] for part in rows[1:]] == [*fields, *extensions],
                "ELF naming link canonical schema/field order differs")
        values = dict(part.split("=", 1) for part in rows[1:])
        require(all(values[key] == value for key, value in extensions.items()) and
                values["build_report_sha256"] == sha(bind(directory / "build.json")) and
                values["policy_object_sha256" if platform else "object_sha256"] == sha(named),
                "ELF naming link evidence differs")
    from native_elf_remainders_admission import admit as admit_remainders
    inputs.update(admit_remainders(directory, build, backend, selection, source_root))
    return inputs


def fixture_inputs(artifacts, source, native):
    """Copy captured inputs for the actual Cargo gate, without recreating evidence."""
    build = json.loads((artifacts / "build.json").read_bytes())
    paths = {source / INPUTS[key]: (HIA / INPUTS[key]).read_bytes()
             for key in ("naming_driver_sha256", "naming_cargo_helper_sha256")}
    from native_elf_remainders_admission import fixture_inputs as remainder_inputs
    paths.update(remainder_inputs(artifacts, source, native, selected(build)))
    if not selected(build):
        return paths
    paths.update({source / name: (HIA / name).read_bytes() for name in INPUTS.values()})
    for name in ("backend.json", "selection.json", "kernel.json", "kernel-compilation.json",
                 "kernel.image.bin", "observer.py", "observer-driver.py"):
        paths[native / "native-elf-naming" / name] = (artifacts / "native-elf-naming" / name).read_bytes()
    for suffix in (".input.bin", ".o"):
        paths[native / (AUXILIARY + suffix)] = (artifacts / (AUXILIARY + suffix)).read_bytes()
    for name in [*build["toolchain"]["modules"], *build["toolchain"].get("platform_components", [])]:
        paths[native / (name + ".o")] = (artifacts / (name + ".o")).read_bytes()
        paths[native / "native-elf-naming" / (name + ".json")] = (artifacts / "native-elf-naming" / (name + ".json")).read_bytes()
        for suffix in (".input.bin", ".output.bin", ".request.json", ".receipt.json"):
            path = Path("native-elf-naming/calls") / (name + suffix)
            paths[native / path] = (artifacts / path).read_bytes()
    return paths
