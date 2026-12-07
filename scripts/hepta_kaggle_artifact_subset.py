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
import traceback
from urllib.parse import urlsplit


BATCH = Path(
    "/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-196d-20261203-v3"
)
LAUNCHER = Path(
    "/home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-196d-20261203-v3"
)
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
    "/home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-196d-20261203-v3/account_launcher.py": "ddcaeaea5f7d52c029962b0824ce6f8a29421af6d0a934964d3e40c620752bf2",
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
                if (
                    directory.st_uid not in (0, os.geteuid())
                    or directory.st_mode & 0o022
                ):
                    raise ValueError("fixed release ancestor ownership or mode differs")
                child = os.open(
                    part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd
                )
                os.close(fd)
                fd = child
            directory = os.fstat(fd)
            if directory.st_uid not in (0, os.geteuid()) or directory.st_mode & 0o022:
                raise ValueError("fixed release parent ownership or mode differs")
            child = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
            try:
                info = os.fstat(child)
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_uid != os.geteuid()
                    or info.st_nlink != 1
                    or stat.S_IMODE(info.st_mode) != 0o600
                    or info.st_size > 2 * 1024 * 1024
                ):
                    raise ValueError(
                        "observed fixed source owner, mode, link count or size differs"
                    )
                with os.fdopen(child, "rb", closefd=False) as stream:
                    body = stream.read(2 * 1024 * 1024 + 1)
                if hashlib.sha256(body).hexdigest() != expected_hash:
                    raise ValueError("observed fixed source SHA-256 differs")
                observed[name] = dict(
                    sha256=expected_hash,
                    uid=info.st_uid,
                    mode=stat.S_IMODE(info.st_mode),
                )
            finally:
                os.close(child)
        finally:
            os.close(fd)
    return observed


