"""Pure controls; no HTTP, artifact, task, model, or archive execution."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import tempfile

import publish


def rejects(call):
    try:
        call()
    except publish.Refusal:
        return
    raise RuntimeError("required refusal was absent")


raw = (publish.ROOT / "APPROVED_COMMIT.txt").read_bytes()
request = publish.commit_request(raw)
lines = ["tree " + request["tree"], "parent " + request["parents"][0]]
for field in ["author", "committer"]:
    person = request[field]
    date = datetime.fromisoformat(person["date"])
    lines.append(f"{field} {person['name']} <{person['email']}> {int(date.timestamp())} {date.strftime('%z')}")
reconstructed = ("\n".join(lines) + "\n\n" + request["message"]).encode()
publish.require(reconstructed == raw, "API date and message preserve exact original commit bytes")
rejects(lambda: publish.commit_request(raw[:-1]))
rejects(lambda: publish.parse('{"path": 1, "path": 2}'))
rejects(lambda: publish.parse('{"value": NaN}'))
with tempfile.TemporaryDirectory(prefix="fixed-publication-controls-") as temporary:
    owner = publish.Publisher(Path(temporary) / "output")
    owner.token = "fixture-never-transmitted"
    rejects(lambda: owner.request("external-token", "https://example.invalid/file", 1))
    rejects(lambda: owner.request("wrong-method", publish.API + "/git/refs", 1, method="PATCH"))
    rejects(lambda: owner.request("read-budget", publish.API + "/git/ref/x", publish.RESPONSE_BUDGET))
    owner.request_reserved = publish.REQUEST_BUDGET
    rejects(lambda: owner.request("write-budget", publish.API + "/git/blobs", 1,
                                  method="POST", payload={"encoding": "base64", "content": "AA=="}))
    publish.require(owner.calls == [], "all rejected before request intent or network")
print(json.dumps({"status": "PASS", "controls": 8, "http_requests": 0,
                  "raw_commit_sha256": hashlib.sha256(raw).hexdigest(), "scientific_executions": 0}))
