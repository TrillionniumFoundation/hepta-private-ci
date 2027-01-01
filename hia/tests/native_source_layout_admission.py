"""Check actual source layout evidence against the unchanged package oracle."""
import hashlib
import json
from pathlib import Path
import struct

from native_source_layout_backend import AUXILIARY, INPUTS, LIMITS, MODE
from native_source_producer import package, unpack
from native_source_transport_admission import FILES as TRANSPORT_FILES, admit_transport

FILES = ("backend.json", "selection.json", "observer.py", "observer-driver.py", "kernel.json",
         "bootstrap-kernel.o", "bootstrap-kernel.input.bin", "kernel.image.bin", "bootstrap-compilation.json",
         "batch.json", "batch-compilation.json", "package.json", "layout.bin", "calls/package.input.bin",
         "calls/package.output.bin", "calls/package.request.json", "calls/package.receipt.json",
         "transport-execute.py", "transport-child.py",
         *("transport/" + name for name in TRANSPORT_FILES))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def admit(directory, build, producer, source_root):
    directory, source_root = Path(directory), Path(source_root)
    selected, inputs = directory / "native-source-layout", {}

    def bind(path, expected):
        raw = path.read_bytes()
        require(sha(raw) == expected, "source layout captured bytes differ: " + str(path))
        inputs[path] = expected
        return raw

    def document(path, expected):
        return json.loads(bind(path, expected))

    backend = document(selected / "backend.json", build["native_source_layout_receipt_sha256"])
    import native_source_batches as batches
    complete = producer.get("schema") == batches.NATIVE_SCHEMA
    fixed = {"schema": ("codex.hia.native-source-layout-backend-batches.v1" if complete else
                        "codex.hia.native-source-layout-backend.v1"), "status": "built",
             "backend": MODE, "revision": build["toolchain"]["revision"],
             "compiler_sha256": build["compiler_sha256"], "inputs_unchanged": True,
             "runtime_python": True, "legacy_package_called": False, "whole_native_delivery_qualified": False}
    fixed.update({"budget_" + key: value for key, value in LIMITS.items()})
    require(all(type(backend.get(k)) is type(v) and backend[k] == v for k, v in fixed.items()),
            "source layout backend scope or original budgets differ")
    for key, name in INPUTS.items():
        bind(source_root / name, backend[key])
    selection = document(selected / "selection.json", backend["layout_selection_sha256"])
    require(selection["source_sha256"] == backend["layout_source_sha256"] and
            selection["contract_sha256"] == backend["layout_contract_sha256"] and
            selection["compiler_sha256"] == build["compiler_sha256"] and
            selection["image_format"] == "flat-x86-64" and selection["backend"] == MODE,
            "source layout canonical selection differs")
    for key, name in (("observer_sha256", "observer.py"), ("observer_driver_sha256", "observer-driver.py")):
        require(backend[key] == selection[key], "source layout selected observer differs")
        bind(selected / name, selection[key])
    kernel = document(selected / "kernel.json", backend["kernel_receipt_sha256"])
    obj = bind(selected / "bootstrap-kernel.o", selection["kernel_object_sha256"])
    require(bind(directory / (AUXILIARY + ".o"), selection["kernel_object_sha256"]) == obj,
            "source layout bootstrap and batch objects differ")
    image = bind(selected / "kernel.image.bin", selection["kernel_image_sha256"])
    from build import text_section
    require(image == text_section(obj) and kernel["image_sha256"] == sha(image) and
            kernel["object_sha256"] == sha(obj), "source layout unchanged object text differs")
    source = (source_root / INPUTS["layout_source_sha256"]).read_bytes()
    header, body = source.split(b"\n", 1)
    prepared = header.rsplit(b" ", 1)[0] + b" selfhost_elf\n" + body
    require(kernel["prepared_source_sha256"] == sha(prepared), "source layout prepared source differs")
    for path in (selected / "bootstrap-kernel.input.bin", directory / (AUXILIARY + ".input.bin")):
        require(bind(path, sha(prepared)) == prepared, "source layout prepared bytes differ")
    document(selected / "bootstrap-compilation.json", kernel["compilation_sha256"])
    batch = document(selected / "batch.json", backend["batch_receipt_sha256"])
    require(batch["bootstrap_object_equal"] is True and batch["object_sha256"] == sha(obj) and
            batch["native_producer_receipt_sha256"] == build["native_producer_receipt_sha256"],
            "source layout actual native batch receipt differs")
    document(selected / "batch-compilation.json", batch["compilation_sha256"])
    if complete:
        from native_source_layout_batches import admit_packages
        require(backend["package_recipe_sha256"] == build["native_source_layout_recipe_sha256"] ==
                producer["source_layout_recipe_sha256"] and
                backend["member_count"] == producer["module_count"] and
                backend["package_count"] == producer["batch_count"],
                "native layout complete batch binding differs")
        leaves = [document(directory / "native-producer" / batches.batch_directory(index) / "producer-receipt.json",
                           producer[batches.batch_key(index)]) for index in range(producer["batch_count"])]
        inputs.update(admit_packages(selected, directory / "native-producer", producer, leaves, source_root))
        for index, leaf in enumerate(leaves):
            wire = bind(directory / "native-producer" / batches.batch_directory(index) / "sources.hiapack",
                        leaf["source_package_sha256"])
            sources = {name[:-6]: raw for name, raw in unpack(wire).items()}
            require(package(sources) == wire, "native batch differs from the original package oracle")
        return inputs
    recipe = document(selected / "package.json", backend["package_recipe_sha256"])
    require(backend["package_recipe_sha256"] == build["native_source_layout_recipe_sha256"] ==
            producer["source_layout_recipe_sha256"] and recipe["legacy_package_called"] is False and
            recipe["kernel_receipt_sha256"] == backend["kernel_receipt_sha256"] ==
            producer["source_layout_kernel_receipt_sha256"] and
            recipe["image_sha256"] == producer["source_layout_image_sha256"] == selection["kernel_image_sha256"],
            "source layout native package provenance differs")
    wire = bind(directory / "native-producer/sources.hiapack", producer["source_package_sha256"])
    members = unpack(wire)
    sources = {name[:-6]: raw for name, raw in members.items()}
    require(all(name.endswith(".hepta") for name in members) and AUXILIARY in sources and
            list(sources) == recipe["members"] and len(sources) == recipe["member_count"] == backend["member_count"],
            "source layout complete ordered inventory differs")
    # This call belongs only to the independent qualification oracle.
    require(package(sources) == wire, "native source package differs from unchanged oracle")
    require(recipe["sources"] == {name: sha(raw) for name, raw in sources.items()},
            "native source package captured sources differ")
    metadata = bind(selected / "calls/package.input.bin", recipe["metadata_sha256"])
    expected = bytearray(struct.pack("<QQQQ", 1, len(sources), 0, 0))
    for name, raw in sources.items():
        encoded = name.encode("ascii")
        expected += struct.pack("<QQQQ", 1, 1, len(encoded), len(raw)) + encoded.ljust(128, b"\0")
    require(metadata == bytes(expected), "source layout metadata differs from actual source package")
    layout = bind(selected / "layout.bin", recipe["layout_sha256"])
    require(bind(selected / "calls/package.output.bin", recipe["layout_sha256"]) == layout,
            "source layout observer output differs")
    require(layout[:24] == wire[:24] and struct.unpack_from("<Q", layout, 24)[0] == len(wire) and
            len(layout) == 32 + 192 * len(sources), "source layout header or extent differs")
    covered = 24
    for i, (name, raw) in enumerate(sources.items()):
        row = layout[32 + i * 192:32 + (i + 1) * 192]
        at, start, size, label_bytes = struct.unpack_from("<QQQQ", row)
        label = (name + ".hepta").encode("ascii")
        require(at == covered and start == at + 24 + len(label) and size == len(raw) and
                label_bytes == len(label) and row[32:56 + len(label)] == wire[at:start] and
                row[56:56 + len(label)] == label and row[56 + len(label):] == bytes(136 - len(label)) and
                wire[start:start + size] == raw, "source layout member coverage differs")
        covered = start + size
    require(covered == len(wire) and recipe["source_package_sha256"] == backend["source_package_sha256"] == sha(wire),
            "source layout complete package identity differs")
    invocation = document(selected / "calls/package.receipt.json", recipe["invocation_sha256"])
    request = document(selected / "calls/package.request.json", recipe["request_sha256"])
    request_fields = {"capacity": len(layout), "format": "flat-x86-64", "image_sha256": sha(image),
                      "source_sha256": sha(metadata), "workspace_fill": 0, "workspace_size": 0}
    require(set(request) == {*request_fields, "image", "source", "output"} and
            all(type(request.get(k)) is type(v) and request[k] == v for k, v in request_fields.items()),
            "source layout original request or capacity differs")
    for key, suffix in (("image", "native-source-layout/kernel.image.bin"),
                        ("source", "native-source-layout/calls/package.input.bin"),
                        ("output", "native-source-layout/calls/package.output.bin")):
        path = Path(request[key])
        require(path.is_absolute() and ".." not in path.parts and path.as_posix().endswith("/" + suffix),
                "source layout original request path differs")
    limits = {"address_bytes": 256 << 20, "core_dumpable": False, "cpu_seconds": 10,
              "output_capacity": len(layout), "stack_bytes": 8 << 20, "workspace_bytes": 0}
    observed_limits = invocation.get("limits", {})
    require(set(observed_limits) == set(limits) and
            all(type(observed_limits.get(k)) is type(v) and observed_limits[k] == v for k, v in limits.items()),
            "source layout original observer limits differ")
    expected = {"status": "returned", "abi_status": 0, "source_unchanged": True,
                "core_u32": len(layout), "result_u64": len(layout), "input_sha256": sha(metadata),
                "source_sha256": sha(metadata), "input_bytes": len(metadata), "output_sha256": sha(layout),
                "image_sha256": sha(image), "artifact_sha256": sha(image), "format": "flat-x86-64",
                "runner_sha256": selection["observer_sha256"], "forbidden_compiler_modules_loaded": [],
                "return_encoding": "zero-extended-u32"}
    require(all(type(invocation.get(k)) is type(v) and invocation[k] == v for k, v in expected.items()),
            "source layout original observer result differs")
    inputs.update(admit_transport(selected, selected, selection, recipe, wire, source_root))
    return inputs


