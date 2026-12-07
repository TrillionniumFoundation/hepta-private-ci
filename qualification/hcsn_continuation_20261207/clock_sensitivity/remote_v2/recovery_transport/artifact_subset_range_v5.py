"""Read selected fixed-version Kaggle outputs using the installed identity checks.

This task-owned recovery helper does not modify the installed release or mark the
router/provider request COLLECTED. It records a verified subset, never completion
of the provider's complete output set. No signed URL or credential is printed.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
from urllib.parse import urlsplit


"""Anonymous fixed-file range transport; used only after provider identity checks."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request


def ranged_transport(module):
    class RangeTransport(module.KaggleTransport):
        def download(self, url, path, *, expected_size, max_bytes, require_content_length=False):
            if expected_size is None or expected_size <= 2*1024*1024:
                return super().download(url, path, expected_size=expected_size,
                                        max_bytes=max_bytes, require_content_length=require_content_length)
            if type(expected_size) is not int or not 0 < expected_size <= max_bytes:
                raise module.AdapterError("RANGE_BUDGET", "Manifest size exceeds the selected byte budget.")
            self._download_url(url)
            path = Path(path)
            parts = path.parent/(path.name+".parts")
            parts.mkdir(mode=0o700, exist_ok=False)
            ranges = [(start, min(start+1024*1024, expected_size)-1)
                      for start in range(0, expected_size, 1024*1024)]

            def once(index, etag, attempt):
                start, end = ranges[index]
                current, response = url, None
                opener = urllib.request.build_opener(module.NoRedirect())
                headers = {"User-Agent":"HeptaRuntime-Kaggle/0.1.7", "Accept-Encoding":"identity",
                           "Range":f"bytes={start}-{end}"}
                if etag is not None and not etag.startswith("W/"):
                    headers["If-Range"] = etag
                for redirect in range(6):
                    self._download_url(current)
                    try:
                        response = opener.open(urllib.request.Request(current, headers=headers), timeout=60)
                        break
                    except urllib.error.HTTPError as error:
                        if error.code in (301,302,303,307,308) and error.headers.get("Location"):
                            current = urllib.parse.urljoin(current, error.headers["Location"])
                            self._download_url(current)
                            error.close()
                            continue
                        code = error.code
                        error.close()
                        raise module.RemoteError("RANGE_HTTP_ERROR", "Range request failed.", status=code) from None
                if response is None:
                    raise module.AdapterError("RANGE_REDIRECT_LIMIT", "Range request exceeded its redirect limit.")
                local = parts/f"part_{index:04d}_attempt_{attempt}.bin"
                try:
                    if response.status != 206:
                        raise module.AdapterError("RANGE_UNSUPPORTED", "Only a strict partial-content response is admitted.")
                    if response.headers.get("Content-Encoding") not in (None, "identity"):
                        raise module.AdapterError("RANGE_ENCODING", "Range response must use identity encoding.")
                    content_range = response.headers.get("Content-Range", "")
                    match = re.fullmatch(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)", content_range)
                    if match is None or tuple(map(int, match.groups())) != (start, end, expected_size):
                        raise module.AdapterError("RANGE_IDENTITY", "Content-Range differs from the exact requested interval.")
                    length = response.headers.get("Content-Length", "")
                    if not length.isdigit() or int(length) != end-start+1:
                        raise module.AdapterError("RANGE_LENGTH_HEADER", "Content-Length differs from the requested interval.")
                    actual_etag = response.headers.get("ETag")
                    if etag is not None and actual_etag != etag:
                        raise module.AdapterError("RANGE_ETAG", "Partial responses do not share the observed entity tag.")
                    fd = os.open(local, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
                    size, digest = 0, hashlib.sha256()
                    with os.fdopen(fd, "wb") as stream:
                        while True:
                            value = response.read(min(65536, end-start+2-size))
                            if not value:
                                break
                            size += len(value)
                            if size > end-start+1:
                                raise module.AdapterError("RANGE_OVERSIZE", "Partial response exceeds its exact interval.")
                            stream.write(value)
                            digest.update(value)
                        stream.flush()
                        os.fsync(stream.fileno())
                    if size != end-start+1:
                        raise module.RemoteError("RANGE_SHORT_BODY", "Partial response terminated before its declared length.")
                    return dict(index=index, start=start, end=end, total=expected_size, bytes=size,
                                sha256=digest.hexdigest(), file=local.name, attempt=attempt,
                                etag=actual_etag, http_content_length=int(length), content_range=content_range,
                                redirect_count=redirect, final_host=urllib.parse.urlsplit(current).hostname)
                finally:
                    response.close()

            def retrieve(index, etag):
                failures = []
                for attempt in (1, 2):
                    try:
                        record = once(index, etag, attempt)
                        record["prior_failures"] = failures
                        return record
                    except (urllib.error.URLError, TimeoutError, OSError) as error:
                        code = type(error).__name__
                    except module.RemoteError as error:
                        if error.code != "RANGE_SHORT_BODY":
                            raise
                        code = error.code
                    failure = {"index":index, "attempt":attempt, "error_code":code}
                    (parts/f"failure_{index:04d}_{attempt}.json").write_text(json.dumps(failure)+"\n")
                    failures.append(failure)
                raise module.RemoteError("RANGE_TRANSPORT_ERROR", "Two bounded attempts did not produce the complete range.")

            first = retrieve(0, None)
            records = [first]
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                futures = {pool.submit(retrieve, index, first["etag"]):index for index in range(1,len(ranges))}
                for future in concurrent.futures.as_completed(futures):
                    record = future.result()
                    records.append(record)
                    print(json.dumps({"stage":"verified_range", "file":path.name, "index":record["index"],
                                      "bytes":record["bytes"], "attempt":record["attempt"]}), flush=True)
            records.sort(key=lambda value:value["index"])
            digest, cursor = hashlib.sha256(), 0
            fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as output:
                for record in records:
                    body = (parts/record["file"]).read_bytes()
                    if record["start"] != cursor or len(body) != record["bytes"] or hashlib.sha256(body).hexdigest() != record["sha256"]:
                        raise module.AdapterError("RANGE_ASSEMBLY", "Retained interval bytes or contiguous coverage changed.")
                    output.write(body)
                    digest.update(body)
                    cursor += len(body)
                output.flush()
                os.fsync(output.fileno())
            if cursor != expected_size:
                raise module.AdapterError("RANGE_COVERAGE", "Assembled ranges do not cover the declared file.")
            receipt = {"schema":"hepta.fixed-artifact-ranges.v1", "file":path.name,
                       "bytes":cursor, "sha256":digest.hexdigest(), "all_ranges_206":True,
                       "max_concurrent_requests":3, "max_attempts_per_range":2,
                       "exact_content_ranges_and_lengths_verified":True, "chunks":records}
            (path.parent/(path.name+".RANGES.json")).write_text(json.dumps(receipt, indent=2)+"\n")
            # The retained complete-byte manifest check remains in the caller.
            return {"bytes":cursor, "sha256":digest.hexdigest(), "http_content_length":cursor,
                    "http_content_length_verified":True, "http_length_evidence":"complete_exact_range_partition"}
    return RangeTransport


BATCH = Path("/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3")
LAUNCHER = Path("/home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-196d-20261203-v3")
OUTPUT_ROOT = Path("/home/qian-qi/.local/state/hepta-cell-research")
MANIFEST = "hepta-execution-manifest.json"
FROZEN_FILES = {
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3/hepta_kaggle.py": "a7c0f17d16f1f7cde6a8687998f1d471f1b5f20db35a5bb2905ef862e0efc3de",
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3/kaggle_create_only.py": "cf47a57c22447a2b018d9613dc4b52a6b7bfa30eb76a6a0f930a8d5a11f7d5d1",
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3/kaggle_jobs.py": "5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef",
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3/kaggle_transport.py": "28f4183a8c541077c85c3a0e04d7a0a2b84b7e6736ad06ddf79a9226155e710a",
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3/private_dataset.py": "2ec72cd41e5848d7b90f6ab9227cc7736e6d4d3a8ad1681f029a12808681fea1",
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3/router_input_lease.py": "7fc682ba4a077e14c75055da98fe789951f30538c0754536efeb6e673b0feb60",
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3/tool_contract.py": "5b6a7fe714fdd32506707651ee3a98d9e81846e3eaaab4db83bda13d5895f309",
    "/home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-196d-20261203-v3/account_launcher.py": "ddcaeaea5f7d52c029962b0824ce6f8a29421af6d0a934964d3e40c620752bf2"
}


def verify_frozen_sources():
    """Check observed exact source bytes and descriptor-bound ownership before imports."""
    observed = {}
    expected_batch = {Path(p).name for p in FROZEN_FILES if Path(p).parent == BATCH}
    if {p.name for p in BATCH.glob("*.py")} != expected_batch:
        raise ValueError("fixed batch release module inventory changed")
    for name, expected_hash in FROZEN_FILES.items():
        path, fd = Path(name), os.open("/", os.O_RDONLY | os.O_DIRECTORY)
        try:
            for part in path.parts[1:-1]:
                directory = os.fstat(fd)
                if directory.st_uid not in (0, os.geteuid()) or directory.st_mode & 0o022:
                    raise ValueError("fixed release ancestor ownership or mode differs")
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd)
                fd = child
            directory = os.fstat(fd)
            if directory.st_uid not in (0, os.geteuid()) or directory.st_mode & 0o022:
                raise ValueError("fixed release parent ownership or mode differs")
            child = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
            try:
                info = os.fstat(child)
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size > 2*1024*1024:
                    raise ValueError("observed fixed source owner, mode, link count or size differs")
                with os.fdopen(child, "rb", closefd=False) as stream:
                    body = stream.read(2*1024*1024+1)
                if hashlib.sha256(body).hexdigest() != expected_hash:
                    raise ValueError("observed fixed source SHA-256 differs")
                observed[name] = dict(sha256=expected_hash, uid=info.st_uid, mode=stat.S_IMODE(info.st_mode))
            finally:
                os.close(child)
        finally:
            os.close(fd)
    return observed


