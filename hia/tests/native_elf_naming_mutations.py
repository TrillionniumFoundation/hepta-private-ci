"""Controlled damaged receipts for the actual Python and Rust admission gates."""
import hashlib
import json

from build import write_link_receipt
from fd_build import write_receipt as write_fd_receipt


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def rebind_hashes(directory):
    """Rehash dependency edges while preserving the intentionally false assertions."""
    parent = directory / "native-elf-naming"
    build_path = directory / "build.json"
    build = json.loads(build_path.read_bytes())
    backend = json.loads((parent / "backend.json").read_bytes())
    kernel = json.loads((parent / "kernel.json").read_bytes())
    kernel["compilation_sha256"] = sha(parent / "kernel-compilation.json")
    write(parent / "kernel.json", kernel)
    backend["kernel_receipt_sha256"] = sha(parent / "kernel.json")
    for group in ("modules", "platform_components"):
        for name, row in build.get(group, {}).items():
            path = parent / (name + ".json")
            recipe = json.loads(path.read_bytes())
            recipe["kernel_receipt_sha256"] = backend["kernel_receipt_sha256"]
            recipe["invocation_sha256"] = sha(parent / "calls" / (name + ".receipt.json"))
            recipe["request_sha256"] = sha(parent / "calls" / (name + ".request.json"))
            write(path, recipe)
            row["naming_recipe_sha256"] = backend["recipe_" + name + "_sha256"] = sha(path)
    write(parent / "backend.json", backend)
    build["native_elf_naming_receipt_sha256"] = sha(parent / "backend.json")
    write(build_path, build)
    digest = sha(build_path)
    for name, row in build["modules"].items():
        if (directory / (name + ".link")).exists():
            write_link_receipt(directory, name, row, build, digest)
    if (directory / "fd_transfer.link").exists():
        write_fd_receipt(directory, build, digest)


def rejected_cases(directory, module, check):
    """The old reject gates must also reject fully rehashed false native evidence."""
    parent = directory / "native-elf-naming"
    cases = [
        ("backend-status", parent / "backend.json", ("status",), "failed"),
        ("backend-cpu", parent / "backend.json", ("budget_cpu_seconds",), 11),
        ("backend-address", parent / "backend.json", ("budget_address_bytes",), 512 << 20),
        ("backend-stack", parent / "backend.json", ("budget_stack_bytes",), 16 << 20),
        ("backend-files", parent / "backend.json", ("budget_file_bytes",), 32 << 20),
        ("backend-descriptors", parent / "backend.json", ("budget_descriptors",), 64),
        ("backend-core", parent / "backend.json", ("budget_core_bytes",), 1),
        ("backend-wall", parent / "backend.json", ("budget_wall_seconds",), 21),
        ("backend-input", parent / "backend.json", ("budget_maximum_input_bytes",), (1 << 20) + 1),
        ("backend-output", parent / "backend.json", ("budget_maximum_output_capacity",), (1 << 20) + 1),
        ("backend-workspace", parent / "backend.json", ("budget_workspace_bytes",), 1),
        ("backend-inventory", parent / "backend.json", ("modules",), [module]),
        ("backend-count", parent / "backend.json", ("module_count",), 0),
        ("backend-runtime-objcopy", parent / "backend.json", ("runtime_objcopy",), True),
        ("backend-hidden-python", parent / "backend.json", ("runtime_python",), False),
        ("kernel-compile-mode", parent / "kernel.json", ("compile_mode",), "seed-only"),
        ("kernel-format", parent / "kernel.json", ("image_format",), "linked-selfhost"),
        ("kernel-ld", parent / "kernel.json", ("ld_invoked",), True),
        ("kernel-ld-type", parent / "kernel.json", ("ld_invoked",), 0),
        ("kernel-custody", parent / "kernel.json", ("image_custody",), "GNU ld"),
        ("request-linked-image", parent / "calls" / (module + ".request.json"), ("format",), "linked-selfhost"),
        ("request-old-image-path", parent / "calls" / (module + ".request.json"), ("image",), "/old/native-elf-naming/kernel.so"),
        ("kernel-compilation-status", parent / "kernel-compilation.json", ("status",), "failed"),
        ("recipe-objcopy-fallback", parent / (module + ".json"), ("objcopy_invoked",), True),
        ("recipe-symbol", parent / (module + ".json"), ("symbol",), "codex_hia_wrong"),
        ("recipe-profile", parent / (module + ".json"), ("entry_profile",), "seed-only"),
        ("recipe-normalization-type", parent / (module + ".json"), ("removed_empty_relocation",), 0),
        ("recipe-short-capacity", parent / (module + ".json"), ("output_capacity",), 0),
        ("recipe-abi-status", parent / (module + ".json"), ("abi_status",), 1),
        ("recipe-input-size", parent / (module + ".json"), ("input_object_bytes",), 0),
        ("recipe-output-size", parent / (module + ".json"), ("output_bytes",), 0),
        ("request-capacity", parent / "calls" / (module + ".request.json"), ("capacity",), 0),
        ("request-workspace", parent / "calls" / (module + ".request.json"), ("workspace_size",), 1),
        ("request-format", parent / "calls" / (module + ".request.json"), ("format",), "seed-shared"),
        ("request-source", parent / "calls" / (module + ".request.json"), ("source_sha256",), "0" * 64),
        ("request-image", parent / "calls" / (module + ".request.json"), ("image_sha256",), "0" * 64),
        ("request-path", parent / "calls" / (module + ".request.json"), ("source",), "/wrong/input.bin"),
        ("request-extra", parent / "calls" / (module + ".request.json"), ("unexpected",), True),
        ("invocation-core-type", parent / "calls" / (module + ".receipt.json"), ("limits", "core_dumpable"), 0),
        ("invocation-cpu", parent / "calls" / (module + ".receipt.json"), ("limits", "cpu_seconds"), 11),
        ("invocation-workspace", parent / "calls" / (module + ".receipt.json"), ("limits", "workspace_bytes"), 1),
        ("invocation-changed-source", parent / "calls" / (module + ".receipt.json"), ("source_unchanged",), False),
        ("invocation-status", parent / "calls" / (module + ".receipt.json"), ("abi_status",), 1),
        ("invocation-boolean-result", parent / "calls" / (module + ".receipt.json"), ("result_u64",), True),
    ]
    paths = [directory / "build.json", *directory.glob("*.link"), *parent.glob("*.json"),
             *parent.glob("calls/*.json")]
    originals = {path: path.read_bytes() for path in paths}
    for label, path, fields, value in cases:
        try:
            data = json.loads(path.read_bytes())
            selected = data
            for key in fields[:-1]:
                selected = selected[key]
            selected[fields[-1]] = value
            if path.name.endswith(".request.json"):
                path.write_text(json.dumps(data, sort_keys=True) + "\n")
            else:
                write(path, data)
            rebind_hashes(directory)
            check("rehashed-naming-" + label)
        finally:
            for original, raw in originals.items():
                original.write_bytes(raw)
    from native_elf_remainders_mutations import rejected_cases as remainder_cases
    remainder_cases(directory, check)