def fixture_inputs(artifacts, source, native):
    artifacts, source, native = Path(artifacts), Path(source), Path(native)
    hia = Path(__file__).resolve().parents[1]
    paths = {source / name: (hia / name).read_bytes() for name in INPUTS.values()}
    import native_source_batches as batches
    producer = json.loads((artifacts / "native-producer/producer-receipt.json").read_bytes())
    complete = producer.get("schema") == batches.NATIVE_SCHEMA
    if complete:
        from native_source_layout_batches import evidence_paths
        files = evidence_paths(producer["batch_count"])
    else:
        files = FILES
    paths.update({native / "native-source-layout" / name: (artifacts / "native-source-layout" / name).read_bytes()
                  for name in files})
    for suffix in (".o", ".input.bin"):
        paths[native / (AUXILIARY + suffix)] = (artifacts / (AUXILIARY + suffix)).read_bytes()
    packages = ([artifacts / "native-producer" / batches.batch_directory(index) / "sources.hiapack"
                 for index in range(producer["batch_count"])] if complete else
                [artifacts / "native-producer/sources.hiapack"])
    members = [(name, raw) for path in packages for name, raw in unpack(path.read_bytes()).items()]
    for name, raw in members:
        require(name.endswith(".hepta"), "source layout fixture requires prepared HIA members")
        prepared = name.removesuffix(".hepta") + ".input.bin"
        source_bytes = (artifacts / prepared).read_bytes()
        require(source_bytes == raw, "source layout fixture member differs from the actual package")
        paths[native / prepared] = source_bytes
    return paths
