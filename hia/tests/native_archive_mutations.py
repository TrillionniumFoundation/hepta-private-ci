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
    parent = directory / "native-archive"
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
            row["archive_recipe_sha256"] = backend["recipe_" + name + "_sha256"] = sha(path)
    write(parent / "backend.json", backend)
    build["native_archive_receipt_sha256"] = sha(parent / "backend.json")
    write(build_path, build)
    digest = sha(build_path)
    for name, row in build["modules"].items():
        if (directory / (name + ".link")).exists():
            write_link_receipt(directory, name, row, build, digest)
    if (directory / "fd_transfer.link").exists():
        write_fd_receipt(directory, build, digest)


def rejected_cases(directory, module, check):
    """The old reject gates must also reject fully rehashed false native evidence."""
    parent = directory / "native-archive"
    cases = [
        ("backend-status", parent / "backend.json", ("status",), "failed"),
        ("backend-cpu", parent / "backend.json", ("budget_cpu_seconds",), 11),
        ("backend-workspace", parent / "backend.json", ("budget_workspace_bytes",), 1),
        ("backend-runtime-ar", parent / "backend.json", ("runtime_ar",), True),
        ("backend-hidden-python", parent / "backend.json", ("runtime_python",), False),
        ("kernel-compile-mode", parent / "kernel.json", ("compile_mode",), "seed-only"),
        ("kernel-format", parent / "kernel.json", ("image_format",), "linked-selfhost"),
        ("kernel-ld", parent / "kernel.json", ("ld_invoked",), True),
        ("kernel-ld-type", parent / "kernel.json", ("ld_invoked",), 0),
        ("kernel-custody", parent / "kernel.json", ("image_custody",), "GNU ld"),
        ("request-linked-image", parent / "calls" / (module + ".request.json"), ("format",), "linked-selfhost"),
        ("request-old-image-path", parent / "calls" / (module + ".request.json"), ("image",), "/old/native-archive/kernel.so"),
        ("kernel-compilation-status", parent / "kernel-compilation.json", ("status",), "failed"),
        ("recipe-ar-fallback", parent / (module + ".json"), ("ar_invoked",), True),
        ("recipe-short-capacity", parent / (module + ".json"), ("output_capacity",), 0),
        ("recipe-abi-status", parent / (module + ".json"), ("abi_status",), 1),
        ("request-capacity", parent / "calls" / (module + ".request.json"), ("capacity",), 0),
        ("request-workspace", parent / "calls" / (module + ".request.json"), ("workspace_size",), 1),
        ("request-format", parent / "calls" / (module + ".request.json"), ("format",), "seed-shared"),
        ("request-source", parent / "calls" / (module + ".request.json"), ("source_sha256",), "0" * 64),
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
            check("rehashed-archive-" + label)
        finally:
            for original, raw in originals.items():
                original.write_bytes(raw)
