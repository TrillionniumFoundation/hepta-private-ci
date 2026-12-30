"""Acquire one exact public source file. No Parquet parse or audio decode."""
import argparse
import json
import os
from pathlib import Path
import resource
import time
import urllib.error
import urllib.parse
import urllib.request

from preparation_io import encode, publish, read_bound, require, sha, verify_package


class HTTPSRedirects(urllib.request.HTTPRedirectHandler):
    def __init__(self):
        super().__init__(); self.redirect_count = 0

    def redirect_request(self, request, fp, code, message, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        host = (parsed.hostname or "").lower()
        require(parsed.scheme == "https" and parsed.username is None and parsed.password is None,
                "HTTPS public-file redirect")
        require(host in ("huggingface.co", "hf.co") or host.endswith(".huggingface.co")
                or host.endswith(".hf.co") or host.endswith(".amazonaws.com"), "declared public dataset CDN")
        self.redirect_count += 1
        require(self.redirect_count <= 4, "bounded redirect chain")
        return super().redirect_request(request, fp, code, message, headers, newurl)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True); parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    here = Path(__file__).resolve().parent
    protocol, plan, _ = verify_package(here, args.protocol, args.protocol_sha256)
    directory = here / "source_private"
    directory.mkdir(mode=0o700, exist_ok=True)
    require(directory.resolve() == directory, "private fixed source directory")
    destination = directory / "source.parquet"
    source = plan["source"]
    pin = {"bytes": source["expected_bytes"], "sha256": source["expected_sha256"]}
    if destination.exists():
        read_bound(destination, pin)
        print(json.dumps({"status": "REUSED_EXACT_SOURCE", "downloads_this_invocation": 0, **pin}))
        return 0
    require(not (here / "ACQUISITION_RESULT.public.json").exists(), "do not silently retry a recorded acquisition attempt")
    started, cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.speech-stage-e.source-acquisition.v1", "status": "FAILED",
        "protocol_sha256": args.protocol_sha256, "source_url": source["url"], "expected": pin,
        "download_attempts": 1, "bytes_received": 0, "audio_decodes": 0, "model_calls": 0,
        "original_environment_or_network_configuration_changed": False}
    redirects = HTTPSRedirects()
    try:
        opener = urllib.request.build_opener(redirects)
        request = urllib.request.Request(source["url"], headers={"User-Agent": "Hepta-frozen-input-audit/1.0", "Accept-Encoding": "identity"})
        chunks = []
        with opener.open(request, timeout=45) as response:
            require(response.status == 200, "exact public source response")
            while True:
                block = response.read(min(65536, pin["bytes"] + 1 - result["bytes_received"]))
                if not block:
                    break
                chunks.append(block); result["bytes_received"] += len(block)
                require(result["bytes_received"] <= pin["bytes"], "download byte cap")
        raw = b"".join(chunks)
        require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "source full byte identity")
        result["artifact"] = publish(destination, raw)
        result["status"] = "ACQUIRED_EXACT_PINNED_SOURCE_NO_DECODE"
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "HTTP_status": getattr(error, "code", None)}
    result.update(redirects=redirects.redirect_count, wall_seconds=time.monotonic() - started,
                  CPU_seconds=time.process_time() - cpu,
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    receipt = publish(here / "ACQUISITION_RESULT.public.json", encode(result))
    print(json.dumps({"status": result["status"], "receipt": receipt, "bytes_received": result["bytes_received"]}))
    return 0 if result["status"] == "ACQUIRED_EXACT_PINNED_SOURCE_NO_DECODE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
