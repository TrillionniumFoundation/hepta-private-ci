"""Replay exact historical editing evidence without restoring retired live paths.

This resolver supplies source bytes, not execution or publication authority.
It never fetches Git objects or substitutes active-tree bytes for missing objects.
Current facades and producer inputs are distinct from historical source locks.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import runpy
import subprocess
import tempfile

COMMIT = "6f9c1d5adba582098378573a56cee66a112c15ec"
TREE = "a631a7f6830d77f69c54febe7145b5ed51d3e1d8"
EDIT = "research/hcsn_continuation_20261228/editing"
TOOL = "tools/hcsn/editing_continuation_20261228"
DIRECT = "tools/hcsn/direct_stem_20261227"
RETIRED = EDIT + "/results/pocket4_v1/QUALIFICATION_STATUS.json"
CONSUMERS = {
    "collection": TOOL + "/verify_collection.py",
    "native": EDIT + "/native_bridge/verify_native_collection.py",
}
ANCHORS = {
    EDIT + "/PUBLICATION_MANIFEST.json":
        "08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db",
    EDIT + "/native_bridge/PUBLICATION_MANIFEST.json":
        "df489929e0f23680a86f82e2b21f1210f735e6727c634a41c076cceb88fd3c99",
}
EXPECTED_FILES, EXPECTED_BYTES = 552, 10559470
MAX_BLOB_BYTES = 16 * 1024 * 1024
OID = re.compile(r"[0-9a-f]{40}\Z")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def relative(name):
    need(isinstance(name, str) and name and "\\" not in name, "invalid historical path")
    path = PurePosixPath(name)
    need(not path.is_absolute() and str(path) == name
         and not any(p in ("", ".", "..", ".git") for p in path.parts)
         and not any(ord(c) < 32 for c in name), "unsafe historical path: " + name)
    return name


def environment():
    env = os.environ.copy()
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    return env


def git_args(repo, *args):
    return ["git", "--no-replace-objects", "-c", "protocol.allow=never", "-C", str(repo), *args]


def git(repo, *args):
    return subprocess.run(git_args(repo, *args), check=True, env=environment(),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


@contextmanager
def exact_blobs(repo):
    """Only exact IDs enter the batch reader; missing objects fail without fetch."""
    need(OID.fullmatch(COMMIT) and git(repo, "cat-file", "-t", COMMIT) == b"commit\n",
         "pinned source commit unavailable")
    need(git(repo, "rev-parse", COMMIT + "^{tree}").decode().strip() == TREE,
         "pinned source tree mismatch")
    entries = {}
    for row in git(repo, "ls-tree", "-r", "-z", COMMIT).split(b"\0"):
        if row:
            header, raw_path = row.split(b"\t", 1)
            mode, kind, oid = header.decode("ascii").split()
            name = relative(raw_path.decode("utf-8"))
            need(name not in entries and OID.fullmatch(oid), "invalid Git inventory")
            entries[name] = (mode, kind, oid)
    with tempfile.TemporaryFile() as errors:
        proc = subprocess.Popen(git_args(repo, "cat-file", "--batch"), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=errors, env=environment())
        cache = {}

        def read(name):
            relative(name)
            if name in cache:
                return cache[name]
            need(name in entries, "historical file missing: " + name)
            mode, kind, oid = entries[name]
            need(kind == "blob" and mode in ("100644", "100755"),
                 "historical member must be a regular file: " + name)
            proc.stdin.write((oid + "\n").encode("ascii"))
            proc.stdin.flush()
            header = proc.stdout.readline(128)
            match = re.fullmatch(rb"([0-9a-f]{40}) blob ([0-9]+)\n", header)
            need(match is not None and match[1].decode() == oid,
                 "historical Git blob unavailable: " + name)
            size = int(match[2])
            need(size <= MAX_BLOB_BYTES, "historical blob exceeds bound: " + name)
            raw = proc.stdout.read(size)
            need(len(raw) == size and proc.stdout.read(1) == b"\n", "truncated Git blob")
            cache[name] = raw
            return raw

        try:
            yield read, entries
        finally:
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
            proc.stdout.close()
            proc.wait()


def closure(repo):
    """Resolve original publication inventories and all explicit source maps."""
    with exact_blobs(repo) as (read, entries):
        files, active = {}, set()

        def add(name, digest=None, size=None):
            name, raw = relative(name), read(name)
            need(digest is None or sha(raw) == digest, "historical SHA mismatch: " + name)
            need(size is None or len(raw) == size, "historical size mismatch: " + name)
            files[name] = {"bytes": len(raw), "sha256": sha(raw),
                           "git_blob": entries[name][2], "git_mode": entries[name][0]}
            return raw

        def document(name):
            return json.loads(add(name))

        for (name, digest), count in zip(ANCHORS.items(), (290, 82)):
            manifest = json.loads(add(name, digest))
            need(len(manifest["files"]) == count
                 and len({x["path"] for x in manifest["files"]}) == count,
                 "historical inventory count or duplicate")
            for item in manifest["files"]:
                add(item["path"], item["sha256"], item["bytes"])
            if count == 290:
                active.update([name] + [x["path"] for x in manifest["files"]])
        bridge = EDIT + "/native_bridge/"
        for key, name in (("original_source_sha256", "CAPSULE_SOURCE.json"),
                          ("source_sha256", "FROZEN_SOURCES.json"),
                          ("source", "fixtures/PRODUCER.json")):
            mapping = document(bridge + name)[key]
            for path, digest in mapping.items():
                add(path, digest)
            if key == "source":
                active.update(mapping)
        execution = document(bridge + "native_qualification/EXECUTION.json")
        need(execution["source_before"] == execution["source_after"],
             "historical execution source sets differ")
        for name, digest in execution["source_before"].items():
            add(bridge + "CAPSULE_WORKSPACE.toml" if name == "codex-rs/Cargo.toml" else name, digest)
        for name, digest in document(TOOL + "/native_bridge/PROTOCOL.json")["frozen_inputs"].items():
            add(name, digest)
            active.add(name)
        for item in document(EDIT + "/results/pocket4_v1/STAGING.json")["files"]:
            add(item["path"], item["sha256"], item["bytes"])
        for run in ("local_v1", "local_v2", "pocket4_v1/results_0p1b"):
            for tail in ("EXECUTION.json", "baseline/REPORT.json", "adopt/REPORT.json", "resume/REPORT.json"):
                for name, digest in document(EDIT + "/results/" + run + "/" + tail)["source"].items():
                    if name.startswith("direct/"):
                        path = DIRECT + "/" + name.removeprefix("direct/")
                    elif name == "session_state_v1.py":
                        path = DIRECT + "/" + name
                    else:
                        path = TOOL + "/" + name
                    # Preserve the historical direct/../foundation address, then
                    # validate its canonical in-repository materialization path.
                    path = relative(posixpath.normpath(path))
                    add(path, digest)
                    active.add(path)
        need(len(files) == EXPECTED_FILES, "historical closure count mismatch")
        need(sum(x["bytes"] for x in files.values()) == EXPECTED_BYTES,
             "historical closure byte count mismatch")
        active.difference_update([RETIRED, *CONSUMERS.values()])
        return {name: read(name) for name in files}, files, sorted(active)


def active_inputs(repo, files, names):
    """Preserve producer input identity; identify current facades separately.

    Historical crate pins are checked in the snapshot, not attributed to current
    production code. Retained producer/prior-evidence inputs remain exact.
    """
    need(not (repo / RETIRED).exists() and not (repo / RETIRED).is_symlink(),
         "retired receipt must not remain in the active tree")
    for name in names:
        path, identity = repo / name, files[name]
        need(path.is_file() and not path.is_symlink(), "retained input missing: " + name)
        raw = path.read_bytes()
        need(len(raw) == identity["bytes"] and sha(raw) == identity["sha256"],
             "retained input changed: " + name)
    return {"retained_files_verified": len(names),
            "current_facades": {name: sha((repo / name).read_bytes()) for name in sorted(CONSUMERS.values())}}


def check_materialized(root, files):
    for name, identity in files.items():
        path = root / name
        need(path.is_file() and not path.is_symlink(), "materialized input missing: " + name)
        raw = path.read_bytes()
        need(len(raw) == identity["bytes"] and sha(raw) == identity["sha256"],
             "materialized input changed: " + name)


def write_snapshot(root, payloads, files):
    root.mkdir(parents=True, exist_ok=False)
    for name, raw in payloads.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    check_materialized(root, files)


def verify(repo, consumer, report=None):
    """Fail closed across every stage while preserving the caller's checks."""
    try:
        if report is not None:
            report["passed"] = False
        return _verify(repo, consumer, report)
    except BaseException:
        if report is not None:
            report["passed"] = False
        raise


