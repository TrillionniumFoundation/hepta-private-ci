"""Explicit HIA layout and complete bounded native opaque source transport."""
import hashlib
import json
from pathlib import Path
import struct

MODE = "native-hia-source-package-layout-v1"
AUXILIARY = "native_source_layout_kernel"
IMAGE_FORMAT = "flat-x86-64"
INPUTS = {
    "layout_driver_sha256": "native_source_layout_backend.py",
    "layout_cargo_helper_sha256": "cargo_native_producer.rs",
    "layout_selection_sha256": "native_source_layout.selection.json",
    "layout_source_sha256": "experimental/native_source_package_layout/layout.hepta",
    "layout_contract_sha256": "experimental/native_source_package_layout/contract.json",
    "layout_transport_driver_sha256": "experimental/native_source_package_layout/transport_execute.py",
    "layout_transport_observer_sha256": "experimental/native_source_package_layout/transport_child.py",
    "layout_transport_admission_sha256": "native_source_transport_admission.py",
    "layout_transport_cargo_helper_sha256": "cargo_native_source_transport.rs",
}
ERRORS = {
    0xfffffff0: "requires 1..128 modules",
    0xfffffff1: "invalid module name",
    0xfffffff2: "source exceeds original 1 MiB bound",
    0xfffffff3: "package exceeds original 64 MiB bound",
}
LIMITS = {
    "cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
    "file_bytes": 16 << 20, "descriptors": 32, "core_bytes": 0,
    "core_dumpable": False, "wall_seconds": 20, "maximum_input_bytes": 1 << 20,
    "maximum_output_capacity": 1 << 20, "workspace_bytes": 0,
    "maximum_members": 128, "maximum_member_bytes": 1 << 20,
    "maximum_package_bytes": 64 << 20,
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rendered(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


class NativeSourceLayout:
    def __init__(self, root, selection, hepta, lock, assemble, object_source,
                 profile, invoke, text_section):
        self.root, self.hepta, self.lock = Path(root), Path(hepta), lock
        self.invoke, self.text_section = invoke, text_section
        self.inputs = {self.root / name: (self.root / name).read_bytes()
                       for name in INPUTS.values()}
        self.selection = Path(selection).resolve(strict=True)
        selected = self.selection.read_bytes()
        if selected != self.inputs[self.root / INPUTS["layout_selection_sha256"]]:
            raise ValueError("source layout requires the exact canonical explicit selection")
        self.inputs[self.selection] = selected
        self.config = json.loads(selected)
        fields = {"schema", "backend", "revision", "compiler_sha256", "source_sha256",
                  "contract_sha256", "kernel_object_sha256", "kernel_image_sha256",
                  "image_format", "observer_sha256", "observer_driver_sha256",
                  "transport_driver_sha256", "transport_observer_sha256"}
        if (set(self.config) != fields
                or self.config["schema"] != "codex.hia.native-source-layout-selection.v1"
                or self.config["backend"] != MODE or self.config["image_format"] != IMAGE_FORMAT
                or self.config["revision"] != lock["revision"]
                or self.config["compiler_sha256"] != lock["bootstrap_sha256"]
                or lock["target"] != "x86_64-unknown-linux-gnu"
                or AUXILIARY in [*lock["modules"], *lock.get("platform_components", [])]):
            raise ValueError("source layout selection, compiler, target or auxiliary differs")
        self.source = self.inputs[self.root / INPUTS["layout_source_sha256"]]
        if (sha(self.source) != self.config["source_sha256"]
                or sha(self.inputs[self.root / INPUTS["layout_contract_sha256"]])
                != self.config["contract_sha256"]):
            raise ValueError("source layout source or contract differs")
        self.observer = self.hepta / "tools/hia_selfhost_child.py"
        self.observer_driver = self.hepta / "tools/qualify_hia_selfhost.py"
        for field, path in (("observer_sha256", self.observer),
                            ("observer_driver_sha256", self.observer_driver)):
            raw = path.read_bytes()
            if sha(raw) != self.config[field]:
                raise ValueError("source layout requires the unchanged pinned observer")
            self.inputs[path] = raw
        for field, key in (("transport_driver_sha256", "layout_transport_driver_sha256"),
                           ("transport_observer_sha256", "layout_transport_observer_sha256")):
            if sha(self.inputs[self.root / INPUTS[key]]) != self.config[field]:
                raise ValueError("source layout requires its exact native transport programs")
        transport_path = self.root / INPUTS["layout_transport_driver_sha256"]
        transport = {"__file__": str(transport_path), "__name__": "fixed_source_transport"}
        exec(compile(self.inputs[transport_path], str(transport_path), "exec"), transport)
        self.transport_invoke = transport["invoke"]
        checked = assemble(self.source)
        self.core_sha256 = checked.sha256
        profile({"modules": [AUXILIARY]}, AUXILIARY, checked.as_dict())
        self.prepared = object_source(self.source, checked.as_dict())
        self.directory = None
        self.recipe = None
        self.batch = None
        self.package_called = False
        self.package_groups = []
        self.complete_order = None

    def unchanged(self):
        if any(path.read_bytes() != raw for path, raw in self.inputs.items()):
            raise ValueError("source layout captured inputs changed")

    def bootstrap(self, output, compiler, compile_stage, inspect_object):
        if self.directory is not None:
            raise ValueError("source layout bootstrap may run once")
        output, compiler = Path(output), Path(compiler)
        compiler_raw = compiler.read_bytes()
        if sha(compiler_raw) != self.config["compiler_sha256"]:
            raise ValueError("source layout requires this build's actual locked B3")
        self.inputs[compiler] = compiler_raw
        self.directory = output / "native-source-layout"
        self.directory.mkdir(mode=0o700)
        (self.directory / "calls").mkdir(mode=0o700)
        for name, raw in (("selection.json", self.inputs[self.selection]),
                          ("observer.py", self.inputs[self.observer]),
                          ("observer-driver.py", self.inputs[self.observer_driver]),
                          ("transport-execute.py", self.inputs[self.root / INPUTS["layout_transport_driver_sha256"]]),
                          ("transport-child.py", self.inputs[self.root / INPUTS["layout_transport_observer_sha256"]])):
            (self.directory / name).write_bytes(raw)
        obj, compilation = compile_stage(self.directory, "bootstrap-kernel", compiler,
                                         self.prepared, output_extension=".o")
        self.object_bytes = obj.read_bytes()
        inventory = inspect_object(self.object_bytes)
        image = self.text_section(self.object_bytes)
        if (sha(self.object_bytes) != self.config["kernel_object_sha256"]
                or type(image) is not bytes or sha(image) != self.config["kernel_image_sha256"]
                or sha(image) != inventory["text_sha256"]
                or image != self.object_bytes[inventory["text_offset"]:
                                              inventory["text_offset"] + inventory["text_bytes"]]):
            raise ValueError("fresh source layout object or unchanged .text differs")
        self.image = self.directory / "kernel.image.bin"
        with self.image.open("xb") as stream:
            stream.write(image)
        self.inputs[obj], self.inputs[self.image] = self.object_bytes, image
        compilation_raw = rendered(compilation)
        (self.directory / "bootstrap-compilation.json").write_bytes(compilation_raw)
        kernel = {
            "schema": "codex.hia.native-source-layout-kernel.v1", "status": "built",
            "backend": MODE, "compiler_sha256": sha(compiler_raw),
            "source_sha256": sha(self.source), "prepared_source_sha256": sha(self.prepared),
            "core_sha256": self.core_sha256, "object_sha256": sha(self.object_bytes),
            "image_sha256": sha(image), "image_bytes": len(image),
            "object_inventory": inventory, "compilation_sha256": sha(compilation_raw),
            "image_format": IMAGE_FORMAT, "auxiliary": AUXILIARY,
            "image_custody": "Python copies the admitted pinned object's .text unchanged",
            "source_unchanged": True, "ld_invoked": False,
            "bootstrap": "this build's actual locked B1/B2/B3",
            "whole_native_delivery_qualified": False,
        }
        kernel_raw = rendered(kernel)
        (self.directory / "kernel.json").write_bytes(kernel_raw)
        self.kernel_sha256 = sha(kernel_raw)
        self.unchanged()

    def package(self, sources):
        if self.directory is None or self.package_called:
            raise ValueError("source layout requires one bootstrapped closed batch")
        self.package_called = True
        return self._package(sources, self.directory)

    def begin_batches(self, names):
        if (self.directory is None or self.package_called or self.complete_order is not None
                or len(names) != len(set(names)) or not names):
            raise ValueError("source layout requires one fresh complete batch inventory")
        self.package_called = True
        self.complete_order = list(names)

    def package_batch(self, sources, index):
        if self.complete_order is None or index != len(self.package_groups):
            raise ValueError("source layout batch order differs")
        prior = [name for row in self.package_groups for name in row[0]["members"]]
        names = list(sources)
        if self.complete_order[len(prior):len(prior) + len(names)] != names:
            raise ValueError("source layout batch is outside its complete ordered inventory")
        directory = self.directory / "packages" / f"{index:06d}"
        (directory / "calls").mkdir(parents=True, mode=0o700)
        wire = self._package(sources, directory)
        self.package_groups.append((self.recipe, self.recipe_sha256))
        return wire

    def complete_batches(self):
        names = [name for row in self.package_groups for name in row[0]["members"]]
        if len(self.package_groups) < 2 or names != self.complete_order:
            raise ValueError("source layout complete batch inventory is unfinished")
        recipe = {
            "schema": "codex.hia.native-source-layout-emission-batches.v1", "status": "built",
            "backend": MODE, "kernel_receipt_sha256": self.kernel_sha256,
            "image_sha256": self.config["kernel_image_sha256"], "members": names,
            "member_count": len(names), "package_count": len(self.package_groups),
            "sources": {name: digest for row, _ in self.package_groups for name, digest in row["sources"].items()},
            "source_unchanged": True, "legacy_package_called": False,
        }
        recipe.update({f"package_{index:06d}_recipe_sha256": digest
                       for index, (_, digest) in enumerate(self.package_groups)})
        raw = rendered(recipe)
        (self.directory / "package.json").write_bytes(raw)
        self.inputs[self.directory / "package.json"] = raw
        self.recipe, self.recipe_sha256 = recipe, sha(raw)
        self.unchanged()

    def _package(self, sources, directory):
        import resource
        import time

        started = time.monotonic()
        deadline = started + LIMITS["wall_seconds"]
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        initial_cpu = usage.ru_utime + usage.ru_stime

        def package_budget():
            usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu = usage.ru_utime + usage.ru_stime - initial_cpu
            wall = time.monotonic() - started
            if cpu < 0 or cpu > LIMITS["cpu_seconds"] or time.monotonic() >= deadline:
                raise TimeoutError("complete metadata and opaque source package budget exceeded")
            return cpu, wall

        count = len(sources)
        packet = bytearray(struct.pack("<QQQQ", 1, count, 0, 0))
        captured = []
        if 1 <= count <= 128:
            captured = list(sources.items())
            for name, raw in captured:
                is_string, is_bytes = isinstance(name, str), type(raw) is bytes
                label = str.encode(name, "utf-8", "surrogatepass") if is_string else b""
                packet += struct.pack("<QQQQ", int(is_string), int(is_bytes),
                                      len(label), len(raw) if is_bytes else 0)
                packet += label[:117].ljust(128, b"\0")
        packet = bytes(packet)
        capacity = 32 + 192 * count if 1 <= count <= 128 else 224
        result, output = self.invoke(directory / "calls", "package", self.image, packet,
                                     image_format=IMAGE_FORMAT, capacity=capacity, workspace_size=0)
        expected = {
            "status": "returned", "abi_status": 0, "return_encoding": "zero-extended-u32",
            "source_unchanged": True, "forbidden_compiler_modules_loaded": [],
            "input_sha256": sha(packet), "source_sha256": sha(packet), "input_bytes": len(packet),
            "artifact_sha256": self.config["kernel_image_sha256"],
            "image_sha256": self.config["kernel_image_sha256"],
            "runner_sha256": self.config["observer_sha256"], "format": IMAGE_FORMAT,
            "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "core_dumpable": False,
                       "stack_bytes": 8 << 20, "output_capacity": capacity, "workspace_bytes": 0},
        }
        size = result.get("core_u32")
        if (type(size) is not int or type(result.get("result_u64")) is not int
                or result["result_u64"] != size
                or any(type(result.get(k)) is not type(v) or result[k] != v for k, v in expected.items())
                or type(output) is not bytes or len(output) != capacity
                or result.get("output_sha256") != sha(output)):
            raise ValueError("source layout observer status or byte custody differs")
        self.unchanged()
        if size in ERRORS:
            if output != b"\xa5" * capacity or result.get("output_unchanged") is not True:
                raise ValueError("source layout failure changed output")
            raise ValueError(ERRORS[size])
        if not 1 <= count <= 128 or len(captured) != count or size != capacity:
            raise ValueError("source layout returned an invalid extent")
        total, = struct.unpack_from("<Q", output, 24)
        if not 24 <= total <= LIMITS["maximum_package_bytes"]:
            raise ValueError("source layout total is outside original transport bounds")
        opaque = b"".join(raw for _, raw in captured)
        transport, wire = self.transport_invoke(self.image, self.config["kernel_image_sha256"],
                                                 opaque, output, directory / "transport",
                                                 deadline=deadline)
        if type(wire) is not bytes or len(wire) != total or wire[:24] != output[:24]:
            raise ValueError("native source transport returned another complete package")
        covered = 24
        for i, (_, raw) in enumerate(captured):
            row = output[32 + i * 192:32 + (i + 1) * 192]
            at, start, extent, label_bytes = struct.unpack_from("<QQQQ", row)
            if (type(raw) is not bytes or at != covered or extent != len(raw)
                    or not at < start <= start + extent <= total or not 1 <= label_bytes <= 123):
                raise ValueError("source layout opaque transport bounds differ")
            header_label = row[32:56 + label_bytes]
            if len(header_label) != start - at:
                raise ValueError("source layout header transport coverage differs")
            if wire[at:start] != header_label or wire[start:start + extent] != raw:
                raise ValueError("native source transport altered an ordered header or opaque member")
            covered = start + extent
        if covered != total or list(sources.items()) != captured:
            raise ValueError("source layout ordered input or complete coverage differs")
        (directory / "layout.bin").write_bytes(output)
        recipe = {
            "schema": "codex.hia.native-source-layout-emission.v1", "status": "built",
            "backend": MODE, "kernel_receipt_sha256": self.kernel_sha256,
            "image_sha256": self.config["kernel_image_sha256"],
            "metadata_sha256": sha(packet), "metadata_bytes": len(packet),
            "layout_sha256": sha(output), "layout_bytes": size, "output_capacity": capacity,
            "source_package_sha256": sha(wire), "source_package_bytes": total,
            "members": [name for name, _ in captured], "member_count": count,
            "sources": {name: sha(raw) for name, raw in captured},
            "invocation_sha256": sha((directory / "calls/package.receipt.json").read_bytes()),
            "request_sha256": sha((directory / "calls/package.request.json").read_bytes()),
            "source_unchanged": True, "abi_status": 0, "workspace_bytes": 0,
            "framing_owner": "HIA validation, ordered errors, headers, labels, offsets and complete byte emission",
            "host_owner": "capture immutable opaque bytes and enforce one cumulative package budget",
            "transport_backend": "native-hia-source-package-window-v1",
            "transport_driver_receipt_sha256": sha((directory / "transport/driver.json").read_bytes()),
            "transport_invocation_sha256": transport["invocation_sha256"],
            "transport_request_sha256": transport["request_sha256"],
            "transport_source_sha256": sha(opaque), "transport_source_bytes": len(opaque),
            "transport_window_count": transport["chunks"],
            "transport_input_unchanged": transport["input_unchanged"],
            "transport_output_complete": transport["ordered_coverage"],
            "package_budget_cpu_seconds": LIMITS["cpu_seconds"],
            "package_budget_wall_seconds": LIMITS["wall_seconds"],
            "legacy_package_called": False,
        }
        from native_source_transport_admission import FILES
        for name in FILES:
            path = directory / "transport" / name
            self.inputs[path] = path.read_bytes()
        self.unchanged()
        cpu, wall = package_budget()
        recipe.update(package_cpu_seconds=cpu, package_wall_seconds=wall)
        recipe_raw = rendered(recipe)
        (directory / "package.json").write_bytes(recipe_raw)
        for name in ("package.json", "layout.bin", "calls/package.input.bin", "calls/package.output.bin",
                     "calls/package.request.json", "calls/package.receipt.json"):
            path = directory / name
            self.inputs[path] = path.read_bytes()
        self.recipe, self.recipe_sha256 = recipe, sha(recipe_raw)
        self.unchanged()
        package_budget()
        return wire

    def accept_batch(self, output, compiler, stage, producer_receipt):
        if self.recipe is None or self.batch is not None or not producer_receipt:
            raise ValueError("source layout batch requires its actual package and producer receipt")
        obj, compilation = stage(output, AUXILIARY, compiler, self.prepared, output_extension=".o")
        raw = obj.read_bytes()
        if raw != self.object_bytes:
            raise ValueError("native source producer did not reproduce its own layout kernel")
        self.inputs[obj] = raw
        compilation_raw = rendered(compilation)
        (self.directory / "batch-compilation.json").write_bytes(compilation_raw)
        self.batch = {
            "schema": "codex.hia.native-source-layout-batch.v1", "status": "built",
            "auxiliary": AUXILIARY, "object_sha256": sha(raw), "object_bytes": len(raw),
            "prepared_source_sha256": sha(self.prepared),
            "native_producer_receipt_sha256": producer_receipt,
            "compilation_sha256": sha(compilation_raw), "bootstrap_object_equal": True,
        }
        batch_raw = rendered(self.batch)
        (self.directory / "batch.json").write_bytes(batch_raw)
        self.batch_sha256 = sha(batch_raw)

    def finish(self):
        if self.recipe is None or self.batch is None:
            raise ValueError("source layout package and native batch must both finish")
        self.unchanged()
        receipt = {
            "schema": "codex.hia.native-source-layout-backend.v1", "status": "built",
            "backend": MODE, "revision": self.lock["revision"],
            "compiler_sha256": self.config["compiler_sha256"],
            "kernel_receipt_sha256": self.kernel_sha256,
            "kernel_object_sha256": self.config["kernel_object_sha256"],
            "kernel_image_sha256": self.config["kernel_image_sha256"],
            "observer_sha256": self.config["observer_sha256"],
            "observer_driver_sha256": self.config["observer_driver_sha256"],
            "package_recipe_sha256": self.recipe_sha256, "batch_receipt_sha256": self.batch_sha256,
            "member_count": self.recipe["member_count"],
            "inputs_unchanged": True, "runtime_python": True, "legacy_package_called": False,
            "whole_native_delivery_qualified": False,
        }
        if self.complete_order is None:
            receipt.update(source_package_sha256=self.recipe["source_package_sha256"],
                           source_package_bytes=self.recipe["source_package_bytes"])
        else:
            if self.recipe["schema"] != "codex.hia.native-source-layout-emission-batches.v1":
                raise ValueError("source layout batches have no complete native recipe")
            receipt.update(schema="codex.hia.native-source-layout-backend-batches.v1",
                           package_count=len(self.package_groups))
        receipt.update({key: sha(self.inputs[self.root / name]) for key, name in INPUTS.items()})
        receipt.update({"budget_" + key: value for key, value in LIMITS.items()})
        raw = rendered(receipt)
        (self.directory / "backend.json").write_bytes(raw)
        return sha(raw)
