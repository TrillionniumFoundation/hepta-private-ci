"""MiniLM-only bindings over the unchanged bounded ReaderBook/loaded-epoch engine."""
from pathlib import Path
import sys
import types
import recovered_runtime as old
import rescore_runtime as base

need = base.need


class MiniLmEpoch(base.Epoch):
    def __init__(self, source, output, binding, local_pins, deadline, final_deadline):
        super().__init__(source, output, {}, {}, deadline, final_deadline)
        self.binding = binding
        self.local_pins = local_pins
        self.allowed = tuple(Path(p) for p in binding["allowed_roots"])
        need(1 <= len(self.allowed) <= 8 and all(
            p.is_absolute() and p.resolve(strict=True) == p for p in self.allowed),
            "explicit_current_minilm_runtime_roots")
        self.obs["profile"] = "English L6/384, CPUExecutionProvider, actual current epoch"
        self.obs["historical_torch_epoch_reused"] = False

    def preflight(self):
        b = self.binding
        need(b["schema"] == "hepta.minilm.current-runtime-binding.v1"
             and b["actual"] is True and not self.expected, "actual_runtime_binding_once")
        p = b["python"]
        need(sys.executable == p["executable"] and sys.prefix == p["prefix"]
             and sys.exec_prefix == p["exec_prefix"] and sys.version == p["version"]
             and sys.byteorder == "little", "current_interpreter_identity")
        need(set(b["versions"]) == {"numpy", "onnxruntime", "tokenizers"}
             and b["versions"] == {"numpy": "2.3.5", "onnxruntime": "1.24.1",
                                    "tokenizers": "0.22.1"}, "declared_cpython314_candidate_package_versions")
        need(type(b["files"]) is dict and 1 <= len(b["files"]) <= 2048
             and len(b["critical"]) <= 32 and len(b["aliases"]) <= 32,
             "bounded_complete_runtime_catalog")
        self.expected = dict(b["files"])
        for name, pin in self.local_pins.items():
            need(name not in self.expected, "source_and_runtime_catalog_disjoint")
            self.expected[name] = pin
        need(len(self.expected) <= 2048, "combined_loaded_catalog_cap")
        for name, pin in self.expected.items():
            need(type(pin) is dict and set(pin) == {"bytes", "sha256"}
                 and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 512 << 20
                 and len(pin["sha256"]) == 64 and all(c in "0123456789abcdef"
                    for c in pin["sha256"]) and str(self._target(Path(name))) == name,
                 "exact_canonical_catalog_row")
        for logical, row in b["aliases"].items():
            target = old.links(Path(logical), row["links"])
            need(str(target) == row["resolved"] and row["resolved"] in self.expected,
                 "explicit_runtime_alias_target")
            self.logical[logical] = str(target)
        need(p["executable"] in self.logical or p["executable"] in self.expected,
             "actual_python_in_catalog")
        need(set(b["critical"]) <= set(self.expected)
             and len(set(b["critical"])) == len(b["critical"])
             and b["critical"], "fixed_critical_preimport_set")
        # The approved catalog covers every possible loaded file. All its bytes
        # are checked before any third-party import; no discovery blesses itself.
        for name in sorted(self.expected):
            self._file(name, self.obs["preflight"])
        self._critical_links()
        need(all(not x["cleanup_errors"] for x in self.obs["readers"]), "preflight_closed")

    def _critical_links(self):
        for logical, row in self.binding["aliases"].items():
            need(str(old.links(Path(logical), row["links"])) == self.logical[logical],
                 "stable_current_minilm_alias")

    def _modules(self):
        table = dict(sys.modules)
        need(len(table) <= base.MODULE_CAP and not any(
            n == "torch" or n.startswith("torch.") for n in table), "minilm_no_torch_dependency")
        rows = {}
        for name, module in sorted(table.items()):
            if name == "__mp_main__":
                main = table.get("__main__")
                need(module is main and type(main) is types.ModuleType
                     and vars(main).get("__file__") == str(self.source / "minilm_start.py"),
                     "only_exact_multiprocessing_main_alias")
                rows[name] = {"kind": "alias", "target": "__main__"}
            else:
                rows[name] = self._module(name, module, table)
            if rows[name].get("kind") == "file":
                need(rows[name]["file"] in self.expected, "loaded_file_in_approved_catalog")
        return rows

    def _maps(self):
        row = super()._maps()
        need(set(row["files"]) <= set(self.expected), "mapped_file_in_approved_catalog")
        return row

    def imports_complete(self, numpy, ort, tokenizers):
        modules = {"numpy": numpy, "onnxruntime": ort, "tokenizers": tokenizers}
        need({k: v.__version__ for k, v in modules.items()} == self.binding["versions"],
             "actual_package_versions")
        need(ort.get_available_providers() == self.binding["available_providers"]
             and "CPUExecutionProvider" in ort.get_available_providers(),
             "observed_provider_inventory")
        for name, module in modules.items():
            need(str(self._target(Path(vars(module)["__file__"]))) ==
                 self.binding["module_origins"][name], "fixed_package_origin:" + name)
