"""Publish only the approved original evidence through normal repository APIs."""
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
API = "https://api.github.com/repos/" + REPOSITORY
TARGET = "refs/heads/evidence/official-generation-originals-fadf"
COMMIT = "18b9a0a9d4847df66c5e62e9ab585b487cffe33f"
TREE = "db57095fb7c35aba451298fc0499fc607b931ddf"
PARENT = "d82cbcd834782f474c29f0ec178dcee552225e92"
BASE_TREE = "2d03ca9afa676251c38b370bad0a0a5980f772e3"
WORKFLOW = ".github/workflows/hepta-official-generation-custody-publish.yml"
SPEC_SHA256 = "19da74e5dd64c24f071a25623cd5cd0c3a88108431da4ef8b2b4c364c4f19658"
ARTIFACTS = {"E1_EVIDENCE.zip": 15493444502, "E1_WHEELS.zip": 15494232309,
             "E2_EVIDENCE.zip": 15498167482, "E2_WHEELS.zip": 15499990239}
PREFIX = "qualification/official-testspec-generation-20261201-fadf/generation-readback/evidence/"
REQUEST_BUDGET = 320 * 1024**2
RESPONSE_BUDGET = 256 * 1024**2
START = time.monotonic_ns()
DEADLINE = time.monotonic() + 900


