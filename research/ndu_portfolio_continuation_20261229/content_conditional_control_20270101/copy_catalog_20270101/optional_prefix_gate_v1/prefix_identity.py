"""New source identity; original frozen Copy5 provenance is kept distinct."""
import hashlib
from pathlib import Path
from shared_capture_conditional_selector_v1.return_contract import digest, sha
ORIGINAL_SOURCE_GENERATION = "66e07e276be6d8d93cf9979474d01056c0234a2180f5b539266de670caf3cd57"
ORIGINAL_RETAINED_GENERATION = "6135511168817d5f630446a10be4e6fde63de65ca5442b741cbbe91fee7c4aca"
ORIGINAL_SOURCE_FREEZE_SHA256 = "06ea3edd1f081ebec30244014a689cf8b5665cf7c2a1f51d9f369075d3c7ec1a"
RUNTIME_FILES = ("prefix_identity.py", "prefix_bounds.py", "prefix_cover.py", "prefix_graph.py")
WORK = dict(source_identity_attempts=0, source_files_read=0, source_bytes_read=0)

def source_generation():
    WORK["source_identity_attempts"] += 1
    rows = []
    for name in RUNTIME_FILES:
        path = Path(__file__).resolve().parent/name
        if path.is_symlink() or not path.is_file():
            raise ValueError("regular new runtime source")
        before = path.stat()
        if not 0 < before.st_size <= 65536:
            raise ValueError("bounded new runtime source")
        raw = path.read_bytes()
        WORK["source_files_read"] += 1
        WORK["source_bytes_read"] += len(raw)
        after = path.stat()
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) != before.st_size or any(getattr(before, k) != getattr(after, k) for k in fields):
            raise ValueError("runtime source changed during identity read")
        rows.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    return digest(dict(schema="hepta.copy-prefix-runtime-source.v1",
        original_source_generation=ORIGINAL_SOURCE_GENERATION,
        original_retained_generation=ORIGINAL_RETAINED_GENERATION,
        original_source_freeze_sha256=ORIGINAL_SOURCE_FREEZE_SHA256, files=rows))

def check_generation(expected):
    sha(expected, "new frozen prefix-runtime generation")
    if source_generation() != expected:
        raise ValueError("new runtime generation differs from its actual complete source")
    return expected
