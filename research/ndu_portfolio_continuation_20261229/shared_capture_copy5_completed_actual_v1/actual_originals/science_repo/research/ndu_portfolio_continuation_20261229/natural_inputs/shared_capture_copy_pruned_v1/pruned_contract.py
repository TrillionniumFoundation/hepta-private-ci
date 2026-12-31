"""Fixed profile and complete finite-law witness for Copy15 to Copy5."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import importlib
import json
from pathlib import Path
import re
import struct
from shared_capture_conditional_selector_v1.conditional_law import CellLaw, SCALE, TRAIN_CAPTURES
from shared_capture_conditional_selector_v1.portfolio_catalog import PROFILE, PaidQuery
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from shared_capture_copy_catalog_v1.copy_catalog import FULL_LIMITS, PRICE_SPEC

PROFILE_WORDS = ("3ff0000000000000", "3f947ae147ae147b", "3f747ae147ae147b",
                 "3fb999999999999a", "4010000000000000", "3fa0000000000000")
BASIS_PINS = {
    "shared_capture_copy_catalog_v1.copy_catalog": {
        "bytes": 4356,
        "sha256": "3da1ae7ce426f99d795aa4ce547e63e3f798bd4b09c34b984ac6a5c4a878be14"
    },
    "shared_capture_copy_catalog_v1.copy_graph": {
        "bytes": 4216,
        "sha256": "705c03e3fe32448ff2658d1afb0c0e49d174851cd24c1c7211b0e00b79d6f32a"
    },
    "shared_capture_conditional_selector_v1.portfolio_catalog": {
        "bytes": 6143,
        "sha256": "a943a34a6451c0b7bdc53d6fd80fdbe24c358759c90c5f2805716da9f99b4d66"
    },
    "shared_capture_conditional_selector_v1.conditional_law": {
        "bytes": 5392,
        "sha256": "b409f216a25d31524cebee39ddd6e626e56271301c103cf7750cd26bb9bbc41a"
    },
    "shared_capture_conditional_selector_v1.conditional_values": {
        "bytes": 7096,
        "sha256": "6525b0bf89e544b0cc7dab98748846ee0fed27fa1f3aa68a4c75121a1f5b95d3"
    },
    "shared_capture_conditional_selector_v1.conditional_graph": {
        "bytes": 3603,
        "sha256": "25b4428ee7e205f27644651a321d23c535b0988f5b9807489d68620abc0af814"
    },
    "shared_capture_conditional_selector_v1.return_contract": {
        "bytes": 7204,
        "sha256": "d8a6cd3e6695cdcb01eebb0aae8f9820950206027f6acf507d895a16cf04dd69"
    },
    "shared_capture_copy_catalog_v1.copy_native": {
        "bytes": 6715,
        "sha256": "0babb87ad5d86156bbbae1de7a9099f85d526561a0f26fba5f5f2b723b995ae7"
    },
    "shared_capture_copy_catalog_v1.copy_factory": {
        "bytes": 4457,
        "sha256": "3e3331dcc497462054e3ec364e4466393a2bafe9c3b07ca467d698b6966f19da"
    },
    "shared_capture_copy_catalog_v1.copy_selector": {
        "bytes": 6812,
        "sha256": "1c3c9bc1452096036157df42ba8ab648ab36d52d0f2d65e05e63885e609ac96b"
    }
}
MAX_COVER_BYTES = 32768
MAX_WITNESS_BYTES = 16384
COVER_SCHEMA = "hepta.copy-dominance-cover.v1"
VALUE_SCHEMA = "hepta.copy-pruned-value.v1"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def exact_basis():
    rows = []
    for name, expected in BASIS_PINS.items():
        path = Path(importlib.import_module(name).__file__)
        require(path.is_file() and not path.is_symlink() and
                path.stat().st_size == expected["bytes"], "regular bounded original source")
        raw = path.read_bytes()
        require(len(raw) == expected["bytes"] and
                hashlib.sha256(raw).hexdigest() == expected["sha256"], "original basis changed")
        rows.append({"module": name, **expected})
    return rows

def ratio(value):
    require(type(value) is Fraction, "exact rational")
    return [str(value.numerator), str(value.denominator)]

def read_ratio(row):
    require(type(row) is list and len(row) == 2 and all(type(x) is str and
        len(x) <= 335 and re.fullmatch(r"0|[1-9][0-9]*", x) is not None for x in row),
        "bounded canonical nonnegative rational")
    n, d = map(int, row)
    require(d > 0 and n <= d, "unit interval rational")
    value = Fraction(n, d)
    require(ratio(value) == row, "reduced canonical rational")
    return value

def unit_word(value):
    require(type(value) is Fraction and 0 <= value <= 1 and
            max(value.numerator.bit_length(), value.denominator.bit_length()) <= 1076,
            "bounded exact original F64 loss")
    converted = float(value)
    require(Fraction.from_float(converted) == value, "loss is not an exact F64")
    return struct.pack(">d", converted).hex()

def read_unit_word(word):
    require(type(word) is str and re.fullmatch(r"[0-9a-f]{16}", word) is not None,
            "canonical loss word")
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    require(0 <= value <= 1, "finite unit loss")
    result = Fraction.from_float(value)
    require(unit_word(result) == word, "canonical rational F64 zero")
    return result

def law_witness(law, query):
    require(type(law) is CellLaw and type(query) is PaidQuery, "original nominal law and query")
    require(type(law.capture_ids) is tuple and 1 <= len(law.capture_ids) <= 21,
            "bounded capture support")
    n = len(law.capture_ids)
    require(len(set(law.capture_ids)) == n and law.query_capture_id == query.capture_id and
            law.cell == query.features["cell"] and type(law.cell) is int, "same query and cell")
    allowed = tuple(x for x in TRAIN_CAPTURES if x in law.capture_ids)
    require(allowed == law.capture_ids and query.capture_id not in law.capture_ids,
            "ordered train support and query exclusion")
    sha(law.generation, "law lineage")
    require(type(law.video_losses) is tuple and len(law.video_losses) == n and
            type(law.sample_image_losses) is tuple and len(law.sample_image_losses) == n,
            "complete paired support")
    videos = []
    for row in law.video_losses:
        require(type(row) is tuple and len(row) == 4, "four paired future losses")
        videos.append([unit_word(x) for x in row])
    samples = [unit_word(x) for x in law.sample_image_losses]
    require(type(law.image_point) is Fraction and
            law.image_point == sum(law.sample_image_losses, Fraction(0)) / n,
            "original deterministic image point")
    result = {"schema": "hepta.copy-pruned-law-witness.v1",
              "law_generation": law.generation, "query_capture_id": query.capture_id,
              "cell": law.cell, "support_captures": list(law.capture_ids),
              "image_point": ratio(law.image_point), "sample_image_words": samples,
              "paired_video_words": videos}
    require(len(canonical(result)) <= MAX_WITNESS_BYTES, "bounded complete law witness")
    return result

def witness_law(record, query):
    require(type(record) is dict and set(record) == {"schema", "law_generation",
        "query_capture_id", "cell", "support_captures", "image_point",
        "sample_image_words", "paired_video_words"}, "exact witness fields")
    require(record["schema"] == "hepta.copy-pruned-law-witness.v1" and
            len(canonical(record)) <= MAX_WITNESS_BYTES, "witness schema and capacity")
    require(type(record["support_captures"]) is list and
            type(record["sample_image_words"]) is list and type(record["paired_video_words"]) is list,
            "witness sequence types")
    n = len(record["support_captures"])
    require(1 <= n <= 21 and len(record["sample_image_words"]) == n and
            len(record["paired_video_words"]) == n and
            all(type(row) is list and len(row) == 4 for row in record["paired_video_words"]),
            "bounded paired witness")
    law = CellLaw(record["law_generation"], record["query_capture_id"], record["cell"],
        tuple(record["support_captures"]), read_ratio(record["image_point"]),
        tuple(tuple(read_unit_word(x) for x in row) for row in record["paired_video_words"]),
        tuple(read_unit_word(x) for x in record["sample_image_words"]))
    require(canonical(law_witness(law, query)) == canonical(record), "complete witness reconstruction")
    return law

def fixed_problem(query):
    require(type(query) is PaidQuery and query.remaining == FULL_LIMITS and
            query.used_operations_post_admit == 3 and query.maximum_operations == 32 and
            query.future_targets_exposed is False, "fresh full-capacity paid query")
    words = tuple(struct.pack(">d", x).hex() for x in PROFILE)
    require(words == PROFILE_WORDS and SCALE == 10_000_000_000, "unchanged NDU profile and units")
    require(PRICE_SPEC == {"schema": "hepta.shared-capture-conditional-prices.v1",
        "scale": SCALE, "resource_ticks_per_unit": [10, 1_000_000, 10_000, 10],
        "owner_operation_ticks": 100_000, "selector_fixed_ticks": 1_000_000,
        "native_tick_price": 1, "selector_reservations": 2, "setup_coordinator_operations": 1,
        "native_work_is_not_cpu_instructions": True, "host_time_is_measured_separately": True},
        "unchanged complete economic contract")
    delta, rho, lam, beta, bound, rate = map(Fraction.from_float, PROFILE)
    require(delta == 1 and rho > lam >= 0 and beta * bound <= 1 and
            rate <= (rho - lam) * bound, "monotone invariant NDU box")
    return Fraction(1) / (1 + rho + lam), Fraction(1) / (1 + rho - lam)

def strict_object(text, maximum):
    require(type(text) is str and len(text.encode("utf-8")) <= maximum, "bounded JSON text")
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=pairs, parse_constant=lambda _: (
        _ for _ in ()).throw(ValueError("finite JSON")))

@dataclass(frozen=True)
class DominanceCover:
    encoded: bytes

    def __post_init__(self):
        require(type(self.encoded) is bytes and 0 < len(self.encoded) <= MAX_COVER_BYTES,
                "bounded immutable dominance record")

    def record(self):
        return strict_object(self.encoded.decode("utf-8"), MAX_COVER_BYTES)

    def identity(self):
        return hashlib.sha256(self.encoded).hexdigest()

EXECUTABLES = ("__init__.py", "pruned_admission.py", "pruned_contract.py", "pruned_cover.py",
    "pruned_decision.py", "pruned_dispatch.py", "pruned_factory.py", "pruned_graph.py",
    "pruned_image.py", "pruned_native.py", "pruned_selector.py", "pruned_session.py",
    "pruned_storage.py", "pruned_video.py")

def source_generation():
    root = Path(__file__).resolve().parent
    rows, total = [], 0
    for name in EXECUTABLES:
        path = root / name
        require(not path.is_symlink() and path.is_file(), "one regular new source member")
        before = path.stat()
        require(0 < before.st_size <= 65536, "new source member size")
        raw = path.read_bytes()
        after = path.stat()
        require(len(raw) == before.st_size and
                (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                "new source changed during generation read")
        total += len(raw)
        require(total <= 1048576, "complete new source bound")
        rows.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return digest({"schema": "hepta.copy-pruned-executable-source.v1", "files": rows})
