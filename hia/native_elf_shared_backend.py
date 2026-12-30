"""Explicit native shared linking for closed, single-export HIA product objects.

The kernel is repository-owned HIA source, compiled by the unchanged locked
Hepta B3. Python admits selection identities, copies the admitted object's text
to a flat executable image, transports bounded windows, and writes receipts.
It never generates ELF output, invokes ld, or falls back after selection.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

MODE = "native-hia-elf-shared-stream-v1"
LEGACY = "gnu-ld-shared"
FD_BOUNDARY = "gnu-ld-fd-boundary"  # Historical receipts only; selected FD routes now require MODE.
SCHEMA = "codex.hia.native-build.v6"
AUXILIARY = "native_elf_shared_kernel"
CAPACITY = 1 << 20
LINK_FIELDS = ("shared_backend", "shared_backend_receipt_sha256",
               "shared_raw_recipe_sha256", "shared_named_recipe_sha256")
INPUTS = {
    "shared_driver_sha256": "native_elf_shared_backend.py",
    "shared_cargo_helper_sha256": "cargo_native_elf_shared.rs",
    "shared_fd_driver_sha256": "native_elf_shared_fd.py",
    "shared_fd_cargo_helper_sha256": "cargo_native_elf_shared_fd.rs",
    "shared_selection_sha256": "native_elf_shared.selection.json",
    "shared_source_sha256": "experimental/native_elf_shared_stream/link_shared_stream.hepta",
    "shared_contract_sha256": "experimental/native_elf_shared_stream/contract.json",
    "shared_observer_sha256": "experimental/native_elf_shared_stream/child.py",
    "shared_observer_driver_sha256": "experimental/native_elf_shared_stream/execute.py",
}
LIMITS = {
    "cpu_seconds": 10, "wall_seconds": 20, "address_bytes": 256 << 20,
    "stack_bytes": 8 << 20, "file_bytes": 16 << 20, "descriptors": 32,
    "core_bytes": 0, "core_dumpable": False, "input_buffer_bytes": CAPACITY,
    "output_buffer_bytes": CAPACITY, "workspace_buffer_bytes": CAPACITY,
    "source_artifact_bytes": CAPACITY + 1024, "source_tail_bytes": 1024,
    "total_artifact_derived_upper_bound": 2 * CAPACITY, "symbol_name_bytes": 255,
    "per_segment_reset": False,
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate native shared field")
        result[key] = value
    return result


def rendered(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def link_fields(record, row):
    if record["schema"] != SCHEMA:
        return {}
    return {"shared_backend": MODE,
            "shared_backend_receipt_sha256": record["native_elf_shared_receipt_sha256"],
            "shared_raw_recipe_sha256": row["shared_raw_recipe_sha256"],
            "shared_named_recipe_sha256": row["shared_named_recipe_sha256"]}


class NativeElfShared:
    def __init__(self, root, config_path, hepta, lock, assemble, object_source,
                 profile, text_section, archive_member):
        self.root, self.hepta, self.lock = Path(root), Path(hepta), lock
        self.text_section, self.archive_member = text_section, archive_member
        self.inputs = {self.root / name: (self.root / name).read_bytes() for name in INPUTS.values()}
        self.config_path = Path(config_path).resolve(strict=True)
        selected = self.config_path.read_bytes()
        canonical = self.inputs[self.root / INPUTS["shared_selection_sha256"]]
        if selected != canonical:
            raise ValueError("native shared selection differs from checked canonical bytes")
        self.inputs[self.config_path] = selected
        self.config = json.loads(selected, object_pairs_hook=unique)
        fields = {"schema", "backend", "source_repository", "source_origin_commit",
                  "revision", "compiler_sha256", "source_sha256", "contract_sha256",
                  "kernel_object_sha256", "kernel_image_sha256",
                  "observer_sha256", "observer_driver_sha256",
                  "compiler_observer_sha256", "compiler_observer_driver_sha256"}
        if (set(self.config) != fields
                or self.config["schema"] != "codex.hia.native-elf-shared-selection.v1"
                or self.config["backend"] != MODE
                or self.config["source_repository"] != "hepta-private-ci"
                or self.config["source_origin_commit"] != "0856c86d470a65c2d9fbff7b8f2900f0fd134978"
                or self.config["revision"] != lock["revision"]
                or self.config["compiler_sha256"] != lock["bootstrap_sha256"]
                or lock["target"] != "x86_64-unknown-linux-gnu"
                or AUXILIARY in lock["modules"]):
            raise ValueError("native shared selection, compiler pin or auxiliary inventory differs")
        for key, field in [("source_sha256", "shared_source_sha256"),
                           ("contract_sha256", "shared_contract_sha256"),
                           ("observer_sha256", "shared_observer_sha256"),
                           ("observer_driver_sha256", "shared_observer_driver_sha256")]:
            if sha(self.inputs[self.root / INPUTS[field]]) != self.config[key]:
                raise ValueError("native shared selected " + key + " differs")
        self.compiler_observers = {
            "compiler_observer_sha256": self.hepta / "tools/hia_selfhost_child.py",
            "compiler_observer_driver_sha256": self.hepta / "tools/qualify_hia_selfhost.py",
        }
        for key, path in self.compiler_observers.items():
            raw = path.read_bytes()
            if sha(raw) != self.config[key]:
                raise ValueError("pinned compiler observer differs")
            self.inputs[path] = raw
        self.source = self.inputs[self.root / INPUTS["shared_source_sha256"]]
        checked = assemble(self.source)
        self.core_sha256 = checked.sha256
        profile({"modules": [AUXILIARY]}, AUXILIARY, checked.as_dict())
        self.prepared = object_source(self.source, checked.as_dict())
        path = self.root / INPUTS["shared_observer_driver_sha256"]
        spec = importlib.util.spec_from_file_location("codex_native_shared_observer_driver", path)
        self.observer_driver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.observer_driver)
        self.rows, self.directory = {}, None

    def unchanged(self):
        if any(path.read_bytes() != before for path, before in self.inputs.items()):
            raise ValueError("native shared captured input changed")

    def build(self, output, compiler, compile_stage, inspect_object, compile_mode, producer_receipt=None):
        output, compiler = Path(output), Path(compiler)
        compiler_bytes = compiler.read_bytes()
        if sha(compiler_bytes) != self.config["compiler_sha256"]:
            raise ValueError("native shared compiler differs from actual selected B3")
        self.inputs[compiler] = compiler_bytes
        self.output = output
        self.directory = output / "native-elf-shared"
        self.directory.mkdir(mode=0o700)
        (self.directory / "calls").mkdir(mode=0o700)
        for name, key in [("selection.json", None), ("observer.py", "shared_observer_sha256"),
                          ("observer-driver.py", "shared_observer_driver_sha256")]:
            raw = self.inputs[self.config_path] if key is None else self.inputs[self.root / INPUTS[key]]
            (self.directory / name).write_bytes(raw)
        for key, name in [("compiler_observer_sha256", "compiler-observer.py"),
                          ("compiler_observer_driver_sha256", "compiler-observer-driver.py")]:
            (self.directory / name).write_bytes(self.inputs[self.compiler_observers[key]])
        obj, compilation = compile_stage(output, AUXILIARY, compiler, self.prepared, output_extension=".o")
        raw = obj.read_bytes()
        inventory = inspect_object(raw)
        if sha(raw) != self.config["kernel_object_sha256"]:
            raise ValueError("fresh native shared object differs from selected qualified bytes")
        image_bytes = self.text_section(raw)
        if sha(image_bytes) != self.config["kernel_image_sha256"]:
            raise ValueError("native shared object text differs from selected flat image")
        self.image = self.directory / "kernel.image.bin"
        self.image.write_bytes(image_bytes)
        self.inputs[obj], self.inputs[self.image] = raw, image_bytes
        compilation_raw = rendered(compilation)
        (self.directory / "kernel-compilation.json").write_bytes(compilation_raw)
        kernel = {
            "schema": "codex.hia.native-elf-shared-kernel.v1", "status": "built", "backend": MODE,
            "source_repository": self.config["source_repository"],
            "source_origin_commit": self.config["source_origin_commit"],
            "compile_mode": compile_mode, "compiler_sha256": sha(compiler_bytes),
            "source_sha256": sha(self.source), "prepared_source_sha256": sha(self.prepared),
            "core_sha256": self.core_sha256, "object_sha256": sha(raw), "object_bytes": len(raw),
            "image_sha256": sha(image_bytes), "image_bytes": len(image_bytes),
            "compilation_sha256": sha(compilation_raw), "entry_profile": "borrowed-buffers-u32-v1",
            "auxiliary": AUXILIARY, "source_unchanged": True, "object_inventory": inventory,
            "bootstrap": "this build's actual locked B1/B2/B3", "ld_invoked": False,
            "image_custody": "Python copies .text from the admitted selected native object without changing bytes",
            "whole_native_delivery_qualified": False,
        }
        if compile_mode == "native-selfhost-source-bundle-v1":
            if not producer_receipt:
                raise ValueError("native source shared kernel requires its producer receipt")
            kernel["native_producer_receipt_sha256"] = producer_receipt
        elif compile_mode != "native-selfhost":
            raise ValueError("native shared kernel requires an actual native compiler")
        self.unchanged()
        raw = rendered(kernel)
        (self.directory / "kernel.json").write_bytes(raw)
        self.kernel, self.kernel_sha256 = kernel, sha(raw)

    def emit(self, name, kind, path, obj, symbol, *, archive=None, archive_backend=None, archive_recipe=None):
        if (self.directory is None or name not in self.lock["modules"]
                or kind not in ("raw", "namespaced")
                or kind in self.rows.get(name, {})):
            raise ValueError("native shared module/kind inventory differs")
        if symbol != ("f0" if kind == "raw" else "codex_hia_" + name):
            raise ValueError("native shared public symbol differs")
        obj, path = Path(obj), Path(path)
        original = self.observer_driver.bounded(obj, CAPACITY + 1024)
        archive_raw = None
        if kind == "raw":
            if archive is not None or archive_backend is not None or archive_recipe is not None:
                raise ValueError("raw shared link cannot claim archive inputs")
        else:
            if archive is None or archive_backend not in ("gnu-ar-crsD", "native-hia-ar-v1"):
                raise ValueError("named shared link requires its actual archive identity")
            archive = Path(archive)
            archive_raw = self.observer_driver.bounded(archive, 2 * CAPACITY)
            if self.archive_member(archive_raw) != original:
                raise ValueError("named shared selected archive member differs")
            if archive_backend == "native-hia-ar-v1":
                if not archive_recipe:
                    raise ValueError("selected archive requires the completed native recipe")
                archive_receipt = self.output / "native-archive" / (name + ".json")
                encoded = archive_receipt.read_bytes()
                value = json.loads(encoded, object_pairs_hook=unique)
                if (sha(encoded) != archive_recipe or value.get("status") != "built"
                        or value.get("module") != name or value.get("profile") != "pure"
                        or value.get("member0_sha256") != sha(original)
                        or value.get("archive_sha256") != sha(archive_raw)):
                    raise ValueError("native archive recipe/object/input disagreement")
            elif archive_recipe is not None:
                raise ValueError("legacy archive cannot claim native recipe")
        call_name = name + "-" + kind
        directory = self.directory / "calls" / call_name
        self.unchanged()
        driver, data = self.observer_driver.invoke(self.image, self.config["kernel_image_sha256"], obj, directory)
        if (self.observer_driver.bounded(obj, CAPACITY + 1024) != original
                or archive is not None and self.observer_driver.bounded(archive, 2 * CAPACITY) != archive_raw):
            raise ValueError("shared link input object or archive changed")
        self.unchanged()
        invocation_raw = (directory / "invocation.json").read_bytes()
        invocation = json.loads(invocation_raw, object_pairs_hook=unique)
        if sha(data) != invocation["output_sha256"]:
            raise ValueError("shared complete output changed")
        with path.open("xb") as stream:
            stream.write(data)
        recipe = {
            "schema": "codex.hia.native-elf-shared-emission.v1", "status": "built",
            "backend": MODE, "module": name, "kind": kind, "symbol": symbol,
            "kernel_receipt_sha256": self.kernel_sha256,
            "image_sha256": self.config["kernel_image_sha256"],
            "source_object": obj.name, "source_object_sha256": sha(original),
            "source_object_bytes": len(original), "source_prefix_bytes": min(CAPACITY, len(original)),
            "source_tail_bytes": max(0, len(original) - CAPACITY),
            "library": path.name, "library_sha256": sha(data), "library_bytes": len(data),
            "invocation_sha256": sha(invocation_raw),
            "driver_receipt_sha256": sha((directory / "driver.json").read_bytes()),
            "request_sha256": sha((directory / "request.json").read_bytes()),
            "chunk_count": len(invocation["chunks"]), "pid": invocation["pid"],
            "process_start_ticks": invocation["process_start_ticks"],
            "source_unchanged": True, "complete_output_only": True,
            "ld_invoked": False, "per_segment_limit_reset": False,
            "input_kind": "native-archive-member" if archive_backend == "native-hia-ar-v1" else "object",
        }
        if archive is not None:
            recipe.update(archive_backend=archive_backend, archive=archive.name,
                          archive_sha256=sha(archive_raw), archive_bytes=len(archive_raw),
                          archive_member="hia.o", archive_member_sha256=sha(original))
            if archive_recipe is not None:
                recipe["archive_recipe_sha256"] = archive_recipe
        for index, chunk in enumerate(invocation["chunks"]):
            encoded = rendered(chunk)
            (directory / ("chunk" + str(index) + ".json")).write_bytes(encoded)
            recipe["chunk" + str(index) + "_sha256"] = sha(encoded)
        raw = rendered(recipe)
        (self.directory / (call_name + ".json")).write_bytes(raw)
        self.rows.setdefault(name, {})[kind] = sha(raw)
        return sha(raw)

    def finish(self, expected):
        if list(self.rows) != list(expected) or any(list(row) != ["raw", "namespaced"] for row in self.rows.values()):
            raise ValueError("native shared completed locked inventory differs")
        self.unchanged()
        receipt = {
            "schema": "codex.hia.native-elf-shared-backend.v1", "status": "built", "backend": MODE,
            "source_repository": self.config["source_repository"],
            "source_origin_commit": self.config["source_origin_commit"],
            "revision": self.lock["revision"], "compiler_sha256": self.config["compiler_sha256"],
            "kernel_receipt_sha256": self.kernel_sha256,
            "kernel_object_sha256": self.config["kernel_object_sha256"],
            "kernel_image_sha256": self.config["kernel_image_sha256"],
            "selection_sha256": sha(self.inputs[self.config_path]), "module_count": len(self.rows),
            "recipe_count": 2 * len(self.rows), "modules": list(self.rows), "inputs_unchanged": True,
            "runtime_python": True, "runtime_ld": False, "whole_native_delivery_qualified": False,
            "operation_budget_scope": "one child CPU limit and one cumulative invocation wall deadline for all windows",
            "host_owner": "Python selection/custody, admitted text copy, byte transport, restricted observer and receipts",
            "native_owner": "repository HIA pure and closed FD ELF admission, internal relocation, hash tables, complete ET_DYN layout and every output byte",
            "remaining_ld_boundaries": ["B0 seed"],
        }
        receipt.update({key: sha(self.inputs[self.root / name]) for key, name in INPUTS.items()})
        receipt.update({key: self.config[key] for key in self.compiler_observers})
        receipt.update({"budget_" + key: value for key, value in LIMITS.items()})
        for name, kinds in self.rows.items():
            for kind, digest in kinds.items():
                receipt["recipe_" + name + "_" + kind + "_sha256"] = digest
        raw = rendered(receipt)
        (self.directory / "backend.json").write_bytes(raw)
        return sha(raw)