def pinned(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{64}", value))


def checked_spec(value):
    fields = {"schema", "account", "provider_request_id", "notebook_ref", "notebook_version",
              "kernel_id", "source_sha256", "manifest_sha256", "artifacts", "max_selected_bytes", "output"}
    if value.get("schema") == "hepta.verified-artifact-subset.v2":
        fields.add("expected_remote_state")
        if value.get("expected_remote_state") not in ("COMPLETE", "ERROR"):
            raise ValueError("explicit original terminal state required")
    elif value.get("schema") != "hepta.verified-artifact-subset.v1":
        raise ValueError("known recovery request schema required")
    if set(value) != fields:
        raise ValueError("complete explicit subset request required")
    if value["account"] not in ("qiqian", "tomas", "sunfo") or not pinned(value["source_sha256"]):
        raise ValueError("configured account and frozen source identity required")
    if value["manifest_sha256"] is not None and not pinned(value["manifest_sha256"]):
        raise ValueError("previous manifest pin must be exact SHA-256")
    if any(type(value[k]) is not int or value[k] < 1 for k in ("notebook_version", "kernel_id")):
        raise ValueError("fixed original kernel and version required")
    names = value["artifacts"]
    if type(names) is not list or not 1 <= len(names) <= 8 or len(names) != len(set(names)):
        raise ValueError("one to eight distinct explicit artifact names required")
    if MANIFEST in names or any(not isinstance(n, str) or not n or n.startswith("/") or ".." in n.split("/") for n in names):
        raise ValueError("safe artifact names excluding the manifest required")
    if type(value["max_selected_bytes"]) is not int or not 1 <= value["max_selected_bytes"] <= 64*1024*1024:
        raise ValueError("bounded selected payload byte allowance required")
    output = Path(value["output"])
    if not output.is_absolute() or output.parent != OUTPUT_ROOT or output.name in ("", ".", ".."):
        raise ValueError("create-only output must be a direct child of the research directory")
    return value


def recover(spec):
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("run with the configured host interpreter and -I -B")
    spec = checked_spec(spec)
    os.umask(0o077)
    preimport_verified = verify_frozen_sources()
    # Reuse exactly the installed OAuth-only loader. No ambient key/token fallback.
    for key in ("KAGGLE_API_TOKEN", "KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_CONFIG_DIR"):
        os.environ.pop(key, None)
    sys.path[:0] = [str(LAUNCHER), str(BATCH)]
    import account_launcher
    import kaggle_transport
    from kaggle_create_only import CreateOnlyKaggleAdapter
    from kaggle_jobs import MAX_SOURCE, hash_file, safe_name

    kaggle_transport.KaggleTransport._load_credentials = account_launcher.isolated_oauth_load
    configuration = json.loads(account_launcher.CONFIG.read_text())
    account = configuration["accounts"][spec["account"]]
    transport = ranged_transport(kaggle_transport)(timeout=240,
        credentials_file=account["credentials_file"], expected_username=account["username"])
    adapter = CreateOnlyKaggleAdapter(transport, Path(account["batch_state_dir"]))
    root = Path(spec["output"])
    root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.parent.is_symlink():
        raise ValueError("output parent cannot be a symlink")
    root.mkdir(mode=0o700, exist_ok=False)
    started, stage, artifacts = time.perf_counter_ns(), "identity", []

    def write(name, value):
        with (root/name).open("x") as stream:
            json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())

    def progress(**fields):
        print(json.dumps(dict(stage=stage, elapsed_seconds=(time.perf_counter_ns()-started)/1e9, **fields)), flush=True)

    try:
        with adapter.ledger.locked(spec["provider_request_id"]):
            record = adapter.ledger.load(spec["provider_request_id"])
            for field in ("notebook_ref", "notebook_version", "kernel_id"):
                if record.get(field) != spec[field]:
                    raise ValueError("original provider identity differs")
            if record.get("submission_state") != "ACCEPTED" or record["intent"]["source_sha256"] != spec["source_sha256"]:
                raise ValueError("original accepted source differs")
            adapter._account_for(record)
            adapter._status(record)
            expected_state = spec.get("expected_remote_state", "COMPLETE")
            if record["remote_state"] != expected_state:
                raise ValueError("original version differs from the explicitly expected terminal state")
            remote = transport.call("get", adapter.ref_params(record))
            adapter._check_source_identity(record, remote)
            progress(identity_verified=True)
            stage = "fixed_version_catalog"
            sizes, items, _ = adapter._artifact_catalog(record, MANIFEST, spec["max_selected_bytes"])
            progress(output_count=len(items))
            stage = "execution_manifest"
            progress(initial_url_host=urlsplit(items[MANIFEST]).hostname)
            info = transport.download(items[MANIFEST], root/MANIFEST, expected_size=None,
                max_bytes=MAX_SOURCE, require_content_length=True)
            actual = hash_file(root/MANIFEST)
            adapter._require_http_length(info, actual)
            if {k:info[k] for k in ("bytes", "sha256")} != actual:
                raise ValueError("manifest transport and independent descriptor hashes differ")
            if spec["manifest_sha256"] is not None and actual["sha256"] != spec["manifest_sha256"]:
                raise ValueError("fresh original-version manifest differs from the prior pin")
            manifest_info = actual
            declared = adapter._manifest_entries(root, spec["provider_request_id"], MANIFEST)
            if set(declared) != set(items)-{MANIFEST}:
                raise ValueError("execution manifest does not exactly cover the fixed-version catalog")
            if any(n not in declared for n in spec["artifacts"]):
                raise ValueError("requested artifact is absent from the original manifest")
            if sum(declared[n]["bytes"] for n in spec["artifacts"]) > spec["max_selected_bytes"]:
                raise ValueError("selected payload budget exceeded")
            for name in spec["artifacts"]:
                name = safe_name(name)
                stage = "payload:"+name
                progress(initial_url_host=urlsplit(items[name]).hostname, expected_bytes=declared[name]["bytes"])
                target = root/name
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                info = transport.download(items[name], target, expected_size=declared[name]["bytes"],
                    max_bytes=spec["max_selected_bytes"]-sum(x["bytes"] for x in artifacts), require_content_length=True)
                actual = hash_file(target)
                adapter._require_http_length(info, actual)
                if actual != declared[name] or {k:info[k] for k in ("bytes", "sha256")} != actual:
                    raise ValueError("selected bytes differ from execution manifest or transport receipt")
                artifacts.append(dict(name=name, **actual, initial_url_host=urlsplit(items[name]).hostname,
                                      provider_list_size=sizes[name], provider_size_matches=sizes[name] == actual["bytes"],
                                      http_length_evidence=info.get("http_length_evidence", "single_response_content_length"),
                                      range_receipt_sha256=(hash_file(root/(name+".RANGES.json"))["sha256"]
                                          if (root/(name+".RANGES.json")).exists() else None)))
            receipt = dict(schema="hepta.verified-artifact-subset-receipt.v2",
                status=("VERIFIED_DECLARED_SUBSET" if expected_state == "COMPLETE"
                        else "VERIFIED_FAILURE_DIAGNOSTIC_SUBSET"),
                compute_succeeded=expected_state == "COMPLETE", provider_terminal_state=expected_state,
                request=spec, manifest=manifest_info, files=artifacts, declared_payload_count=len(declared),
                verified_selected_payload_count=len(artifacts), whole_output_set_collected=False,
                source_identity_verified=True, exact_version_verified=True,
                http_length_and_manifest_hash_verified=True, router_completion_state_modified=False,
                helper_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                frozen_source_verified_before_import=preimport_verified,
                frozen_import_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (
                    LAUNCHER/"account_launcher.py", BATCH/"kaggle_jobs.py", BATCH/"kaggle_transport.py")},
                wall_ns=time.perf_counter_ns()-started)
            write("SUBSET_RECEIPT.json", receipt)
            return receipt
    except Exception as error:
        failure = dict(status="SUBSET_INCOMPLETE", stage=stage, completed_files=artifacts,
                       error_code=getattr(error, "code", type(error).__name__),
                       wall_ns=time.perf_counter_ns()-started)
        write("FAILED.json", failure)
        print(json.dumps(failure), flush=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request")
    parser.add_argument("--verify-release", action="store_true")
    try:
        args = parser.parse_args()
        if args.verify_release:
            print(json.dumps(dict(status="FROZEN_SOURCES_VERIFIED", files=verify_frozen_sources()), sort_keys=True))
        elif args.request:
            print(json.dumps(recover(json.loads(Path(args.request).read_text())), sort_keys=True))
        else:
            raise ValueError("explicit request or release verification required")
    except Exception as failure:
        print(json.dumps(dict(ok=False, error_code=getattr(failure, "code", type(failure).__name__))))
        raise SystemExit(1)
