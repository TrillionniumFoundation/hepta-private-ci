"""New named consumer of old, fully verified development target exports.

The original Direct loader is unchanged and authenticates its old exports.
This new callback is explicitly a different full/direct consumer. No request
is disguised as an old Direct request; no original private target is opened.
"""
import json
from pathlib import Path
import modal_finite_table as table
from mm4_target_cache import _immutable_targets, check_payload_receipt
import direct_target_cache as legacy
import hl_contract as C
from hl_io import read


class ExposedTargets:
    def __init__(self, root, public, owner_source, *, arm, retain, reader_source_sha, run_identity):
        self.root, self.public, self.owner_source = Path(root), public, owner_source
        self.arm, self.retain, self.run_identity = arm, retain, run_identity
        pins = json.loads(read(self.root / "metadata/JOINT_TARGET_INPUT_PINS.json")[0])
        self.exports = json.loads(read(self.root / "metadata/DIRECT_DEPENDENCIES.json")[0])
        self.binding = {"schema": "ndu.modal4.target-reader-binding.v1", "source_manifest_sha256": owner_source,
            "cohort_identity": public["cohort_identity"],
            "observation_identities": tuple(p.identity for p in public["packets"]),
            "target_manifest_sha256": table._digest(pins), "reader_source_sha256": reader_source_sha,
            "stage": "training"}
        self.binding_identity = table._digest(self.binding)
        self.target_law_identity = None; self.value = None; self.value_digest = None
        self.evidence = None; self.attempts = []; self.failed = False

    def emit(self, label, value):
        receipt = self.retain(label, value)
        if type(receipt) is not dict or receipt.get("durable") is not True:
            raise ValueError("Complete actual target-export return retention")
        return receipt

    def _load(self):
        # load_exports stores every full raw/parser return before validation.
        result = legacy.load_exports(self.exports, self.public, self.owner_source, retain=self.retain)
        original_cache = result["cache"]
        # These private field names are an explicitly pinned ABI of that source,
        # not a reconstructed target or a forged original cache request.
        value, binding = original_cache._value, original_cache._binding
        self.emit("paired.targets.original_loader_complete_plain_return", {
            "value": value, "original_binding": binding, "evidence": result["evidence"],
            "old_binding_values": result["binding_values"],
            "old_terminal_identity": result["expected_terminal_identity"],
            "old_cache_object_not_serialized_or_called": True})
        for key in ("source_manifest_sha256", "cohort_identity", "observation_identities", "target_manifest_sha256", "stage"):
            if binding[key] != self.binding[key]: raise ValueError("The identical authorized development law")
        _immutable_targets(value)
        self.value, self.value_digest = value, table._digest(value)
        self.target_law_identity = value["target_law_identity"]
        self.evidence = result["evidence"]
        if any(x["generation"] in original_cache._old_seals for x in self.attempts):
            raise ValueError("New science cannot reuse either historical Joint generation seal")

    def _consume(self, request, *, kind):
        if self.failed or len(self.attempts) >= 2: raise ValueError("Exactly two new endpoint cache returns, no retry")
        phase = C.RELEASE_PHASES[self.arm][len(self.attempts)]
        receipt = request["generation_receipt"]
        check_payload_receipt(receipt, phase_id=phase, kind=kind)
        if receipt.get("phase_id") != phase or receipt.get("run_identity") != self.run_identity:
            raise ValueError("Current paired normal and current phase receipt")
        generation = request["generation_seal"] if kind == "full" else request["generation_identity"]
        if any(x["generation"] == generation for x in self.attempts): raise ValueError("No repeated endpoint reuse")
        attempt = {"phase": phase, "generation": generation, "request": request, "returned": False}
        self.attempts.append(attempt)
        self.emit("paired.targets.cache_request", attempt)
        try:
            if self.value is None: self._load()
            if table._digest(self.value) != self.value_digest or table._digest(self.binding) != self.binding_identity:
                raise ValueError("Immutable original target return or new consumer binding changed")
            _immutable_targets(self.value)
            self.emit("paired.targets.complete_cache_return", self.value)
            attempt["returned"] = True
            return self.value
        except BaseException as exc:
            self.failed = True
            try:
                self.emit("paired.targets.failed_prefix", {"type": type(exc).__name__, "message": str(exc),
                    "attempts": tuple(self.attempts), "original_private_source_reads": 0})
            except BaseException as keep_error:
                exc.add_note("target failure retention also failed: " + repr(keep_error))
            raise

    def __call__(self, request):
        if (self.arm != "joint" or type(request) is not dict
                or set(request) != set(self.binding) | {"generation_seal", "generation_receipt"}
                or any(request[k] != v for k, v in self.binding.items())):
            raise ValueError("New actual full endpoint uses its own explicitly named target binding")
        return self._consume(request, kind="full")

    def reuse(self, request):
        fields = {"cohort_identity", "observation_identities", "generation_identity", "generation_receipt",
                  "source_manifest_sha256", "kind", "binding_identity"}
        if (self.arm != "direct" or type(request) is not dict or set(request) != fields
                or request["kind"] != "direct" or request["binding_identity"] != self.binding_identity
                or any(request[k] != self.binding[k] for k in
                       ("cohort_identity", "observation_identities", "source_manifest_sha256"))):
            raise ValueError("Independently generated Direct128 uses the new consumer binding")
        return self._consume(request, kind="direct")

    def record(self):
        return {"schema": "ndu.mm4.hard-lower.exposed-export-cache.v1", "arm": self.arm,
            "run_identity": self.run_identity,
            "binding": self.binding, "binding_identity": self.binding_identity,
            "target_law_identity": self.target_law_identity, "target_return_digest": self.value_digest,
            "attempts": tuple(self.attempts), "returned_reuses": sum(x["returned"] for x in self.attempts),
            "failed": self.failed, "full_export_reads": 0 if self.evidence is None else 3,
            "new_private_descriptor_or_payload_source_reads": 0, "new_target_codec_decodes": 0,
            "historical_original_source_reads": None if self.value is None else self.value["new_scientific_source_reads"],
            "current_first_export_read_after_complete_hard_seal": True,
            "previous_exposure_not_erased": True, "new_holdout_or_blind_training_claim": False}