class Refusal(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Refusal(message)


def parse(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    def invalid(value):
        raise Refusal("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def write_json(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2)
        handle.write("\n")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Publisher:
    def __init__(self, out):
        self.out = out
        self.out.mkdir(mode=0o700)
        self.calls = []
        self.request_reserved = 0
        self.response_reserved = 0
        self.token = os.environ.get("GITHUB_TOKEN", "")
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, name, url, limit, method="GET", payload=None, authenticated=True, target=None):
        require(time.monotonic() < DEADLINE and method in {"GET", "POST"}, "request deadline/method")
        parsed = urllib.parse.urlsplit(url)
        require(parsed.scheme == "https" and not parsed.username and not parsed.password, "HTTPS request")
        require(not authenticated or (self.token and url.startswith(API + "/")),
                "workflow token restricted to fixed repository API")
        body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode()
        body_bytes = 0 if body is None else len(body)
        require(self.request_reserved + body_bytes <= REQUEST_BUDGET, "request body budget")
        require(self.response_reserved + limit + 1 <= RESPONSE_BUDGET, "response body budget")
        self.request_reserved += body_bytes
        self.response_reserved += limit + 1
        receipt = {"name": name, "method": method, "host": parsed.hostname,
                   "authenticated_repository_api": authenticated, "request_body_reserved_bytes": body_bytes,
                   "response_body_reserved_bytes": limit + 1, "attempt": 1, "state": "INTENT",
                   "started_unix_ns": time.time_ns()}
        write_json(self.out / (name + ".intent.json"), receipt)
        self.calls.append(receipt)
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                   "User-Agent": "hepta-fixed-original-custody"}
        if authenticated:
            headers["Authorization"] = "Bearer " + self.token
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        began = time.monotonic_ns()
        received = 0
        hasher = hashlib.sha256()
        try:
            try:
                response = self.opener.open(request, timeout=min(60, DEADLINE - time.monotonic()))
            except urllib.error.HTTPError as error:
                response = error
            with response:
                receipt["status"] = response.status
                chunks = []
                handle = target.open("xb") if target is not None and response.status == 200 else None
                try:
                    while received <= limit:
                        part = response.read(min(262144, limit + 1 - received))
                        if not part:
                            break
                        hasher.update(part)
                        received += len(part)
                        if handle is None:
                            chunks.append(part)
                        else:
                            handle.write(part)
                        require(time.monotonic() < DEADLINE, "whole publisher deadline")
                finally:
                    if handle is not None:
                        handle.close()
                receipt.update(observed_body_bytes=received, body_sha256=hasher.hexdigest(),
                               state="RESPONSE_READ", raw_error_body_public=False)
                require(received <= limit, "response body size")
                self.response_reserved -= limit + 1 - received
                return response.status, response.headers, b"".join(chunks)
        except BaseException as error:
            receipt.update(state="FAILED_OR_REMOTE_OUTCOME_UNKNOWN", error_type=type(error).__name__,
                           observed_body_bytes=received, body_sha256=hasher.hexdigest())
            raise
        finally:
            receipt["wall_ns"] = time.monotonic_ns() - began
            write_json(self.out / (name + ".receipt.json"), receipt)

    def api(self, name, suffix, method="GET", payload=None, accepted=(200,), limit=8388608):
        status, _, raw = self.request(name, API + suffix, limit, method, payload)
        require(status in accepted, name + " HTTP status " + str(status))
        value = parse(raw)
        public = value if status < 400 else {"http_status": status, "error_json_sha256":
                                             hashlib.sha256(raw).hexdigest(), "error_body_public": False}
        write_json(self.out / (name + ".public.json"), public)
        return status, value

    def read_ref(self, name):
        status, value = self.api(name, "/git/ref/" + TARGET.removeprefix("refs/"), accepted=(200, 404))
        if status == 200:
            require(value.get("ref") == TARGET and value.get("object", {}).get("sha") == COMMIT,
                    "existing target differs from exact approved commit")
        return status == 200

    def download(self, name, entry):
        status, headers, _ = self.request("locate-" + name, API + "/actions/artifacts/" +
                                          str(ARTIFACTS[name]) + "/zip", 65536)
        require(status in {302, 307} and headers.get("Location"), "original artifact redirect")
        url = headers["Location"]
        destination = self.out / name
        for redirect in range(3):
            status, headers, _ = self.request("read-" + name + "-" + str(redirect), url, entry["bytes"],
                                             authenticated=False, target=destination)
            if status not in {301, 302, 303, 307, 308}:
                break
            require(redirect < 2 and headers.get("Location"), "bounded unauthenticated redirect")
            url = urllib.parse.urljoin(url, headers["Location"])
        require(status == 200, "original artifact HTTP status " + str(status))
        raw = destination.read_bytes()
        require(identity(raw) == {"bytes": entry["bytes"], "sha256": entry["sha256"],
                                  "git_blob": entry["sha"]}, "whole original artifact identity")
        return destination


def commit_request(raw):
    require(hashlib.sha1(b"commit " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == COMMIT,
            "approved original commit bytes")
    header, message = raw.decode().split("\n\n", 1)
    fields = header.splitlines()
    require(len(fields) == 4 and fields[:2] == ["tree " + TREE, "parent " + PARENT], "commit tree/parent")
    people = {}
    for line, kind in zip(fields[2:], ["author", "committer"], strict=True):
        match = re.fullmatch(kind + r" (.+) <([^<>]+)> ([0-9]+) ([+-][0-9]{4})", line)
        require(match is not None, "fixed commit identity format")
        name, email, seconds, offset = match.groups()
        minutes = (int(offset[1:3]) * 60 + int(offset[3:])) * (1 if offset[0] == "+" else -1)
        people[kind] = {"name": name, "email": email,
                        "date": datetime.fromtimestamp(int(seconds), timezone(timedelta(minutes=minutes))).isoformat()}
    return {"tree": TREE, "parents": [PARENT], "message": message, **people}


def main():
    require(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and
            os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "fixed repository and first workflow attempt")
    require(len(sys.argv) == 2, "one new output directory")
    out = Path(sys.argv[1]).resolve()
    require(not out.exists() and shutil.disk_usage(out.parent).free >= 512 * 1024**2, "owned output resources")
    os.umask(0o077)
    publisher = Publisher(out)
    result = {"status": "NOT_PUBLISHED", "target": TARGET, "commit": COMMIT, "tree": TREE,
              "planned_blobs": 25, "blob_states": {}, "force": False, "existing_ref_updates": 0,
              "planned_originals": 4, "original_states": dict.fromkeys(ARTIFACTS, "NOT_ATTEMPTED"),
              "archive_program_executions": 0, "scientific_native_task_model_docker_executions": 0}
    sources = sorted(path for path in ROOT.rglob("*") if path.is_file() and "__pycache__" not in path.parts)
    sources.append(ROOT.parents[1] / WORKFLOW)
    source_before = {}
    exit_code = 0
    try:
        for path in sources:
            relative = str(path.relative_to(ROOT.parents[1]))
            actual = path.read_bytes()
            source_before[relative] = identity(actual)
            saved = out / "SOURCE" / relative
            saved.parent.mkdir(parents=True, exist_ok=True)
            with saved.open("xb") as handle:
                handle.write(actual)
        write_json(out / "SOURCE_BEFORE.json", source_before)
        require(bool(publisher.token), "workflow token missing")
        raw = (ROOT / "APPROVED_PUBLICATION.json").read_bytes()
        require(hashlib.sha256(raw).hexdigest() == SPEC_SHA256, "approved manifest bytes")
        spec = parse(raw)
        require((spec["parent"], spec["tree"], spec["commit"]) == (PARENT, TREE, COMMIT)
                and len(spec["entries"]) == 25, "exact approved stage")
        commit = commit_request((ROOT / "APPROVED_COMMIT.txt").read_bytes())
        entries = spec["entries"]
        require(len({entry["path"] for entry in entries}) == 25, "unique approved paths")
        paths = {}
        for entry in entries:
            path = entry["path"]
            regular = entry["mode"] == "100644" and entry["type"] == "blob"
            scoped = path == ".github/blob-size-allowlist.txt" or (
                path.startswith(PREFIX) and "/" not in path[len(PREFIX):])
            require(regular and scoped, "fixed regular evidence paths")
            name = Path(path).name
            result["blob_states"][path] = "NOT_ATTEMPTED"
            if name not in ARTIFACTS:
                asset = ROOT / "assets" / name
                require(identity(asset.read_bytes()) == {"bytes": entry["bytes"], "sha256": entry["sha256"],
                                                        "git_blob": entry["sha"]}, "fixed small source asset")
                paths[path] = asset
        if publisher.read_ref("ref-before"):
            result["status"] = "EXACT_APPROVED_REF_ALREADY_PRESENT_READ_ONLY"
            return
        for entry in entries:
            name = Path(entry["path"]).name
            if name in ARTIFACTS:
                result["original_states"][name] = "READ_STARTED"
                paths[entry["path"]] = publisher.download(name, entry)
                result["original_states"][name] = "EXACT_WHOLE_BYTES_VERIFIED"
        require(sum(entry["bytes"] for entry in entries if Path(entry["path"]).name in ARTIFACTS) == 214044087,
                "all four original archives retained")
        for index, entry in enumerate(entries):
            result["blob_states"][entry["path"]] = "UPLOAD_STARTED"
            content = paths[entry["path"]].read_bytes()
            require(identity(content) == {"bytes": entry["bytes"], "sha256": entry["sha256"],
                                          "git_blob": entry["sha"]}, "actual bytes immediately before upload")
            _, value = publisher.api("blob-" + str(index).zfill(2), "/git/blobs", "POST",
                                     {"encoding": "base64", "content": base64.b64encode(content).decode()},
                                     accepted=(201,), limit=65536)
            require(value["sha"] == entry["sha"], "created original blob identity")
            result["blob_states"][entry["path"]] = "EXACT_BLOB_VERIFIED"
        _, value = publisher.api("create-tree", "/git/trees", "POST",
                                 {"base_tree": BASE_TREE, "tree": [{key: entry[key] for key in
                                  ["path", "mode", "type", "sha"]} for entry in entries]}, accepted=(201,))
        require(value["sha"] == TREE, "exact original tree")
        _, value = publisher.api("create-commit", "/git/commits", "POST", commit, accepted=(201,))
        require(value["sha"] == COMMIT, "exact original commit; no substitute commit permitted")
        status, _ = publisher.api("create-only-ref", "/git/refs", "POST",
                                  {"ref": TARGET, "sha": COMMIT}, accepted=(201, 422), limit=65536)
        require(publisher.read_ref("ref-after"), "published exact ref readback")
        result["status"] = "PUBLISHED_EXACT_APPROVED_COMMIT" if status == 201 else "EXACT_REF_OBSERVED_AFTER_CREATE_CONFLICT"
    except BaseException as error:
        result.update(status="FAILED_OR_REMOTE_OUTCOME_UNKNOWN", error_type=type(error).__name__,
                      reason=str(error) if isinstance(error, Refusal) else "See bounded request receipts; no retry")
        exit_code = 1
    finally:
        source_after = {str(path.relative_to(ROOT.parents[1])): identity(path.read_bytes()) for path in sources}
        write_json(out / "SOURCE_AFTER.json", source_after)
        unchanged = source_before == source_after
        if not unchanged:
            result["status"] = "SOURCE_CHANGED_OR_SOURCE_CAPTURE_INCOMPLETE"
        result.update(calls=publisher.calls, request_body_reserved_bytes=publisher.request_reserved,
                      response_body_reserved_bytes=publisher.response_reserved, wall_ns=time.monotonic_ns() - START,
                      source_reader=identity(Path(__file__).read_bytes()), source_unchanged=unchanged,
                      source_checkout_sha=os.environ.get("SOURCE_SHA"),
                      python={"version": sys.version, "executable": str(Path(sys.executable).resolve())})
        write_json(out / "RESULT.json", result)
        print(json.dumps({"status": result["status"], "target": TARGET, "commit": COMMIT,
                          "completed_blobs": sum(value == "EXACT_BLOB_VERIFIED" for value in result["blob_states"].values()),
                          "archive_program_executions": 0, "scientific_executions": 0}))
        require(unchanged, "source changed or incomplete source capture")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
