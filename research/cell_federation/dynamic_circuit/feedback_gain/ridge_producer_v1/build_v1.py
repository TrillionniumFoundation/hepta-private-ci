"""Explicit immutable pins for the separately compiled ridge producer; no authority grant."""
from dataclasses import dataclass
import json
from pathlib import Path

from research.cell_federation.memory_router_adapter.io_bound import (
    MAX_BINARY, MAX_CONTROL, read_bounded, write_new)
from research.cell_federation.memory_router_adapter.records import (
    decoded, digest, is_digest, require)

API_SOURCE_COMMIT = "08e013ee3bb077a906c60fa9c4798ada5dadbebc"


@dataclass(frozen=True)
class BuildPin:
    receipt_sha256: str
    source_manifest_sha256: str
    binary_sha256: str
    binary_bytes: int
    wrapper_commit: str

    def __post_init__(self):
        require(all(is_digest(value) for value in (self.receipt_sha256,
            self.source_manifest_sha256, self.binary_sha256)), "ridge_build_pin_digests")
        require(type(self.binary_bytes) is int and 1 <= self.binary_bytes <= MAX_BINARY
                and type(self.wrapper_commit) is str and len(self.wrapper_commit) == 40
                and all(c in "0123456789abcdef" for c in self.wrapper_commit),
                "ridge_build_pin_scope")


@dataclass(frozen=True)
class CompiledBuild:
    receipt_path: Path
    manifest_path: Path
    binary_path: Path
    receipt: bytes
    manifest: bytes
    pin: BuildPin

    @property
    def identity(self):
        return digest(self.receipt)

    def check(self):
        require(read_bounded(self.receipt_path, MAX_CONTROL) == self.receipt,
                "ridge_compiled_receipt_changed")
        require(read_bounded(self.manifest_path, MAX_CONTROL) == self.manifest,
                "ridge_compiled_manifest_changed")
        binary = read_bounded(self.binary_path, MAX_BINARY)
        require(len(binary) == self.pin.binary_bytes
                and digest(binary) == self.pin.binary_sha256, "ridge_compiled_binary_changed")

    def retain(self, directory):
        write_new(directory/"COMPILED_BUILD.json", self.receipt)
        write_new(directory/"COMPILED_SOURCES.json", self.manifest)


def load_compiled_build(receipt_path, pin):
    require(type(pin) is BuildPin, "ridge_explicit_frozen_build_pin")
    path = Path(receipt_path)
    require(path.is_absolute(), "ridge_absolute_compiled_receipt")
    raw = read_bounded(path, MAX_CONTROL)
    require(digest(raw) == pin.receipt_sha256, "ridge_unpinned_compiled_receipt")
    # The exact pinned receipt contains observational CPU floats. Numerical
    # request/result JSON still uses the strict integer-only decoder.
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "ridge_build_duplicate_key")
            result[key] = value
        return result
    def forbidden(value):
        raise ValueError("ridge_nonfinite_build_number:"+value)
    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=forbidden)
    require(value["schema"] == "hepta.memory-ridge.producer.rust-build.v1"
            and value["api_commit"] == API_SOURCE_COMMIT
            and value["wrapper_commit"] == pin.wrapper_commit
            and type(value["build"]["exit_code"]) is int and value["build"]["exit_code"] == 0
            and value["status"] == "passed"
            and value["error"] is None and value["source_after_error"] is None
            and value["tool_after_error"] is None and value["tool_bytes_unchanged"] is True
            and value["tool_before"] is not None and value["tool_before"] == value["tool_after"]
            and value["cargo_command_requests"] == 1
            and value["tests_executed"] == value["model_calls"] == value["binary_invocations"] == 0
            and value["source_and_locks_unchanged"] is True
            and value["source_before"] == value["source_after"]
            and value["source_manifest_sha256"] == pin.source_manifest_sha256,
            "ridge_actual_compilation_binding")
    source_path, binary_path = Path(value["source_manifest_path"]), Path(value["binary"]["path"])
    require(source_path.is_absolute() and binary_path.is_absolute(), "ridge_absolute_build_paths")
    source_raw = read_bounded(source_path, MAX_CONTROL)
    require(digest(source_raw) == pin.source_manifest_sha256, "ridge_pinned_sources_changed")
    sources = decoded(source_raw)
    require(sources["schema"] == "hepta.memory-ridge.producer.rust-leaf.v1"
            and sources["api_commit"] == API_SOURCE_COMMIT
            and sources["wrapper_commit"] == pin.wrapper_commit
            and sources["external_lock_entries_same_source_version_checksum"] is True
            and 1 <= len(sources["complete_original_crates"]) <= 1024
            and len(sources["wrapper_files"]) == 7 and len(sources["shared_files"]) == 2,
            "ridge_compiled_source_scope")
    require(value["binary"]["sha256"] == pin.binary_sha256
            and value["binary"]["bytes"] == pin.binary_bytes, "ridge_binary_receipt")
    build = CompiledBuild(path, source_path, binary_path, raw, source_raw, pin)
    build.check()
    return build
