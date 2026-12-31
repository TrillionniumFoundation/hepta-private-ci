"""Frozen actual inputs plus a metadata/weights-only restore view."""
import copy
from pathlib import Path

from shared_capture_conditional_data_v1 import bank_contract as data
from shared_capture_conditional_data_v1.policy_inputs import (
    COMMON_KEYS, validate_common, validate_file_map, pin)
from shared_capture_conditional_selector_v1.native_runner import BINARY_PIN
from shared_capture_conditional_selector_v1.return_contract import sha
from .qualification_io import decoded, identity, read

DATA_FREEZE = "248ef289ae44395f31eb1bc013a990169437b67501fc3d6d164bc37d113edc1d"
SELECTOR_GENERATION = "384ca841151c9cd948baf0a8111fa14bfbdf710e050a452a5038917e93e90dff"
REQUESTS = ("davis:train:bear:w0000", "davis:validation:blackswan:w0000",
            "davis:test:bmx-trees:w0000", "davis:test:scooter-black:w0000")
REQUIRED = ("policy/POLICY_MANIFEST.json", "terminal/SCORER_MANIFEST.json",
    "train_bank.json", "native/stochastic_finite_ndu_probe",
    "original_collection/COLLECTION_SEAL.json", "original_collection/COLLECTOR_RECEIPT.json",
    "original_scoring/SCORER_RECEIPT.json", "native_evidence/QUALIFICATION.json",
    "native_evidence/FINAL_SCIENCE_RECEIPT.json", "native_evidence/SOURCE_FREEZE.json")

class ActualInputs:
    def __init__(self, root, manifest_sha):
        self.root = Path(root).resolve(strict=True); self.observed = {}
        raw = read(self.root/"ACTUAL_INPUTS.json", maximum=131072)
        if identity(raw)["sha256"] != manifest_sha: raise ValueError("externally frozen actual inputs")
        m = decoded(raw)
        expected = {"schema", "files", "data_source_sha256", "selector_source_generation",
            "model_family_generation", "bank_canonical_digest", "original_native_qualified",
            "new_data_collection_and_scoring_qualified", "science_execution_authorized"}
        if (set(m) != expected or m["schema"] != "hepta.conditional-selector-actual-inputs.v1"
                or m["data_source_sha256"] != DATA_FREEZE
                or m["selector_source_generation"] != SELECTOR_GENERATION
                or any(m[k] is not True for k in ("original_native_qualified",
                    "new_data_collection_and_scoring_qualified", "science_execution_authorized"))):
            raise ValueError("actual prerequisite authorization and generation")
        for key in ("model_family_generation", "bank_canonical_digest"): sha(m[key], key)
        if type(m["files"]) is not dict or not set(REQUIRED).issubset(m["files"]):
            raise ValueError("complete actual input inventory")
        for name, row in m["files"].items():
            p = Path(name)
            if p.is_absolute() or ".." in p.parts or str(p) != name or type(row) is not dict:
                raise ValueError("canonical actual input path")
            if (set(row) != {"bytes", "sha256"} or type(row["bytes"]) is not int
                    or not 0 < row["bytes"] <= 32*1024*1024): raise ValueError("bounded actual input")
            sha(row["sha256"], "input SHA")
        if m["files"]["native/stochastic_finite_ndu_probe"] != BINARY_PIN:
            raise ValueError("already qualified original native binary")
        self.manifest, self.pin = m, identity(raw)
        self.observed[str(self.root/"ACTUAL_INPUTS.json")] = self.pin

    def path(self, relative):
        if relative not in self.manifest["files"]: raise ValueError("undeclared input")
        return self.root/relative

    def pin_for(self, relative):
        return dict(self.manifest["files"][relative])

    def load(self, relative):
        raw = read(self.path(relative), self.pin_for(relative), maximum=32*1024*1024)
        self.observed[str(self.path(relative))] = self.pin_for(relative)
        return raw

    def verify_all_after_seal(self):
        for relative in self.manifest["files"]: self.load(relative)
        return dict(self.observed)

    def factory_arguments(self, native_directory):
        return dict(bank_path=self.path("train_bank.json"), bank_pin=self.pin_for("train_bank.json"),
            bank_canonical_digest=self.manifest["bank_canonical_digest"],
            model_generation=self.manifest["model_family_generation"], collector_sha=DATA_FREEZE,
            scorer_sha=DATA_FREEZE, selector_source_generation=SELECTOR_GENERATION,
            binary=self.path("native/stochastic_finite_ndu_probe"), native_directory=native_directory)

class RestoreInputs:
    """Same original manifest/bindings; no raw policy file exists in this private root."""
    def __init__(self, root, manifest_sha):
        self.root = Path(root).resolve(strict=True); self.read_log = []
        raw = read(self.root/"POLICY_MANIFEST.json")
        if identity(raw)["sha256"] != manifest_sha: raise ValueError("same policy descriptor")
        m = decoded(raw); rows = validate_common(m, DATA_FREEZE)
        if (set(m) != COMMON_KEYS | {"schema", "files", "model_assets", "model_asset_manifest",
                    "current_raw_views_are_separate_from_model_asset_provenance", "future_values_allowed"}
                or m["schema"] != "hepta.shared-conditional-policy-inputs.v1"
                or m["future_values_allowed"] is not False
                or m["model_asset_manifest"] != data.MODEL_INPUT_MANIFEST
                or m["current_raw_views_are_separate_from_model_asset_provenance"] is not True):
            raise ValueError("original metadata-only policy contract")
        validate_file_map(m["files"], ("PAST", "IMAGE"))
        if set(p.name for p in self.root.iterdir()) != {"POLICY_MANIFEST.json", "model_assets"}:
            raise ValueError("raw-free fresh process has only metadata and weights")
        self.model_assets_root = self.root/"model_assets"
        if (set(m["model_assets"]) != set(data.MODEL_ASSET_NAMES) or
                set(p.name for p in self.model_assets_root.iterdir()) != set(data.MODEL_ASSET_NAMES)):
            raise ValueError("same original model assets")
        self.observed = {str(self.root/"POLICY_MANIFEST.json"): identity(raw)}
        for name, value in m["model_assets"].items():
            pin(value); read(self.model_assets_root/name, value)
            self.observed[str(self.model_assets_root/name)] = value
        self.manifest_identity = identity(raw); self.manifest = m
        self.rows = {r["request_id"]: r for r in rows}
        self.source_digest = m["source_digest"]; self.feature_schema_digest = m["feature_schema_digest"]
        self.feature_verifications = 0; self.feature_verification_seconds = 0.0
        self.raw_attempts = 0

    def request(self, key):
        return copy.deepcopy(self.rows[key])

    def raw(self, *args):
        self.raw_attempts += 1
        raise ValueError("fresh restore cannot reread a raw request")

    def verify_unchanged(self):
        for name, value in self.observed.items(): read(name, value)
        return dict(self.observed)
