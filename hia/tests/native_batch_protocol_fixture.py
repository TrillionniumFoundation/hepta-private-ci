"""Labelled non-executed wire fixtures; never native qualification evidence."""
import json
from pathlib import Path
import shutil
import struct

import native_source_batches as B
import native_source_producer as P
import native_source_startup as S
from native_source_layout_backend import NativeSourceLayout
from test_native_source_batches import Batching, encoded
from test_native_source_layout_abi import expected_plan


def fixture(owner):
    f = Batching(methodName="runTest")
    f.setUp()
    owner.addCleanup(f.doCleanups)
    for name in ("native_archive_kernel", "native_elf_naming_kernel", "native_elf_shared_kernel",
                 "native_source_layout_kernel"):
        raw = f"hia-asm.v1 hepta.hia.program.v9 {name}\nlabelled protocol fixture\n".encode()
        path = f.source / B.source_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        f.sources[name] = raw.split(b"\n", 1)[0].rsplit(b" ", 1)[0] + b" selfhost_elf\n" + raw.split(b"\n", 1)[1]
    f.groups = B.partition(f.sources)
    shutil.rmtree(f.selected / "batches")
    image = bytearray(192)
    struct.pack_into("<16sHHIQQQIHHHHHH", image, 0,
        b"\x7fELF\x02\x01\x01\0" + bytes(8), 2, 62, 1, 0x4000B0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    struct.pack_into("<IIQQQQQQ", image, 64, 1, 5, 0, 0x400000, 0x400000, len(image), len(image), 4096)
    struct.pack_into("<IIQQQQQQ", image, 120, 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    f.common["producer.elf"] = bytes(image)
    manifest = json.loads(f.common["manifest.json"])
    manifest["executable_sha256"] = B.sha(image)
    f.common["manifest.json"] = encoded(manifest)
    config = json.loads(f.common["selection.json"])
    for role, file in (("producer", "producer.elf"), ("manifest", "manifest.json")):
        config[role]["sha256"] = B.sha(f.common[file])
    f.common["selection.json"] = encoded(config)
    for file, raw in f.common.items():
        (f.selected / file).write_bytes(raw)
    f.fixed.update({key: B.sha(f.common[file]) for key, file in B.COMMON.items()})
    stub = b"x" * 236 + bytes(8)
    execution = bytearray(image + stub)
    struct.pack_into("<Q", execution, 24, 0x400000 + len(image))
    struct.pack_into("<QQ", execution, 96, len(execution), len(execution))
    struct.pack_into("<Q", execution, len(execution) - 8, 0x4000B0)
    values = {"execution.elf": bytes(execution), "budget.o": b"labelled".ljust(960, b"\0"),
              "budget.bin": stub, "budget.request.bin": b"\x01" + bytes(15)}
    for file, raw in values.items():
        (f.selected / file).write_bytes(raw)
    startup = {"schema": S.SCHEMA, "status": "built", **S.FIXED,
        "compiler_sha256": f.compiler_sha, "budget_profile": P.budget.PROFILE,
        "limits": dict(P.budget.LIMITS), "runtime_python": True, "whole_native_delivery_qualified": False,
        **{"budget_" + key: value for key, value in P.budget.LIMITS.items()},
        **{key: f.fixed[key] for key in [*B.COMMON, *P.SOURCES]},
        **{key: B.sha(values[file]) for key, file in S.FILES.items()},
        **{key: B.sha(("labelled unexecuted " + operation).encode()) for key, operation in S.RECIPES.items()}}
    raw = encoded(startup)
    (f.selected / "shared-startup.json").write_bytes(raw)
    shared = {**S.FIXED, **{key: startup[key] for key in [*S.FILES, *S.RECIPES]},
              "shared_startup_receipt_sha256": B.sha(raw)}
    layout = NativeSourceLayout.__new__(NativeSourceLayout)
    layout.directory = f.root / "native-source-layout"
    layout.directory.mkdir()
    layout.package_called, layout.complete_order, layout.package_groups = False, None, []
    layout.recipe, layout.batch = None, None
    layout.image = layout.directory / "kernel.image.bin"
    layout.image.write_bytes(b"labelled unexecuted layout image")
    layout.config = {"compiler_sha256": f.compiler_sha,
        "kernel_image_sha256": B.sha(layout.image.read_bytes()),
        "observer_sha256": B.sha(b"labelled observer"), "observer_driver_sha256": B.sha(b"labelled driver")}
    raw = encoded(layout.config)
    (f.source / "native_source_layout.selection.json").write_bytes(raw)
    (layout.directory / "selection.json").write_bytes(raw)
    for name, content in (("observer.py", b"labelled observer"), ("observer-driver.py", b"labelled driver")):
        (layout.directory / name).write_bytes(content)
    kernel = encoded({"compiler_sha256": f.compiler_sha, "image_sha256": layout.config["kernel_image_sha256"]})
    (layout.directory / "kernel.json").write_bytes(kernel)
    layout.kernel_sha256, layout.inputs = B.sha(kernel), {layout.image: layout.image.read_bytes()}
    f.native_calls_fixture = []

    def invoke(directory, label, image, metadata, *, image_format, capacity, workspace_size):
        group = f.groups[len(f.native_calls_fixture)]
        f.native_calls_fixture.append(list(group))
        output = bytes(expected_plan(P.package(group)))
        owner.assertEqual(len(output), capacity)
        result = {"status": "returned", "abi_status": 0, "return_encoding": "zero-extended-u32",
            "source_unchanged": True, "forbidden_compiler_modules_loaded": [],
            "input_sha256": B.sha(metadata), "source_sha256": B.sha(metadata), "input_bytes": len(metadata),
            "artifact_sha256": layout.config["kernel_image_sha256"], "image_sha256": layout.config["kernel_image_sha256"],
            "runner_sha256": layout.config["observer_sha256"], "format": image_format,
            "core_u32": len(output), "result_u64": len(output), "output_sha256": B.sha(output),
            "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "core_dumpable": False,
                "stack_bytes": 8 << 20, "output_capacity": capacity, "workspace_bytes": workspace_size}}
        request = {"capacity": capacity, "format": image_format, "image": str(image),
            "image_sha256": B.sha(image.read_bytes()), "source": str(directory / "package.input.bin"),
            "source_sha256": B.sha(metadata), "output": str(directory / "package.output.bin"),
            "workspace_fill": 0, "workspace_size": workspace_size}
        for name, raw in (("input.bin", metadata), ("output.bin", output),
                          ("receipt.json", encoded(result)), ("request.json", encoded(request))):
            (directory / (label + "." + name)).write_bytes(raw)
        return result, output

    layout.invoke = invoke
    from native_source_transport_fixture import attach
    attach(owner, f, layout, P.package, encoded)
    layout.begin_batches(list(f.sources))
    f.leaves = []
    f.receipt.update(schema=B.NATIVE_SCHEMA, **shared, module_count=len(f.sources), module_order=list(f.sources),
        sources={name: B.sha(raw) for name, raw in f.sources.items()}, objects={})
    f.receipt.update({key: f.fixed[key] for key in B.COMMON})
    for index, group in enumerate(f.groups):
        base = f.selected / B.batch_directory(index)
        leaf = f.write_leaf(base, group)
        for file in [*S.FILES.values(), "shared-startup.json"]:
            (base / file).write_bytes((f.selected / file).read_bytes())
        owner.assertEqual(layout.package_batch(group, index), (base / "sources.hiapack").read_bytes())
        leaf.update(schema="codex.hia.native-source-producer.v6", **shared,
            source_package_framing="native-hia-source-package-layout-v1", legacy_package_called=False,
            source_layout_recipe_sha256=layout.recipe_sha256, source_layout_kernel_receipt_sha256=layout.kernel_sha256,
            source_layout_image_sha256=layout.config["kernel_image_sha256"])
        f.leaves.append(leaf)
        f.rehash_leaf(index, leaf)
        f.receipt["objects"].update(leaf["objects"])
    layout.complete_batches()
    f.receipt.update(source_package_framing="native-hia-source-package-layout-v1", legacy_package_called=False,
        source_layout_recipe_sha256=layout.recipe_sha256, source_layout_kernel_receipt_sha256=layout.kernel_sha256,
        source_layout_image_sha256=layout.config["kernel_image_sha256"])
    (f.selected / "producer-receipt.json").write_bytes(encoded(f.receipt))
    return f, layout
