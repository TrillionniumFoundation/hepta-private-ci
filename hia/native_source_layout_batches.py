"""Admission of every actual HIA layout invocation in a complete source batch.

This checks captured metadata and byte transport. It does not emit package
headers and does not replace the original single-package HIA error contract.
"""
from pathlib import Path
import struct

from native_source_batches import batch_directory, decode, exact, require, sha
from native_source_layout_backend import MODE
from native_source_producer import unpack
from native_source_transport_admission import FILES as TRANSPORT_FILES, admit_transport

SCHEMA = "codex.hia.native-source-layout-emission-batches.v1"
BACKEND_SCHEMA = "codex.hia.native-source-layout-backend-batches.v1"
GROUP_FILES = ("package.json", "layout.bin", "calls/package.input.bin", "calls/package.output.bin",
               "calls/package.request.json", "calls/package.receipt.json",
               *("transport/" + name for name in TRANSPORT_FILES))
COMMON_FILES = ("backend.json", "selection.json", "observer.py", "observer-driver.py", "kernel.json",
                "bootstrap-kernel.o", "bootstrap-kernel.input.bin", "kernel.image.bin",
                "bootstrap-compilation.json", "batch.json", "batch-compilation.json", "package.json",
                "transport-execute.py", "transport-child.py")


def evidence_paths(count):
    require(type(count) is int and count >= 2, "source layout evidence batch count differs")
    return [*[Path(name) for name in COMMON_FILES],
            *[Path("packages") / f"{index:06d}" / name for index in range(count) for name in GROUP_FILES]]


