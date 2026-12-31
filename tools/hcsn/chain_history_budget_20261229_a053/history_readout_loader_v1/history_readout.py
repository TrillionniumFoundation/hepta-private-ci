"""Fixed consumption of the selected HCSN 2x28 field; no history generation.

No Stem, observer, Owner, training, solver, network, or adoption is invoked.
Raw scores/predictions require a separate finite numerical qualification.
"""
from dataclasses import dataclass, field
import hashlib
import io
from itertools import combinations_with_replacement
import json
from pathlib import Path
import platform
import sys
import zipfile
import numpy as np

VERSION = "a053.history-readout-loader.v1"
FIELD_SCHEMA = "a053.history-binary-terminal-field.v1"
FEATURE_SCHEMA = "a053.r2-hcsn24-history4-terminal.v1"
OUTPUT_SCHEMA = "a053.binary-margin-minus-plus.v1"
FEATURE_NAMES = tuple(
    ["u" + str(i) for i in range(4)]
    + ["u" + "".join(map(str, t))
       for t in combinations_with_replacement(range(4), 3)]
    + ["unknown_bayes", "clock_gate", "majority", "last"]
)
ARCHIVE_SHA256 = "715d0f2205d4563596202eb7e10667c95bdd277aba9616e67c0e40e00ea138e0"
FIELD_SHA256 = "e6e645cb60a8d5e6ba899f285800bd3d55cff0a5d60624157c95de4df7ee04b7"
SELECTION_SHA256 = "4c7b68549d470686cdc6c4c0a9210dd1bace41ddf3206f11a06a8870b3539126"
MAX_ROWS = 4096
EXPECTED_BINDING = {
    "schema": FIELD_SCHEMA, "version": 1, "loader_version": VERSION,
    "array": "hcsn_augmented", "shape": [2, 28], "dtype": "<f4",
    "row_order": ["minus", "plus"], "field_sha256": FIELD_SHA256,
    "archive_sha256": ARCHIVE_SHA256, "selection_sha256": SELECTION_SHA256,
    "output_schema": OUTPUT_SCHEMA, "feature_schema": FEATURE_SCHEMA,
    "feature_order": list(FEATURE_NAMES), "feature_dtype": "<f8",
    "feature_phase": "one_terminal_query_after_observations",
    "source_commit": "cd00163976b05174ff207b935dad3917942df479",
    "source_blobs": {
        "tools/hcsn/task_edit_20261230_r2/model.py":
            "f63d119e01a013e5ccc1db40a2bc39ee0de0bb77",
        "tools/hcsn/clock_organ_20261230/model.py":
            "d2abaebc56688a8695b4cabc3d2fe5634fb73208",
    },
    "source_artifact_commit": "7df9370e0c632f2ddf4288cd02ab5cccf7231c2b",
    "source_artifacts_sha256": {
        "fast": "2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187",
        "slow": "7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316",
    },
    "elapsed": 1.0,
    "extra_columns": ["unknown_bayes", "clock_gate", "majority", "last"],
    "majority_semantics": "sum_of_observed_signs_not_length_normalized",
    "arithmetic": "F64_two_dots_then_plus_minus", "zero_tie_class": -1,
    "producer_binding_is_execution_proof": False, "automatic_adoption": False,
}

class ContractError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def _require(condition, code):
    if not condition:
        raise ContractError(code)

def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")

def _sha(raw):
    return hashlib.sha256(raw).hexdigest()

def _pairs(pairs):
    value = {}
    for key, item in pairs:
        _require(key not in value, "JSON_DUPLICATE_KEY")
        value[key] = item
    return value

def _constant(value):
    raise ContractError("JSON_NONFINITE")

def _document(raw, limit):
    _require(type(raw) is bytes and 0 < len(raw) <= limit, "DOCUMENT_BYTES")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_constant=_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise ContractError("DOCUMENT_FORMAT") from error
    _require(type(value) is dict, "DOCUMENT_OBJECT")
    return value

