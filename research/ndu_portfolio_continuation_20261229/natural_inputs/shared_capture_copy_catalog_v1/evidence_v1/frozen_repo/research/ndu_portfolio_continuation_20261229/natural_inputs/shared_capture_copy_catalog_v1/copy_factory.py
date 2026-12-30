"""Concrete frozen-bank factory. Its file access occurs only after paid admission."""
import copy
import hashlib
import json
from pathlib import Path
import time

from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
from .copy_selector import CopyConditionalSelector, objective_manifest
from .copy_native import CopyStochasticRunner
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha

CONTRACT_SHA = "d8a6cd3e6695cdcb01eebb0aae8f9820950206027f6acf507d895a16cf04dd69"


def strict_bank(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate bank JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: (
        _ for _ in ()).throw(ValueError("finite bank JSON")))


class FrozenCopySelectorFactory:
    def __init__(self, bank_path, bank_pin, bank_canonical_digest, model_generation,
                 collector_sha, scorer_sha, selector_source_generation, binary, native_directory):
        if (type(bank_pin) is not dict or set(bank_pin) != {"bytes", "sha256"}
                or type(bank_pin["bytes"]) is not int or not 0 < bank_pin["bytes"] <= 1_048_576):
            raise ValueError("bounded exact train-only bank identity")
        for value in (bank_pin["sha256"], bank_canonical_digest, model_generation,
                      collector_sha, scorer_sha, selector_source_generation):
            sha(value, "externally frozen actual provenance")
        self.bank_path, self.bank_pin = Path(bank_path), copy.deepcopy(bank_pin)
        self.bank_canonical_digest = bank_canonical_digest
        self.model_generation = model_generation
        self.collector_sha, self.scorer_sha = collector_sha, scorer_sha
        self.source_generation = selector_source_generation
        self.binary, self.native_directory = binary, native_directory
        self.objective_digest = digest(objective_manifest(model_generation,
                                       bank_canonical_digest, selector_source_generation))
        self.attempted, self.history = False, []

    def __call__(self):
        if self.attempted:
            raise ValueError("one paid factory attempt; no free reconstruction retry")
        self.attempted = True
        start = time.perf_counter()
        row = {"phase": "ENTER", "passed": False, "bank_pin": self.bank_pin,
               "native_calls_by_factory": 0, "model_calls_by_factory": 0}
        self.history.append(row)
        try:
            path = self.bank_path
            if path.is_symlink() or not path.is_file():
                raise ValueError("regular frozen train-only bank")
            before = path.stat()
            if before.st_size != self.bank_pin["bytes"]:
                raise ValueError("bank size changed")
            raw = path.read_bytes()
            after = path.stat()
            keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns")
            if (any(getattr(before, key) != getattr(after, key) for key in keys)
                    or len(raw) != before.st_size
                    or hashlib.sha256(raw).hexdigest() != self.bank_pin["sha256"]):
                raise ValueError("train bank changed during paid read")
            bank = strict_bank(raw)
            if digest(bank) != self.bank_canonical_digest:
                raise ValueError("raw file and logical bank identities disagree")
            estimator = EmpiricalCellEstimator(bank, self.model_generation,
                self.collector_sha, self.scorer_sha, CONTRACT_SHA)
            runner = CopyStochasticRunner(self.binary, self.native_directory)
            selector = CopyConditionalSelector(estimator, runner, self.source_generation)
            if selector.objective_digest != self.objective_digest:
                raise ValueError("factory scientific objective changed")
            row.update(passed=True, phase="COMPLETE", bank_read_bytes=len(raw),
                       canonical_bank_bytes=len(canonical(bank)),
                       binary_verified_without_executing=True)
            return selector
        except BaseException as error:
            row.update(phase="FAILED", error_type=type(error).__name__, error=str(error)[:1024])
            raise
        finally:
            row["host_factory_wall_seconds"] = time.perf_counter()-start
