"""Read one already-pinned wheel as bytes and ZIP metadata; execute no wheel code."""
import argparse
import email.parser
import email.policy
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import urllib.request
import zipfile


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        raise ValueError("REDIRECT_NOT_ADMITTED")


def timeout(signum, frame):
    raise TimeoutError("WALL_LIMIT")


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--out", required=True)
    args.add_argument("--lock", required=True)
    args.add_argument("--lock-sha", required=True)
    args.add_argument("--source-sha", required=True)
    a = args.parse_args()
    start = time.monotonic()
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15-os.nice(0))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 7))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_FSIZE, (3145728, 3145728))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(60)
    out = Path(a.out)
    assert out.is_absolute()
    out.mkdir(mode=0o700)
    result = {"schema": "pft.pinned-wheel-tag-inspection.v1", "completed": False,
              "http_open_attempted": 0, "body_bytes_read": 0,
              "automatic_retry": False, "wheel_code_executed": False,
              "model_loads": 0, "model_forwards": 0, "errors": [],
              "python": sys.version, "executable": sys.executable,
              "run_id": os.environ["GITHUB_RUN_ID"],
              "commit": os.environ["GITHUB_SHA"]}
    try:
        source = Path(__file__).read_bytes()
        assert hashlib.sha256(source).hexdigest() == a.source_sha
        lock_bytes = Path(a.lock).read_bytes()
        assert len(lock_bytes) == 69357 and hashlib.sha256(lock_bytes).hexdigest() == a.lock_sha
        lock = json.loads(lock_bytes)
        wheels = [w for w in lock["wheels"] if w["name"] == "pydantic-core"]
        assert len(wheels) == 1
        w = wheels[0]
        assert w["version"] == "2.41.5" and w["bytes"] == 2073164
        assert w["sha256"] == "406bf18d345822d6c21366031003612b9c77b3e29ffdb0f612367352aab7d586"
        assert w["url"].startswith("https://files.pythonhosted.org/packages/")
        result["source"] = {"bytes": len(source), "sha256": a.source_sha}
        result["lock"] = {"bytes": len(lock_bytes), "sha256": a.lock_sha}
        result["wheel_pin"] = w
        path = out / w["filename"]
        digest = hashlib.sha256()
        result["http_open_attempted"] += 1
        with path.open("xb") as f:
            with urllib.request.build_opener(NoRedirect).open(w["url"], timeout=20) as response:
                assert response.status == 200 and response.geturl() == w["url"]
                while True:
                    b = response.read(min(65536, w["bytes"]+1-result["body_bytes_read"]))
                    if not b:
                        break
                    result["body_bytes_read"] += len(b)
                    f.write(b)
                    digest.update(b)
                    assert result["body_bytes_read"] <= w["bytes"], "BODY_CAP"
            f.flush()
            os.fsync(f.fileno())
        result["body_sha256"] = digest.hexdigest()
        assert result["body_bytes_read"] == w["bytes"] and digest.hexdigest() == w["sha256"]
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            assert 0 < len(infos) <= 256
            names = [x.filename for x in infos]
            assert len(set(names)) == len(names)
            for kind in ("WHEEL", "METADATA"):
                members = [x for x in infos if x.filename.endswith(".dist-info/"+kind)]
                assert len(members) == 1 and members[0].file_size <= 131072
                raw = archive.read(members[0])
                with (out/(kind+".txt")).open("xb") as f:
                    f.write(raw); f.flush(); os.fsync(f.fileno())
                message = email.parser.BytesParser(policy=email.policy.default).parsebytes(raw)
                assert not message.defects
                record = {"member": members[0].filename, "bytes": len(raw),
                          "sha256": hashlib.sha256(raw).hexdigest()}
                if kind == "WHEEL":
                    record["raw_utf8"] = raw.decode("utf-8")
                    record["tags"] = [str(x) for x in message.get_all("Tag", [])]
                    fields = w["filename"][:-4].rsplit("-", 3)
                    wanted = {a+"-"+b+"-"+c for a in fields[1].split(".")
                              for b in fields[2].split(".") for c in fields[3].split(".")}
                    record["filename_expanded"] = sorted(wanted)
                    record["old_comparison_equal"] = wanted == {x.strip() for x in record["tags"]}
                result[kind] = record
        result["source_unchanged"] = Path(__file__).read_bytes() == source
        result["lock_unchanged"] = Path(a.lock).read_bytes() == lock_bytes
        assert result["source_unchanged"] and result["lock_unchanged"]
        result["completed"] = True
    except BaseException as e:
        result["errors"].append({"type": type(e).__name__, "message": str(e)[:1024]})
    finally:
        signal.alarm(0)
        u = resource.getrusage(resource.RUSAGE_SELF)
        result["cost_before_final_write"] = {"user_seconds": u.ru_utime,
            "system_seconds": u.ru_stime, "peak_rss_kib": u.ru_maxrss,
            "wall_seconds": time.monotonic()-start, "whole_workflow_cost_known": False}
        encoded = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
        assert len(encoded) <= 32768
        with (out/"RESULT.json").open("xb") as f:
            f.write(encoded); f.flush(); os.fsync(f.fileno())
        print(encoded.decode(), end="")
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