def pinned(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{64}", value))


def checked_spec(value):
    fields = {
        "schema",
        "account",
        "provider_request_id",
        "notebook_ref",
        "notebook_version",
        "kernel_id",
        "source_sha256",
        "manifest_sha256",
        "artifacts",
        "max_selected_bytes",
        "output",
    }
    if value.get("schema") == "hepta.verified-artifact-subset.v2":
        fields.add("expected_remote_state")
        if value.get("expected_remote_state") not in ("COMPLETE", "ERROR"):
            raise ValueError("explicit original terminal state required")
    elif value.get("schema") != "hepta.verified-artifact-subset.v1":
        raise ValueError("known recovery request schema required")
    if set(value) != fields:
        raise ValueError("complete explicit subset request required")
    if value["account"] not in ("qiqian", "tomas", "sunfo") or not pinned(
        value["source_sha256"]
    ):
        raise ValueError("configured account and frozen source identity required")
    if value["manifest_sha256"] is not None and not pinned(value["manifest_sha256"]):
        raise ValueError("previous manifest pin must be exact SHA-256")
    if any(
        type(value[k]) is not int or value[k] < 1
        for k in ("notebook_version", "kernel_id")
    ):
        raise ValueError("fixed original kernel and version required")
    names = value["artifacts"]
    if (
        type(names) is not list
        or not 1 <= len(names) <= 8
        or len(names) != len(set(names))
    ):
        raise ValueError("one to eight distinct explicit artifact names required")
    if MANIFEST in names or any(
        not isinstance(n, str) or not n or n.startswith("/") or ".." in n.split("/")
        for n in names
    ):
        raise ValueError("safe artifact names excluding the manifest required")
    if (
        type(value["max_selected_bytes"]) is not int
        or not 1 <= value["max_selected_bytes"] <= 64 * 1024 * 1024
    ):
        raise ValueError("bounded selected payload byte allowance required")
    output = Path(value["output"])
    if (
        not output.is_absolute()
        or output.parent != OUTPUT_ROOT
        or output.name in ("", ".", "..")
    ):
        raise ValueError(
            "create-only output must be a direct child of the research directory"
        )
    return value


def prepare_adapter(spec):
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("run with the configured host interpreter and -I -B")
    os.umask(0o077)
    preimport_verified = verify_frozen_sources()
    # Reuse exactly the installed OAuth-only loader. No ambient key/token fallback.
    for key in (
        "KAGGLE_API_TOKEN",
        "KAGGLE_USERNAME",
        "KAGGLE_KEY",
        "KAGGLE_CONFIG_DIR",
    ):
        os.environ.pop(key, None)
    sys.path[:0] = [str(LAUNCHER), str(BATCH)]
    import account_launcher
    import kaggle_transport
    from kaggle_create_only import CreateOnlyKaggleAdapter

    kaggle_transport.KaggleTransport._load_credentials = (
        account_launcher.isolated_oauth_load
    )
    configuration = json.loads(account_launcher.CONFIG.read_text())
    account = configuration["accounts"][spec["account"]]
    transport = kaggle_transport.KaggleTransport(
        timeout=60,
        credentials_file=account["credentials_file"],
        expected_username=account["username"],
    )
    adapter = CreateOnlyKaggleAdapter(transport, Path(account["batch_state_dir"]))
    return adapter, preimport_verified


def recover_failed_json(spec):
    """Explicitly weaker forensic read: ERROR + original source/version, no manifest."""
    spec = checked_spec(spec)
    if (
        spec.get("expected_remote_state") != "ERROR"
        or spec["artifacts"] != ["software_result.json"]
        or spec["max_selected_bytes"] > 65536
    ):
        raise ValueError(
            "only the explicitly authorized bounded failure JSON may use this diagnostic path"
        )
    adapter, verified = prepare_adapter(spec)
    from kaggle_jobs import hash_file, safe_name

    root = Path(spec["output"])
    root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.parent.is_symlink():
        raise ValueError("output parent cannot be a symlink")
    root.mkdir(mode=0o700, exist_ok=False)
    with adapter.ledger.locked(spec["provider_request_id"]):
        record = adapter.ledger.load(spec["provider_request_id"])
        if (
            any(
                record.get(k) != spec[k]
                for k in ("notebook_ref", "notebook_version", "kernel_id")
            )
            or record.get("submission_state") != "ACCEPTED"
            or record["intent"]["source_sha256"] != spec["source_sha256"]
        ):
            raise ValueError("original accepted execution differs")
        adapter._account_for(record)
        adapter._status(record)
        if record["remote_state"] != "ERROR":
            raise ValueError(
                "diagnostic read requires the original ERROR terminal state"
            )
        adapter._check_source_identity(
            record, adapter.transport.call("get", adapter.ref_params(record))
        )
        sizes, urls, display_duplicates = {}, {}, set()
        for action, destination, name_key in (
            ("files", sizes, "name"),
            ("output", urls, "fileName"),
        ):
            for page in adapter._pages(record, action):
                for item in page.get("files") or []:
                    name = safe_name(item.get(name_key, item.get("file_name")))
                    if len(destination) >= 5000 or (
                        action == "output" and name in destination
                    ):
                        raise ValueError(
                            "duplicate or oversized fixed-version metadata catalog"
                        )
                    if action == "files" and name in destination:
                        display_duplicates.add(name)
                    destination[name] = (
                        item.get("size") if action == "files" else item.get("url")
                    )
        catalog = dict(
            metadata_files=sorted(sizes),
            url_named_files=sorted(urls),
            metadata_count=len(sizes),
            url_count=len(urls),
            same_names=set(sizes) == set(urls),
            requested_in_metadata="software_result.json" in sizes,
            requested_in_output="software_result.json" in urls,
            manifest_present=MANIFEST in urls,
            ambiguous_provider_display_basenames=sorted(display_duplicates),
        )
        with (root / "FAILURE_CATALOG.json").open("x") as stream:
            json.dump(catalog, stream, sort_keys=True, indent=2)
        print(
            json.dumps(
                {
                    k: v
                    for k, v in catalog.items()
                    if k not in ("metadata_files", "url_named_files")
                }
            ),
            flush=True,
        )
        if "software_result.json" not in urls:
            raise ValueError(
                "failure result absent from the authoritative fixed-version full-path output catalog"
            )
        if MANIFEST in urls:
            raise ValueError(
                "manifest exists; use the stronger manifest-bound recovery path"
            )
        name = "software_result.json"
        info = adapter.transport.download(
            urls[name],
            root / name,
            expected_size=None,
            max_bytes=spec["max_selected_bytes"],
            require_content_length=True,
        )
        actual = hash_file(root / name)
        adapter._require_http_length(info, actual)
        if {k: info[k] for k in ("bytes", "sha256")} != actual:
            raise ValueError("diagnostic download and local hashes differ")
        receipt = dict(
            schema="hepta.unmanifested-failure-diagnostic.v1",
            status="UNMANIFESTED_FAILURE_DIAGNOSTIC",
            request=spec,
            file=dict(name=name, **actual),
            provider_terminal_state="ERROR",
            compute_succeeded=False,
            execution_manifest_verified=False,
            source_identity_verified=True,
            exact_version_verified=True,
            scientific_efficacy_evidence=False,
            http_length_verified=True,
            initial_url_host=urlsplit(urls[name]).hostname,
            provider_list_size=sizes.get(name),
            ambiguous_provider_display_basenames=sorted(display_duplicates),
            provider_display_names_match_output_paths=set(sizes) == set(urls),
            frozen_source_verified_before_import=verified,
            router_completion_state_modified=False,
            helper_source_sha256=hashlib.sha256(
                Path(__file__).read_bytes()
            ).hexdigest(),
        )
        with (root / "UNMANIFESTED_DIAGNOSTIC_RECEIPT.json").open("x") as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        return receipt


def recover(spec):
    spec = checked_spec(spec)
    adapter, preimport_verified = prepare_adapter(spec)
    transport = adapter.transport
    from kaggle_jobs import MAX_SOURCE, hash_file, safe_name

    root = Path(spec["output"])
    root.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.parent.is_symlink():
        raise ValueError("output parent cannot be a symlink")
    root.mkdir(mode=0o700, exist_ok=False)
    started, stage, artifacts = time.perf_counter_ns(), "identity", []

    def write(name, value):
        with (root / name).open("x") as stream:
            json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())

    def progress(**fields):
        print(
            json.dumps(
                dict(
                    stage=stage,
                    elapsed_seconds=(time.perf_counter_ns() - started) / 1e9,
                    **fields,
                )
            ),
            flush=True,
        )

    try:
        with adapter.ledger.locked(spec["provider_request_id"]):
            record = adapter.ledger.load(spec["provider_request_id"])
            for field in ("notebook_ref", "notebook_version", "kernel_id"):
                if record.get(field) != spec[field]:
                    raise ValueError("original provider identity differs")
            if (
                record.get("submission_state") != "ACCEPTED"
                or record["intent"]["source_sha256"] != spec["source_sha256"]
            ):
                raise ValueError("original accepted source differs")
            adapter._account_for(record)
            adapter._status(record)
            expected_state = spec.get("expected_remote_state", "COMPLETE")
            if record["remote_state"] != expected_state:
                raise ValueError(
                    "original version differs from the explicitly expected terminal state"
                )
            remote = transport.call("get", adapter.ref_params(record))
            adapter._check_source_identity(record, remote)
            progress(identity_verified=True)
            stage = "fixed_version_catalog"
            sizes, items, _ = adapter._artifact_catalog(
                record, MANIFEST, spec["max_selected_bytes"]
            )
            progress(output_count=len(items))
            stage = "execution_manifest"
            progress(initial_url_host=urlsplit(items[MANIFEST]).hostname)
            info = transport.download(
                items[MANIFEST],
                root / MANIFEST,
                expected_size=None,
                max_bytes=MAX_SOURCE,
                require_content_length=True,
            )
            actual = hash_file(root / MANIFEST)
            adapter._require_http_length(info, actual)
            if {k: info[k] for k in ("bytes", "sha256")} != actual:
                raise ValueError(
                    "manifest transport and independent descriptor hashes differ"
                )
            if (
                spec["manifest_sha256"] is not None
                and actual["sha256"] != spec["manifest_sha256"]
            ):
                raise ValueError(
                    "fresh original-version manifest differs from the prior pin"
                )
            manifest_info = actual
            declared = adapter._manifest_entries(
                root, spec["provider_request_id"], MANIFEST
            )
            if set(declared) != set(items) - {MANIFEST}:
                raise ValueError(
                    "execution manifest does not exactly cover the fixed-version catalog"
                )
            if any(n not in declared for n in spec["artifacts"]):
                raise ValueError(
                    "requested artifact is absent from the original manifest"
                )
            if (
                sum(declared[n]["bytes"] for n in spec["artifacts"])
                > spec["max_selected_bytes"]
            ):
                raise ValueError("selected payload budget exceeded")
            for name in spec["artifacts"]:
                name = safe_name(name)
                stage = "payload:" + name
                progress(
                    initial_url_host=urlsplit(items[name]).hostname,
                    expected_bytes=declared[name]["bytes"],
                )
                target = root / name
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                info = transport.download(
                    items[name],
                    target,
                    expected_size=declared[name]["bytes"],
                    max_bytes=spec["max_selected_bytes"]
                    - sum(x["bytes"] for x in artifacts),
                    require_content_length=True,
                )
                actual = hash_file(target)
                adapter._require_http_length(info, actual)
                if (
                    actual != declared[name]
                    or {k: info[k] for k in ("bytes", "sha256")} != actual
                ):
                    raise ValueError(
                        "selected bytes differ from execution manifest or transport receipt"
                    )
                artifacts.append(
                    dict(
                        name=name,
                        **actual,
                        initial_url_host=urlsplit(items[name]).hostname,
                        provider_list_size=sizes[name],
                        provider_size_matches=sizes[name] == actual["bytes"],
                    )
                )
            receipt = dict(
                schema="hepta.verified-artifact-subset-receipt.v3",
                status=(
                    "VERIFIED_DECLARED_SUBSET"
                    if expected_state == "COMPLETE"
                    else "VERIFIED_FAILURE_DIAGNOSTIC_SUBSET"
                ),
                compute_succeeded=None if expected_state == "COMPLETE" else False,
                provider_execution_completed=expected_state == "COMPLETE",
                computation_result_scope="provider completion does not determine the internal experiment outcome; inspect verified result artifacts",
                provider_terminal_state=expected_state,
                request=spec,
                manifest=manifest_info,
                files=artifacts,
                declared_payload_count=len(declared),
                verified_selected_payload_count=len(artifacts),
                whole_output_set_collected=False,
                source_identity_verified=True,
                exact_version_verified=True,
                http_length_and_manifest_hash_verified=True,
                router_completion_state_modified=False,
                helper_source_sha256=hashlib.sha256(
                    Path(__file__).read_bytes()
                ).hexdigest(),
                frozen_source_verified_before_import=preimport_verified,
                frozen_import_sha256={
                    str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (
                        LAUNCHER / "account_launcher.py",
                        BATCH / "kaggle_jobs.py",
                        BATCH / "kaggle_transport.py",
                    )
                },
                wall_ns=time.perf_counter_ns() - started,
            )
            write("SUBSET_RECEIPT.json", receipt)
            return receipt
    except Exception as error:
        failure = dict(
            status="SUBSET_INCOMPLETE",
            stage=stage,
            completed_files=artifacts,
            error_code=getattr(error, "code", type(error).__name__),
            wall_ns=time.perf_counter_ns() - started,
        )
        write("FAILED.json", failure)
        print(json.dumps(failure), flush=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request")
    parser.add_argument("--verify-release", action="store_true")
    parser.add_argument("--failed-json", action="store_true")
    try:
        args = parser.parse_args()
        if args.verify_release:
            print(
                json.dumps(
                    dict(
                        status="FROZEN_SOURCES_VERIFIED", files=verify_frozen_sources()
                    ),
                    sort_keys=True,
                )
            )
        elif args.request:
            recover_function = recover_failed_json if args.failed_json else recover
            print(
                json.dumps(
                    recover_function(json.loads(Path(args.request).read_text())),
                    sort_keys=True,
                )
            )
        else:
            raise ValueError("explicit request or release verification required")
    except Exception as failure:
        frames = [
            dict(file=Path(f.filename).name, line=f.lineno, function=f.name)
            for f in traceback.extract_tb(failure.__traceback__)[-3:]
        ]
        print(
            json.dumps(
                dict(
                    ok=False,
                    error_code=getattr(failure, "code", type(failure).__name__),
                    frames=frames,
                )
            )
        )
        raise SystemExit(1)
