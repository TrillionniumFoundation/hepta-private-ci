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
    operations = [("fd_object", "fd_object"), ("fd_adapter", "fd_rename")]
    if "fd_sync" in build["toolchain"].get("platform_components", []):
        operations.append(("fd_sync_object", "fd_sync_object"))
    if cli:
        operations.insert(0, ("launcher_text", "launcher_text"))
        operations.insert(0, ("budget_object", "budget_object"))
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
    if cli:
        calls = root / "producer_entry_packing/calls/producer_entry_packing"
        recipe_path = root / "producer_entry_packing.json"
        recipe = json.loads(recipe_path.read_bytes())
        invocation_path, driver_path = calls / "invocation.json", calls / "driver.json"
        invocation, driver = json.loads(invocation_path.read_bytes()), json.loads(driver_path.read_bytes())
        request_hash = sha(calls / "request.json")
        invocation["request_sha256"] = request_hash
        write(invocation_path, invocation)
        driver["request_sha256"] = request_hash
        driver["invocation_sha256"] = sha(invocation_path)
        write(driver_path, driver)
        recipe["kernel_receipt_sha256"] = backend["kernel_producer_entry_packing_sha256"]
        recipe["request_sha256"] = request_hash
        recipe["invocation_sha256"] = sha(invocation_path)
        recipe["driver_sha256"] = sha(driver_path)
        recipe["product_sha256"] = sha(directory / "native-producer/execution.elf")
        write(recipe_path, recipe)
        backend["recipe_producer_entry_packing_sha256"] = sha(recipe_path)
    build["platform_components"]["fd_transfer"]["adapter_object_recipe_sha256"] = backend["recipe_fd_object_sha256"]
    build["platform_components"]["fd_transfer"]["adapter_naming_recipe_sha256"] = backend["recipe_fd_adapter_sha256"]
    if "fd_sync" in build["toolchain"].get("platform_components", []):
        build["platform_components"]["fd_sync"]["adapter_object_recipe_sha256"] = backend["recipe_fd_sync_object_sha256"]
    if cli:
        producer_path = directory / "native-producer/producer-receipt.json"
        producer = json.loads(producer_path.read_bytes())
        producer["budget_object_recipe_sha256"] = backend["recipe_budget_object_sha256"]
        producer["budget_object_sha256"] = sha(directory / "native-producer/budget.o")
        producer["launcher_text_recipe_sha256"] = backend["recipe_launcher_text_sha256"]
        producer["entry_packing_recipe_sha256"] = backend["recipe_producer_entry_packing_sha256"]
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
        ("hidden-fd-assembler", "runtime_fd_assembler", True),
        ("hidden-budget-assembler", "runtime_budget_assembler", True),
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

    operations = [("fd_object", "fd_object"), ("fd_adapter", "fd_rename")]
    if "fd_sync" in build["toolchain"].get("platform_components", []):
        operations.append(("fd_sync_object", "fd_sync_object"))
    if cli:
        operations.insert(0, ("launcher_text", "launcher_text"))
        operations.insert(0, ("budget_object", "budget_object"))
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
    fd_profiles = [("fd_transfer", "fd_object")]
    if "fd_sync" in build["toolchain"].get("platform_components", []):
        fd_profiles.append(("fd_sync", "fd_sync_object"))
    for module, operation in fd_profiles:
        prefix = operation.replace("_", "-")
        for label, value in (("called", True), ("false-type", 0)):
            add(prefix + "-assembler-" + label, root / (operation + ".json"), ("assembler_invoked",), value)
        add(prefix + "-hidden-assembler-command", directory / "build.json",
            ("platform_components", module, "fd_link_abi", "platform_commands"),
            build["platform_components"][module]["fd_link_abi"]["platform_commands"]
            + [["as", "--64", module + "_syscalls.S"]])
        if build["schema"] == "codex.hia.native-build.v6":
            for label, value in (
                ("legacy-linkers", [["ld", "-shared"], ["ld", "-shared"]]),
                ("hidden-objcopy", [["objcopy", "--redefine-sym", module + "=hidden"]]),
                ("empty-command", [[]]),
                ("wrong-empty-type", {}),
            ):
                add(prefix + "-native-shared-" + label, directory / "build.json",
                    ("platform_components", module, "fd_link_abi", "platform_commands"), value)
            add(prefix + "-native-shared-legacy-selection", directory / "build.json",
                ("shared_linking",), "gnu-ld-shared")
        else:
            for label, value in (("missing-linkers", []), ("missing-linker", [["ld", "-shared"]])):
                add(prefix + "-legacy-shared-" + label, directory / "build.json",
                    ("platform_components", module, "fd_link_abi", "platform_commands"), value)
    if cli:
        for label, value in (("called", True), ("false-type", 0)):
            add("budget-object-assembler-" + label, root / "budget_object.json", ("assembler_invoked",), value)
        producer_path = directory / "native-producer/producer-receipt.json"
        for label, field, value in (
            ("backend", "startup_object_backend", "gnu-as"),
            ("assembler", "runtime_startup_assembler", True),
            ("assembler-type", "runtime_startup_assembler", 0),
            ("old-schema", "schema", "codex.hia.native-source-producer.v4"),
            ("hidden-command", "startup_commands", [["as", "--64", "native_producer_budget.S"]]),
        ):
            add("producer-budget-object-" + label, producer_path, (field,), value)
        for field, value in (("schema", "codex.hia.native-source-producer.v2"),
                             ("startup_text_backend", "gnu-objcopy")):
            add("producer-" + field, producer_path, (field,), value)
    if cli:
        calls = root / "producer_entry_packing/calls/producer_entry_packing"
        for label, field, value in (
            ("role", "operation", "launcher_text"),
            ("kernel", "kernel", "launcher_text"),
            ("input-size-type", "input_image_bytes", True),
            ("capacity", "per_buffer_capacity", (1 << 20) + 1),
            ("window-limit", "maximum_window_bytes", 1 << 20),
            ("reset", "per_segment_limit_reset", True),
            ("process", "one_process_for_complete_operation", False),
            ("coverage", "ordered_coverage", False),
            ("final-offset", "final_offset", 0),
            ("window-count", "window_count", 0),
            ("wall", "budget_wall_seconds", 21),
            ("cpu", "budget_cpu_seconds", 11),
        ):
            add("packing-recipe-" + label, root / "producer_entry_packing.json", (field,), value)
        for label, fields, value in (
            ("descriptor", ("source_fd",), 2),
            ("seal", ("source_identity", "seals"), 7),
            ("source-size", ("source_bytes",), True),
            ("extra", ("unexpected",), True),
        ):
            add("packing-request-" + label, calls / "request.json", fields, value)
        for label, fields, value in (
            ("status", ("status",), "failed"),
            ("cpu-limit", ("limits", "0"), [11, 11]),
            ("cpu-total", ("cpu_user_seconds",), 11),
            ("wall", ("elapsed_ns",), 20_000_000_001),
            ("seal", ("source_identity", "seals"), 7),
            ("pid-type", ("pid",), True),
            ("window-offset", ("chunks", 0, "offset"), 1),
            ("window-count", ("chunks", 0, "written"), 0),
            ("window-pid", ("chunks", 0, "pid"), 0),
            ("window-abi", ("chunks", 0, "abi_status"), 1),
            ("window-frame", ("chunks", 0, "input_sha256"), "0" * 64),
            ("window-buffer", ("chunks", 0, "output_buffer_sha256"), "0" * 64),
            ("window-tail", ("chunks", 0, "output_guards_unchanged"), False),
            ("window-workspace", ("chunks", 0, "workspace_bytes"), 1),
            ("window-duration", ("chunks", 0, "native_elapsed_ns"), 20_000_000_001),
        ):
            add("packing-invocation-" + label, calls / "invocation.json", fields, value)
        for label, fields, value in (
            ("status", ("status",), "failed"),
            ("return", ("returncode",), 1),
            ("reset", ("per_segment_limit_reset",), True),
            ("cpu", ("budget_cpu_seconds",), 11),
            ("wall", ("elapsed_seconds",), 21),
            ("stdout-count", ("stdout_bytes",), 0),
            ("seal", ("source_identity", "seals"), 7),
            ("isolation", ("command", 1), "-B"),
        ):
            add("packing-driver-" + label, calls / "driver.json", fields, value)
        add("producer-packing-backend", directory / "native-producer/producer-receipt.json",
            ("entry_packing_backend",), "python-struct-pack")
        add("producer-old-native-schema", directory / "native-producer/producer-receipt.json",
            ("schema",), "codex.hia.native-source-producer.v3")
    paths = {directory / "build.json", *directory.glob("*.link")}
    for parent in ("native-elf-remainders", "native-elf-naming", "native-archive"):
        paths.update((directory / parent).rglob("*.json"))
    if cli:
        paths.update((directory / "native-producer" / name for name in
                      ("producer-receipt.json", "execution.elf")))
    profiles = [(operation, directory / (module + ".adapter.request.bin"), root / operation / "calls")
                for module, operation in fd_profiles]
    for operation, request, calls in profiles:
        paths.update((request, calls / (operation + ".input.bin")))
    if cli:
        paths.update((directory / "native-producer/budget.request.bin",
                      root / "budget_object/calls/budget_object.input.bin"))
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
        profiles.append(("budget_object", directory / "native-producer/budget.request.bin",
                         root / "budget_object/calls"))
    for operation, profile_request, profile_calls in profiles:
        try:
            invalid_profile = b"\x02" + bytes(15)
            profile_request.write_bytes(invalid_profile)
            (profile_calls / (operation + ".input.bin")).write_bytes(invalid_profile)
            digest = sha(profile_request)
            for path, fields in (
                (root / (operation + ".json"), ("input_object_sha256",)),
                (profile_calls / (operation + ".request.json"), ("source_sha256",)),
                (profile_calls / (operation + ".receipt.json"), ("input_sha256", "source_sha256")),
            ):
                data = json.loads(path.read_bytes())
                data.update({key: digest for key in fields})
                if path.name.endswith(".request.json"):
                    path.write_text(json.dumps(data, sort_keys=True) + "\n")
                else:
                    write(path, data)
            rebind_hashes(directory)
            check("rehashed-remainders-" + operation.replace("_", "-") + "-wrong-profile")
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
