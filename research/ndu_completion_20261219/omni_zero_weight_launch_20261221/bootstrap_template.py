"""SOURCE ONLY template. Normal research runner, fixed public assets, zero weights."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import tarfile
import time
import traceback
import urllib.parse
import urllib.request

SPEC = json.loads(r'''__SPEC_JSON__''')
CAPSULE_SHA256 = "__CAPSULE_SHA256__"
CAPSULE_B64 = "__CAPSULE_B64__"
FILE_LIMIT = 134217728
ARTIFACTS = ("ndu_zero_bootstrap.json", "ndu_zero_summary.json", "ndu_zero_evidence.tar.xz")


def need(value, code):
    if not value:
        raise ValueError(code)


def ident(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "regular_file")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return {"bytes": path.stat().st_size, "sha256": h.hexdigest()}


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def allowed(url):
    parsed = urllib.parse.urlsplit(url)
    host = parsed.hostname or ""
    return (parsed.scheme == "https" and not parsed.username and not parsed.password and
            (host in ("huggingface.co", "hf.co") or host.endswith(".huggingface.co") or host.endswith(".hf.co")))


class FixedHTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        need(allowed(newurl), "official_https_redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(root, name, row, deadline):
    need(time.monotonic() < deadline and allowed(row["url"]), "fixed_public_fetch_deadline")
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(row["url"], headers={"Accept-Encoding": "identity"})
    opener = urllib.request.build_opener(FixedHTTPSRedirect())
    h, size = hashlib.sha256(), 0
    with opener.open(request, timeout=min(30, max(0.1, deadline-time.monotonic()))) as response:
        need(response.status == 200 and allowed(response.geturl()), "official_asset_response")
        need(response.headers.get("Content-Encoding", "identity") == "identity", "asset_encoding")
        final = urllib.parse.urlsplit(response.geturl())
        with path.open("xb") as out:
            while True:
                need(time.monotonic() < deadline, "public_asset_download_deadline")
                block = response.read(min(1048576, row["bytes"] - size + 1))
                if not block:
                    break
                size += len(block)
                need(size <= row["bytes"] and size <= FILE_LIMIT, "asset_size")
                out.write(block)
                h.update(block)
            out.flush()
            os.fsync(out.fileno())
        declared = response.headers.get("Content-Length")
        need(declared is None or int(declared) == size, "asset_content_length")
    need(size == row["bytes"] and h.hexdigest() == row["sha256"], "asset_full_sha256")
    return {"name": name, "bytes": size, "sha256": h.hexdigest(), "url": row["url"],
            "resolved_origin_path": final._replace(query="", fragment="").geturl(),
            "resolved_query_present": bool(final.query), "attempts": 1}


def verify(root):
    got = {str(p.relative_to(root)): ident(p) for sub in ("inputs", "source")
           for p in sorted((root / sub).rglob("*")) if p.is_file()}
    need(got == SPEC["files"], "complete_36_fixed_files")
    need(not any(p.is_symlink() for sub in ("inputs", "source")
                 for p in (root / sub).rglob("*")), "no_input_symlinks")
    return got


def main():
    started = time.monotonic()
    os.umask(0o077)
    cwd = Path.cwd().resolve()
    root = cwd / "ndu_zero_weight_v1"
    bootstrap, summary, archive = [cwd / name for name in ARTIFACTS]
    need(not root.exists() and not root.is_symlink() and not any(p.exists() for p in (bootstrap, summary, archive)),
         "fresh_task_outputs")
    root.mkdir(mode=0o700)
    result = {"schema": "hepta.omni.zero-weight.bootstrap.v1", "passed": False,
              "source_publication": SPEC["source_publication"], "source_freeze_sha256": SPEC["source_freeze_sha256"],
              "checkpoint_tensor_bytes_read": 0, "public_asset_requests": [],
              "entrypoint_started": False, "entrypoint_system_exit": None,
              "actual_OS_exit_requires_provider_receipt": True, "resource_limits_modified": False}
    code = 1
    try:
        result["rlimit_fsize"] = list(resource.getrlimit(resource.RLIMIT_FSIZE))
        need(result["rlimit_fsize"][0] == FILE_LIMIT, "ordinary_research_file_contract")
        need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 13, 18) and
             sys.flags.optimize == 0, "fixed_python")
        result["bootstrap_source"] = ident(Path(__file__))
        packed = base64.b64decode(CAPSULE_B64, validate=True)
        need(hashlib.sha256(packed).hexdigest() == CAPSULE_SHA256, "source_capsule_hash")
        seen, expanded = set(), 0
        expected = set(SPEC["files"]) - set(SPEC["fetch"])
        with tarfile.open(fileobj=io.BytesIO(packed), mode="r:xz") as bundle:
            for member in bundle:
                need(member.isfile() and member.name in expected and member.name not in seen,
                     "source_capsule_member")
                rel = Path(member.name)
                need(not rel.is_absolute() and ".." not in rel.parts, "capsule_path")
                expected_identity = SPEC["files"][member.name]
                need(member.size == expected_identity["bytes"], "capsule_member_size")
                expanded += member.size
                need(expanded <= 2097152, "small_source_capsule_limit")
                raw = bundle.extractfile(member).read(member.size+1)
                need(len(raw) == member.size and hashlib.sha256(raw).hexdigest() == expected_identity["sha256"],
                     "capsule_member_identity")
                write(root / member.name, raw)
                seen.add(member.name)
        need(seen == expected, "complete_source_capsule")
        deadline = started + 300
        for name, row in sorted(SPEC["fetch"].items()):
            attempt = {"name": name, "url": row["url"], "started": True, "completed": False}
            result["public_asset_requests"].append(attempt)
            attempt.update(fetch(root, name, row, deadline))
            attempt["completed"] = True
        result["identity_before"] = verify(root)
        need(result["identity_before"]["source/SOURCE_FREEZE.json"]["sha256"] == SPEC["source_freeze_sha256"],
             "fixed_source_freeze")
        need(not any(n in sys.modules for n in ("zero_common", "owned_run")), "fresh_scientific_namespace")
        entry = root / "source" / "run_once.py"
        argv = [str(entry), "--inputs", str(root / "inputs"), "--work", str(root / "work"),
                "--archive", str(archive), "--summary", str(summary),
                "--freeze-sha256", SPEC["source_freeze_sha256"], "--publication", SPEC["source_publication"]]
        result["entrypoint_argv"] = argv
        prior = sys.argv
        prior_no_bytecode = sys.dont_write_bytecode
        result["entrypoint_bytecode_control"] = {"original": prior_no_bytecode, "during": True,
                                                "scope": "same-process frozen runpy entrypoint only"}
        result["entrypoint_started"] = True
        try:
            sys.dont_write_bytecode = True
            sys.argv = argv
            try:
                runpy.run_path(str(entry), run_name="__main__")
                raise RuntimeError("frozen_entrypoint_returned_without_SystemExit")
            except SystemExit as exit_event:
                need(type(exit_event.code) is int, "entrypoint_integer_SystemExit")
                result["entrypoint_system_exit"] = exit_event.code
        finally:
            sys.argv = prior
            sys.dont_write_bytecode = prior_no_bytecode
            result["entrypoint_bytecode_control"]["restored"] = sys.dont_write_bytecode
        saved = json.loads(summary.read_bytes())
        result["saved_scientific_summary"] = saved
        need(result["entrypoint_system_exit"] == 0 and saved["passed"] is True and
             saved["archive"] == ident(archive), "complete_zero_weight_entrypoint")
        result["passed"], code = True, 0
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        try:
            result["identity_after"] = verify(root)
            need(result.get("identity_before") == result["identity_after"], "source_input_identity_unchanged")
        except BaseException:
            result["identity_after_error"] = traceback.format_exc()
            result["passed"], code = False, 1
        result["elapsed_bootstrap_and_entrypoint_seconds"] = time.monotonic() - started
        result["created_placeholders"] = []
        if not summary.exists():
            write(summary, json_bytes({"schema": "hepta.omni.zero-weight.not-started-or-incomplete.v1",
                                      "passed": False, "entrypoint_started": result["entrypoint_started"]}))
            result["created_placeholders"].append(summary.name)
        result["fallback_archive_created"] = not archive.exists()
        write(bootstrap, json_bytes(result))
        if not archive.exists():
            with archive.open("xb") as out:
                with tarfile.open(fileobj=out, mode="w:xz") as bundle:
                    bundle.add(bootstrap, arcname="bootstrap_failure.json", recursive=False)
                    evidence = root / "work" / "evidence"
                    for p in sorted(evidence.rglob("*")) if evidence.exists() else []:
                        if p.is_file() and not p.is_symlink():
                            bundle.add(p, arcname="partial_evidence/"+str(p.relative_to(evidence)), recursive=False)
                out.flush()
                os.fsync(out.fileno())
    print(json.dumps({"passed": result["passed"], "entrypoint_system_exit": result["entrypoint_system_exit"],
                      "actual_OS_exit_is_external": True, "artifacts": {p.name: ident(p) for p in (bootstrap, summary, archive)}}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
