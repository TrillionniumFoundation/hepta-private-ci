"""Bounded transport-only mocks; no network, model inference or optimization."""
import hashlib
import importlib.util
import io
import json
import tempfile
import time
import urllib.error
from datetime import datetime, timedelta, timezone
from email.message import Message
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Response(io.BytesIO):
    status = 200


def error(code, after=None):
    headers = Message()
    if after is not None:
        headers["Retry-After"] = after
    return urllib.error.HTTPError("https://example.invalid/input", code, "mock", headers, None)


def main():
    tests = [
        ("success", [b"abc"], 3, None, 1, []),
        ("503_then_success", [error(503), b"abc"], 3, None, 2, [1.]),
        ("429_retry_after_seconds", [error(429, "7"), b"abc"], 3, None, 2, [7.]),
        ("excess_retry_after", [error(503, "31")], 3, "RuntimeError", 1, []),
        ("permanent_404", [error(404)], 3, "HTTPError", 1, []),
        ("response_size_limit", [b"abcd"], 3, "RuntimeError", 1, []),
        ("third_temporary_failure_stops", [error(503), error(503), error(503)], 3, "HTTPError", 3, [1., 2.]),
        ("http_date_retry_after", [error(503, format_datetime(datetime.now(timezone.utc) + timedelta(seconds=10), usegmt=True)), b"abc"], 3, None, 2, "date"),
    ]
    outcomes = []
    with tempfile.TemporaryDirectory(prefix="diagnosis-loader-qualification-") as temporary:
        for index, (name, actions, limit, expected_error, count, expected_delays) in enumerate(tests):
            spec = importlib.util.spec_from_file_location("loader_case_" + str(index), ROOT / "binding.py")
            module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
            module.DOWNLOAD_JOURNAL = Path(temporary) / (name + ".json")
            actions = list(actions); calls = []; delays = []; receipts = []
            original_open = module.urllib.request.urlopen; original_sleep = module.time.sleep
            def fake_open(request, timeout):
                assert request.full_url == "https://example.invalid/input"
                assert 0 < timeout <= 35
                calls.append(timeout)
                action = actions.pop(0)
                if isinstance(action, BaseException):
                    raise action
                return Response(action)
            module.urllib.request.urlopen = fake_open
            module.time.sleep = lambda delay: delays.append(delay)
            caught = None; result = None
            try:
                result = module.download("https://example.invalid/input", limit, receipts, name)
            except BaseException as exception:
                caught = type(exception).__name__
            finally:
                module.urllib.request.urlopen = original_open; module.time.sleep = original_sleep
            assert caught == expected_error, (name, caught, expected_error)
            assert len(calls) == count, (name, calls)
            if expected_delays == "date":
                assert len(delays) == 1 and 8 <= delays[0] <= 10
            else:
                assert delays == expected_delays, (name, delays)
            if caught is None:
                assert result == b"abc" and receipts[-1]["sha256"] == hashlib.sha256(b"abc").hexdigest()
            durable = json.loads(module.DOWNLOAD_JOURNAL.read_text())
            assert durable == receipts and len(durable) == count
            outcomes.append({"case": name, "qualified": True, "mock_attempts": count,
                             "mock_sleep_seconds": delays, "observed_error": caught,
                             "receipt_count": len(durable)})
    record = {"schema": "heptatrader.wsp.diagnosis_repair.loader_qualification.v2",
              "at_utc": datetime.now(timezone.utc).isoformat(), "qualified": True,
              "binding_sha256": hashlib.sha256((ROOT / "binding.py").read_bytes()).hexdigest(),
              "qualification_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "cases": outcomes, "actual_network_requests": 0, "model_calls": 0, "optimizer_updates": 0}
    target = ROOT / "LOADER_QUALIFICATION.json"
    target.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"qualified": True, "cases": len(outcomes), "actual_network_requests": 0,
                      "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
