"""Read the pinned public Qwen release once, before any model/tokenizer load."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

REVISION = "060db6499f32faf8b98477b0a26969ef7d8b9987"
MODEL = "Qwen/Qwen2.5-0.5B"
FILES = ("config.json", "generation_config.json", "merges.txt", "tokenizer.json",
         "tokenizer_config.json", "vocab.json", "LICENSE", "model.safetensors")
BASE = "https://huggingface.co/" + MODEL + "/resolve/" + REVISION + "/"


class PublicHTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urllib.parse.urlsplit(newurl)
        host = target.hostname or ""
        if (target.scheme != "https" or target.username is not None or target.password is not None
                or target.port not in (None, 443)
                or not (host == "huggingface.co" or host.endswith(".huggingface.co")
                        or host == "hf.co" or host.endswith(".hf.co"))):
            raise ValueError("PUBLIC_ASSET_REDIRECT_SCOPE")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def json_write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def obtain(manifest_path, manifest_sha256, destination, output, worker_start):
    """No authentication, model construction, pip, range resume, or request retry."""
    began, cpu = time.monotonic(), time.process_time()
    manifest_raw = Path(manifest_path).read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest() != manifest_sha256:
        raise ValueError("ASSET_MANIFEST_IDENTITY")
    manifest = json.loads(manifest_raw)
    if (manifest.get("schema") != "hepta-public-qwen-pinned-assets-v1"
            or manifest.get("model") != MODEL or manifest.get("revision") != REVISION
            or set(manifest.get("files", {})) != set(FILES)):
        raise ValueError("ASSET_MANIFEST_SCOPE")
    destination, output = Path(destination), Path(output)
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    result = {
        "schema": "hepta-public-qwen-single-read-v1",
        "revision": REVISION, "manifest_sha256": manifest_sha256,
        "complete": False, "file_attempts": 0, "completed_files": [],
        "model_loads": 0, "tokenizer_loads": 0, "model_forwards": 0,
        "automatic_retries": 0, "explicit_origin_authorization_headers": 0,
        "range_resume_requests": 0, "error": None,
    }
    current = None
    try:
        for ordinal, name in enumerate(FILES):
            if time.monotonic() - worker_start >= 300:
                raise TimeoutError("PUBLIC_ASSET_DOWNLOAD_WALL")
            expected = manifest["files"][name]
            size = expected["bytes"]
            if type(size) is not int or not 0 < size <= 988097824:
                raise ValueError("PUBLIC_ASSET_SIZE")
            sha = hashlib.sha256()
            git = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
            current = {
                "ordinal": ordinal, "name": name, "bytes_observed": 0, "bytes_written": 0,
                "expected_bytes": size, "complete": False,
                "http_status": None, "declared_length": None,
            }
            result["file_attempts"] += 1
            json_write(output / ("START_%02d.json" % ordinal), current)
            opener = urllib.request.build_opener(PublicHTTPSRedirect())
            request = urllib.request.Request(BASE + name, headers={
                "User-Agent": "HeptaRuntime-Public-ICL-Replay/1.0",
                "Accept-Encoding": "identity",
            })
            with opener.open(request, timeout=30) as response:
                current["http_status"] = response.status
                current["declared_length"] = response.headers.get("Content-Length")
                current["final_host"] = urllib.parse.urlsplit(response.geturl()).hostname
                if response.status != 200:
                    raise ValueError("PUBLIC_ASSET_HTTP_STATUS")
                enc = response.headers.get("Content-Encoding")
                if enc not in (None, "identity"):
                    raise ValueError("PUBLIC_ASSET_ENCODING")
                length = current["declared_length"]
                if length is not None and (not length.isdigit() or int(length) != size):
                    raise ValueError("PUBLIC_ASSET_HTTP_LENGTH")
                with (destination / name).open("xb") as stream:
                    while True:
                        if time.monotonic() - worker_start >= 300:
                            raise TimeoutError("PUBLIC_ASSET_DOWNLOAD_WALL")
                        block = response.read(min(1 << 20, size + 1 - current["bytes_observed"]))
                        if not block:
                            break
                        current["bytes_observed"] += len(block)
                        sha.update(block)
                        git.update(block)
                        written = stream.write(block)
                        current["bytes_written"] += written
                        if written != len(block):
                            raise IOError("PUBLIC_ASSET_SHORT_WRITE")
                        if current["bytes_observed"] > size:
                            raise ValueError("PUBLIC_ASSET_BODY_LIMIT")
                    stream.flush()
                    os.fsync(stream.fileno())
            current.update(sha256=sha.hexdigest(), git_blob_sha1=git.hexdigest())
            if current["bytes_observed"] != size:
                raise ValueError("PUBLIC_ASSET_BODY_LENGTH")
            if "sha256" in expected and current["sha256"] != expected["sha256"]:
                raise ValueError("PUBLIC_ASSET_SHA256")
            if name != "model.safetensors" and current["git_blob_sha1"] != expected["git_blob_sha1"]:
                raise ValueError("PUBLIC_ASSET_GIT_BLOB")
            if name == "model.safetensors" and expected.get("sha256") != "88c142557820ccad55bb59756bfcfcf891de9cc6202816bd346445188a0ed342":
                raise ValueError("PUBLIC_ASSET_LFS_POINTER")
            current["complete"] = True
            json_write(output / ("ACK_%02d.json" % ordinal), current)
            result["completed_files"].append(dict(current))
            current = None
        result["complete"] = len(result["completed_files"]) == len(FILES)
    except BaseException as exc:
        result["error"] = {
            "type": type(exc).__name__,
            "message_sha256": hashlib.sha256(str(exc).encode()).hexdigest(),
            "http_status": exc.code if isinstance(exc, urllib.error.HTTPError) else None,
        }
        if current is not None:
            current["observed_response_prefix_sha256"] = sha.hexdigest()
            current["prefix_git_digest_is_not_complete_blob_identity"] = True
            result["failed_file_prefix"] = current
        raise
    finally:
        result["self_cpu_seconds_before_final_write"] = time.process_time() - cpu
        result["wall_seconds_before_final_write"] = time.monotonic() - began
        result["worker_elapsed_wall_before_final_write"] = time.monotonic() - worker_start
        result["final_write_tail_unmeasured"] = True
        json_write(output / "DOWNLOAD_RESULT.json", result)
    return destination
