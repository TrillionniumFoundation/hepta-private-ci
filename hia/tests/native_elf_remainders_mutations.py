"""Fully rehashed false auxiliary/launcher evidence for real admission gates."""
import json

from native_elf_remainders_backend import KERNELS, auxiliary
from native_elf_naming_mutations import sha, write


def rebind_hashes(directory):
    """Repair every affected hash edge, leaving each false semantic assertion."""
    root = directory / "native-elf-remainders"
    build_path = directory / "build.json"
    build = json.loads(build_path.read_bytes())
    backend = json.loads((root / "backend.json").read_bytes())
    cli = build["build_mode"] == "native-selfhost-source-bundle-v1"
    for name in KERNELS:
        child = root / name
        kernel = json.loads((child / "kernel.json").read_bytes())
        label = auxiliary(name)
        kernel["compilation_sha256"] = sha(child / "kernel-compilation.json")
        kernel["compiler_request_sha256"] = sha(child / (label + ".request.json"))
        kernel["compiler_output_sha256"] = sha(child / (label + ".output.bin"))
        write(child / "kernel.json", kernel)
        backend["kernel_" + name + "_sha256"] = sha(child / "kernel.json")
    operations = [("fd_adapter", "fd_rename")]
    if cli:
        operations.insert(0, ("launcher_text", "launcher_text"))
    for operation, name in operations:
        path = root / (operation + ".json")
        recipe = json.loads(path.read_bytes())
        calls = root / name / "calls"
        recipe["kernel_receipt_sha256"] = backend["kernel_" + name + "_sha256"]
        recipe["invocation_sha256"] = sha(calls / (operation + ".receipt.json"))
        recipe["request_sha256"] = sha(calls / (operation + ".request.json"))
        recipe["output_buffer_sha256"] = sha(calls / (operation + ".output.bin"))
        write(path, recipe)
        backend["recipe_" + operation + "_sha256"] = sha(path)
    build["platform_components"]["fd_transfer"]["adapter_naming_recipe_sha256"] = backend["recipe_fd_adapter_sha256"]
    if cli:
        producer_path = directory / "native-producer/producer-receipt.json"
        producer = json.loads(producer_path.read_bytes())
        producer["launcher_text_recipe_sha256"] = backend["recipe_launcher_text_sha256"]
        producer["execution_image_sha256"] = sha(directory / "native-producer/execution.elf")
        write(producer_path, producer)
        digest = sha(producer_path)
        def update(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if key in ("producer_receipt_sha256", "native_producer_receipt_sha256"):
                        value[key] = digest
                    else:
                        update(item)
            elif isinstance(value, list):
                for item in value:
                    update(item)
        update(build)
        for backend_name in ("native-elf-naming", "native-archive"):
            parent = directory / backend_name
            if not parent.exists():
                continue
            for filename in ("kernel.json", "kernel-compilation.json"):
                path = parent / filename
                value = json.loads(path.read_bytes())
                update(value)
                write(path, value)
    write(build_path, build)
    write(root / "backend.json", backend)
    parent = directory / "native-elf-naming"
    naming = json.loads((parent / "backend.json").read_bytes())
    naming["remainder_backend_receipt_sha256"] = sha(root / "backend.json")
    write(parent / "backend.json", naming)
    if (directory / "native-archive/backend.json").exists():
        from native_archive_mutations import rebind_hashes as archive_rebind
        archive_rebind(directory)
    from native_elf_naming_mutations import rebind_hashes as naming_rebind
    naming_rebind(directory)


def rejected_cases(directory, check):
    root = directory / "native-elf-remainders"
    build = json.loads((directory / "build.json").read_bytes())
    cli = build["build_mode"] == "native-selfhost-source-bundle-v1"
    cases = []
    def add(label, path, field, value):
        cases.append((label, path, field, value))
    for label, field, value in (
        ("phase", "phase", "component-producer"),
        ("compile-mode", "compile_mode", "seed-only"),
        ("cli-selection-type", "source_cli_selected", int(cli)),
        ("cli-selection", "source_cli_selected", not cli),
        ("kernels", "kernels", ["fd_rename"]),
        ("kernel-count-type", "kernel_count", True),
        ("operations", "operations", []),
        ("operation-count", "operation_count", 0),
        ("hidden-objcopy", "runtime_objcopy", True),
        ("hidden-python", "runtime_python", False),
        ("false-host-exit", "whole_native_delivery_qualified", True),
        ("cpu", "budget_cpu_seconds", 11),
        ("address", "budget_address_bytes", 512 << 20),
        ("stack", "budget_stack_bytes", 16 << 20),
        ("file", "budget_file_bytes", 32 << 20),
        ("descriptors", "budget_descriptors", 64),
        ("core", "budget_core_bytes", 1),
        ("dumpable-type", "budget_core_dumpable", 0),
        ("wall", "budget_wall_seconds", 21),
        ("input", "budget_maximum_input_bytes", (1 << 20) + 1),
        ("output", "budget_maximum_output_capacity", (1 << 20) + 1),
        ("workspace", "budget_workspace_bytes", 1),
    ):
        add("backend-" + label, root / "backend.json", (field,), value)
    for name in KERNELS:
        child, label = root / name, auxiliary(name)
        for label_suffix, fields, value in (
            ("phase", ("phase",), "component-producer"),
            ("compile-mode", ("compile_mode",), "native-selfhost-source-bundle-v1"),
            ("custody-type", ("source_unchanged",), 1),
            ("format", ("image_format",), "linked-selfhost"),
            ("ld", ("ld_invoked",), True),
            ("ld-type", ("ld_invoked",), 0),
            ("image-custody", ("image_custody",), "GNU ld"),
        ):
            add(name + "-kernel-" + label_suffix, child / "kernel.json", fields, value)
        for label_suffix, fields, value in (
            ("status", ("status",), "produced"),
            ("cpu", ("limits", "cpu_seconds"), 11),
            ("workspace", ("limits", "workspace_bytes"), 0),
            ("dumpable-type", ("limits", "core_dumpable"), 0),
        ):
            add(name + "-compilation-" + label_suffix, child / "kernel-compilation.json", fields, value)
        for field, value in (("format", "seed-shared"), ("capacity", (1 << 20) + 1),
                             ("workspace_size", 0), ("workspace_fill", 1),
                             ("image", "/wrong/bootstrap/B2.image.bin"), ("unexpected", True)):
            add(name + "-compiler-request-" + field, child / (label + ".request.json"), (field,), value)

    operations = [("fd_adapter", "fd_rename")]
    if cli:
        operations.insert(0, ("launcher_text", "launcher_text"))
    for operation, name in operations:
        for field, value in (("operation", "wrong-role"), ("relative_input", "wrong.o"),
                             ("relative_output", "wrong.o"), ("output_capacity", 0),
                             ("output_bytes", 0), ("objcopy_invoked", True)):
            add(operation + "-recipe-" + field, root / (operation + ".json"), (field,), value)
        calls = root / name / "calls"
        for field, value in (("format", "linked-selfhost"), ("capacity", 0), ("workspace_size", 1),
                             ("source", "/wrong/input.bin"), ("image", "/old/native-elf-remainders/" + name + "/kernel.so"), ("unexpected", True)):
            add(operation + "-request-" + field, calls / (operation + ".request.json"), (field,), value)
        for label, fields, value in (
            ("status", ("status",), "failed"), ("abi", ("abi_status",), 1),
            ("result-type", ("result_u64",), True), ("custody", ("source_unchanged",), False),
            ("cpu", ("limits", "cpu_seconds"), 11), ("dumpable-type", ("limits", "core_dumpable"), 0),
        ):
            add(operation + "-invocation-" + label, calls / (operation + ".receipt.json"), fields, value)
    if cli:
        producer_path = directory / "native-producer/producer-receipt.json"
        for field, value in (("schema", "codex.hia.native-source-producer.v2"),
                             ("startup_text_backend", "gnu-objcopy")):
            add("producer-" + field, producer_path, (field,), value)
    paths = {directory / "build.json", *directory.glob("*.link")}
    for parent in ("native-elf-remainders", "native-elf-naming", "native-archive"):
        paths.update((directory / parent).rglob("*.json"))
    if cli:
        paths.update((directory / "native-producer" / name for name in
                      ("producer-receipt.json", "execution.elf")))
    originals = {path: path.read_bytes() for path in paths}
    def restore():
        for path, raw in originals.items():
            path.write_bytes(raw)
    for label, path, fields, value in cases:
        try:
            data = json.loads(path.read_bytes())
            current = data
            for key in fields[:-1]:
                current = current[key]
            current[fields[-1]] = value
            if path.name.endswith(".request.json"):
                path.write_text(json.dumps(data, sort_keys=True) + "\n")
            else:
                write(path, data)
            rebind_hashes(directory)
            check("rehashed-remainders-" + label)
        finally:
            restore()
    if cli:
        path = directory / "native-producer/execution.elf"
        for label, offset in (("entry-bypasses-launcher", 24), ("launcher-body", -244),
                              ("original-code", 176), ("original-entry-continuation", -8)):
            try:
                raw = bytearray(originals[path])
                raw[offset] ^= 1
                path.write_bytes(raw)
                rebind_hashes(directory)
                check("rehashed-remainders-" + label)
            finally:
                restore()
