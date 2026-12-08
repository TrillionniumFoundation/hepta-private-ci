"""Pinned public ancestor transport for new sampled NDU experiments.

This helper performs only idempotent HTTPS reads before any model is loaded or
TRAIN/DEV case is constructed. It retains every failed transport attempt. It
does not alter the generator, sampler, objective, protocol or source snapshot.
The caller still uses load_sampled_ancestor for the semantic tensor digest.
"""

import gzip
import hashlib
import io
import json
from pathlib import Path
import ssl
import time
import urllib.error
import urllib.request


MANIFEST_SHA = "8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0"
SOURCES_SHA = "216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147"
PUBLIC_COMMIT = "7db3b8347080326ded0cba037fc770df76c94a6a"
PINS = {
    "hepta-17-32": "61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c",
    "ordinary-17-32": "7be4502a00063321358734340b85fafd87ca2e13df2eaba5341e362f0c2ab98f",
    "hepta-29-32": "9cb8143bce026ef0fc56cd7d5b2a1c1ab2591bf132de5aa12cf37622f885af78",
    "ordinary-29-32": "338c09aab1fa35370936aac53c93868ae86f6c8d0d69e3fe23d666ff89a522ac",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def load_inputs(directory):
    directory = Path(directory)
    if sha(directory / "CHECKPOINTS.json") != MANIFEST_SHA or sha(directory / "PUBLIC_SOURCES.json") != SOURCES_SHA:
        raise ValueError("Pinned complete ancestor source manifests changed")
    original = json.loads((directory / "CHECKPOINTS.json").read_bytes())
    sources = json.loads((directory / "PUBLIC_SOURCES.json").read_bytes())
    entries = {entry["label"]: entry for entry in original["checkpoints"]}
    lookup = {entry["label"]: entry for entry in sources["checkpoints"]}
    if {name: entry["file_sha256"] for name, entry in entries.items()} != PINS or set(lookup) != set(PINS):
        raise ValueError("Ancestor population changed")
    for label, entry in entries.items():
        public = lookup[label]
        relative = Path(entry["path"])
        if relative.is_absolute() or ".." in relative.parts or entry["original_commit"] != PUBLIC_COMMIT:
            raise ValueError("Invalid original ancestor path or commit")
        for key in ("path", "file_sha256", "model_sha256", "original_commit", "original_path"):
            if public[key] != entry[key]:
                raise ValueError("Public transport metadata differs from original binding")
        expected = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/" + PUBLIC_COMMIT + "/" + entry["original_path"]
        if public["url"] != expected or public["compressed_sidecar_url"] != expected + ".manifest.json.gz":
            raise ValueError("Only the exact fixed public source is admitted")
    return entries, sources, lookup


def _fetch(url, limit, expected_sha, target, attempt_directory, *, attempts, timeout):
    receipts = []
    for attempt in range(attempts):
        temporary = attempt_directory / f"attempt-{attempt:02d}.part"
        started = time.perf_counter()
        row = {"attempt": attempt, "url": url, "TLS_verification": True, "expected_sha256": expected_sha,
               "limit": limit, "scientific_model_loaded": False, "TRAIN_or_DEV_consumed": False}
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "HeptaSampledNDU/pinned-ancestor-transport-v1"})
            with temporary.open("xb") as output:
                with urllib.request.urlopen(request, timeout=timeout, context=ssl.create_default_context()) as response:
                    if not response.geturl().startswith("https://"):
                        raise ValueError("Non-HTTPS redirect forbidden")
                    total = 0
                    while chunk := response.read(min(65536, limit + 1 - total)):
                        output.write(chunk)
                        total += len(chunk)
                        if total > limit:
                            raise ValueError("Pinned public object exceeds its declared bound")
            if sha(temporary) != expected_sha:
                raise ValueError("Pinned public bytes changed; this is not a transient network failure")
            temporary.rename(target)
            row.update(status="complete", bytes=target.stat().st_size, actual_sha256=sha(target))
        except (OSError, urllib.error.URLError, TimeoutError) as error:
            row.update(status="transport_failure", error_type=type(error).__name__)
            if isinstance(error, urllib.error.HTTPError):
                row["http_status"] = error.code
            if temporary.exists():
                row.update(partial_bytes=temporary.stat().st_size, partial_sha256=sha(temporary))
        except BaseException as error:
            row.update(status="integrity_or_nontransport_failure", error_type=type(error).__name__, message=str(error))
            row["wall_seconds"] = time.perf_counter() - started
            write_json(attempt_directory / f"attempt-{attempt:02d}.json", row)
            raise
        row["wall_seconds"] = time.perf_counter() - started
        write_json(attempt_directory / f"attempt-{attempt:02d}.json", row)
        receipts.append(row)
        if row["status"] == "complete":
            return receipts
        if attempt + 1 < attempts:
            time.sleep(1)
    raise RuntimeError("All fixed-source transport attempts failed before scientific execution")


