"""Copy four exact original artifacts into one private bounded observation directory."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent
payload = json.loads((ROOT / "PRIVATE_DOWNLOAD_INPUT.json").read_bytes())
expected = {
    "E1_EVIDENCE.zip": (15493444502, 16686041, "9777c378c5428251256e81aebaca83abdd5db770b674229754ed5293e9fc50bd"),
    "E1_WHEELS.zip": (15494232309, 86671097, "82e232aa055d0710e57d57a5bd8aff793540d4bbfe10837143d1ea68aba0178c"),
    "E2_EVIDENCE.zip": (15498167482, 24015852, "ade9a81b6ddf1dc124dc07ef0ca86bbf54b9b08fe9ac4a1cb1354e769a75573b"),
    "E2_WHEELS.zip": (15499990239, 86671097, "d9116b06ca51baf01e1cd426a5fa76e384d16e92159788779ac705239d4a9e47"),
}
if set(payload) != set(expected):
    raise ValueError("fixed original artifact set")
os.umask(0o077)
receipts = []
deadline = time.monotonic() + 360
try:
    for name, (artifact, size, digest) in expected.items():
        item = payload[name]
        url = urllib.parse.urlsplit(item["url"])
        if item["artifact"] != artifact or url.scheme != "https" or not url.hostname.endswith(".oaiusercontent.com"):
            raise ValueError("fixed original artifact input")
        if shutil.disk_usage(ROOT).free < size + 100_000_000 or time.monotonic() >= deadline:
            raise ValueError("bounded local observation resource budget")
        receipt = {"artifact": artifact, "name": name, "expected_bytes": size, "expected_sha256": digest,
                   "status": "READ_INTENT", "attempt": 1, "started_unix_ns": time.time_ns()}
        with (ROOT / (name + ".intent.json")).open("x") as handle:
            json.dump(receipt, handle, indent=2)
        began = time.monotonic_ns()
        received = 0
        hasher = hashlib.sha256()
        with (ROOT / name).open("xb") as target:
            with urllib.request.urlopen(item["url"], timeout=45) as response:
                receipt.update(http_status=response.status, response_host=urllib.parse.urlsplit(response.url).hostname)
                while received <= size:
                    part = response.read(min(1024 * 1024, size + 1 - received))
                    if not part:
                        break
                    target.write(part)
                    hasher.update(part)
                    received += len(part)
                    if time.monotonic() >= deadline:
                        raise TimeoutError("whole observation network deadline")
        receipt.update(actual_bytes=received, actual_sha256=hasher.hexdigest(),
                       observer_wall_ns=time.monotonic_ns() - began)
        if received != size or receipt["actual_sha256"] != digest or receipt["http_status"] != 200:
            raise ValueError("original full artifact identity: " + name)
        receipt["status"] = "ORIGINAL_BYTES_VERIFIED"
        receipts.append(receipt)
        with (ROOT / (name + ".receipt.json")).open("x") as handle:
            json.dump(receipt, handle, indent=2)
        print(json.dumps(receipt), flush=True)
except BaseException:
    with (ROOT / "DOWNLOAD_FAILURE.txt").open("x") as handle:
        handle.write(traceback.format_exc())
    raise
finally:
    with (ROOT / "DOWNLOAD_READBACK.json").open("x") as handle:
        json.dump({"scope": "New local read of existing immutable artifacts, separate from earlier Mac observations",
                   "completed": receipts, "archive_code_executions": 0, "official_generator_calls": 0,
                   "task_executions": 0, "model_executions": 0, "docker_executions": 0}, handle, indent=2)