def admit_packages(selected, producer_directory, producer, leaves, source_root):
    selected, producer_directory, source_root = Path(selected), Path(producer_directory), Path(source_root)
    inputs = {}

    def bind(path, expected):
        require(path.is_file() and not path.is_symlink(), "missing or linked native layout evidence")
        raw = path.read_bytes()
        require(sha(raw) == expected, "native layout captured bytes differ: " + str(path))
        inputs[path] = expected
        return raw

    def document(path, expected):
        return decode(bind(path, expected))

    selection_raw = (source_root / "native_source_layout.selection.json").read_bytes()
    selection = decode(selection_raw)
    bind(source_root / "native_source_layout.selection.json", sha(selection_raw))
    require(bind(selected / "selection.json", sha(selection_raw)) == selection_raw and
            selection["compiler_sha256"] == producer["compiler_sha256"] and
            selection["kernel_image_sha256"] == producer["source_layout_image_sha256"],
            "native layout batch canonical selection differs")
    image = bind(selected / "kernel.image.bin", selection["kernel_image_sha256"])
    for key, name in (("observer_sha256", "observer.py"), ("observer_driver_sha256", "observer-driver.py")):
        bind(selected / name, selection[key])
    kernel = document(selected / "kernel.json", producer["source_layout_kernel_receipt_sha256"])
    require(kernel["image_sha256"] == sha(image) and kernel["compiler_sha256"] == producer["compiler_sha256"],
            "native layout batch kernel identity differs")
    aggregate = document(selected / "package.json", producer["source_layout_recipe_sha256"])
    fixed = {"schema": SCHEMA, "status": "built", "backend": MODE,
             "kernel_receipt_sha256": producer["source_layout_kernel_receipt_sha256"],
             "image_sha256": sha(image), "members": producer["module_order"],
             "member_count": producer["module_count"], "package_count": producer["batch_count"],
             "sources": producer["sources"], "source_unchanged": True, "legacy_package_called": False}
    require(all(exact(aggregate.get(key), value) for key, value in fixed.items()) and
            len(leaves) == producer["batch_count"] and
            set(aggregate) == {*fixed, *{f"package_{i:06d}_recipe_sha256" for i in range(len(leaves))}},
            "native layout aggregate is incomplete or differs from its source children")
    observed = []
    for index, leaf in enumerate(leaves):
        directory = selected / "packages" / f"{index:06d}"
        recipe_hash = aggregate[f"package_{index:06d}_recipe_sha256"]
        require(recipe_hash == leaf["source_layout_recipe_sha256"],
                "native source child consumed another layout recipe")
        recipe = document(directory / "package.json", recipe_hash)
        wire = bind(producer_directory / batch_directory(index) / "sources.hiapack", leaf["source_package_sha256"])
        members = unpack(wire)
        require(1 <= len(members) <= 128 and all(name.endswith(".hepta") for name in members),
                "native layout child request exceeds original source count")
        sources = {name[:-6]: raw for name, raw in members.items()}
        names = list(sources)
        observed.extend(names)
        fixed = {"schema": "codex.hia.native-source-layout-emission.v1", "status": "built",
                 "backend": MODE, "kernel_receipt_sha256": producer["source_layout_kernel_receipt_sha256"],
                 "image_sha256": sha(image), "members": names, "member_count": len(names),
                 "sources": {name: sha(raw) for name, raw in sources.items()},
                 "source_package_sha256": sha(wire), "source_package_bytes": len(wire),
                 "legacy_package_called": False, "source_unchanged": True, "abi_status": 0,
                 "workspace_bytes": 0, "output_capacity": 32 + 192 * len(names),
                 "layout_bytes": 32 + 192 * len(names), "metadata_bytes": 32 + 160 * len(names)}
        require(all(exact(recipe.get(key), value) for key, value in fixed.items()),
                "native layout package recipe or original bounds differ")
        metadata = bind(directory / "calls/package.input.bin", recipe["metadata_sha256"])
        expected = bytearray(struct.pack("<QQQQ", 1, len(sources), 0, 0))
        for name, raw in sources.items():
            label = name.encode("ascii")
            expected += struct.pack("<QQQQ", 1, 1, len(label), len(raw)) + label.ljust(128, b"\0")
        require(metadata == bytes(expected), "native layout package metadata differs from its source bytes")
        layout = bind(directory / "layout.bin", recipe["layout_sha256"])
        require(bind(directory / "calls/package.output.bin", recipe["layout_sha256"]) == layout and
                len(layout) == recipe["layout_bytes"] and layout[:24] == wire[:24] and
                struct.unpack_from("<Q", layout, 24)[0] == len(wire),
                "native layout package output or extent differs")
        covered = 24
        for position, (name, raw) in enumerate(sources.items()):
            row = layout[32 + position * 192:32 + (position + 1) * 192]
            at, start, size, label_bytes = struct.unpack_from("<QQQQ", row)
            label = (name + ".hepta").encode("ascii")
            require(at == covered and start == at + 24 + len(label) and size == len(raw) and
                    label_bytes == len(label) and row[32:56 + len(label)] == wire[at:start] and
                    row[56:56 + len(label)] == label and row[56 + len(label):] == bytes(136 - len(label)) and
                    wire[start:start + size] == raw, "native layout package ordered coverage differs")
            covered = start + size
        require(covered == len(wire), "native layout package coverage is incomplete")
        request = document(directory / "calls/package.request.json", recipe["request_sha256"])
        expected = {"capacity": len(layout), "format": "flat-x86-64", "image_sha256": sha(image),
                    "source_sha256": sha(metadata), "workspace_fill": 0, "workspace_size": 0}
        require(set(request) == {*expected, "image", "source", "output"} and
                all(exact(request.get(key), value) for key, value in expected.items()),
                "native layout original request or capacity differs")
        suffix = f"native-source-layout/packages/{index:06d}/calls/"
        for key, tail in (("image", "native-source-layout/kernel.image.bin"),
                          ("source", suffix + "package.input.bin"),
                          ("output", suffix + "package.output.bin")):
            path = Path(request[key])
            require(path.is_absolute() and ".." not in path.parts and path.as_posix().endswith("/" + tail),
                    "native layout original request path differs")
        invocation = document(directory / "calls/package.receipt.json", recipe["invocation_sha256"])
        expected = {"status": "returned", "abi_status": 0, "source_unchanged": True,
                    "core_u32": len(layout), "result_u64": len(layout), "input_sha256": sha(metadata),
                    "source_sha256": sha(metadata), "input_bytes": len(metadata), "output_sha256": sha(layout),
                    "image_sha256": sha(image), "artifact_sha256": sha(image), "format": "flat-x86-64",
                    "runner_sha256": selection["observer_sha256"], "forbidden_compiler_modules_loaded": [],
                    "return_encoding": "zero-extended-u32", "limits": {
                        "address_bytes": 256 << 20, "core_dumpable": False, "cpu_seconds": 10,
                        "output_capacity": len(layout), "stack_bytes": 8 << 20, "workspace_bytes": 0}}
        require(all(exact(invocation.get(key), value) for key, value in expected.items()),
                "native layout original invocation status, custody or budget differs")
        inputs.update(admit_transport(selected, directory, selection, recipe, wire, source_root))
    require(observed == producer["module_order"] and len(set(observed)) == len(observed),
            "native layout packages omit, duplicate or reorder complete sources")
    return inputs
