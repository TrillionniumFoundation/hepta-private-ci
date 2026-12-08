"""Read only the accepted original A3 output with bounded, verified HTTP ranges.

This task-owned transport helper never submits a kernel or edits installed code.
Only the official adapter can subsequently import a complete recovered cache.
Credentials are loaded by the exact deployed account loader and never printed.
"""

import argparse
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import re
import stat
import sys
import time
from urllib.parse import urljoin
import urllib.error
import urllib.request


REQUEST = "hc-7b2e92acb709ece6c2df35fd39c3f7a740b473aa"
MANIFEST_SHA = "323db197066bb82bbcc5ff1252aa8c73c7cee91e7bdf01a40387715c62f3a4bc"
NDU_SHA = "5924a46e71d04397370ed8b7f577b851982b84f96f979a88321a5281c9aedf57"
ARCHIVE_SHA = "0578b81793d5466fd1bdf89dd7cd5e780e11bcb924c93354a9a1ae36fea2404c"
ARCHIVE_BYTES = 56675744
PREFIX_BYTES = 9437184
PREFIX_SHA = "56256a29e08a30dc83b1cc854282ef1f924a5697870a04a6118b9e0eff1d143c"
CHUNK = 1048576
RELEASE = Path(
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3"
)
LAUNCHER = Path(
    "/home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-196d-20261203-v3/account_launcher.py"
)
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-temporal-logmass-v2-88bf4ebef313")
ORIGINAL = TASK / "transport_diagnostics/ancestor-3-original-read3/observed-wonwdkjc"
ROOT = TASK / "transport_diagnostics/a3-range-recovery-v1"
SOURCE_PINS = {
    LAUNCHER: "ddcaeaea5f7d52c029962b0824ce6f8a29421af6d0a934964d3e40c620752bf2",
    RELEASE
    / "kaggle_transport.py": "28f4183a8c541077c85c3a0e04d7a0a2b84b7e6736ad06ddf79a9226155e710a",
    RELEASE
    / "hepta_kaggle.py": "a7c0f17d16f1f7cde6a8687998f1d471f1b5f20db35a5bb2905ef862e0efc3de",
    RELEASE
    / "kaggle_jobs.py": "5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef",
    RELEASE
    / "kaggle_create_only.py": "cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1",
}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def regular_bytes(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(
            stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "NONREGULAR_INPUT"
        )
        require(before.st_size <= maximum, "INPUT_BUDGET")
        data = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    require(
        (before.st_size, before.st_mtime_ns, before.st_ino)
        == (after.st_size, after.st_mtime_ns, after.st_ino),
        "INPUT_CHANGED",
    )
    require(len(data) == before.st_size, "INPUT_LENGTH")
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def checked_directory(path):
    for parent in (path, *path.parents):
        require(not parent.is_symlink(), "SYMLINK_DIRECTORY")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(path.is_dir() and path.stat().st_uid == os.getuid(), "DIRECTORY_OWNER")


def official_adapter():
    for path, expected in SOURCE_PINS.items():
        require(
            sha(regular_bytes(path, 1048576)) == expected, "DEPLOYED_SOURCE_CHANGED"
        )
    logging.disable(logging.CRITICAL)
    for key in (
        "KAGGLE_API_TOKEN",
        "KAGGLE_USERNAME",
        "KAGGLE_KEY",
        "KAGGLE_CONFIG_DIR",
    ):
        os.environ.pop(key, None)
    spec = importlib.util.spec_from_file_location(
        "a3_original_account_launcher", LAUNCHER
    )
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    # The host's existing account-selection function supplies paths and guards.
    config = json.loads(regular_bytes(launcher.CONFIG, 1048576))
    entry, _ = launcher.invocation("qiqian", "batch", [], config)
    require(launcher.RELEASES["batch"] == RELEASE, "ACCOUNT_RELEASE_CHANGED")
    require(entry["username"] == "alexqipku", "ACCOUNT_IDENTITY_CHANGED")
    sys.path.insert(0, str(RELEASE))
    import kaggle_transport
    from kaggle_create_only import CreateOnlyKaggleAdapter

    # Exactly the same process-local credential hook as the selected launcher.
    kaggle_transport.KaggleTransport._load_credentials = launcher.isolated_oauth_load
    transport = kaggle_transport.KaggleTransport(
        timeout=120,
        credentials_file=entry["credentials_file"],
        expected_username=entry["username"],
    )
    adapter = CreateOnlyKaggleAdapter(transport, Path(entry["batch_state_dir"]))
    return adapter, kaggle_transport.NoRedirect


def original_catalog(adapter):
    with adapter.ledger.locked(REQUEST):
        record = adapter.ledger.load(REQUEST)
        adapter._account_for(record)
        require(record["submission_state"] == "ACCEPTED", "ORIGINAL_NOT_ACCEPTED")
        require(
            int(record["kernel_id"]) == 150534833
            and int(record["notebook_version"]) == 1,
            "ORIGINAL_VERSION_CHANGED",
        )
        require(
            record["notebook_ref"]
            == "alexqipku/hepta-hc-7b2e92acb709ece-25d972cba66336e1ab3bb936",
            "ORIGINAL_REF_CHANGED",
        )
        params = adapter.ref_params(record)
        adapter._status(record)
        require(record["remote_state"] == "COMPLETE", "ORIGINAL_NOT_COMPLETE")
        identity = adapter.transport.call("get", params)
        adapter._check_source_identity(record, identity)
        sizes, items, warnings = adapter._artifact_catalog(
            record, "hepta-execution-manifest.json", 134217728
        )
        require(
            set(items)
            == {"hepta-execution-manifest.json", "NDU_RESULT.json", "RESULTS.tar.gz"},
            "ORIGINAL_OUTPUT_SET_CHANGED",
        )
        public = {
            "kernel_id": record["kernel_id"],
            "notebook_version": record["notebook_version"],
            "input_digest": record["input_digest"],
            "provider_list_sizes": sizes,
            "provider_list_warnings": warnings,
            "identity_response_sha256": sha(
                json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
            ),
        }
    return items, public


def validate_range_headers(status, headers, start, end, total, prior_etag):
    require(status == 206, "SERVER_DID_NOT_HONOR_RANGE")
    require(
        headers.get("Content-Encoding", "identity").lower() == "identity",
        "ENCODING_CHANGED",
    )
    value = headers.get("Content-Range", "")
    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", value)
    require(
        match is not None and tuple(map(int, match.groups())) == (start, end, total),
        "CONTENT_RANGE_MISMATCH",
    )
    require(
        headers.get("Content-Length") == str(end - start + 1), "RANGE_LENGTH_MISMATCH"
    )
    etag = headers.get("ETag")
    require(prior_etag is None or etag == prior_etag, "ETAG_CHANGED")
    return etag


def fetch_range(transport, redirect_type, url, destination, start, end, prior_etag):
    opener = urllib.request.build_opener(redirect_type())
    headers = {
        "User-Agent": "HeptaRuntime-Original-A3-Recovery/1",
        "Accept-Encoding": "identity",
        "Range": f"bytes={start}-{end}",
    }
    if prior_etag and not prior_etag.startswith("W/"):
        headers["If-Range"] = prior_etag
    for _ in range(6):
        transport._download_url(url)
        try:
            response = opener.open(
                urllib.request.Request(url, headers=headers), timeout=120
            )
            break
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 303, 307, 308) and exc.headers.get("Location"):
                url = urljoin(url, exc.headers["Location"])
                exc.close()
                continue
            code = exc.code
            exc.close()
            raise ValueError(f"RANGE_HTTP_{code}") from None
    else:
        raise ValueError("REDIRECT_LIMIT")
    try:
        etag = validate_range_headers(
            response.status, response.headers, start, end, ARCHIVE_BYTES, prior_etag
        )
        count, digest = 0, hashlib.sha256()
        fd = os.open(
            destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600
        )
        with os.fdopen(fd, "wb") as stream:
            while True:
                chunk = response.read(min(65536, end - start + 2 - count))
                if not chunk:
                    break
                count += len(chunk)
                require(count <= end - start + 1, "RANGE_OVERFLOW")
                stream.write(chunk)
                digest.update(chunk)
            stream.flush()
            os.fsync(stream.fileno())
        require(count == end - start + 1, "TRUNCATED_RANGE")
        return {
            "start": start,
            "end": end,
            "total": ARCHIVE_BYTES,
            "bytes": count,
            "sha256": digest.hexdigest(),
            "etag": etag,
            "http_status": response.status,
            "content_range_exact": True,
            "content_length_exact": True,
        }
    finally:
        response.close()