def _binding(raw):
    value = _document(raw, 16384)
    _require(value.get("schema") == FIELD_SCHEMA, "BINDING_SCHEMA")
    _require(_canonical(value) == _EXPECTED_BINDING_CANONICAL,
             "BINDING_EXACT_IDENTITY")
    return _canonical(value)

def _field(value):
    _require(type(value) is np.ndarray, "FIELD_ARRAY")
    _require(value.shape == (2, 28), "FIELD_SHAPE")
    _require(value.dtype.str == "<f4", "FIELD_DTYPE")
    _require(np.isfinite(value).all(), "FIELD_NONFINITE")
    _require(np.array_equal(value[0], -value[1]), "FIELD_CENTERING")
    raw = value.tobytes(order="C")
    _require(_sha(raw) == FIELD_SHA256, "FIELD_IDENTITY")
    return raw

def validate_frozen_field(values):
    """Check the exact field array contract, without inference or adoption."""
    return _field(values)


def runtime_fingerprint():
    raw = Path(__file__).read_bytes()
    _require(len(raw) <= 131072, "IMPLEMENTATION_SIZE")
    _require(_sha(raw) == _IMPLEMENTATION_SHA256, "IMPLEMENTATION_CHANGED")
    return {
        "loader_version": VERSION, "implementation_sha256": _sha(raw),
        "numpy_version": np.__version__, "python": list(sys.version_info[:3]),
        "machine": platform.machine(), "byteorder": sys.byteorder,
        "arithmetic": "F64_two_dots_then_plus_minus",
        "BLAS_bit_identity_across_environments_claimed": False,
    }

@dataclass(frozen=True, slots=True)
class FeatureBatch:
    raw_f64: bytes
    rows: int
    binding_json: bytes

    def __post_init__(self):
        _require(type(self.rows) is int and 1 <= self.rows <= MAX_ROWS,
                 "FEATURE_ROW_COUNT")
        _require(type(self.raw_f64) is bytes
                 and len(self.raw_f64) == self.rows * 28 * 8, "FEATURE_BYTES")
        _binding(self.binding_json)
        _require(np.isfinite(self.values).all(), "FEATURE_NONFINITE")

    @property
    def values(self):
        return np.frombuffer(self.raw_f64, dtype="<f8").reshape(self.rows, 28)

    @property
    def identity(self):
        return _sha(_canonical({
            "schema": FEATURE_SCHEMA, "rows": self.rows,
            "binding": _sha(_binding(self.binding_json)),
        }) + self.raw_f64)

def bind_features(values, binding_json):
    """Bind supplied terminal features, without proving their production."""
    binding = _binding(binding_json)
    _require(type(values) is np.ndarray, "FEATURE_ARRAY")
    _require(values.dtype.str == "<f8", "FEATURE_DTYPE")
    _require(values.ndim == 2 and values.shape[1] == 28, "FEATURE_SHAPE")
    _require(1 <= values.shape[0] <= MAX_ROWS, "FEATURE_ROW_COUNT")
    _require(np.isfinite(values).all(), "FEATURE_NONFINITE")
    return FeatureBatch(values.tobytes(order="C"), int(values.shape[0]), binding)

