"""Finite reviewed executable binding. Loading it performs no model call."""
from dataclasses import dataclass
import json
from pathlib import Path

from .io_bound import MAX_BINARY, MAX_CONTROL, read_bounded, write_new
from .records import API_SOURCE_COMMIT, decoded, digest, require

BUILD_COMMIT = "01281344fee9970a0d6dc6c236f125070c7892f6"
BUILD_SHA256 = "4b6f194fd29ada4060d541a3ef0ea4c130023c4d8bd3860bafbe8baea2516532"
MANIFEST_SHA256 = "b46fcaf39b5441689e92e7101587af50b09db1186799637a46a0319f0efc3fef"
BINARY_SHA256 = "3f82fbef263f2fb681187da65fadb229546226976b11e1c75a32831b3ce4e961"
BINARY_BYTES = 2271312
LOCK_SHA256 = "34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d"
WORKSPACE_SHA256 = "1b057473fda5d0c4ab14e989ab62915ad4fcba603b662fec0e4002021af051e2"


@dataclass(frozen=True)
class CompiledBuild:
    receipt_path: Path
    manifest_path: Path
    binary_path: Path
    receipt: bytes
    manifest: bytes

    @property
    def identity(self):
        return digest(self.receipt)

    def check(self):
        require(read_bounded(self.receipt_path, MAX_CONTROL) == self.receipt,
                "compiled_receipt_changed")
        require(read_bounded(self.manifest_path, MAX_CONTROL) == self.manifest,
                "compiled_manifest_changed")
        binary = read_bounded(self.binary_path, MAX_BINARY)
        require(len(binary) == BINARY_BYTES and digest(binary) == BINARY_SHA256,
                "compiled_executable_changed")

    def retain(self, directory):
        write_new(directory/"COMPILED_BUILD.json", self.receipt)
        write_new(directory/"COMPILED_SOURCES.json", self.manifest)


def load_compiled_build(receipt_path):
    path = Path(receipt_path)
    raw = read_bounded(path, MAX_CONTROL)
    require(digest(raw) == BUILD_SHA256, "unreviewed_compiled_receipt")
    # This exact immutable build receipt contains observational CPU floats.
    # Computational request/result JSON uses the integer-only decoder instead.
    value = json.loads(raw)
    require(value["schema"] == "hepta.memory-router.rust-build.v1"
            and value["api_commit"] == API_SOURCE_COMMIT
            and value["source_commit"] == BUILD_COMMIT
            and type(value["build"]["exit_code"]) is int and value["build"]["exit_code"] == 0
            and value["source_and_locks_unchanged"] is True
            and value["source_before"] == value["source_after"]
            and len(value["source_before"]) == 228
            and value["source_manifest_sha256"] == MANIFEST_SHA256
            and value["lock_sha256"] == LOCK_SHA256
            and value["workspace_sha256"] == WORKSPACE_SHA256, "compiled_build_scope")
    source_path = Path(value["source_manifest_path"])
    manifest_raw = read_bounded(source_path, MAX_CONTROL)
    require(digest(manifest_raw) == MANIFEST_SHA256, "compiled_sources_changed")
    sources = decoded(manifest_raw)
    require(sources["schema"] == "hepta.memory-router.rust-leaf.v1"
            and sources["api_commit"] == API_SOURCE_COMMIT
            and sources["builder_commit"] == BUILD_COMMIT
            and len(sources["complete_original_crates"]) == 220
            and len(sources["builder_files"]) == 5
            and sources["external_lock_entries_same_source_version_checksum"] is True,
            "compiled_source_scope")
    require(value["binary"]["sha256"] == BINARY_SHA256
            and value["binary"]["bytes"] == BINARY_BYTES, "compiled_binary_receipt")
    build = CompiledBuild(path, source_path, Path(value["binary"]["path"]), raw, manifest_raw)
    build.check()
    return build
