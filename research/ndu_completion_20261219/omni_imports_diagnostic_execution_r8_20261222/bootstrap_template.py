"""SOURCE ONLY template: stage bytes, then exec the isolated launcher at the same PID."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import tarfile
import time
import traceback
import urllib.parse
import urllib.request

SPEC = json.loads(r'''__SPEC_JSON__''')
CAPSULE_SHA256 = "__CAPSULE_SHA256__"
CAPSULE_B64 = "__CAPSULE_B64__"
FILE_LIMIT, OUTPUT_LIMIT = 134217728, 8388608
ARTIFACTS = ("ndu_imports_bootstrap.json", "ndu_imports_summary.json", "ndu_imports_evidence.tar.xz")


def need(value, code):
    if not value:
        raise ValueError(code)


def ident(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "ordinary_regular_file")
    h, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            size += len(block)
            need(size <= FILE_LIMIT, "single_file_limit")
            h.update(block)
    return {"bytes": size, "sha256": h.hexdigest()}


def write(path, raw):
    need(len(raw) <= FILE_LIMIT, "bounded_write")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())


def encoded(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()


def allowed(url):
    p = urllib.parse.urlsplit(url)
    host = p.hostname or ""
    return (p.scheme == "https" and p.port in (None, 443) and not p.username and not p.password
            and not p.fragment and (host == "huggingface.co" or host.endswith(".huggingface.co")
                                    or host.endswith(".hf.co")))


class Redirect(urllib.request.HTTPRedirectHandler):
    max_redirections, max_repeats = 5, 1
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        need(allowed(newurl), "public_asset_https_redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(root, name, row, deadline):
    need(time.monotonic() < deadline and allowed(row["url"]), "public_asset_before_deadline")
    target, count, digest = root / name, 0, hashlib.sha256()
    target.parent.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirect())
    request = urllib.request.Request(row["url"], headers={"Accept-Encoding": "identity"})
    with opener.open(request, timeout=min(30, max(0.1, deadline-time.monotonic()))) as response:
        need(response.status == 200 and allowed(response.geturl()) and
             response.headers.get("Content-Encoding", "identity") == "identity", "public_asset_response")
        with target.open("xb") as out:
            while True:
                need(time.monotonic() < deadline, "public_asset_read_deadline")
                block = response.read(min(1048576, row["bytes"] - count + 1))
                if not block:
                    break
                count += len(block)
                need(count <= row["bytes"] <= FILE_LIMIT, "public_asset_bounded_body")
                digest.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        declared = response.headers.get("Content-Length")
        need(declared is None or int(declared) == count, "public_asset_content_length")
    need({"bytes": count, "sha256": digest.hexdigest()} == {k: row[k] for k in ("bytes", "sha256")},
         "original_public_asset_identity")
    need(time.monotonic() < deadline, "public_asset_verified_before_absolute_deadline")
    return {"bytes": count, "sha256": digest.hexdigest(), "attempts": 1}


def verify(root):
    files = {}
    for directory in ("source", "inputs", "publication"):
        for path in sorted((root / directory).rglob("*")):
            need(not path.is_symlink() and (path.is_file() or path.is_dir()), "ordinary_input_tree")
            if path.is_file():
                files[str(path.relative_to(root))] = ident(path)
    need(files == SPEC["files"] and len(files) == 53, "complete_53_byte_inputs")
    return files


def main():
    started = time.monotonic()
    os.umask(0o077)
    cwd, code = Path.cwd().resolve(), 1
    root = cwd / "ndu_imports_diagnostic_v8"
    bootstrap, summary, archive = [cwd / n for n in ARTIFACTS]
    need(not root.exists() and not any(p.exists() for p in (bootstrap, summary, archive)),
         "fresh_owned_imports_diagnostic_request")
    root.mkdir(mode=0o700)
    result = {"schema": "hepta.omni.imports-diagnostic.bootstrap.v1", "passed": False,
              "source_publication": SPEC["source_publication"], "source_freeze_sha256": SPEC["source_freeze_sha256"],
              "public_asset_requests": [], "launcher_exec_attempted": False,
              "scope": "byte-only bootstrap; passed is not a model result",
              "actual_provider_terminal_is_external": True, "resource_limits_modified": False}
    try:
        need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 13, 18)
             and not sys.flags.optimize, "ordinary_fixed_python")
        need(ident(Path(sys.executable).resolve()) == {"bytes": 6536120,
             "sha256": "dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f"}, "actual_python_bytes")
        result["rlimit_fsize"] = list(resource.getrlimit(resource.RLIMIT_FSIZE))
        need(result["rlimit_fsize"] == [FILE_LIMIT, FILE_LIMIT], "unchanged_official_research_file_contract")
        result["bootstrap_source"] = ident(Path(__file__))
        packed = base64.b64decode(CAPSULE_B64, validate=True)
        need(hashlib.sha256(packed).hexdigest() == CAPSULE_SHA256, "source_capsule_sha256")
        expected, seen, expanded = set(SPEC["files"]) - set(SPEC["fetch"]), set(), 0
        with tarfile.open(fileobj=io.BytesIO(packed), mode="r:xz") as bundle:
            for member in bundle:
                rel = Path(member.name)
                need(member.isfile() and member.name in expected and member.name not in seen and
                     not rel.is_absolute() and ".." not in rel.parts, "capsule_regular_exact_member")
                row = SPEC["files"][member.name]
                expanded += member.size
                need(member.size == row["bytes"] and expanded <= 2097152, "bounded_small_source_capsule")
                raw = bundle.extractfile(member).read(member.size + 1)
                need(len(raw) == member.size and hashlib.sha256(raw).hexdigest() == row["sha256"], "capsule_member_identity")
                write(root / member.name, raw)
                seen.add(member.name)
        need(seen == expected and len(seen) == 45 and len(SPEC["fetch"]) == 8, "fixed_capsule_and_public_assets")
        for name, row in sorted(SPEC["fetch"].items()):
            attempt = {"name": name, "started": True, "completed": False}
            result["public_asset_requests"].append(attempt)
            attempt.update(fetch(root, name, row, started + 120))
            attempt["completed"] = True
        result["identity_before"] = verify(root)
        cache = root / "parent_cache"
        cache.mkdir()
        command = [sys.executable, "-I", "-B", "-X", "pycache_prefix=" + str(cache),
                   str(root / "source/launch.py"), "--inputs", str(root / "inputs"), "--work", str(root / "work"),
                   "--archive", str(archive), "--summary", str(summary), "--parent-cache", str(cache),
                   "--freeze-sha256", SPEC["source_freeze_sha256"], "--publication", SPEC["source_publication"],
                   "--publication-receipt", str(root / "publication/RECEIPT.json"),
                   "--receipt-sha256", SPEC["publication_receipt_sha256"], "--provider-started-monotonic", repr(started)]
        result["identity_after"] = verify(root)
        need(result["identity_after"] == result["identity_before"], "bootstrap_source_bytes_stable")
        result.update(passed=True, launcher_exec_attempted=True, launcher_argv=command,
                      pid_before_exec=os.getpid(), elapsed_bootstrap_seconds=time.monotonic()-started)
        write(bootstrap, encoded(result))
        # The official runner owns/waits this PID. exec preserves PID/session/rlimits
        # and avoids another owned launcher group between it and the actual parent.
        os.execve(sys.executable, command, os.environ.copy())
        raise RuntimeError("execve_unexpected_return")
    except BaseException:
        result["passed"] = False
        result["error"] = traceback.format_exc()
    finally:
        try:
            result["identity_after"] = verify(root)
            need(result.get("identity_before") == result["identity_after"], "fixed_source_input_unchanged")
        except BaseException:
            result["identity_after_error"] = traceback.format_exc()
            result["passed"], code = False, 1
        result["elapsed_failed_bootstrap_seconds"] = time.monotonic() - started
        result["placeholder_artifacts"] = []
        if not summary.exists():
            write(summary, encoded({"schema": "hepta.omni.imports-diagnostic.not-started-or-incomplete.v1", "passed": False}))
            result["placeholder_artifacts"].append(summary.name)
        result["fallback_archive"] = not archive.exists()
        failure = root / "bootstrap_exec_failure.json" if bootstrap.exists() else bootstrap
        write(failure, encoded(result))
        if not archive.exists():
            with archive.open("xb") as out:
                with tarfile.open(fileobj=out, mode="w:xz") as bundle:
                    bundle.add(failure, arcname="bootstrap_failure.json", recursive=False)
                    for name in ("source", "inputs", "publication"):
                        for p in sorted((root / name).rglob("*")):
                            if p.is_file() and not p.is_symlink():
                                bundle.add(p, arcname="partial_bytes/" + str(p.relative_to(root)), recursive=False)
                out.flush()
                os.fsync(out.fileno())
    print(json.dumps({"passed": False, "scope": "bootstrap failure; launcher never completed", 
                      "actual_provider_terminal_is_external": True,
                      "artifacts": {p.name: ident(p) for p in (bootstrap, summary, archive)}}, separators=(",", ":")))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
