"""Native transforms for the fixed FD adapter and source-CLI launcher.

These auxiliaries are always compiled by this build's actual ordinary-native
B3 before the component source producer starts. They are not fallback paths.
Python retains framing, custody, receipts and the pinned disposable observer.
"""
import hashlib
import json
from pathlib import Path

MODE = "native-hia-elf-remainders-v1"
PHASE = "ordinary-native-auxiliary-bootstrap"
IMAGE_FORMAT = "flat-x86-64"
IMAGE_CUSTODY = "Python copies the admitted pinned object's .text unchanged"
CAPACITY = 1 << 20
KERNELS = {
    "fd_rename": ("codex_native_fd_elf_naming", 1168, 1176),
    "launcher_text": ("codex_native_launcher_text", 960, 244),
}
INPUTS = {
    "remainder_driver_sha256": "native_elf_remainders_backend.py",
    "remainder_cargo_helper_sha256": "cargo_native_elf_remainders.rs",
    "remainder_selection_sha256": "native_elf_remainders.selection.json",
}
for _name in KERNELS:
    INPUTS[_name + "_source_sha256"] = "experimental/native_elf_remainders/" + _name + ".hepta"
    INPUTS[_name + "_contract_sha256"] = "experimental/native_elf_remainders/" + _name + ".contract.json"
