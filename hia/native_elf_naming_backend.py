"""Selected HIA ELF naming through the unchanged pinned disposable observer."""
import hashlib
import json
from pathlib import Path
import struct

import native_elf_remainders_backend as remainder_backend

MODE = "native-hia-elf-name-v2"
LEGACY = "gnu-objcopy-f0"
SCHEMA = "codex.hia.native-build.v5"
AUXILIARY = "native_elf_naming_kernel"
IMAGE_FORMAT = "flat-x86-64"
IMAGE_CUSTODY = "Python copies the admitted pinned object's .text unchanged"
CAPACITY = 1 << 20
LINK_FIELDS = ("naming_backend", "naming_backend_receipt_sha256", "naming_recipe_sha256")
INPUTS = {
    "naming_driver_sha256": "native_elf_naming_backend.py",
    "naming_cargo_helper_sha256": "cargo_native_elf_naming.rs",
    "naming_selection_sha256": "native_elf_naming.selection.json",
    "naming_source_sha256": "experimental/native_elf_naming/normalize.hepta",
    "naming_contract_sha256": "experimental/native_elf_naming/contract.json",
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
    if record["schema"] not in (SCHEMA, "codex.hia.native-build.v6"):
        return {}
    if record["schema"] == "codex.hia.native-build.v6" and record.get("object_naming") == LEGACY:
        return {"naming_backend": LEGACY}
    if record.get("object_naming") != MODE:
        raise ValueError("v5 requires its explicit native ELF naming backend")
    return {
        "naming_backend": MODE,
        "naming_backend_receipt_sha256": record["native_elf_naming_receipt_sha256"],
        "naming_recipe_sha256": row["naming_recipe_sha256"],
    }


class NativeElfNaming:
    def __init__(self, root, config_path, hepta, lock, assemble, object_source, profile, invoke, text_section):
        self.root, self.hepta, self.lock, self.invoke = Path(root), Path(hepta), lock, invoke
        self.text_section = text_section
        self.inputs = {self.root / name: (self.root / name).read_bytes() for name in INPUTS.values()}
        self.config_path = Path(config_path).resolve(strict=True)
        selected = self.config_path.read_bytes()
        canonical = self.inputs[self.root / INPUTS["naming_selection_sha256"]]
        if selected != canonical:
            raise ValueError("native ELF naming selection must equal the checked canonical selection bytes")
        self.inputs[self.config_path] = selected
        self.config = json.loads(selected)
        fields = {"schema", "backend", "revision", "compiler_sha256", "source_sha256",
                  "contract_sha256", "kernel_object_sha256", "kernel_image_sha256", "image_format",
                  "observer_sha256", "observer_driver_sha256", "remainder_selection_sha256"}
        if (set(self.config) != fields or
                self.config["schema"] != "codex.hia.native-elf-naming-selection.v3" or
                self.config["image_format"] != IMAGE_FORMAT or
                self.config["backend"] != MODE or self.config["revision"] != lock["revision"] or
                self.config["compiler_sha256"] != lock["bootstrap_sha256"] or
                lock["target"] != "x86_64-unknown-linux-gnu" or AUXILIARY in lock["modules"]):
            raise ValueError("native ELF naming selection, target or auxiliary inventory differs")
        self.source = self.inputs[self.root / INPUTS["naming_source_sha256"]]
        contract = self.inputs[self.root / INPUTS["naming_contract_sha256"]]
        if sha(self.source) != self.config["source_sha256"] or sha(contract) != self.config["contract_sha256"]:
            raise ValueError("native ELF naming source or contract differs from explicit selection")
        self.observer = self.hepta / "tools/hia_selfhost_child.py"
        self.observer_driver = self.hepta / "tools/qualify_hia_selfhost.py"
        for key, path in [("observer_sha256", self.observer), ("observer_driver_sha256", self.observer_driver)]:
            raw = path.read_bytes()
            if sha(raw) != self.config[key]:
                raise ValueError("native ELF naming observer differs from the selected pinned source")
            self.inputs[path] = raw
        checked = assemble(self.source)
        self.core_sha256 = checked.sha256
        profile({"modules": [AUXILIARY]}, AUXILIARY, checked.as_dict())
        self.prepared = object_source(self.source, checked.as_dict())
        self.remainders = remainder_backend.NativeElfRemainders(
            self.root, self.hepta, lock, assemble, object_source, profile, invoke, text_section)
        remainder_selection = self.remainders.inputs[self.root / "native_elf_remainders.selection.json"]
        if sha(remainder_selection) != self.config["remainder_selection_sha256"]:
            raise ValueError("native ELF remainder selection differs from the selected naming bundle")
        self.inputs.update(self.remainders.inputs)
        self.rows = {}
        self.directory = None

    def build(self, output, compiler, compile_stage, inspect_object, compile_mode, producer_receipt=None):
        output, compiler = Path(output), Path(compiler)
        compiler_bytes = compiler.read_bytes()
        if sha(compiler_bytes) != self.config["compiler_sha256"]:
            raise ValueError("native ELF naming compiler differs from the selected qualified B3")
        self.inputs[compiler] = compiler_bytes
        self.output = output
        self.directory = output / "native-elf-naming"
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
            raise ValueError("fresh native ELF naming object differs from selected qualified bytes")
        image_bytes = self.text_section(raw)
        if (type(image_bytes) is not bytes
                or sha(image_bytes) != self.config["kernel_image_sha256"]
                or sha(image_bytes) != inventory["text_sha256"]
                or image_bytes != raw[inventory["text_offset"]:inventory["text_offset"] + inventory["text_bytes"]]):
            raise ValueError("fresh native ELF naming flat image differs from selected object text")
        self.image = self.directory / "kernel.image.bin"
        with self.image.open("xb") as stream:
            stream.write(image_bytes)
        self.inputs[obj] = raw
        self.inputs[self.image] = image_bytes
        compilation_raw = (json.dumps(compilation, indent=2, sort_keys=True) + "\n").encode()
        (self.directory / "kernel-compilation.json").write_bytes(compilation_raw)
        self.kernel = {
            "schema": "codex.hia.native-elf-naming-kernel.v2", "status": "built",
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
                raise ValueError("native source ELF naming kernel requires its producer receipt")
            self.kernel["native_producer_receipt_sha256"] = producer_receipt
        elif compile_mode != "native-selfhost":
            raise ValueError("native ELF naming kernel requires an actual native compiler")
        kernel_raw = (json.dumps(self.kernel, indent=2, sort_keys=True) + "\n").encode()
        (self.directory / "kernel.json").write_bytes(kernel_raw)
        self.kernel_sha256 = sha(kernel_raw)

    def emit(self, name, path, original_path, symbol, profile):
        profiles = {"borrowed-buffers-u32-v1": 1, "u64-pair-to-u64-v1": 2}
        if self.directory is None or name in self.rows or profile not in profiles:
            raise ValueError("native ELF naming was not built or module/profile repeats")
        if (not isinstance(symbol, str) or not symbol.startswith("codex_hia_") or
                not 11 <= len(symbol) <= 127 or
                any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in symbol[10:])):
            raise ValueError("native ELF naming symbol is outside the closed profile")
        original_path = Path(original_path)
        original = original_path.read_bytes()
        if not 64 <= len(original) <= CAPACITY:
            raise ValueError("native ELF naming object extent differs")
        name_bytes = symbol.encode("ascii")
        packet = struct.pack("<QQQQ", 1, profiles[profile], len(original), len(name_bytes)) + name_bytes + original
        capacity = len(packet)
        if capacity > CAPACITY:
            raise ValueError("ELF naming input/output exceeds the unchanged observer budget")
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
        if (type(size) is not int or not 64 <= size <= capacity or
                type(result.get("result_u64")) is not int or result["result_u64"] != size or
                any(type(result.get(k)) is not type(v) or result[k] != v for k, v in checks.items()) or
                type(output) is not bytes or len(output) != capacity or
                result.get("output_sha256") != sha(output) or output[size:] != b"\xa5" * (capacity - size)):
            raise ValueError("native ELF naming observer rejected input or returned invalid custody/status")
        if original_path.read_bytes() != original or any(p.read_bytes() != raw for p, raw in self.inputs.items()):
            raise ValueError("native ELF naming inputs changed during execution")
        named = output[:size]
        with Path(path).open("xb") as stream:
            stream.write(named)
        self.inputs[original_path] = original
        self.inputs[Path(path)] = named
        invocation = self.directory / "calls" / (name + ".receipt.json")
        request = self.directory / "calls" / (name + ".request.json")
        recipe = {
            "schema": "codex.hia.native-elf-naming-emission.v2", "status": "built", "backend": MODE,
            "module": name, "entry_profile": profile, "symbol": symbol,
            "kernel_receipt_sha256": self.kernel_sha256,
            "image_sha256": self.config["kernel_image_sha256"],
            "input_object_sha256": sha(original), "input_object_bytes": len(original),
            "packet_sha256": sha(packet), "packet_bytes": len(packet),
            "output_capacity": capacity, "output_bytes": size, "object_sha256": sha(named),
            "output_buffer_sha256": sha(output), "invocation_sha256": sha(invocation.read_bytes()),
            "request_sha256": sha(request.read_bytes()), "abi_status": 0, "workspace_bytes": 0,
            "objcopy_invoked": False, "source_unchanged": True,
            "removed_empty_relocation": profile == "u64-pair-to-u64-v1",
        }
        rendered = (json.dumps(recipe, indent=2, sort_keys=True) + "\n").encode()
        (self.directory / (name + ".json")).write_bytes(rendered)
        self.rows[name] = sha(rendered)
        return sha(rendered)

    def finish(self, expected):
        if list(self.rows) != list(expected):
            raise ValueError("native ELF naming completed module inventory differs")
        if any(p.read_bytes() != raw for p, raw in self.inputs.items()):
            raise ValueError("native ELF naming captured inputs changed before admission")
        receipt = {
            "schema": "codex.hia.native-elf-naming-backend.v3", "status": "built", "backend": MODE,
            "revision": self.lock["revision"], "compiler_sha256": self.config["compiler_sha256"],
            "remainder_backend_receipt_sha256": self.remainders.finish(),
            "kernel_receipt_sha256": self.kernel_sha256, "kernel_object_sha256": self.kernel["object_sha256"],
            "kernel_image_sha256": self.kernel["image_sha256"],
            "observer_sha256": self.config["observer_sha256"],
            "observer_driver_sha256": self.config["observer_driver_sha256"],
            "selection_sha256": sha(self.inputs[self.config_path]), "module_count": len(self.rows),
            "modules": list(self.rows), "inputs_unchanged": True, "runtime_python": True,
            "runtime_objcopy": False, "whole_native_delivery_qualified": False,
            "host_owner": "Python framing/custody/receipts, unchanged object text copy and pinned disposable observer running the flat image",
            "native_owner": "HIA closed ELF admission, symbol naming, empty scalar relocation removal and output bytes",
        }
        receipt.update({key: sha(self.inputs[self.root / name]) for key, name in INPUTS.items()})
        receipt.update({"budget_" + key: value for key, value in LIMITS.items()})
        receipt.update({"recipe_" + name + "_sha256": digest for name, digest in self.rows.items()})
        raw = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
        (self.directory / "backend.json").write_bytes(raw)
        return sha(raw)
