"""Selected HIA archives through the unchanged pinned disposable observer."""
import hashlib
import json
from pathlib import Path
import struct

import native_elf_naming_backend as naming_backend
import native_elf_shared_backend as shared_backend

MODE = "native-hia-ar-v1"
LEGACY = "gnu-ar-crsD"
SCHEMA = "codex.hia.native-build.v3"
AUXILIARY = "native_archive_kernel"
IMAGE_FORMAT = "flat-x86-64"
IMAGE_CUSTODY = "Python copies the admitted pinned object's .text unchanged"
CAPACITY = 1 << 20
LINK_FIELDS = ("archive_backend", "archive_backend_receipt_sha256", "archive_recipe_sha256")
INPUTS = {
    "archive_driver_sha256": "native_archive_backend.py",
    "archive_cargo_helper_sha256": "cargo_native_archive.rs",
    "archive_selection_sha256": "native_archive.selection.json",
    "archive_source_sha256": "experimental/native_archive/archive_emit.hepta",
    "archive_contract_sha256": "experimental/native_archive/contract.json",
}
LIMITS = {
    "cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
    "file_bytes": 16 << 20, "descriptors": 32, "core_bytes": 0,
    "core_dumpable": False, "wall_seconds": 20, "maximum_input_bytes": CAPACITY,
    "maximum_output_capacity": CAPACITY, "workspace_bytes": 0,
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def link_fields(record, row):
    extensions = {}
    if record["schema"] in (SCHEMA, naming_backend.SCHEMA, shared_backend.SCHEMA):
        if record["archive_backend"] == MODE:
            extensions = {
                "archive_backend": MODE,
                "archive_backend_receipt_sha256": record["native_archive_receipt_sha256"],
                "archive_recipe_sha256": row["archive_recipe_sha256"],
            }
        elif record["schema"] in (naming_backend.SCHEMA, shared_backend.SCHEMA) and record["archive_backend"] == LEGACY:
            extensions = {"archive_backend": LEGACY}
        else:
            raise ValueError("selected archive build schema/backend differs")
    extensions.update(naming_backend.link_fields(record, row))
    extensions.update(shared_backend.link_fields(record, row))
    return extensions

class NativeArchive:
    def __init__(self, root, config_path, hepta, lock, assemble, object_source, profile, invoke, text_section):
        self.root, self.hepta, self.lock, self.invoke = Path(root), Path(hepta), lock, invoke
        self.text_section = text_section
        self.inputs = {self.root / name: (self.root / name).read_bytes() for name in INPUTS.values()}
        self.config_path = Path(config_path).resolve(strict=True)
        selected = self.config_path.read_bytes()
        canonical = self.inputs[self.root / INPUTS["archive_selection_sha256"]]
        if selected != canonical:
            raise ValueError("native archive selection must equal the checked canonical selection bytes")
        self.inputs[self.config_path] = selected
        self.config = json.loads(selected)
        fields = {"schema", "backend", "revision", "compiler_sha256", "source_sha256",
                  "contract_sha256", "kernel_object_sha256", "kernel_image_sha256", "image_format",
                  "observer_sha256", "observer_driver_sha256"}
        if (set(self.config) != fields or
                self.config["schema"] != "codex.hia.native-archive-selection.v2" or
                self.config["image_format"] != IMAGE_FORMAT or
                self.config["backend"] != MODE or self.config["revision"] != lock["revision"] or
                self.config["compiler_sha256"] != lock["bootstrap_sha256"] or
                lock["target"] != "x86_64-unknown-linux-gnu" or AUXILIARY in lock["modules"]):
            raise ValueError("native archive selection, target or auxiliary inventory differs")
        self.source = self.inputs[self.root / INPUTS["archive_source_sha256"]]
        contract = self.inputs[self.root / INPUTS["archive_contract_sha256"]]
        if sha(self.source) != self.config["source_sha256"] or sha(contract) != self.config["contract_sha256"]:
            raise ValueError("native archive source or contract differs from explicit selection")
        self.observer = self.hepta / "tools/hia_selfhost_child.py"
        self.observer_driver = self.hepta / "tools/qualify_hia_selfhost.py"
        for key, path in [("observer_sha256", self.observer), ("observer_driver_sha256", self.observer_driver)]:
            raw = path.read_bytes()
            if sha(raw) != self.config[key]:
                raise ValueError("native archive observer differs from the selected pinned source")
            self.inputs[path] = raw
        checked = assemble(self.source)
        self.core_sha256 = checked.sha256
        profile({"modules": [AUXILIARY]}, AUXILIARY, checked.as_dict())
        self.prepared = object_source(self.source, checked.as_dict())
        self.rows = {}
        self.directory = None

    def build(self, output, compiler, compile_stage, inspect_object, compile_mode, producer_receipt=None):
        output, compiler = Path(output), Path(compiler)
        compiler_bytes = compiler.read_bytes()
        if sha(compiler_bytes) != self.config["compiler_sha256"]:
            raise ValueError("native archive compiler differs from the selected qualified B3")
        self.inputs[compiler] = compiler_bytes
        self.output = output
        self.directory = output / "native-archive"
        self.directory.mkdir(mode=0o700)
        (self.directory / "calls").mkdir(mode=0o700)
        for name, raw in [
            ("selection.json", self.inputs[self.config_path]),
            ("observer.py", self.inputs[self.observer]),
            ("observer-driver.py", self.inputs[self.observer_driver]),
        ]:
            (self.directory / name).write_bytes(raw)
        obj, compilation = compile_stage(output, AUXILIARY, compiler, self.prepared, output_extension=".o")
        raw = obj.read_bytes()
        inventory = inspect_object(raw)
        if sha(raw) != self.config["kernel_object_sha256"]:
            raise ValueError("fresh native archive object differs from selected qualified bytes")
        image_bytes = self.text_section(raw)
        if (type(image_bytes) is not bytes
                or sha(image_bytes) != self.config["kernel_image_sha256"]
                or sha(image_bytes) != inventory["text_sha256"]
                or image_bytes != raw[inventory["text_offset"]:inventory["text_offset"] + inventory["text_bytes"]]):
            raise ValueError("fresh native archive flat image differs from selected object text")
        self.image = self.directory / "kernel.image.bin"
        with self.image.open("xb") as stream:
            stream.write(image_bytes)
        self.inputs[obj] = raw
        self.inputs[self.image] = image_bytes
        compilation_raw = (json.dumps(compilation, indent=2, sort_keys=True) + "\n").encode()
        (self.directory / "kernel-compilation.json").write_bytes(compilation_raw)
        self.kernel = {
            "schema": "codex.hia.native-archive-kernel.v2", "status": "built",
            "backend": MODE, "compile_mode": compile_mode, "compiler_sha256": sha(compiler_bytes),
            "source_sha256": sha(self.source), "prepared_source_sha256": sha(self.prepared),
            "core_sha256": self.core_sha256, "object_sha256": sha(raw), "object_bytes": len(raw),
            "image_sha256": sha(image_bytes), "image_bytes": len(image_bytes),
            "compilation_sha256": sha(compilation_raw), "entry_profile": "borrowed-buffers-u32-v1",
            "auxiliary": AUXILIARY, "source_unchanged": True, "object_inventory": inventory,
            "image_format": IMAGE_FORMAT, "ld_invoked": False, "image_custody": IMAGE_CUSTODY,
            "bootstrap": "this build's actual locked B1/B2/B3",
            "whole_native_delivery_qualified": False,
        }
        if compile_mode == "native-selfhost-source-bundle-v1":
            if not producer_receipt:
                raise ValueError("native source archive kernel requires its producer receipt")
            self.kernel["native_producer_receipt_sha256"] = producer_receipt
        elif compile_mode != "native-selfhost":
            raise ValueError("native archive kernel requires an actual native compiler")
        kernel_raw = (json.dumps(self.kernel, indent=2, sort_keys=True) + "\n").encode()
        (self.directory / "kernel.json").write_bytes(kernel_raw)
        self.kernel_sha256 = sha(kernel_raw)

    def emit(self, name, path, objects, profile):
        if self.directory is None or name in self.rows or profile not in ("pure", "fd"):
            raise ValueError("native archive backend was not built or module/profile repeats")
        if len(objects) != (1 if profile == "pure" else 2):
            raise ValueError("native archive member count differs")
        if any(type(raw) is not bytes or not 64 <= len(raw) <= CAPACITY for raw in objects):
            raise ValueError("native archive object extent differs")
        capacity = sum(map(len, objects)) + 512
        if capacity > CAPACITY:
            raise ValueError("archive input/output exceeds the unchanged official observer budget")
        second = objects[1] if profile == "fd" else b""
        packet = struct.pack("<QQQQ", 1, len(objects), len(objects[0]), len(second)) + b"".join(objects)
        result, output = self.invoke(
            self.directory / "calls", name, self.image, packet,
            image_format="flat-x86-64", capacity=capacity, workspace_size=0)
        size = result.get("core_u32")
        limits = {"cpu_seconds": 10, "address_bytes": 256 << 20, "core_dumpable": False,
                  "stack_bytes": 8 << 20, "output_capacity": capacity, "workspace_bytes": 0}
        checks = {
            "status": "returned", "abi_status": 0, "return_encoding": "zero-extended-u32",
            "source_unchanged": True, "forbidden_compiler_modules_loaded": [],
            "input_sha256": sha(packet), "source_sha256": sha(packet), "input_bytes": len(packet),
            "artifact_sha256": self.config["kernel_image_sha256"],
            "image_sha256": self.config["kernel_image_sha256"],
            "runner_sha256": self.config["observer_sha256"], "format": "flat-x86-64",
            "limits": limits,
        }
        if (type(size) is not int or not 8 <= size <= capacity or
                type(result.get("result_u64")) is not int or result["result_u64"] != size or
                any(type(result.get(k)) is not type(v) or result[k] != v for k, v in checks.items()) or
                type(output) is not bytes or len(output) != capacity or
                result.get("output_sha256") != sha(output) or output[size:] != b"\xa5" * (capacity - size)):
            raise ValueError("native archive observer rejected input or returned invalid custody/status")
        if any(p.read_bytes() != raw for p, raw in self.inputs.items()):
            raise ValueError("native archive selected inputs changed during execution")
        archive = output[:size]
        with Path(path).open("xb") as stream:
            stream.write(archive)
        invocation = self.directory / "calls" / (name + ".receipt.json")
        request = self.directory / "calls" / (name + ".request.json")
        names = ["hia.o"] if profile == "pure" else ["adapter.o", "policy.o"]
        recipe = {
            "schema": "codex.hia.native-archive-emission.v2", "status": "built", "backend": MODE,
            "module": name, "profile": profile, "member_count": len(objects),
            "kernel_receipt_sha256": self.kernel_sha256,
            "image_sha256": self.config["kernel_image_sha256"],
            "packet_sha256": sha(packet), "packet_bytes": len(packet),
            "output_capacity": capacity, "output_bytes": size, "archive_sha256": sha(archive),
            "output_buffer_sha256": sha(output), "invocation_sha256": sha(invocation.read_bytes()),
            "request_sha256": sha(request.read_bytes()), "abi_status": 0, "workspace_bytes": 0,
            "ar_invoked": False, "source_unchanged": True,
        }
        for index, (member, raw) in enumerate(zip(names, objects)):
            recipe.update({f"member{index}_name": member, f"member{index}_sha256": sha(raw),
                           f"member{index}_bytes": len(raw)})
        rendered = (json.dumps(recipe, indent=2, sort_keys=True) + "\n").encode()
        (self.directory / (name + ".json")).write_bytes(rendered)
        self.rows[name] = sha(rendered)
        return sha(rendered)

    def finish(self, expected):
        if list(self.rows) != list(expected):
            raise ValueError("native archive completed module inventory differs")
        if any(p.read_bytes() != raw for p, raw in self.inputs.items()):
            raise ValueError("native archive captured inputs changed before admission")
        receipt = {
            "schema": "codex.hia.native-archive-backend.v2", "status": "built", "backend": MODE,
            "revision": self.lock["revision"], "compiler_sha256": self.config["compiler_sha256"],
            "kernel_receipt_sha256": self.kernel_sha256, "kernel_object_sha256": self.kernel["object_sha256"],
            "kernel_image_sha256": self.kernel["image_sha256"],
            "observer_sha256": self.config["observer_sha256"],
            "observer_driver_sha256": self.config["observer_driver_sha256"],
            "selection_sha256": sha(self.inputs[self.config_path]), "module_count": len(self.rows),
            "modules": list(self.rows), "inputs_unchanged": True, "runtime_python": True,
            "runtime_ar": False, "whole_native_delivery_qualified": False,
            "host_owner": "Python framing/custody/receipts, unchanged object text copy and pinned disposable observer running the flat image",
            "native_owner": "HIA ELF admission, symbol index, deterministic archive headers/padding/copies",
        }
        receipt.update({key: sha(self.inputs[self.root / name]) for key, name in INPUTS.items()})
        receipt.update({"budget_" + key: value for key, value in LIMITS.items()})
        receipt.update({"recipe_" + name + "_sha256": digest for name, digest in self.rows.items()})
        raw = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
        (self.directory / "backend.json").write_bytes(raw)
        return sha(raw)
