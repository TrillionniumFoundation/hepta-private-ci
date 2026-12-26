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
