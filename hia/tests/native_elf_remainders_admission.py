"""Admit the explicit ordinary-native ELF auxiliary bootstrap and its outputs."""
import hashlib
import json
from pathlib import Path
import struct
import sys

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
from native_elf_remainders_backend import CAPACITY, INPUTS, KERNELS, LIMITS, MODE, PHASE, auxiliary


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate ELF remainder receipt field")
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


def request(raw, image_hash, source_hash, capacity, workspace, image_suffix, source_suffix, output_suffix, image_format):
    row = decode(raw)
    require(set(row) == {"format", "image", "image_sha256", "source", "source_sha256",
                         "capacity", "workspace_size", "workspace_fill", "output"},
            "ELF remainder observer request fields differ")
    fixed(row, {"format": image_format, "image_sha256": image_hash, "source_sha256": source_hash,
                "capacity": capacity, "workspace_size": workspace, "workspace_fill": 0},
          "ELF remainder observer request inputs or original budget differ")
    for key, suffix in (("image", image_suffix), ("source", source_suffix), ("output", output_suffix)):
        require(type(row[key]) is str and Path(row[key]).is_absolute() and row[key].endswith(suffix),
                "ELF remainder observer request role/path differs")


def wrapper(image, stub, execution):
    require(len(image) >= 176 and len(stub) == 244 and stub[-8:] == bytes(8),
            "native launcher original layout differs")
    expected = (b"\x7fELF\x02\x01\x01\0" + bytes(8), 2, 62, 1, 0x4000B0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    require(struct.unpack_from("<16sHHIQQQIHHHHHH", image) == expected and
            struct.unpack_from("<IIQQQQQQ", image, 64) == (1, 5, 0, 0x400000, 0x400000, len(image), len(image), 4096) and
            struct.unpack_from("<IIQQQQQQ", image, 120) == (0x6474E551, 6, 0, 0, 0, 0, 0, 16),
            "native launcher original closed static ELF differs")
    start = (len(image) + 15) & ~15
    require(len(execution) == start + len(stub) and execution[:24] == image[:24] and
            execution[32:96] == image[32:96] and execution[112:len(image)] == image[112:] and
            execution[len(image):start] == bytes(start - len(image)) and
            execution[start:-8] == stub[:-8] and
            struct.unpack_from("<Q", execution, 24)[0] == 0x400000 + start and
            struct.unpack_from("<QQ", execution, 96) == (len(execution), len(execution)) and
            struct.unpack_from("<Q", execution, len(execution) - 8)[0] == 0x4000B0,
            "actual execution image does not use the admitted native launcher text")


def admit(directory, build, naming_backend, naming_selection, source_root=HIA):
    directory, source_root = Path(directory), Path(source_root)
    inputs = {}

    def bind(path, expected=None):
        raw = path.read_bytes()
        digest = sha(raw)
        require(expected is None or digest == expected, "ELF remainder input changed: " + str(path))
        inputs[path] = digest
        return raw

    require(build["build_mode"] in ("native-selfhost", "native-selfhost-source-bundle-v1"),
            "ELF remainder build mode differs")
    cli = build["build_mode"] == "native-selfhost-source-bundle-v1"
    operations = ["launcher_text", "fd_adapter"] if cli else ["fd_adapter"]
    parent = directory / "native-elf-remainders"
    backend = decode(bind(parent / "backend.json", naming_backend["remainder_backend_receipt_sha256"]))
    expected = {
        "schema": "codex.hia.native-elf-remainders-backend.v2", "status": "built", "backend": MODE,
        "revision": build["toolchain"]["revision"], "compiler_sha256": build["compiler_sha256"],
        "phase": PHASE, "compile_mode": "native-selfhost", "source_cli_selected": cli,
        "kernels": list(KERNELS), "kernel_count": len(KERNELS), "operations": operations,
        "operation_count": len(operations), "inputs_unchanged": True, "runtime_python": True,
        "runtime_objcopy": False, "whole_native_delivery_qualified": False,
    }
    expected.update({"budget_" + key: value for key, value in LIMITS.items()})
    fixed(backend, expected, "ELF remainder auxiliary phase/inventory/custody/budget differs")
    for key, path in INPUTS.items():
        bind(source_root / path, backend[key])
    canonical = bind(source_root / INPUTS["remainder_selection_sha256"], naming_selection["remainder_selection_sha256"])
    require(bind(parent / "selection.json", backend["selection_sha256"]) == canonical,
            "ELF remainder selection is not the checked canonical bytes")
    selection = decode(canonical)
    fields = {"schema", "backend", "revision", "compiler_sha256", "observer_sha256", "observer_driver_sha256", "image_format"}
    fields.update(name + "_" + kind + "_sha256" for name in KERNELS
                  for kind in ("source", "contract", "object", "image"))
    require(set(selection) == fields, "ELF remainder selection inventory differs")
    fixed(selection, {"schema": "codex.hia.native-elf-remainders-selection.v2", "backend": MODE, "image_format": "flat-x86-64",
                      "revision": build["toolchain"]["revision"], "compiler_sha256": build["compiler_sha256"]},
          "ELF remainder selected pin differs")
    for key, name in (("observer_sha256", "observer.py"), ("observer_driver_sha256", "observer-driver.py")):
        require(selection[key] == backend[key], "ELF remainder observer identity differs")
        bind(parent / name, selection[key])
    require({key for key in backend if key.startswith("kernel_") and key.endswith("_sha256")} ==
            {"kernel_" + name + "_sha256" for name in KERNELS}, "ELF remainder kernel receipt inventory differs")
    require({key for key in backend if key.startswith("recipe_")} ==
            {"recipe_" + name + "_sha256" for name in operations}, "ELF remainder invocation inventory differs")
    bind(directory / "bootstrap/B3.image.bin", build["compiler_sha256"])

    for name, (module, _, _) in KERNELS.items():
        label = auxiliary(name)
        child = parent / name
        digest = backend["kernel_" + name + "_sha256"]
        kernel = decode(bind(child / "kernel.json", digest))
        expected = {
            "schema": "codex.hia.native-elf-remainder-kernel.v2", "status": "built", "backend": MODE,
            "image_format": "flat-x86-64", "ld_invoked": False, "image_custody": "Python copies the admitted pinned object's .text unchanged",
            "kernel": name, "auxiliary": label, "phase": PHASE, "compile_mode": "native-selfhost",
            "compiler_sha256": build["compiler_sha256"], "source_sha256": selection[name + "_source_sha256"],
            "entry_profile": "borrowed-buffers-u32-v1", "source_unchanged": True,
            "bootstrap": "this build's actual locked B1/B2/B3 before component source producer",
            "whole_native_delivery_qualified": False,
        }
        fixed(kernel, expected, "ELF remainder kernel must use explicit ordinary-native B3 bootstrap")
        for kind in ("source", "contract"):
            key = name + "_" + kind + "_sha256"
            require(selection[key] == backend[key], "ELF remainder selected source identity differs")
        source = bind(source_root / INPUTS[name + "_source_sha256"], selection[name + "_source_sha256"])
        header, rest = source.split(b"\n", 1)
        require(header == ("hia-asm.v1 hepta.hia.program.v9 " + module).encode(),
                "ELF remainder source header differs")
        prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + rest
        require(bind(child / (label + ".input.bin"), kernel["prepared_source_sha256"]) == prepared,
                "ELF remainder actual compiled input differs")
        obj = bind(child / (label + ".o"), selection[name + "_object_sha256"])
        image = bind(child / "kernel.image.bin", selection[name + "_image_sha256"])
        from build import text_section
        require(image == text_section(obj), "ELF auxiliary image differs from pinned object text")
        fixed(kernel, {"object_sha256": sha(obj), "object_bytes": len(obj),
                       "image_sha256": sha(image), "image_bytes": len(image)},
              "ELF remainder selected native object/image differs")
        compilation = decode(bind(child / "kernel-compilation.json", kernel["compilation_sha256"]))
        compiled = bind(child / (label + ".output.bin"), kernel["compiler_output_sha256"])
        require(len(compiled) == CAPACITY and compiled == obj + b"\xa5" * (CAPACITY - len(obj)),
                "ELF remainder compiler output/guard differs")
        request(bind(child / (label + ".request.json"), kernel["compiler_request_sha256"]),
                build["compiler_sha256"], sha(prepared), CAPACITY, CAPACITY,
                "/bootstrap/B3.image.bin", "/native-elf-remainders/" + name + "/" + label + ".input.bin",
                "/native-elf-remainders/" + name + "/" + label + ".output.bin", "flat-x86-64")
        fixed(compilation, {
            "case": label, "status": "returned", "abi_status": 0, "format": "flat-x86-64",
            "source_unchanged": True, "forbidden_compiler_modules_loaded": [],
            "input_bytes": len(prepared), "input_sha256": sha(prepared), "source_sha256": sha(prepared),
            "core_u32": len(obj), "produced_bytes": len(obj), "produced_sha256": sha(obj),
            "artifact_sha256": build["compiler_sha256"], "image_sha256": build["compiler_sha256"],
            "runner_sha256": selection["observer_sha256"], "output_sha256": sha(compiled),
            "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                       "core_dumpable": False, "output_capacity": CAPACITY, "workspace_bytes": CAPACITY},
        }, "ELF remainder actual ordinary-native compilation/custody/budget differs")
    roles = {
        "fd_adapter": ("fd_rename", "fd_transfer.adapter.raw.o", "fd_transfer.adapter.o"),
        "launcher_text": ("launcher_text", "native-producer/budget.o", "native-producer/budget.bin"),
    }
    for operation in operations:
        name, input_path, output_path = roles[operation]
        _, input_bytes, output_bytes = KERNELS[name]
        digest = backend["recipe_" + operation + "_sha256"]
        recipe = decode(bind(parent / (operation + ".json"), digest))
        original = bind(directory / input_path, recipe["input_object_sha256"])
        product = bind(directory / output_path, recipe["product_sha256"])
        capacity = output_bytes + 23
        fixed(recipe, {
            "schema": "codex.hia.native-elf-remainder-emission.v2", "status": "built", "backend": MODE,
            "operation": operation, "kernel": name, "kernel_receipt_sha256": backend["kernel_" + name + "_sha256"],
            "image_sha256": selection[name + "_image_sha256"],
            "relative_input": input_path, "relative_output": output_path,
            "input_object_bytes": input_bytes, "output_capacity": capacity, "output_bytes": output_bytes,
            "workspace_bytes": 0, "abi_status": 0, "source_unchanged": True, "objcopy_invoked": False,
        }, "ELF remainder invocation role/profile/receipt differs")
        require(len(original) == input_bytes and len(product) == output_bytes,
                "ELF remainder actual input/output size differs")
        calls = parent / name / "calls"
        require(bind(calls / (operation + ".input.bin"), sha(original)) == original,
                "ELF remainder actual invocation input differs")
        buffer = bind(calls / (operation + ".output.bin"), recipe["output_buffer_sha256"])
        require(buffer == product + b"\xa5" * (capacity - len(product)),
                "ELF remainder output/canary differs")
        request(bind(calls / (operation + ".request.json"), recipe["request_sha256"]),
                selection[name + "_image_sha256"], sha(original), capacity, 0,
                "/native-elf-remainders/" + name + "/kernel.image.bin",
                "/native-elf-remainders/" + name + "/calls/" + operation + ".input.bin",
                "/native-elf-remainders/" + name + "/calls/" + operation + ".output.bin", "flat-x86-64")
        invocation = decode(bind(calls / (operation + ".receipt.json"), recipe["invocation_sha256"]))
        fixed(invocation, {
            "status": "returned", "case": operation, "abi_status": 0, "return_encoding": "zero-extended-u32",
            "result_u64": output_bytes, "core_u32": output_bytes, "source_unchanged": True,
            "forbidden_compiler_modules_loaded": [], "format": "flat-x86-64",
            "input_sha256": sha(original), "source_sha256": sha(original), "input_bytes": input_bytes,
            "artifact_sha256": selection[name + "_image_sha256"],
            "image_sha256": selection[name + "_image_sha256"], "runner_sha256": selection["observer_sha256"],
            "output_sha256": sha(buffer),
            "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                       "core_dumpable": False, "output_capacity": capacity, "workspace_bytes": 0},
        }, "ELF remainder actual invocation/custody/budget differs")
        if operation == "fd_adapter":
            from fd_archive import adapter_text
            row = build["platform_components"]["fd_transfer"]
            require(row["adapter_naming_recipe_sha256"] == digest and
                    row["fd_link_abi"]["adapter_object_sha256"] == sha(product) and
                    adapter_text(product) == original[64:371] and product[504:528] == original[496:520],
                    "FD output no longer preserves admitted text/relocation or its actual product identity")
        else:
            require(product == original[64:308], "native launcher text differs from its input section")
            receipt = decode(bind(directory / "native-producer/producer-receipt.json",
                                  build["native_producer_receipt_sha256"]))
            fixed(receipt, {"schema": "codex.hia.native-source-producer.v3",
                            "startup_text_backend": MODE, "launcher_text_recipe_sha256": digest},
                  "source producer did not use the selected native launcher extraction")
            image = bind(directory / "native-producer/producer.elf", receipt["producer_sha256"])
            execution = bind(directory / "native-producer/execution.elf", receipt["execution_image_sha256"])
            wrapper(image, product, execution)
    return inputs


def fixture_inputs(artifacts, source, native, selected):
    """Copy captured files for the real Cargo gate, never synthesize receipts."""
    artifacts, source, native = Path(artifacts), Path(source), Path(native)
    paths = {source / "cargo_native_elf_remainders.rs": (HIA / "cargo_native_elf_remainders.rs").read_bytes()}
    if not selected:
        return paths
    build = json.loads((artifacts / "build.json").read_bytes())
    paths.update({source / path: (HIA / path).read_bytes() for path in INPUTS.values()})
    relative = [Path("bootstrap/B3.image.bin"),
                Path("fd_transfer.adapter.raw.o"), Path("fd_transfer.adapter.o")]
    parent = Path("native-elf-remainders")
    relative.extend(parent / name for name in ("backend.json", "selection.json", "observer.py", "observer-driver.py"))
    for name in KERNELS:
        label = auxiliary(name)
        child = parent / name
        relative.extend(child / (label + suffix) for suffix in (".o", ".input.bin", ".output.bin", ".request.json"))
        relative.extend(child / file for file in ("kernel.json", "kernel.image.bin", "kernel-compilation.json"))
    operations = [("fd_adapter", "fd_rename")]
    if build["build_mode"] == "native-selfhost-source-bundle-v1":
        operations.insert(0, ("launcher_text", "launcher_text"))
        relative.extend(Path("native-producer") / name for name in (
            "budget.o", "budget.bin", "producer.elf", "execution.elf", "producer-receipt.json"))
    for operation, kernel in operations:
        relative.append(parent / (operation + ".json"))
        relative.extend(parent / kernel / "calls" / (operation + suffix)
                        for suffix in (".input.bin", ".output.bin", ".request.json", ".receipt.json"))
    for path in relative:
        paths[native / path] = (artifacts / path).read_bytes()
    return paths