@dataclass(frozen=True, slots=True)
class FrozenReadout:
    raw_f32: bytes
    binding_json: bytes
    _runtime_json: bytes = field(init=False, repr=False)
    _identity: str = field(init=False, repr=False)

    def __post_init__(self):
        _binding(self.binding_json)
        _require(type(self.raw_f32) is bytes and len(self.raw_f32) == 224,
                 "FIELD_BYTES")
        _field(self.weights)
        runtime = _canonical(runtime_fingerprint())
        identity = _sha(_canonical({
            "binding": _sha(_binding(self.binding_json)),
            "runtime": json.loads(runtime),
        }) + self.raw_f32)
        object.__setattr__(self, "_runtime_json", runtime)
        object.__setattr__(self, "_identity", identity)

    @property
    def weights(self):
        return np.frombuffer(self.raw_f32, dtype="<f4").reshape(2, 28)

    @property
    def identity(self):
        return self._identity

    @property
    def runtime_binding(self):
        return json.loads(self._runtime_json)

    def readout(self, features):
        _require(_canonical(runtime_fingerprint()) == self._runtime_json,
                 "RUNTIME_BINDING_CHANGED")
        _require(type(features) is FeatureBatch, "FEATURE_CONTRACT")
        _require(_binding(features.binding_json) == _binding(self.binding_json),
                 "FEATURE_BINDING")
        with np.errstate(over="raise", invalid="raise", under="ignore"):
            try:
                logits = np.matmul(features.values,
                                   self.weights.astype(np.float64).T)
                scores = logits[:, 1] - logits[:, 0]
            except FloatingPointError as error:
                raise ContractError("READOUT_NONFINITE") from error
        _require(np.isfinite(logits).all() and np.isfinite(scores).all(),
                 "READOUT_NONFINITE")
        predictions = np.where(scores > 0, 1, -1).astype(np.int8)
        return {
            "schema": OUTPUT_SCHEMA,
            "field_identity": self.identity,
            "runtime_binding": self.runtime_binding,
            "feature_identity": features.identity,
            "logits": np.frombuffer(logits.astype("<f8").tobytes(), dtype="<f8")
                .reshape(features.rows, 2),
            "scores": np.frombuffer(scores.astype("<f8").tobytes(), dtype="<f8"),
            "predictions": np.frombuffer(predictions.tobytes(), dtype="i1"),
            "numerical_admission": "not_assessed_by_this_readout_module",
            "online_history_generated": False,
            "automatic_adoption": False,
        }

def load_readout(archive_raw, selection_raw, binding_raw):
    binding = _binding(binding_raw)
    selection = _document(selection_raw, 16384)
    _require(selection.get("schema")
             == "a053.v34.retained-calibration-selection", "SELECTION_SCHEMA")
    _require(_sha(selection_raw) == SELECTION_SHA256, "SELECTION_IDENTITY")
    item = selection["representations"]["hcsn"]
    _require(
        item["selected"] == "candidate"
        and item["selected_field_array"] == "hcsn_augmented"
        and item["selected_field_sha256"] == FIELD_SHA256
        and item["candidate_eligible_for_next_stage"] is True
        and selection["field_archive_sha256"] == ARCHIVE_SHA256,
        "SELECTED_HCSN_ONLY",
    )
    _require(type(archive_raw) is bytes and 0 < len(archive_raw) <= 65536,
             "ARCHIVE_BYTES")
    # Reject all unpinned bytes before NPY header parsing or allocation.
    _require(_sha(archive_raw) == ARCHIVE_SHA256, "ARCHIVE_IDENTITY")
    try:
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
            infos = archive.infolist()
            names = [x.filename for x in infos]
            _require(1 <= len(infos) <= 16
                     and len(names) == len(set(names)), "ARCHIVE_MEMBERS")
            _require(all(
                not x.is_dir() and x.filename.endswith(".npy")
                and "/" not in x.filename and "\\" not in x.filename
                and not x.flag_bits & 1 and 0 <= x.file_size <= 4096
                for x in infos
            ) and sum(x.file_size for x in infos) <= 16384,
                "ARCHIVE_MEMBER_LIMIT")
            _require("hcsn_augmented.npy" in names, "ARCHIVE_SELECTED_MEMBER")
            array = np.load(io.BytesIO(archive.read("hcsn_augmented.npy")),
                            allow_pickle=False, max_header_size=1024)
    except (zipfile.BadZipFile, OSError, EOFError, ValueError) as error:
        if isinstance(error, ContractError):
            raise
        raise ContractError("ARCHIVE_FORMAT") from error
    field_raw = _field(array)
    return FrozenReadout(field_raw, binding)

# Bind this imported implementation and canonical contract before any API use.
_EXPECTED_BINDING_CANONICAL = _canonical(EXPECTED_BINDING)
_IMPLEMENTATION_BYTES = Path(__file__).read_bytes()
_require(len(_IMPLEMENTATION_BYTES) <= 131072, "IMPLEMENTATION_SIZE")
_IMPLEMENTATION_SHA256 = _sha(_IMPLEMENTATION_BYTES)
del _IMPLEMENTATION_BYTES
