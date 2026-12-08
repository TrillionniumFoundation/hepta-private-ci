"""Typed complete-array artifacts. Integrity references are not owner authority."""
from dataclasses import asdict, dataclass
from enum import Enum
import hashlib
import json
from pathlib import Path


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def file_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Operation(Enum):
    SEAL = "seal"
    ADVANCE = "advance"
    READ = "read"


@dataclass(frozen=True)
class CapsuleIdentity:
    schema: str
    manifest_sha256: str
    anchor_sha256: str
    components: dict
    model_ids: tuple
    artifact_bytes: int

    @classmethod
    def from_verified(cls, folder, anchor_path, anchor):
        folder = Path(folder)
        return cls(anchor["schema"], file_digest(folder / "MANIFEST.json"),
                   file_digest(anchor_path), dict(anchor["components"]),
                   tuple(anchor["model_ids"]), sum((folder / n).stat().st_size for n in
                   ("MANIFEST.json", "CONTRACT.json", "arrays.npz")))

    def record(self):
        value = asdict(self)
        value["model_ids"] = list(self.model_ids)
        return value


@dataclass(frozen=True)
class ArrayArtifact:
    """Consumable non-pickle payload plus every array's shape, dtype and raw SHA."""
    schema: str
    filename: str
    sha256: str
    bytes: int
    arrays: dict


def physical_time(meta):
    # These are the two declared clocks; no unchecked float-to-integer cast.
    periods = {0.025: 25_000_000, 0.0125: 12_500_000}
    period = periods.get(meta["dt"])
    tick = meta["tick"]
    if period is None or type(tick) is not int or not 0 <= tick <= (1 << 64) - 1:
        raise ValueError("unsupported_physical_clock")
    if meta["phase"] != "after_full_step" or tick % meta["input_factor"]:
        raise ValueError("partial_public_clock_boundary")
    if tick > ((1 << 64) - 1) // period:
        raise ValueError("physical_clock_overflow")
    return tick * period, period


def target_tick(meta, target_ns):
    current, period = physical_time(meta)
    if type(target_ns) is not int or not current <= target_ns <= (1 << 64) - 1:
        raise ValueError("physical_clock_order_or_overflow")
    if target_ns % period or (target_ns // period) % meta["input_factor"]:
        raise ValueError("unaligned_physical_clock")
    return target_ns // period