def _verify(repo, consumer, report=None):
    """Call an unchanged historical read-only verifier; retain its return schema."""
    repo = Path(repo).resolve()
    need(consumer in CONSUMERS, "unknown historical consumer")
    need(report is None or consumer == "native", "caller report is native-only")
    payloads, files, active = closure(repo)
    live = active_inputs(repo, files, active)
    with tempfile.TemporaryDirectory(prefix="hepta-editing-evidence-") as temporary:
        root = Path(temporary) / "snapshot"
        write_snapshot(root, payloads, files)
        module = runpy.run_path(str(root / CONSUMERS[consumer]),
                                run_name="_hepta_archived_" + consumer)
        if consumer == "collection":
            result = module["verify"]()
        else:
            result = report if report is not None else {
                "schema": "hepta.hcsn.native-event-collection-verification.v1",
                "passed": False, "checks": []}
            result["passed"] = False
            module["verify"](result)
        need(result.get("passed") is True, "historical consumer rejected evidence")
        check_materialized(root, files)
    result["archived_evidence"] = {
        "source_commit": COMMIT, "source_tree": TREE,
        "historical_consumer": CONSUMERS[consumer],
        "historical_consumer_sha256": files[CONSUMERS[consumer]]["sha256"],
        "materialized_files": len(files), "materialized_bytes": EXPECTED_BYTES,
        "active_input_binding": live, "git_network_fetches": 0,
        "current_production_qualification": False,
        "scope": "Unchanged historical saved-evidence consumer; no new model/native execution.",
    }
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--consumer", choices=sorted(CONSUMERS), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.repository, args.consumer)
    with args.output.open("x") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps({"passed": True, "consumer": args.consumer,
                      "historical_commit": COMMIT, "materialized_files": EXPECTED_FILES}))
