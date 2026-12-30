"""Admit the explicit ordinary-native ELF auxiliary bootstrap and its outputs."""
import hashlib
import json
import math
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


def producer_schema(build):
    if "native_producer_batch_schema" in build:
        require(build["native_producer_batch_schema"] == "codex.hia.native-source-producer-batches.v2" and
                build["object_naming"] == "native-hia-elf-name-v2",
                "native remainder aggregate producer selection differs")
        return build["native_producer_batch_schema"]
    if "source_package_framing" in build:
        require(build["source_package_framing"] == "native-hia-source-package-layout-v1",
                "ELF remainder source framing selection differs")
        return "codex.hia.native-source-producer.v6"
    return "codex.hia.native-source-producer.v5"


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
    operations = ["budget_object", "launcher_text", "producer_entry_packing", "fd_object", "fd_adapter"] if cli else ["fd_object", "fd_adapter"]
    if "fd_sync" in build["toolchain"].get("platform_components", []):
        operations.append("fd_sync_object")
    parent = directory / "native-elf-remainders"
    backend = decode(bind(parent / "backend.json", naming_backend["remainder_backend_receipt_sha256"]))
    expected = {
        "schema": "codex.hia.native-elf-remainders-backend.v6", "status": "built", "backend": MODE,
        "revision": build["toolchain"]["revision"], "compiler_sha256": build["compiler_sha256"],
        "phase": PHASE, "compile_mode": "native-selfhost", "source_cli_selected": cli,
        "kernels": list(KERNELS), "kernel_count": len(KERNELS), "operations": operations,
        "operation_count": len(operations), "inputs_unchanged": True, "runtime_python": True,
        "runtime_objcopy": False, "runtime_fd_assembler": False, "runtime_budget_assembler": False, "whole_native_delivery_qualified": False,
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
    fields.update({"packing_observer_sha256", "packing_observer_driver_sha256"})
    fields.update(name + "_" + kind + "_sha256" for name in KERNELS
                  for kind in ("source", "contract", "object", "image"))
    require(set(selection) == fields, "ELF remainder selection inventory differs")
    fixed(selection, {"schema": "codex.hia.native-elf-remainders-selection.v6", "backend": MODE, "image_format": "flat-x86-64",
                      "revision": build["toolchain"]["revision"], "compiler_sha256": build["compiler_sha256"]},
          "ELF remainder selected pin differs")
    for key in ("packing_observer_sha256", "packing_observer_driver_sha256"):
        require(selection[key] == backend[key], "entry packing observer identity differs")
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
            "schema": "codex.hia.native-elf-remainder-kernel.v6", "status": "built", "backend": MODE,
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
    fd_contract = decode(bind(source_root / INPUTS["fd_object_contract_sha256"],
                              selection["fd_object_contract_sha256"]))
    require(sha(bind(source_root / "fd_transfer_syscalls.S")) == fd_contract["adapter_source_sha256"],
            "fixed FD object emitter assembly source differs")
    fd_sync_contract = decode(bind(source_root / INPUTS["fd_sync_object_contract_sha256"],
                                   selection["fd_sync_object_contract_sha256"]))
    require(sha(bind(source_root / "fd_sync_syscalls.S")) == fd_sync_contract["adapter_source_sha256"],
            "fixed FD sync object emitter assembly source differs")
    budget_contract = decode(bind(source_root / INPUTS["budget_object_contract_sha256"],
                                  selection["budget_object_contract_sha256"]))
    require(sha(bind(source_root / "native_producer_budget.S")) == budget_contract["adapter_source_sha256"],
            "fixed startup-budget emitter assembly source differs")
    roles = {
        "budget_object": ("budget_object", "native-producer/budget.request.bin", "native-producer/budget.o"),
        "fd_object": ("fd_object", "fd_transfer.adapter.request.bin", "fd_transfer.adapter.raw.o"),
        "fd_sync_object": ("fd_sync_object", "fd_sync.adapter.request.bin", "fd_sync.adapter.raw.o"),
        "fd_adapter": ("fd_rename", "fd_transfer.adapter.raw.o", "fd_transfer.adapter.o"),
        "launcher_text": ("launcher_text", "native-producer/budget.o", "native-producer/budget.bin"),
    }
    for operation in operations:
        if operation == "producer_entry_packing":
            admit_entry_packing(directory, build, backend, selection, bind)
            continue
        name, input_path, output_path = roles[operation]
        _, input_bytes, output_bytes = KERNELS[name]
        digest = backend["recipe_" + operation + "_sha256"]
        recipe = decode(bind(parent / (operation + ".json"), digest))
        original = bind(directory / input_path, recipe["input_object_sha256"])
        product = bind(directory / output_path, recipe["product_sha256"])
        capacity = output_bytes + 23
        fixed(recipe, {
            "schema": "codex.hia.native-elf-remainder-emission.v6", "status": "built", "backend": MODE,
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
        if operation == "budget_object":
            fixed(recipe, {"assembler_invoked": False}, "startup-budget emitter invoked an assembler")
            require(original == b"\x01" + bytes(15)
                    and sha(product) == budget_contract["original_object_sha256"],
                    "startup-budget request or fixed original object differs")
            producer = decode(bind(directory / "native-producer/producer-receipt.json",
                                   build["native_producer_receipt_sha256"]))
            fixed(producer, {"schema": producer_schema(build),
                             "startup_object_backend": MODE, "budget_object_recipe_sha256": digest,
                             "runtime_startup_assembler": False, "startup_commands": [],
                             "budget_object_sha256": sha(product)},
                  "source producer did not consume the exact native startup object")
        elif operation in ("fd_object", "fd_sync_object"):
            from native_elf_shared_admission import selected as shared_selected
            module = "fd_transfer" if operation == "fd_object" else "fd_sync"
            contract = fd_contract if operation == "fd_object" else fd_sync_contract
            row = build["platform_components"][module]
            fixed(recipe, {"assembler_invoked": False}, "FD emitter invoked an assembler")
            require(original == b"\x01" + bytes(15)
                    and sha(product) == contract["original_object_sha256"]
                    and row["adapter_object_recipe_sha256"] == digest,
                    "FD object input, original bytes or actual recipe differs")
            if operation == "fd_sync_object":
                require(bind(directory / "fd_sync.adapter.o", row["fd_link_abi"]["adapter_object_sha256"]) == product,
                        "FD sync adapter differs from the original native object")
            commands = row["fd_link_abi"]["platform_commands"]
            if shared_selected(build):
                require(exact(commands, []), "FD native shared route invoked a platform command")
            else:
                require(type(commands) is list and len(commands) == 2
                        and all(type(command) is list and command and command[0] == "ld"
                                and all(type(argument) is str for argument in command)
                                for command in commands),
                        "FD legacy shared route differs from its two linker commands")
        elif operation == "fd_adapter":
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
            fixed(receipt, {"schema": producer_schema(build),
                            "startup_text_backend": MODE, "launcher_text_recipe_sha256": digest},
                  "source producer did not use the selected native launcher extraction")
            image = bind(directory / "native-producer/producer.elf", receipt["producer_sha256"])
            execution = bind(directory / "native-producer/execution.elf", receipt["execution_image_sha256"])
            wrapper(image, product, execution)
    return inputs


def admit_entry_packing(directory, build, backend, selection, bind):
    """Reconstruct every frame and compare the complete original wrapper bytes."""
    parent = directory / "native-elf-remainders"
    name = "producer_entry_packing"
    calls = parent / name / "calls" / name
    recipe_hash = backend["recipe_" + name + "_sha256"]
    recipe = decode(bind(parent / (name + ".json"), recipe_hash))
    require(len(recipe) == 36, "entry packing recipe inventory differs")
    image = bind(directory / "native-producer/producer.elf", recipe["input_image_sha256"])
    stub = bind(directory / "native-producer/budget.bin", recipe["stub_sha256"])
    product = bind(directory / "native-producer/execution.elf", recipe["product_sha256"])
    wrapper(image, stub, product)
    total, width = len(product), CAPACITY - 240 - 1024
    windows = (total + width - 1) // width
    fixed(recipe, {
        "schema": "codex.hia.native-elf-remainder-emission.v6", "status": "built", "backend": MODE,
        "operation": name, "kernel": name, "kernel_receipt_sha256": backend["kernel_" + name + "_sha256"],
        "image_sha256": selection[name + "_image_sha256"],
        "relative_input": "native-producer/producer.elf", "relative_stub": "native-producer/budget.bin",
        "relative_output": "native-producer/execution.elf", "input_image_bytes": len(image),
        "stub_bytes": len(stub), "output_bytes": total, "per_buffer_capacity": CAPACITY,
        "maximum_window_bytes": width, "workspace_bytes": 0, "abi_status": 0,
        "source_unchanged": True, "ordered_coverage": True, "one_process_for_complete_operation": True,
        "per_segment_limit_reset": False, "window_count": windows, "final_offset": total,
        "budget_wall_seconds": 20, "budget_cpu_seconds": 10,
        "packing_observer_sha256": selection["packing_observer_sha256"],
        "packing_observer_driver_sha256": selection["packing_observer_driver_sha256"],
    }, "entry packing recipe role, coverage or budget differs")

    def duration(value, maximum, label):
        require(type(value) in (int, float) and math.isfinite(value) and 0 <= value <= maximum, label)
        return value

    def uint(value, label):
        require(type(value) is int and 0 <= value <= (1 << 64) - 1, label)
        return value

    duration(recipe["elapsed_seconds"], 20, "entry packing complete deadline differs")
    require(bind(calls / "source.elf", sha(image)) == image and
            bind(calls / "stub.bin", sha(stub)) == stub and
            bind(calls / "output.partial.bin", sha(product)) == product,
            "entry packing captured bytes differ")
    bind(calls / "observer.py", selection["packing_observer_sha256"])
    require(bind(calls / "stderr", sha(b"")) == b"", "entry packing child stderr differs")
    req = decode(bind(calls / "request.json", recipe["request_sha256"]))
    require(set(req) == {"schema", "image", "image_sha256", "source_fd", "source_identity",
            "source_capture", "source_sha256", "source_bytes", "stub", "stub_sha256", "invocation"},
            "entry packing request inventory differs")
    fixed(req, {"schema": "codex.hia.producer-entry-packing-request.v1",
                "image_sha256": selection[name + "_image_sha256"], "source_bytes": len(image),
                "source_sha256": sha(image), "stub_sha256": sha(stub)},
          "entry packing request identity differs")
    require(uint(req["source_fd"], "entry packing source descriptor differs") >= 3,
            "entry packing source descriptor is not inherited")
    suffix = "/native-elf-remainders/producer_entry_packing/calls/producer_entry_packing/"
    for key, tail in (("image", "/native-elf-remainders/producer_entry_packing/kernel.image.bin"),
                      ("source_capture", suffix + "source.elf"), ("stub", suffix + "stub.bin"),
                      ("invocation", suffix + "invocation.json")):
        require(type(req[key]) is str and Path(req[key]).is_absolute() and req[key].endswith(tail),
                "entry packing request path differs: " + key)
    identity = req["source_identity"]
    require(type(identity) is dict and set(identity) == {"device", "inode", "bytes", "seals", "sha256"},
            "entry packing sealed source inventory differs")
    fixed(identity, {"bytes": len(image), "seals": 15, "sha256": sha(image)},
          "entry packing sealed source differs")
    uint(identity["device"], "entry packing source device differs")
    require(uint(identity["inode"], "entry packing source inode differs") > 0,
            "entry packing source inode missing")

    invocation = decode(bind(calls / "invocation.json", recipe["invocation_sha256"]))
    require(len(invocation) == 33, "entry packing invocation inventory differs")
    fixed(invocation, {
        "schema": "codex.hia.producer-entry-packing-invocation.v1", "status": "returned",
        "request_sha256": recipe["request_sha256"], "image_sha256": selection[name + "_image_sha256"],
        "source_bytes": len(image), "source_sha256": sha(image), "source_capture": req["source_capture"],
        "source_identity": identity, "stub_bytes": len(stub), "stub_sha256": sha(stub),
        "output_bytes": total, "output_sha256": sha(product), "final_offset": total,
        "input_unchanged": True, "ordered_coverage": True, "dumpable": 0,
        "per_buffer_capacity": CAPACITY, "maximum_window_bytes": width, "workspace_bytes": 0,
        "one_process_for_complete_operation": True, "per_segment_limit_reset": False,
        "runtime_python": True, "runtime_linker": False, "producer_executed": False,
        "forbidden_compiler_modules_loaded": [],
        "limits": {"0": [10, 10], "1": [16777216, 16777216], "3": [8388608, 8388608],
                   "4": [0, 0], "7": [32, 32], "9": [268435456, 268435456]},
    }, "entry packing actual invocation identity, coverage or resource limits differ")
    pid = uint(invocation["pid"], "entry packing PID differs")
    ticks = uint(invocation["process_start_ticks"], "entry packing process start differs")
    require(pid > 0 and ticks > 0, "entry packing process identity missing")
    fixed(recipe, {"pid": pid, "process_start_ticks": ticks}, "entry packing recipe process differs")
    elapsed = uint(invocation["elapsed_ns"], "entry packing elapsed time differs")
    require(elapsed <= 20_000_000_000, "entry packing child exceeded cumulative deadline")
    user = duration(invocation["cpu_user_seconds"], 10, "entry packing user CPU differs")
    system = duration(invocation["cpu_system_seconds"], 10, "entry packing system CPU differs")
    require(user + system <= 10, "entry packing complete CPU budget exceeded")
    require(type(invocation["proc_limits"]) is str and "Max cpu time" in invocation["proc_limits"],
            "entry packing original process limits capture missing")
    chunks = invocation["chunks"]
    require(type(chunks) is list and len(chunks) == windows, "entry packing window count differs")
    offset, native_elapsed = 0, 0
    for chunk in chunks:
        count = min(width, total - offset)
        begin = min(len(image), max(offset, 176))
        end = max(begin, min(len(image), offset + count))
        frame = struct.pack("<8Q", 1, len(image), len(stub), offset, count, 0, 0, 0) + image[:176] + stub + image[begin:end]
        require(len(frame) <= CAPACITY and type(chunk) is dict and len(chunk) == 17,
                "entry packing frame/window extent differs")
        fixed(chunk, {"offset": offset, "written": count, "total": total, "pid": pid,
            "process_start_ticks": ticks, "input_unchanged": True, "request_tail_guards_unchanged": True,
            "output_guards_unchanged": True, "workspace_guards_unchanged": True,
            "input_bytes": len(frame), "input_sha256": sha(frame), "output_capacity": CAPACITY,
            "output_buffer_sha256": sha(product[offset:offset + count] + b"\xA5" * (CAPACITY - count)),
            "abi_status": 0, "workspace_bytes": 0, "sha256": sha(product[offset:offset + count])},
            "entry packing complete window bytes, guards or sequence differ")
        native_elapsed += uint(chunk["native_elapsed_ns"], "entry packing window duration differs")
        offset += count
    require(offset == total and native_elapsed <= elapsed, "entry packing complete coverage or duration differs")

    driver = decode(bind(calls / "driver.json", recipe["driver_sha256"]))
    require(len(driver) == 39, "entry packing driver inventory differs")
    fixed(driver, {
        "schema": "codex.hia.producer-entry-packing-driver.v1", "status": "returned", "returncode": 0,
        "observer_sha256": selection["packing_observer_sha256"], "image_sha256": selection[name + "_image_sha256"],
        "source_sha256": sha(image), "source_bytes": len(image), "source_identity": identity,
        "stub_sha256": sha(stub), "stub_bytes": len(stub), "budget_wall_seconds": 20, "budget_cpu_seconds": 10,
        "segments_share_one_process": True, "per_segment_limit_reset": False, "runtime_python": True,
        "runtime_linker": False, "producer_executed": False,
        "budget_scope": "one child CPU limit; one cumulative packing deadline including host custody",
        "stdout_file": "output.partial.bin", "source_file": "source.elf", "stub_file": "stub.bin",
        "request_sha256": recipe["request_sha256"], "invocation_sha256": recipe["invocation_sha256"],
        "output_bytes": total, "output_sha256": sha(product), "stdout_bytes": total, "stdout_sha256": sha(product),
        "stderr_bytes": 0, "stderr_sha256": sha(b""), "chunks": windows, "pid": pid,
        "process_start_ticks": ticks, "ordered_coverage": True, "final_offset": total, "input_unchanged": True,
    }, "entry packing driver source/output/process custody differs")
    duration(driver["elapsed_seconds"], 20, "entry packing driver exceeded cumulative deadline")
    command = driver["command"]
    require(type(command) is list and len(command) == 6 and all(type(x) is str for x in command)
            and Path(command[0]).is_absolute() and Path(command[0]).name.startswith("python3")
            and all(c in "0123456789." for c in Path(command[0]).name[7:])
            and command[1:4] == ["-I", "-S", "-B"]
            and Path(command[4]).is_absolute() and command[4].endswith(suffix + "observer.py")
            and Path(command[5]).is_absolute() and command[5].endswith(suffix + "request.json"),
            "entry packing child launch command differs")
    removed = driver["removed_selector_keys"]
    require(type(removed) is list and all(type(key) is str and key.startswith("HEPTA_") and
            key != "HEPTA_RUNTIME_JOB_ID" for key in removed) and removed == sorted(set(removed)),
            "entry packing selector removal record differs")
    require(driver["runtime_job_id"] is None or type(driver["runtime_job_id"]) is str,
            "entry packing runtime job identity differs")
    producer = decode(bind(directory / "native-producer/producer-receipt.json", build["native_producer_receipt_sha256"]))
    fixed(producer, {"schema": producer_schema(build),
                    "entry_packing_backend": "native-hia-producer-entry-window-v1",
                    "entry_packing_recipe_sha256": recipe_hash, "producer_sha256": sha(image),
                    "execution_image_sha256": sha(product)}, "producer did not consume the exact packed image")


def fixture_inputs(artifacts, source, native, selected):
    """Copy captured files for the real Cargo gate, never synthesize receipts."""
    artifacts, source, native = Path(artifacts), Path(source), Path(native)
    paths = {source / "cargo_native_elf_remainders.rs": (HIA / "cargo_native_elf_remainders.rs").read_bytes()}
    if not selected:
        return paths
    build = json.loads((artifacts / "build.json").read_bytes())
    paths.update({source / path: (HIA / path).read_bytes() for path in INPUTS.values()})
    relative = [Path("bootstrap/B3.image.bin"), Path("fd_transfer.adapter.request.bin"),
                Path("fd_transfer.adapter.raw.o"), Path("fd_transfer.adapter.o")]
    parent = Path("native-elf-remainders")
    relative.extend(parent / name for name in ("backend.json", "selection.json", "observer.py", "observer-driver.py"))
    for name in KERNELS:
        label = auxiliary(name)
        child = parent / name
        relative.extend(child / (label + suffix) for suffix in (".o", ".input.bin", ".output.bin", ".request.json"))
        relative.extend(child / file for file in ("kernel.json", "kernel.image.bin", "kernel-compilation.json"))
    operations = [("fd_object", "fd_object"), ("fd_adapter", "fd_rename")]
    if "fd_sync" in build["toolchain"].get("platform_components", []):
        operations.append(("fd_sync_object", "fd_sync_object"))
        relative.extend(Path(name) for name in ("fd_sync.adapter.request.bin", "fd_sync.adapter.raw.o", "fd_sync.adapter.o"))
    if build["build_mode"] == "native-selfhost-source-bundle-v1":
        operations.insert(0, ("launcher_text", "launcher_text"))
        operations.insert(0, ("budget_object", "budget_object"))
        relative.append(parent / "producer_entry_packing.json")
        packing = parent / "producer_entry_packing/calls/producer_entry_packing"
        relative.extend(packing / name for name in ("driver.json", "invocation.json", "observer.py", "output.partial.bin",
                                                   "request.json", "source.elf", "stderr", "stub.bin"))
        relative.extend(Path("native-producer") / name for name in (
            "budget.request.bin", "budget.o", "budget.bin", "producer.elf", "execution.elf", "producer-receipt.json"))
    for operation, kernel in operations:
        relative.append(parent / (operation + ".json"))
        relative.extend(parent / kernel / "calls" / (operation + suffix)
                        for suffix in (".input.bin", ".output.bin", ".request.json", ".receipt.json"))
    for path in relative:
        paths[native / path] = (artifacts / path).read_bytes()
    return paths