def _verify_sidecar(path, original, public, bounds):
    raw = Path(str(path) + ".manifest.json.gz").read_bytes()
    if len(raw) > bounds["compressed_sidecar_bytes"] or hashlib.sha256(raw).hexdigest() != public["compressed_sidecar_sha256"]:
        raise ValueError("Compressed source sidecar binding changed")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as source:
        plain = source.read(bounds["decompressed_sidecar_bytes"] + 1)
    if len(plain) > bounds["decompressed_sidecar_bytes"]:
        raise ValueError("Decompressed source sidecar exceeds its bound")
    sidecar = json.loads(plain)
    if sidecar.get("file_sha256") != original["file_sha256"] or sidecar.get("model_sha256") != original["model_sha256"]:
        raise ValueError("Source sidecar tensor/file binding changed")


def download_ancestors(input_directory, destination, labels, *, attempts=3, timeout=60):
    """Return original entries after exact byte/sidecar verification; no Torch load."""
    if type(attempts) is not int or not 1 <= attempts <= 3 or type(timeout) is not int or not 1 <= timeout <= 120:
        raise ValueError("Transport attempts and per-read timeout must be finite and bounded")
    entries, sources, lookup = load_inputs(input_directory)
    if len(labels) != len(set(labels)) or not labels or not set(labels).issubset(entries):
        raise ValueError("Invalid ancestor selection")
    root = Path(destination).resolve()
    root.mkdir(parents=True, exist_ok=False)
    rows = []
    for label in labels:
        original, public = entries[label], lookup[label]
        path = root / original["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {"ancestor": label, "file_sha256": original["file_sha256"], "model_sha256": original["model_sha256"],
               "original_commit": PUBLIC_COMMIT, "scientific_model_loaded": False, "objects": []}
        for name, url, limit, pin, target in (
            ("model", public["url"], sources["bounds"]["per_model_bytes"], original["file_sha256"], path),
            ("sidecar", public["compressed_sidecar_url"], sources["bounds"]["compressed_sidecar_bytes"], public["compressed_sidecar_sha256"], Path(str(path) + ".manifest.json.gz")),
        ):
            attempt_directory = root / "transport-attempts" / label / name
            attempt_directory.mkdir(parents=True, exist_ok=False)
            receipts = _fetch(url, limit, pin, target, attempt_directory, attempts=attempts, timeout=timeout)
            row["objects"].append({"kind": name, "attempts": receipts})
        if path.stat().st_size != public["bytes"]:
            raise ValueError("Pinned model byte count differs")
        _verify_sidecar(path, original, public, sources["bounds"])
        write_json(root / (label + ".DOWNLOAD.json"), row)
        rows.append(row)
    write_json(root / "DOWNLOADS.json", {"schema": "hepta.pinned-ancestor-transport.v1", "results": rows,
        "original_manifest_sha256": MANIFEST_SHA, "public_sources_sha256": SOURCES_SHA,
        "model_tensor_digest_still_required_at_load": True, "retry_scope": "idempotent_public_HTTPS_reads_before_model_load_only"})
    return entries


def verify_cached_ancestors(input_directory, root, labels):
    entries, sources, lookup = load_inputs(input_directory)
    if not set(labels).issubset(entries) or len(labels) != len(set(labels)):
        raise ValueError("Invalid ancestor selection")
    for label in labels:
        path = Path(root) / entries[label]["path"]
        if sha(path) != entries[label]["file_sha256"] or path.stat().st_size != lookup[label]["bytes"]:
            raise ValueError("Cached ancestor differs from the original pinned model")
        _verify_sidecar(path, entries[label], lookup[label], sources["bounds"])
    return entries