def retained_chunks():
    rows, offset, etag = [], PREFIX_BYTES, None
    for path in sorted((ROOT / "chunks").glob("*.json")):
        row = json.loads(regular_bytes(path, 65536))
        expected_end = min(offset + CHUNK, ARCHIVE_BYTES) - 1
        require(
            row["start"] == offset and row["end"] == expected_end,
            "NONCONTIGUOUS_CHUNKS",
        )
        require(
            row["total"] == ARCHIVE_BYTES
            and row["content_range_exact"]
            and row["content_length_exact"],
            "CHUNK_IDENTITY",
        )
        payload = regular_bytes(path.with_suffix(".bin"), CHUNK)
        require(
            len(payload) == row["bytes"] == expected_end - offset + 1
            and sha(payload) == row["sha256"],
            "CHUNK_CHANGED",
        )
        require(etag is None or row["etag"] == etag, "RETAINED_ETAG_CHANGED")
        etag = row["etag"]
        rows.append(row)
        offset = expected_end + 1
    return rows, offset, etag


def run(args, evidence):
    started = time.monotonic()
    binding = {
        "schema": "hepta.original-A3-range-recovery.v1",
        "request_id": REQUEST,
        "manifest_sha256": MANIFEST_SHA,
        "archive_sha256": ARCHIVE_SHA,
        "archive_bytes": ARCHIVE_BYTES,
        "helper_sha256": sha(Path(__file__).read_bytes()),
        "science_dispatch_performed": False,
        "provider_kernel_mutation_performed": False,
        "installed_adapter_modified": False,
    }
    pin = ROOT / "BINDING.json"
    if pin.exists():
        require(
            json.loads(regular_bytes(pin, 65536)) == binding, "HELPER_BINDING_CHANGED"
        )
    else:
        put_json(pin, binding)
    prefix = regular_bytes(ORIGINAL / "RESULTS.tar.gz", PREFIX_BYTES)
    require(
        len(prefix) == PREFIX_BYTES and sha(prefix) == PREFIX_SHA,
        "ORIGINAL_PREFIX_CHANGED",
    )
    ndu = regular_bytes(ORIGINAL / "NDU_RESULT.json", 65536)
    require(len(ndu) == 1447 and sha(ndu) == NDU_SHA, "ORIGINAL_RECEIPT_CHANGED")
    adapter, redirect_type = official_adapter()
    items, identity = original_catalog(adapter)
    put_json(evidence / "ORIGINAL_IDENTITY.json", {**binding, **identity})
    manifest_path = evidence / "hepta-execution-manifest.json"
    adapter.transport.download(
        items["hepta-execution-manifest.json"],
        manifest_path,
        expected_size=344,
        max_bytes=65536,
        require_content_length=True,
    )
    require(
        sha(regular_bytes(manifest_path, 65536)) == MANIFEST_SHA,
        "FRESH_MANIFEST_CHANGED",
    )
    declared = adapter._manifest_entries(
        evidence, REQUEST, "hepta-execution-manifest.json"
    )
    require(
        declared
        == {
            "NDU_RESULT.json": {"bytes": 1447, "sha256": NDU_SHA},
            "RESULTS.tar.gz": {"bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA},
        },
        "MANIFEST_PAYLOAD_CHANGED",
    )
    rows, offset, etag = retained_chunks()
    for _ in range(args.max_ranges):
        if (
            offset == ARCHIVE_BYTES
            or time.monotonic() - started > args.wall_seconds - 130
        ):
            break
        end = min(offset + CHUNK, ARCHIVE_BYTES) - 1
        partial = evidence / f"range-{offset:09d}-{end:09d}.partial"
        row = fetch_range(
            adapter.transport,
            redirect_type,
            items["RESULTS.tar.gz"],
            partial,
            offset,
            end,
            etag,
        )
        stable = ROOT / "chunks" / f"{offset:09d}"
        require(not stable.with_suffix(".json").exists(), "CHUNK_RECEIPT_EXISTS")
        if stable.with_suffix(".bin").exists():
            # A crash between publishing bytes and their receipt may leave an
            # orphan. Admit it only after a fresh exact HTTP range matches it.
            previous = regular_bytes(stable.with_suffix(".bin"), CHUNK)
            require(
                len(previous) == row["bytes"] and sha(previous) == row["sha256"],
                "ORPHAN_RANGE_DIFFERS_FROM_FRESH_READ",
            )
            row["orphan_reconciled_by_fresh_exact_range"] = True
        else:
            partial.rename(stable.with_suffix(".bin"))
        put_json(stable.with_suffix(".json"), row)
        rows.append(row)
        offset, etag = end + 1, row["etag"]
        print(
            json.dumps(
                {
                    "event": "original_range_verified",
                    "through_byte": offset,
                    "total_bytes": ARCHIVE_BYTES,
                    "complete_not_inferred": offset != ARCHIVE_BYTES,
                }
            ),
            flush=True,
        )
    complete = offset == ARCHIVE_BYTES
    if complete:
        # Each phase has a new create-only cache. An interrupted previous
        # assembly remains evidence; later phases rebuild from verified chunks.
        cache = evidence / "cache"
        checked_directory(cache)
        archive = cache / "RESULTS.tar.gz"
        with archive.open("xb") as output:
            output.write(prefix)
            for row in rows:
                path = ROOT / "chunks" / f"{row['start']:09d}.bin"
                data = regular_bytes(path, CHUNK)
                require(
                    len(data) == row["bytes"] and sha(data) == row["sha256"],
                    "ASSEMBLY_RANGE_CHANGED",
                )
                output.write(data)
            output.flush()
            os.fsync(output.fileno())
        require(
            sha(regular_bytes(archive, ARCHIVE_BYTES)) == ARCHIVE_SHA,
            "FULL_ARCHIVE_HASH_MISMATCH",
        )
        with (cache / "NDU_RESULT.json").open("xb") as output:
            output.write(ndu)
    receipt = {
        **binding,
        "status": "complete_cache_pending_official_import"
        if complete
        else "partial_ranges_retained",
        "verified_archive_prefix_bytes": offset,
        "range_count": len(rows),
        "original_prefix_bytes": PREFIX_BYTES,
        "official_cache_import_performed": False,
        "cache_root": str(cache) if complete else None,
        "full_archive_sha256_verified": complete,
        "whole_tree_science_verified": False,
        "wall_seconds": time.monotonic() - started,
        "signed_urls_or_credentials_recorded": False,
    }
    put_json(evidence / "RESULT.json", receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True)
    parser.add_argument("--max-ranges", type=int, required=True)
    parser.add_argument("--wall-seconds", type=int, default=480)
    args = parser.parse_args()
    require(re.fullmatch(r"[a-z0-9-]{1,40}", args.phase) is not None, "PHASE_NAME")
    require(
        1 <= args.max_ranges <= 48 and 180 <= args.wall_seconds <= 1800, "READ_BUDGET"
    )
    os.umask(0o077)
    checked_directory(ROOT)
    checked_directory(ROOT / "chunks")
    evidence = ROOT / args.phase
    require(not evidence.exists(), "PHASE_ALREADY_EXISTS")
    evidence.mkdir(mode=0o700)
    try:
        run(args, evidence)
    except Exception as exc:
        # Do not serialize exception messages containing HTTP URLs or auth details.
        code = (
            str(exc)
            if isinstance(exc, ValueError)
            and re.fullmatch(r"[A-Z0-9_]{1,80}", str(exc))
            else type(exc).__name__
        )
        failure = {
            "status": "readonly_recovery_incomplete",
            "code": code,
            "request_id": REQUEST,
            "science_dispatch_performed": False,
            "partial_bytes_preserved": True,
            "official_cache_import_performed": False,
            "full_archive_success_claimed": False,
        }
        put_json(evidence / "FAILURE.json", failure)
        print(json.dumps(failure), flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
