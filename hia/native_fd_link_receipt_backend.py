"""Explicit FD receipt bytes under the unchanged disposable native observer."""
import hashlib
import json
from pathlib import Path
import re
import struct

MODE = "native-hia-fd-static-link-receipt-v1"
AUXILIARY = "native_fd_link_receipt_kernel"
CAPACITY = 65536
IMAGE_FORMAT = "flat-x86-64"
INPUTS = {
    "fd_link_receipt_driver_sha256": "native_fd_link_receipt_backend.py",
    "fd_link_receipt_cargo_helper_sha256": "cargo_native_fd_link_receipt.rs",
    "fd_link_receipt_selection_sha256": "native_fd_link_receipt.selection.json",
    "fd_link_receipt_source_sha256": "experimental/native_fd_link_receipt/emit.hepta",
    "fd_link_receipt_contract_sha256": "experimental/native_fd_link_receipt/contract.json",
}
LIMITS = {
    "cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
    "file_bytes": 16 << 20, "descriptors": 32, "core_bytes": 0,
    "core_dumpable": False, "wall_seconds": 20,
    "maximum_input_bytes": CAPACITY, "maximum_output_capacity": CAPACITY,
    "workspace_bytes": 0,
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rendered(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def packet(version, fields):
    """Capture ordered strings; the kernel owns validation and text framing."""
    if version not in ("v1", "v2", "v3", "v4", "v5", "v6") or type(fields) is not list:
        raise ValueError("link receipt requires a supported version and ordered fields")
    result = bytearray(struct.pack("<QQQQ", 1, int(version[1]), len(fields), 0))
    for key, value in fields:
        if type(key) is not str or type(value) is not str:
            raise ValueError("link receipt capture requires exact strings")
        key_raw, value_raw = key.encode("ascii"), value.encode("ascii")
        result += struct.pack("<QQ", len(key_raw), len(value_raw)) + key_raw + value_raw
        if len(result) > CAPACITY:
            raise ValueError("link receipt exceeds its bounded input")
    return bytes(result)


def require_ready(config):
    """Only actual fixed native object/image identities can enable selection."""
    if type(config) is not dict or config.get("qualification_status") != "pinned-native-object-image":
        raise ValueError("FD receipt selection is pending native B3 object/image qualification")
    for key in ("kernel_object_sha256", "kernel_image_sha256"):
        value = config.get(key)
        if type(value) is not str or not re.fullmatch(r"[0-9a-f]{64}", value) or value == "0" * 64:
            raise ValueError("FD receipt requires actual fixed native object/image identities")


def check_selection(root, selection, lock):
    """Reject pending or foreign selectors before creating bootstrap output."""
    root, selection = Path(root), Path(selection).resolve(strict=True)
    raw = selection.read_bytes()
    if raw != (root / INPUTS["fd_link_receipt_selection_sha256"]).read_bytes():
        raise ValueError("FD receipt requires the exact canonical explicit selection")
    config = json.loads(raw)
    keys = {"schema", "backend", "revision", "compiler_sha256", "source_sha256", "contract_sha256",
            "kernel_object_sha256", "kernel_image_sha256", "image_format", "observer_sha256",
            "observer_driver_sha256", "qualification_status"}
    if type(config) is not dict or set(config) != keys:
        raise ValueError("FD receipt selection fields differ")
    require_ready(config)
    if (config["schema"] != "codex.hia.native-fd-link-receipt-selection.v1"
            or config["backend"] != MODE or config["image_format"] != IMAGE_FORMAT
            or config["revision"] != lock["revision"] or config["compiler_sha256"] != lock["bootstrap_sha256"]
            or lock["target"] != "x86_64-unknown-linux-gnu"
            or lock.get("platform_components") != ["fd_transfer", "fd_sync"]):
        raise ValueError("FD receipt selection, compiler, target or inventory differs")
    for key, field in (("source_sha256", "fd_link_receipt_source_sha256"),
                       ("contract_sha256", "fd_link_receipt_contract_sha256")):
        if sha((root / INPUTS[field]).read_bytes()) != config[key]:
            raise ValueError("FD receipt current source or contract differs")
    return config


class NativeFdLinkReceipt:
    def __init__(self, root, selection, hepta, lock, assemble, object_source,
                 profile, invoke, text_section):
        self.root, self.hepta, self.lock = Path(root), Path(hepta), lock
        self.invoke, self.text_section = invoke, text_section
        self.inputs = {self.root / name: (self.root / name).read_bytes() for name in INPUTS.values()}
        self.selection = Path(selection).resolve(strict=True)
        selected = self.selection.read_bytes()
        if selected != self.inputs[self.root / INPUTS["fd_link_receipt_selection_sha256"]]:
            raise ValueError("link receipt requires the exact canonical explicit selection")
        self.inputs[self.selection] = selected
        self.config = json.loads(selected)
        require_ready(self.config)
        keys = {"schema", "backend", "revision", "compiler_sha256", "source_sha256", "contract_sha256",
                "kernel_object_sha256", "kernel_image_sha256", "image_format", "observer_sha256",
                "observer_driver_sha256", "qualification_status"}
        if (set(self.config) != keys or self.config["schema"] != "codex.hia.native-fd-link-receipt-selection.v1"
                or self.config["backend"] != MODE or self.config["image_format"] != IMAGE_FORMAT
                or self.config["revision"] != lock["revision"]
                or self.config["compiler_sha256"] != lock["bootstrap_sha256"]
                or lock["target"] != "x86_64-unknown-linux-gnu"
                or lock.get("platform_components") != ["fd_transfer", "fd_sync"]
                or AUXILIARY in [*lock["modules"], *lock.get("platform_components", [])]):
            raise ValueError("link receipt selection, compiler, target or auxiliary differs")
        self.source = self.inputs[self.root / INPUTS["fd_link_receipt_source_sha256"]]
        if (sha(self.source) != self.config["source_sha256"]
                or sha(self.inputs[self.root / INPUTS["fd_link_receipt_contract_sha256"]]) != self.config["contract_sha256"]):
            raise ValueError("link receipt source or contract differs")
        self.observer = self.hepta / "tools/hia_selfhost_child.py"
        self.observer_driver = self.hepta / "tools/qualify_hia_selfhost.py"
        for key, path in (("observer_sha256", self.observer), ("observer_driver_sha256", self.observer_driver)):
            raw = path.read_bytes()
            if sha(raw) != self.config[key]:
                raise ValueError("link receipt requires the unchanged pinned observer")
            self.inputs[path] = raw
        checked = assemble(self.source)
        self.core_sha256 = checked.sha256
        profile({"modules": [AUXILIARY]}, AUXILIARY, checked.as_dict())
        self.prepared = object_source(self.source, checked.as_dict())
        self.directory, self.rows = None, {}

    def unchanged(self):
        if any(path.read_bytes() != raw for path, raw in self.inputs.items()):
            raise ValueError("link receipt captured inputs changed")

    def build(self, output, compiler, compile_stage, inspect_object, compile_mode, producer_receipt=None):
        if self.directory is not None or compile_mode not in ("native-selfhost", "native-selfhost-source-bundle-v1"):
            raise ValueError("link receipt requires one actual native compiler build")
        compiler = Path(compiler)
        compiler_raw = compiler.read_bytes()
        if sha(compiler_raw) != self.config["compiler_sha256"]:
            raise ValueError("link receipt requires this build's locked B3")
        if compile_mode == "native-selfhost-source-bundle-v1" and not producer_receipt:
            raise ValueError("link receipt source CLI compilation lacks its original receipt")
        self.inputs[compiler] = compiler_raw
        self.output = Path(output)
        self.directory = self.output / "native-fd-link-receipt"
        self.directory.mkdir(mode=0o700)
        (self.directory / "calls").mkdir(mode=0o700)
        for name, raw in (("selection.json", self.inputs[self.selection]),
                          ("observer.py", self.inputs[self.observer]),
                          ("observer-driver.py", self.inputs[self.observer_driver])):
            (self.directory / name).write_bytes(raw)
        obj, compilation = compile_stage(output, AUXILIARY, compiler, self.prepared, output_extension=".o")
        prepared_path = self.output / (AUXILIARY + ".input.bin")
        if prepared_path.read_bytes() != self.prepared:
            raise ValueError("receipt compiler input changed")
        self.inputs[prepared_path] = self.prepared
        object_bytes = obj.read_bytes()
        inventory = inspect_object(object_bytes)
        image = self.text_section(object_bytes)
        if (sha(object_bytes) != self.config["kernel_object_sha256"]
                or type(image) is not bytes or sha(image) != self.config["kernel_image_sha256"]
                or sha(image) != inventory["text_sha256"]
                or image != object_bytes[inventory["text_offset"]:inventory["text_offset"] + inventory["text_bytes"]]):
            raise ValueError("fresh link receipt object or unchanged text differs")
        self.image = self.directory / "kernel.image.bin"
        self.image.write_bytes(image)
        self.inputs[obj], self.inputs[self.image] = object_bytes, image
        compilation_raw = rendered(compilation)
        (self.directory / "compilation.json").write_bytes(compilation_raw)
        kernel = {
            "schema": "codex.hia.native-fd-link-receipt-kernel.v1", "status": "built", "backend": MODE,
            "auxiliary": AUXILIARY, "entry_profile": "borrowed-buffers-u32-v1", "compile_mode": compile_mode,
            "compiler_sha256": sha(compiler_raw), "source_sha256": sha(self.source),
            "prepared_source_sha256": sha(self.prepared), "core_sha256": self.core_sha256,
            "object_sha256": sha(object_bytes), "object_bytes": len(object_bytes),
            "image_sha256": sha(image), "image_bytes": len(image),
            "image_custody": "Python copies the admitted pinned object's .text unchanged",
            "object_inventory": inventory, "compilation_sha256": sha(compilation_raw),
            "image_format": IMAGE_FORMAT, "ld_invoked": False, "source_unchanged": True,
            "whole_native_delivery_qualified": False,
        }
        if producer_receipt:
            kernel["native_producer_receipt_sha256"] = producer_receipt
        raw = rendered(kernel)
        (self.directory / "kernel.json").write_bytes(raw)
        self.kernel_sha256 = sha(raw)
        for name in ("selection.json", "observer.py", "observer-driver.py", "compilation.json", "kernel.json"):
            path = self.directory / name
            self.inputs[path] = path.read_bytes()
        self.unchanged()

    def record_fields(self):
        if self.directory is None:
            raise ValueError("link receipt kernel has not been built")
        fields = {"fd_link_receipt_backend": MODE, "fd_link_receipt_kernel_receipt_sha256": self.kernel_sha256,
                  "fd_link_receipt_module_count": len(self.lock["platform_components"])}
        fields.update({key: sha(self.inputs[self.root / name]) for key, name in INPUTS.items()})
        fields.update({"fd_link_receipt_" + key: self.config[key] for key in
                       ("kernel_object_sha256", "kernel_image_sha256", "observer_sha256", "observer_driver_sha256")})
        return fields

    def emit(self, output, name, version, fields, report_hash):
        if (self.directory is None or Path(output) != self.output or name in self.rows
                or name not in ("fd_transfer", "fd_sync")
                or not fields or fields[0] != ("module", name)
                or dict(fields).get("build_report_sha256") != report_hash):
            raise ValueError("link receipt emission differs from the original build fields")
        raw = packet(version, fields)
        report_path = self.output / "build.json"
        report_raw = report_path.read_bytes()
        if sha(report_raw) != report_hash:
            raise ValueError("native receipt build report changed before emission")
        if report_path in self.inputs and self.inputs[report_path] != report_raw:
            raise ValueError("native receipt build report changed between emissions")
        self.inputs[report_path] = report_raw
        result, output_buffer = self.invoke(self.directory / "calls", name, self.image, raw,
                                             image_format=IMAGE_FORMAT, capacity=CAPACITY, workspace_size=0)
        expected = {
            "status": "returned", "abi_status": 0, "return_encoding": "zero-extended-u32",
            "source_unchanged": True, "forbidden_compiler_modules_loaded": [],
            "input_sha256": sha(raw), "source_sha256": sha(raw), "input_bytes": len(raw),
            "artifact_sha256": self.config["kernel_image_sha256"], "image_sha256": self.config["kernel_image_sha256"],
            "runner_sha256": self.config["observer_sha256"], "format": IMAGE_FORMAT,
            "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "core_dumpable": False,
                       "stack_bytes": 8 << 20, "output_capacity": CAPACITY, "workspace_bytes": 0},
        }
        size = result.get("core_u32")
        if (type(size) is not int or type(result.get("result_u64")) is not int or result["result_u64"] != size
                or any(type(result.get(k)) is not type(v) or result[k] != v for k, v in expected.items())
                or type(output_buffer) is not bytes or len(output_buffer) != CAPACITY
                or result.get("output_sha256") != sha(output_buffer)):
            raise ValueError("link receipt observer status, limits or custody differs")
        self.unchanged()
        if size in (0xffffffff, 0xfffffffe):
            if output_buffer != b"\xa5" * CAPACITY or result.get("output_unchanged") is not True:
                raise ValueError("failed link receipt emission changed output")
            raise ValueError("link receipt kernel refused input")
        if not 28 < size <= CAPACITY or output_buffer[size:] != b"\xa5" * (CAPACITY - size):
            raise ValueError("link receipt output extent or untouched tail differs")
        emitted = output_buffer[:size]
        (self.output / (name + ".link")).write_bytes(emitted)
        recipe = {
            "schema": "codex.hia.native-fd-link-receipt-emission.v1", "status": "built", "backend": MODE,
            "module": name, "version": version, "field_count": len(fields),
            "build_report_sha256": report_hash, "kernel_receipt_sha256": self.kernel_sha256,
            "image_sha256": self.config["kernel_image_sha256"], "packet_sha256": sha(raw), "packet_bytes": len(raw),
            "output_capacity": CAPACITY, "output_bytes": size, "receipt_sha256": sha(emitted),
            "output_buffer_sha256": sha(output_buffer), "source_unchanged": True, "workspace_bytes": 0,
            "invocation_sha256": sha((self.directory / "calls" / (name + ".receipt.json")).read_bytes()),
            "request_sha256": sha((self.directory / "calls" / (name + ".request.json")).read_bytes()),
        }
        recipe_raw = rendered(recipe)
        (self.directory / (name + ".json")).write_bytes(recipe_raw)
        self.rows[name] = sha(recipe_raw)
        for suffix in (".input.bin", ".output.bin", ".request.json", ".receipt.json"):
            path = self.directory / "calls" / (name + suffix)
            self.inputs[path] = path.read_bytes()
        self.inputs[self.directory / (name + ".json")] = recipe_raw
        self.inputs[self.output / (name + ".link")] = emitted

    def finish(self, names, report_hash):
        if list(self.rows) != list(names):
            raise ValueError("native receipt inventory is incomplete or reordered")
        self.unchanged()
        result = {
            "schema": "codex.hia.native-fd-link-receipt-backend.v1", "status": "built", "backend": MODE,
            "build_report_sha256": report_hash, "module_count": len(self.rows), "modules": list(self.rows),
            "compiler_sha256": self.config["compiler_sha256"], "revision": self.lock["revision"],
            "kernel_receipt_sha256": self.kernel_sha256, "inputs_unchanged": True,
            "runtime_python": True, "whole_native_delivery_qualified": False,
            "host_owner": "field capture, source and artifact admission, file I/O, process supervision and durable publication",
            "native_owner": "bounded canonical FD static-link receipt validation and byte emission",
        }
        result.update(self.record_fields())
        result.update({"budget_" + key: value for key, value in LIMITS.items()})
        result.update({"recipe_" + name + "_sha256": digest for name, digest in self.rows.items()})
        backend_raw = rendered(result)
        backend_path = self.directory / "backend.json"
        backend_path.write_bytes(backend_raw)
        self.inputs[backend_path] = backend_raw
        for name in self.rows:
            emitted = self.inputs[self.output / (name + ".link")]
            binding = ("codex.hia.native-fd-link-receipt-binding.v1\n"
                       + "build_report_sha256=" + report_hash + "\n"
                       + "backend_sha256=" + sha(backend_raw) + "\n"
                       + "receipt_sha256=" + sha(emitted) + "\n").encode("ascii")
            path = self.directory / (name + ".binding")
            path.write_bytes(binding)
            self.inputs[path] = binding
        self.unchanged()
        return sha(backend_raw)
