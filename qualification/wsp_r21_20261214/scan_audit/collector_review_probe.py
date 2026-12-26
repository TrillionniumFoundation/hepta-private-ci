"""Synthetic, offline probes used for the independent October collector review.

This is a diagnostic reproducer, not a post-fix acceptance suite. A changed
preflight API may block an old fixture before its intended branch is reached;
that observation must not be reported as proof that a race has been repaired.
No real selection/final data are read and every network call is mocked.
"""
import concurrent.futures
import hashlib
import importlib.util
import json
import lzma
from pathlib import Path
import struct
import tempfile
import threading
from unittest.mock import patch
import urllib.error

SOURCE = Path(__file__).resolve().parent.parent / "october/collect.py"


def run():
    spec = importlib.util.spec_from_file_location("review_collect", SOURCE)
    collect = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collect)
    result = {"source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              "synthetic_only": True, "real_network_calls": 0, "observations": {}}
    observations = result["observations"]
    with tempfile.TemporaryDirectory(prefix="collector-review-") as tmp:
        root = Path(tmp)
        artifact = root / "unrelated.txt"
        artifact.write_bytes(b"unrelated object")
        manifest = root / "freeze.json"
        manifest.write_text(json.dumps({"next_stage": 1, "artifacts": [
            {"path": str(artifact), "sha256": collect.sha(artifact.read_bytes())}]}))
        try:
            value = collect.verify_freeze(manifest, 1)
            observations["unrelated_freeze"] = {"accepted": True, "return": value}
        except Exception as error:
            observations["unrelated_freeze"] = {"accepted": False, "error": str(error),
                                                  "type": type(error).__name__}
        prior = root / "prior"
        (prior / "october/data").mkdir(parents=True)
        (prior / "october/data/stage0.json").write_text(json.dumps({
            "decoder": collect.DECODER_SHA, "days": []}))
        (root / "stage0.json").write_text("{}")
        failed = {"path": "synthetic", "complete": False, "errors": [{"code": 429}]}
        for label, stage, frozen in [("invalid_prior_stage", 1, manifest),
                                      ("existing_current_stage", 0, None)]:
            with patch.object(collect, "PRIOR", prior), \
                    patch.object(collect, "load_decoder", return_value=object()), \
                    patch.object(collect, "fetch_one", return_value=failed) as fetch:
                try:
                    collect.run(root, stage, frozen)
                    error_text = None
                except Exception as error:
                    error_text = str(error)
                observations[label] = {"fetch_calls": fetch.call_count, "error": error_text,
                    "incomplete_created": (root / f"stage{stage}.incomplete.json").exists()}
        original_read = Path.read_bytes
        old_raw = manifest.read_bytes()
        new_raw = b'{"next_stage":2,"artifacts":[]}'

        def swapping(path):
            value = original_read(path)
            if path == artifact:
                manifest.write_bytes(new_raw)
            return value

        try:
            with patch.object(Path, "read_bytes", swapping):
                returned = collect.verify_freeze(manifest, 1)
            observations["freeze_toctou"] = {
                "returned_unvalidated_new_hash": returned == collect.sha(new_raw),
                "returned_validated_old_hash": returned == collect.sha(old_raw)}
        except Exception as error:
            observations["freeze_toctou"] = {"blocked": True, "error": str(error),
                "branch_reached": manifest.read_bytes() == new_raw,
                "note": "A preflight rejection alone does not test a valid-manifest race."}

    body = lzma.compress(struct.pack(">IIIff", 1, 100001, 100000, 1., 1.), format=lzma.FORMAT_ALONE)

    class Reply:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size):
            return body

    with tempfile.TemporaryDirectory(prefix="collector-rate-") as tmp:
        root = Path(tmp)
        entered, limited = threading.Event(), threading.Event()
        calls = []

        def http(request, timeout):
            url = request.full_url
            calls.append({"url": url, "after_429": limited.is_set()})
            if "/06h_" in url:
                if not entered.wait(2):
                    raise RuntimeError("synthetic second request did not start")
                limited.set()
                raise urllib.error.HTTPError(url, 429, "limited", {"Retry-After": "60"}, None)
            if "https://www." in url:
                entered.set()
                if not limited.wait(2):
                    raise RuntimeError("synthetic rate response did not occur")
                raise urllib.error.HTTPError(url, 503, "unavailable", {}, None)
            return Reply()

        with patch.object(collect.urllib.request, "urlopen", side_effect=http):
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(collect.fetch_one, root, 5, hour, None) for hour in (6, 7)]
                outcomes = []
                for future in futures:
                    try:
                        outcomes.append(future.result()["complete"])
                    except Exception as error:
                        outcomes.append({"error": str(error), "type": type(error).__name__})
        observations["parallel_rate_limit"] = {"calls": calls, "outcomes": outcomes,
            "note": "If fetch_one now requires a shared stop token, rerun with the production run token."}

    with tempfile.TemporaryDirectory(prefix="collector-write-") as tmp:
        root = Path(tmp)
        target = root / "2026/09/05/05h_ticks.bi5"
        original_open = Path.open

        class Torn:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def write(self, data):
                with original_open(target, "xb") as stream:
                    stream.write(data[:5])
                raise OSError("synthetic interrupted write")

        def opening(path, *args, **kwargs):
            if path == target and args and args[0] == "xb":
                return Torn()
            return original_open(path, *args, **kwargs)

        try:
            with patch.object(collect.urllib.request, "urlopen", return_value=Reply()), \
                    patch.object(Path, "open", opening):
                collect.fetch_one(root, 5, 5, None)
        except Exception as error:
            observations["first_write_error"] = str(error)
        try:
            with patch.object(collect.urllib.request, "urlopen") as call:
                receipt = collect.fetch_one(root, 5, 5, None)
            observations["torn_cache_retry"] = {
                "cached_bytes": target.stat().st_size if target.exists() else None,
                "hour_marked_complete": receipt["complete"], "network_calls": call.call_count,
                "interrupted_final_path_write_exercised": target.exists() and target.stat().st_size == 5}
        except Exception as error:
            observations["torn_cache_retry"] = {"error": str(error), "type": type(error).__name__}
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