LIMITS = {
    "cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
    "file_bytes": 16 << 20, "descriptors": 32, "core_bytes": 0,
    "core_dumpable": False, "wall_seconds": 20, "maximum_input_bytes": CAPACITY,
    "maximum_output_capacity": CAPACITY, "workspace_bytes": 0,
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def render(record):
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


def auxiliary(name):
    if name not in KERNELS:
        raise ValueError("unknown native ELF remainder kernel")
    return "native_elf_" + name + "_kernel"


class NativeElfRemainders:
    def __init__(self, root, hepta, lock, assemble, object_source, profile, invoke, text_section):
        self.root, self.hepta, self.lock, self.invoke = Path(root), Path(hepta), lock, invoke
        self.text_section = text_section
        self.inputs = {self.root / p: (self.root / p).read_bytes() for p in INPUTS.values()}
        canonical = self.inputs[self.root / INPUTS["remainder_selection_sha256"]]
        self.selection = json.loads(canonical)
        fields = {"schema", "backend", "revision", "compiler_sha256", "observer_sha256", "observer_driver_sha256", "image_format"}
        fields.update(name + "_" + kind + "_sha256" for name in KERNELS
                      for kind in ("source", "contract", "object", "image"))
        if (set(self.selection) != fields or self.selection["schema"] != "codex.hia.native-elf-remainders-selection.v2"
                or self.selection["image_format"] != IMAGE_FORMAT
                or self.selection["backend"] != MODE or self.selection["revision"] != lock["revision"]
                or self.selection["compiler_sha256"] != lock["bootstrap_sha256"]
                or lock["target"] != "x86_64-unknown-linux-gnu"
                or lock.get("platform_components") != ["fd_transfer"]
                or any(auxiliary(name) in lock["modules"] for name in KERNELS)):
            raise ValueError("native ELF remainder selection or locked inventory differs")
        self.observer = self.hepta / "tools/hia_selfhost_child.py"
        self.observer_driver = self.hepta / "tools/qualify_hia_selfhost.py"
        for key, path in (("observer_sha256", self.observer), ("observer_driver_sha256", self.observer_driver)):
            raw = path.read_bytes()
            if sha(raw) != self.selection[key]:
                raise ValueError("native ELF remainder observer differs from selected pin")
            self.inputs[path] = raw
        self.prepared, self.core_hashes = {}, {}
        for name, (module, _, _) in KERNELS.items():
            source = self.inputs[self.root / INPUTS[name + "_source_sha256"]]
            contract = self.inputs[self.root / INPUTS[name + "_contract_sha256"]]
            if sha(source) != self.selection[name + "_source_sha256"] or sha(contract) != self.selection[name + "_contract_sha256"]:
                raise ValueError("native ELF remainder source or contract differs")
            checked = assemble(source)
            if checked.as_dict()["module"] != module:
                raise ValueError("native ELF remainder module differs")
            profile({"modules": [auxiliary(name)]}, auxiliary(name), checked.as_dict())
            self.prepared[name] = object_source(source, checked.as_dict())
            self.core_hashes[name] = checked.sha256
        self.directory = None
        self.source_cli_selected = None
        self.kernels, self.rows = {}, {}

    def bootstrap(self, output, compiler, compile_stage, inspect_object, *, source_cli_selected):
        if type(source_cli_selected) is not bool or self.directory is not None:
            raise ValueError("native ELF remainder bootstrap selection/phase differs")
        self.output = Path(output).resolve()
        compiler = Path(compiler).resolve(strict=True)
        compiler_bytes = compiler.read_bytes()
        if compiler != self.output / "bootstrap/B3.image.bin" or sha(compiler_bytes) != self.selection["compiler_sha256"]:
            raise ValueError("ELF auxiliaries require this build's actual locked B3")
        self.inputs[compiler] = compiler_bytes
        self.source_cli_selected = source_cli_selected
        self.directory = self.output / "native-elf-remainders"
        self.directory.mkdir(mode=0o700)
        for name, raw in (("selection.json", self.inputs[self.root / INPUTS["remainder_selection_sha256"]]),
                          ("observer.py", self.inputs[self.observer]),
                          ("observer-driver.py", self.inputs[self.observer_driver])):
            (self.directory / name).write_bytes(raw)
        for name in KERNELS:
            directory = self.directory / name
            directory.mkdir(mode=0o700)
            (directory / "calls").mkdir(mode=0o700)
            label = auxiliary(name)
            obj, compilation = compile_stage(directory, label, compiler, self.prepared[name], output_extension=".o")
            raw = obj.read_bytes()
            inventory = inspect_object(raw)
            if sha(raw) != self.selection[name + "_object_sha256"]:
                raise ValueError("fresh ELF remainder object differs from selected native bytes")
            image_bytes = self.text_section(raw)
            if (type(image_bytes) is not bytes
                    or sha(image_bytes) != self.selection[name + "_image_sha256"]
                    or sha(image_bytes) != inventory["text_sha256"]
                    or image_bytes != raw[inventory["text_offset"]:inventory["text_offset"] + inventory["text_bytes"]]):
                raise ValueError("fresh ELF remainder flat image differs from selected object text")
            image = directory / "kernel.image.bin"
            with image.open("xb") as stream:
                stream.write(image_bytes)
            self.inputs[obj], self.inputs[image] = raw, image_bytes
            compilation_raw = render(compilation)
            (directory / "kernel-compilation.json").write_bytes(compilation_raw)
            request = (directory / (label + ".request.json")).read_bytes()
            buffer = (directory / (label + ".output.bin")).read_bytes()
            if len(buffer) != CAPACITY or buffer[:len(raw)] != raw or buffer[len(raw):] != b"\xa5" * (CAPACITY - len(raw)):
                raise ValueError("actual auxiliary compiler output or tail differs")
            kernel = {
                "schema": "codex.hia.native-elf-remainder-kernel.v2", "status": "built", "backend": MODE,
                "kernel": name, "auxiliary": label, "phase": PHASE, "compile_mode": "native-selfhost",
                "compiler_sha256": sha(compiler_bytes), "source_sha256": self.selection[name + "_source_sha256"],
                "prepared_source_sha256": sha(self.prepared[name]), "core_sha256": self.core_hashes[name],
                "object_sha256": sha(raw), "object_bytes": len(raw), "image_sha256": sha(image_bytes),
                "image_bytes": len(image_bytes), "compilation_sha256": sha(compilation_raw),
                "compiler_request_sha256": sha(request), "compiler_output_sha256": sha(buffer),
                "entry_profile": "borrowed-buffers-u32-v1", "source_unchanged": True,
                "object_inventory": inventory, "image_format": IMAGE_FORMAT, "ld_invoked": False,
                "image_custody": IMAGE_CUSTODY,
                "bootstrap": "this build's actual locked B1/B2/B3 before component source producer",
                "whole_native_delivery_qualified": False,
            }
            kernel_raw = render(kernel)
            (directory / "kernel.json").write_bytes(kernel_raw)
            self.kernels[name] = sha(kernel_raw)
            for suffix, data in ((".input.bin", self.prepared[name]), (".request.json", request), (".output.bin", buffer)):
                self.inputs[directory / (label + suffix)] = data
            self.inputs[directory / "kernel-compilation.json"] = compilation_raw
            self.inputs[directory / "kernel.json"] = kernel_raw
        if any(path.read_bytes() != raw for path, raw in self.inputs.items()):
            raise ValueError("ELF remainder inputs changed during auxiliary bootstrap")

    def _emit(self, operation, kernel_name, original_path, output_path, relative_input, relative_output):
        expected = ["launcher_text", "fd_adapter"] if self.source_cli_selected else ["fd_adapter"]
        if (self.directory is None or len(self.rows) >= len(expected)
                or operation != expected[len(self.rows)] or set(self.kernels) != set(KERNELS)):
            raise ValueError("ELF remainder invocation phase/inventory differs")
        original_path, output_path = Path(original_path).resolve(strict=True), Path(output_path).resolve()
        if original_path != self.output / relative_input or output_path != self.output / relative_output:
            raise ValueError("ELF remainder input/output role differs")
        original = original_path.read_bytes()
        _, input_bytes, output_bytes = KERNELS[kernel_name]
        if len(original) != input_bytes:
            raise ValueError("ELF remainder object is outside its fixed profile")
        directory = self.directory / kernel_name
        image = directory / "kernel.image.bin"
        capacity = output_bytes + 23
        result, buffer = self.invoke(directory / "calls", operation, image, original,
                                     image_format="flat-x86-64", capacity=capacity, workspace_size=0)
        image_sha = self.selection[kernel_name + "_image_sha256"]
        fields = {
            "status": "returned", "abi_status": 0, "return_encoding": "zero-extended-u32",
            "result_u64": output_bytes, "core_u32": output_bytes, "source_unchanged": True,
            "forbidden_compiler_modules_loaded": [], "input_sha256": sha(original),
            "source_sha256": sha(original), "input_bytes": len(original),
            "artifact_sha256": image_sha, "image_sha256": image_sha,
            "runner_sha256": self.selection["observer_sha256"], "format": "flat-x86-64",
            "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                       "core_dumpable": False, "output_capacity": capacity, "workspace_bytes": 0},
        }
        if (any(type(result.get(k)) is not type(v) or result.get(k) != v for k, v in fields.items())
                or type(buffer) is not bytes or len(buffer) != capacity
                or result.get("output_sha256") != sha(buffer)
                or buffer[output_bytes:] != b"\xa5" * (capacity - output_bytes)):
            raise ValueError("ELF remainder observer refused input or returned invalid custody/status/budget")
        if original_path.read_bytes() != original or any(path.read_bytes() != raw for path, raw in self.inputs.items()):
            raise ValueError("ELF remainder inputs changed during invocation")
        product = buffer[:output_bytes]
        with output_path.open("xb") as stream:
            stream.write(product)
        self.inputs[original_path], self.inputs[output_path] = original, product
        calls = directory / "calls"
        recipe = {
            "schema": "codex.hia.native-elf-remainder-emission.v2", "status": "built", "backend": MODE,
            "operation": operation, "kernel": kernel_name, "kernel_receipt_sha256": self.kernels[kernel_name],
            "image_sha256": image_sha, "relative_input": relative_input, "relative_output": relative_output,
            "input_object_sha256": sha(original), "input_object_bytes": len(original),
            "output_capacity": capacity, "output_bytes": len(product), "product_sha256": sha(product),
            "output_buffer_sha256": sha(buffer), "workspace_bytes": 0, "abi_status": 0,
            "invocation_sha256": sha((calls / (operation + ".receipt.json")).read_bytes()),
            "request_sha256": sha((calls / (operation + ".request.json")).read_bytes()),
            "source_unchanged": True, "objcopy_invoked": False,
        }
        raw = render(recipe)
        (self.directory / (operation + ".json")).write_bytes(raw)
        self.rows[operation] = sha(raw)
        return sha(raw)

    def emit_fd_adapter(self, original_path, output_path):
        return self._emit("fd_adapter", "fd_rename", original_path, output_path,
                          "fd_transfer.adapter.raw.o", "fd_transfer.adapter.o")

    def emit_launcher_text(self, original_path, output_path):
        return self._emit("launcher_text", "launcher_text", original_path, output_path,
                          "native-producer/budget.o", "native-producer/budget.bin")

    def finish(self):
        operations = ["launcher_text", "fd_adapter"] if self.source_cli_selected else ["fd_adapter"]
        if list(self.rows) != operations or list(self.kernels) != list(KERNELS):
            raise ValueError("ELF remainder completed kernel/operation inventory differs")
        if any(path.read_bytes() != raw for path, raw in self.inputs.items()):
            raise ValueError("ELF remainder captured input changed before admission")
        record = {
            "schema": "codex.hia.native-elf-remainders-backend.v2", "status": "built", "backend": MODE,
            "revision": self.lock["revision"], "compiler_sha256": self.selection["compiler_sha256"],
            "phase": PHASE, "compile_mode": "native-selfhost",
            "source_cli_selected": self.source_cli_selected, "kernels": list(self.kernels),
            "kernel_count": len(self.kernels), "operations": operations, "operation_count": len(operations),
            "selection_sha256": sha(self.inputs[self.root / INPUTS["remainder_selection_sha256"]]),
            "observer_sha256": self.selection["observer_sha256"],
            "observer_driver_sha256": self.selection["observer_driver_sha256"],
            "inputs_unchanged": True, "runtime_python": True, "runtime_objcopy": False,
            "whole_native_delivery_qualified": False,
            "host_owner": "Python Core admission/framing/custody/receipts, unchanged disposable observer and assembly adapters remain transitional",
            "native_owner": "HIA fixed FD dual-symbol naming and launcher .text extraction",
        }
        record.update({key: sha(self.inputs[self.root / path]) for key, path in INPUTS.items()})
        record.update({"budget_" + key: value for key, value in LIMITS.items()})
        record.update({"kernel_" + name + "_sha256": digest for name, digest in self.kernels.items()})
        record.update({"recipe_" + operation + "_sha256": digest for operation, digest in self.rows.items()})
        raw = render(record)
        (self.directory / "backend.json").write_bytes(raw)
        return sha(raw)
