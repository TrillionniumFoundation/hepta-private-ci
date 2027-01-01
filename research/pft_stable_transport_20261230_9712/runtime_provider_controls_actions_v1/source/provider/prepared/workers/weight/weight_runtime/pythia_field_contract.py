"""Fixed Pythia field admission and finite request accounting; no model import."""
import hashlib
import importlib.metadata
import os
from pathlib import Path
import platform
import re
import stat
import sys

from .errors import canonical, digest, loads, need

PROFILE_SHA256 = "a4bab45de3e252b5e841002dfd3f9500f54d3f07b1154e85a96dfb04427b65df"
PROFILE_NAME = "pythia14m_field_bool_v1"
PROFILE_PATH = Path(__file__).with_name("PYTHIA_FIELD_PROFILE_V1.json")
MAX_SOURCE_FILE = 1 << 20


def blob_identity(raw):
    need(type(raw) is bytes, "FIELD_BYTES", "Expected immutable bytes")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def bump(counts, key, amount=1):
    counts[key] = counts.get(key, 0) + amount


def read_exact(path, expected, counts):
    """One regular no-follow descriptor; returned bytes counted before close."""
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "FIELD_PATH", "File path must contain no symlink or relative component")
    bump(counts, "file_open_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    bump(counts, "file_open_returned")
    chunks, total = [], 0
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected["bytes"],
             "FIELD_FILE_SIZE", "Bound file size or type differs")
        while total <= expected["bytes"]:
            bump(counts, "file_read_attempted")
            chunk = stream.read(min(1 << 20, expected["bytes"] + 1 - total))
            bump(counts, "file_read_returned")
            bump(counts, "file_bytes_returned", len(chunk))
            total += len(chunk)
            chunks.append(chunk)
            if not chunk:
                break
        after = os.fstat(stream.fileno())
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
              before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
              after.st_ctime_ns), "FIELD_FILE_CHANGED", "Input changed during read")
    raw = b"".join(chunks)
    need(blob_identity(raw) == expected, "FIELD_FILE_IDENTITY", "Bound bytes differ")
    bump(counts, "file_identity_validated")
    return raw


def load_profile(counts):
    raw = read_exact(PROFILE_PATH.resolve(), {"bytes": 21824, "sha256": PROFILE_SHA256}, counts)
    result = loads(raw)
    need(result["schema"] == "hepta.weight.pythia14m-field-profile.v1" and
         result["profile"] == PROFILE_NAME and result["generation"] == "1" and
         len(result["parent_state"]) == 76, "FIELD_PROFILE", "Unexpected fixed profile")
    return result


def check_config(config, profile):
    need(type(config) is dict and set(config) ==
         {"profile", "generation", "assets", "worker_package_sha256"},
         "FIELD_CONFIG", "Only the four fixed provider fields are accepted")
    need(config["profile"] == PROFILE_NAME and
         type(config["generation"]) is str and config["generation"] == profile["generation"],
         "FIELD_GENERATION", "Generation/profile differs")
    need(type(config["assets"]) is dict and set(config["assets"]) == set(profile["assets"]),
         "FIELD_ASSET_ROSTER", "Exactly five fixed assets are required")
    need(type(config["worker_package_sha256"]) is str and
         re.fullmatch("[0-9a-f]{64}", config["worker_package_sha256"]),
         "FIELD_SOURCE_PIN", "Owner-admitted worker package digest is required")


def read_assets(config, profile, policy, counts):
    result, paths = {}, {}
    for name, expected in profile["assets"].items():
        original = Path(config["assets"][name])
        resolved = policy.read(original)
        need(original.is_absolute() and resolved == original,
             "FIELD_PATH", "Asset path must not pass through a symlink")
        need(resolved != policy.output and policy.output not in resolved.parents,
             "FIELD_INPUT_OUTPUT", "Fixed input assets must be outside the artifact root")
        result[name] = read_exact(resolved, expected, counts)
        paths[name] = resolved
    return result, paths


def software_metadata(profile):
    observed = {"python": platform.python_version(), "machine": platform.machine(),
                "packages": {name: importlib.metadata.version(name)
                             for name in profile["software"]["packages"]}}
    need(observed == {k: profile["software"][k] for k in observed} and
         sys.byteorder == "little", "FIELD_SOFTWARE", "Exact CPU software identity differs")
    return observed


def package_snapshot(counts):
    root = Path(__file__).resolve().parent
    paths = [root.parent / "worker.py"] + sorted(root.glob("*.py"))
    need(len(paths) <= 64, "FIELD_SOURCE_ROSTER", "Too many worker modules")
    found = {}
    for path in paths:
        size = path.stat().st_size
        need(0 < size <= MAX_SOURCE_FILE, "FIELD_SOURCE_SIZE", "Worker source file exceeds cap")
        # Unlike immutable asset admission, this snapshot supplies the current
        # digest; its complete map is compared with the admitted map on every probe.
        need(path.resolve(strict=True) == path and not path.is_symlink(),
             "FIELD_SOURCE_PATH", "Worker source symlink is forbidden")
        bump(counts, "source_read_attempted")
        with path.open("rb") as stream:
            raw = stream.read(size + 1)
            bump(counts, "source_read_returned")
            bump(counts, "source_bytes_returned", len(raw))
        need(len(raw) == size, "FIELD_SOURCE_SIZE", "Worker source changed in size")
        found[path.relative_to(root.parent).as_posix()] = hashlib.sha256(raw).hexdigest()
    return found


class RequestBudget:
    """The outer owner still independently limits RPCs and process lifetime."""
    def __init__(self, generation, tokenizer_sha256, token_count, limits):
        self.generation, self.tokenizer_sha256 = generation, tokenizer_sha256
        self.token_count, self.limits = token_count, dict(limits)
        self.counts = {k: 0 for k in (
            "attempted", "admitted", "invoked", "returned", "validated",
            "positions_reserved", "positions_invoked", "positions_returned",
            "positions_validated")}

    def begin(self, params, intervention=False):
        c = self.counts
        c["attempted"] += 1
        need(c["attempted"] <= self.limits["max_probe_attempts"],
             "FIELD_REQUEST_CAP", "Provider request attempt budget exhausted")
        need(intervention is False and type(params) is dict and
             set(params) in ({"inputs"}, {"inputs", "timeout_ms"}),
             "FIELD_PROBE_SCOPE", "Only an uninstrumented probe and owner timeout are accepted")
        if "timeout_ms" in params:
            need(type(params["timeout_ms"]) is int and 1000 <= params["timeout_ms"] <= 120000,
                 "FIELD_TIMEOUT", "Owner request deadline must be 1000..120000 ms")
        v = params["inputs"]
        need(type(v) is dict and set(v) == {"generation", "tokenizer_sha256", "input_ids"},
             "FIELD_INPUT_SCHEMA", "Unexpected input fields")
        need(type(v["generation"]) is str and v["generation"] == self.generation and
             v["tokenizer_sha256"] == self.tokenizer_sha256,
             "FIELD_INPUT_IDENTITY", "Input generation/tokenizer differs")
        ids = v["input_ids"]
        need(type(ids) is list and 1 <= len(ids) <= self.limits["max_tokens_per_probe"] and
             all(type(x) is int and 0 <= x < self.token_count for x in ids),
             "FIELD_TOKENS", "One nonempty unpadded token prefix is required")
        need(c["positions_reserved"] + len(ids) <= self.limits["max_token_positions"],
             "FIELD_POSITION_CAP", "Input token-position budget exhausted")
        c["admitted"] += 1
        c["positions_reserved"] += len(ids)
        return {"attempt": c["attempted"], "ids": tuple(ids),
                "input_sha256": digest(v), "positions": len(ids),
                "timeout_ms": params.get("timeout_ms", 120000)}

    def event(self, name, request):
        need(name in ("invoked", "returned", "validated"), "FIELD_COUNTER", "Unknown event")
        self.counts[name] += 1
        self.counts["positions_" + name] += request["positions"]


def merge_retained_budget(previous, current):
    """Validate before model load; merge completed-ledger cumulative counters."""
    keys = {"attempted", "admitted", "invoked", "returned", "validated",
            "positions_reserved", "positions_invoked", "positions_returned", "positions_validated"}
    need(type(current) is dict and set(current) == {"schema", "generation", "binding_id", "counts", "poisoned"} and
         current["schema"] == "hepta.weight.pythia-budget.v1" and
         current["generation"] == "1" and type(current["poisoned"]) is bool and
         type(current["binding_id"]) is str and
         re.fullmatch("[0-9a-f]{64}", current["binding_id"]),
         "FIELD_RETAINED_BUDGET", "Retained provider budget identity is malformed")
    c = current["counts"]
    need(type(c) is dict and set(c) == keys and
         all(type(v) is int and v >= 0 for v in c.values()),
         "FIELD_RETAINED_BUDGET", "Retained counters must be exact nonnegative integers")
    need(0 <= c["validated"] <= c["returned"] <= c["invoked"] <= c["admitted"] <= 88 and
         c["admitted"] <= c["attempted"] <= 89 and
         0 <= c["positions_validated"] <= c["positions_returned"] <=
         c["positions_invoked"] <= c["positions_reserved"] <= 1136,
         "FIELD_RETAINED_BUDGET", "Retained counter ordering/caps differ")
    if previous is None:
        return loads(canonical(current))
    previous = merge_retained_budget(None, previous)
    need({k: previous[k] for k in ("schema", "generation", "binding_id")} ==
         {k: current[k] for k in ("schema", "generation", "binding_id")},
         "FIELD_RETAINED_BUDGET", "Different generation budgets cannot be merged")
    return {**current, "poisoned": previous["poisoned"] or current["poisoned"],
            "counts": {k: max(previous["counts"][k], c[k]) for k in keys}}
