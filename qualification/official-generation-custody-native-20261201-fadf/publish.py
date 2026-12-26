"""One normal native Git publication of the exact approved original evidence."""
import importlib.util
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parents[1]
BASE = ROOT.parent / "official-generation-custody-publish-20261201-fadf"
SPEC = importlib.util.spec_from_file_location("fixed_original_publisher", BASE / "publish.py")
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)
WORKFLOW = ".github/workflows/hepta-official-generation-custody-native.yml"
REMOTE = "https://github.com/TrillionniumFoundation/hepta-private-ci.git"

class AlreadyPresent(Exception):
    pass

class Commands:
    def __init__(self, out):
        self.out = out
        self.receipts = []
        self.index = out / "owned.index"

    def run(self, name, args, input_path=None, accepted=(0,)):
        receipt = {"name": name, "args": args, "attempt": 1, "state": "INTENT",
                   "started_unix_ns": time.time_ns(), "returncode": None}
        base.write_json(self.out / (name + ".intent.json"), receipt)
        self.receipts.append(receipt)
        environment = dict(os.environ)
        environment.pop("GITHUB_TOKEN", None)
        environment.update(GIT_INDEX_FILE=str(self.index), GIT_TERMINAL_PROMPT="0",
                           HEPTA_PUBLICATION_HOOK_RECEIPT=str(self.out / "PRE_PUSH.json"))
        process = None
        source = None
        selector = selectors.DefaultSelector()
        captured = bytearray()
        started = time.monotonic_ns()
        error_type = None
        try:
            source = input_path.open("rb") if input_path is not None else subprocess.DEVNULL
            process = subprocess.Popen(args, cwd=REPO_ROOT, env=environment, stdin=source,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
            receipt.update(pid=process.pid, state="STARTED")
            base.write_json(self.out / (name + ".started.json"), receipt)
            selector.register(process.stdout, selectors.EVENT_READ)
            with (self.out / (name + ".log")).open("xb") as log:
                while True:
                    for key, _ in selector.select(0.05):
                        part = os.read(key.fileobj.fileno(), min(65536, 4 * 1024**2 + 1 - len(captured)))
                        if not part:
                            selector.unregister(key.fileobj)
                            key.fileobj.close()
                            continue
                        log.write(part)
                        log.flush()
                        captured.extend(part)
                        base.require(len(captured) <= 4 * 1024**2, "bounded native command output")
                    if process.poll() is not None and not selector.get_map():
                        break
                    base.require(time.monotonic() < base.DEADLINE, "whole publication deadline")
            receipt.update(state="EXITED", returncode=process.returncode)
        except BaseException as error:
            error_type = type(error).__name__
            receipt.update(state="FAILED_OR_REMOTE_OUTCOME_UNKNOWN", error_type=error_type)
            raise
        finally:
            if process is not None and (error_type is not None or process.returncode is None):
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                    receipt["owned_process_group_killed"] = True
                except ProcessLookupError:
                    receipt["owned_process_group_absent"] = True
                try:
                    process.wait(timeout=30)
                except BaseException as cleanup_error:
                    receipt["owned_process_cleanup"] = type(cleanup_error).__name__
                    receipt["state"] = "FAILED_OR_REMOTE_OUTCOME_UNKNOWN"
            for key in list(selector.get_map().values()):
                key.fileobj.close()
            selector.close()
            if hasattr(source, "close"):
                source.close()
            receipt.update(returncode=process.returncode if process is not None else None,
                           wall_ns=time.monotonic_ns() - started, retained_output=base.identity(bytes(captured)))
            base.write_json(self.out / (name + ".receipt.json"), receipt)
        base.require(receipt["returncode"] in accepted, "native command exit: " + name)
        return bytes(captured)

def snapshot(out, label, sources, copy=False):
    result = {}
    for path in sources:
        relative = str(path.relative_to(REPO_ROOT))
        raw = path.read_bytes()
        result[relative] = base.identity(raw)
        if copy:
            target = out / "SOURCE" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(raw)
    base.write_json(out / (label + ".json"), result)
    return result

def main():
    base.require(os.environ.get("GITHUB_REPOSITORY") == base.REPOSITORY and
                 os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "same repository and first native publication attempt")
    base.require(len(sys.argv) == 2, "one new output directory")
    out = Path(sys.argv[1]).resolve()
    base.require(not out.exists(), "create-only publication directory")
    base.require(shutil.disk_usage(REPO_ROOT).free >= 1024**3 and
                 shutil.disk_usage(out.parent).free >= 512 * 1024**2, "native publication disk headroom")
    os.umask(0o077)
    network = base.Publisher(out)
    commands = Commands(out)
    result = {"status": "NOT_PUBLISHED", "target": base.TARGET, "commit": base.COMMIT,
              "force": False, "existing_ref_updates": 0, "native_push_invocations": 0, "native_push_intents": 0,
              "planned_blobs": 25, "blob_states": {}, "planned_originals": 4,
              "original_states": dict.fromkeys(base.ARTIFACTS, "NOT_ATTEMPTED"),
              "Git_API_POST_calls": 0, "archive_program_executions": 0, "scientific_executions": 0}
    sources = sorted(path for directory in [ROOT, BASE] for path in directory.rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    sources.append(REPO_ROOT / WORKFLOW)
    before = {}
    exit_code = 0
    try:
        before = snapshot(out, "SOURCE_BEFORE", sources, copy=True)
        base.require(bool(network.token), "ordinary workflow token required")
        actual_head = commands.run("checkout-identity", ["git", "rev-parse", "HEAD"]).decode().strip()
        base.require(actual_head == os.environ.get("SOURCE_SHA"), "actual exact workflow checkout")
        raw = (BASE / "APPROVED_PUBLICATION.json").read_bytes()
        base.require(base.identity(raw)["sha256"] == base.SPEC_SHA256, "original approved manifest")
        spec = base.parse(raw)
        base.require((spec["parent"], spec["tree"], spec["commit"]) == (base.PARENT, base.TREE, base.COMMIT)
                     and len(spec["entries"]) == 25, "same approved stage")
        base.commit_request((BASE / "APPROVED_COMMIT.txt").read_bytes())
        paths = {}
        for entry in spec["entries"]:
            path = entry["path"]
            name = Path(path).name
            result["blob_states"][path] = "NOT_ATTEMPTED"
            if name not in base.ARTIFACTS:
                paths[path] = BASE / "assets" / name
                base.require(base.identity(paths[path].read_bytes()) ==
                             {"bytes": entry["bytes"], "sha256": entry["sha256"], "git_blob": entry["sha"]},
                             "unchanged small original asset")
        if network.read_ref("ref-before"):
            raise AlreadyPresent()
        for entry in spec["entries"]:
            name = Path(entry["path"]).name
            if name in base.ARTIFACTS:
                result["original_states"][name] = "READ_STARTED"
                paths[entry["path"]] = network.download(name, entry)
                result["original_states"][name] = "EXACT_WHOLE_BYTES_VERIFIED"
        commands.run("base-commit", ["git", "cat-file", "-e", base.PARENT + "^{commit}"])
        hooks = commands.run("existing-hooks", ["git", "config", "--get", "core.hooksPath"], accepted=(0, 1))
        base.require(hooks.strip() == b"", "do not replace an existing configured hook owner")
        default_hook = commands.run("default-hook-path", ["git", "rev-parse", "--git-path", "hooks/pre-push"]).decode().strip()
        base.require(not (REPO_ROOT / default_hook).exists(), "do not replace an existing default pre-push hook")
        commands.run("read-base-index", ["git", "read-tree", base.PARENT])
        index_lines = []
        for index, entry in enumerate(spec["entries"]):
            result["blob_states"][entry["path"]] = "LOCAL_OBJECT_WRITE_STARTED"
            actual = commands.run("object-%02d" % index, ["git", "hash-object", "-w", "--stdin"],
                                  input_path=paths[entry["path"]]).decode().strip()
            base.require(actual == entry["sha"], "native whole original Git blob")
            result["blob_states"][entry["path"]] = "EXACT_LOCAL_OBJECT_VERIFIED"
            index_lines.append(entry["mode"] + " " + actual + "\t" + entry["path"] + "\n")
        with (out / "INDEX_INPUT.txt").open("x") as handle:
            handle.write("".join(index_lines))
        commands.run("update-owned-index", ["git", "update-index", "--index-info"], input_path=out / "INDEX_INPUT.txt")
        tree = commands.run("exact-tree", ["git", "write-tree"]).decode().strip()
        base.require(tree == base.TREE, "exact original tree")
        commit = commands.run("exact-commit", ["git", "hash-object", "-t", "commit", "-w", "--stdin"],
                              input_path=BASE / "APPROVED_COMMIT.txt").decode().strip()
        base.require(commit == base.COMMIT, "exact original raw commit")
        hook = ROOT / "hooks" / "pre-push"
        base.require(os.access(hook, os.X_OK), "actual executable create-only hook")
        base.write_json(out / "PUSH_INTENT.json", {"target": base.TARGET, "commit": base.COMMIT,
                        "remote": REMOTE, "force": False, "expected_remote_old_oid": "0" * 40,
                        "normal_git_protocol_subrequests_or_retries": "NOT_INDEPENDENTLY_METERED"})
        result["native_push_intents"] = 1
        commands.run("create-only-push", ["git", "-c", "core.hooksPath=" + str(hook.parent),
                            "-c", "pack.threads=1", "-c", "pack.windowMemory=64m", "push", "--porcelain",
                            REMOTE, base.COMMIT + ":" + base.TARGET], accepted=(0, 1, 128))
        result["native_push_returncode"] = commands.receipts[-1]["returncode"]
        observed = network.read_ref("ref-after")
        base.require(observed, "exact target readback")
        receipt = base.parse((out / "PRE_PUSH.json").read_bytes())
        base.require(receipt["status"] == "ALLOWED_CREATE_ONLY" and len(receipt["updates"]) == 1,
                     "actual hook checked the advertised old object identity")
        base.require(result["native_push_returncode"] == 0, "retain real failed native push even if target appears")
        result["status"] = "PUBLISHED_EXACT_APPROVED_COMMIT_WITH_NORMAL_GIT"
    except AlreadyPresent:
        result["status"] = "EXACT_APPROVED_REF_ALREADY_PRESENT_READ_ONLY"
    except BaseException as error:
        result.update(status="FAILED_OR_REMOTE_OUTCOME_UNKNOWN", error_type=type(error).__name__,
                      reason=str(error) if isinstance(error, base.Refusal) else "See preserved command and request receipts")
        exit_code = 1
    finally:
        try:
            after = snapshot(out, "SOURCE_AFTER", sources)
        except BaseException as error:
            after = None
            result["source_after_error_type"] = type(error).__name__
        result["native_push_invocations"] = sum(item["name"] == "create-only-push" and "pid" in item
                                                for item in commands.receipts)
        result.update(source_unchanged=before == after, commands=commands.receipts, requests=network.calls,
                      request_body_reserved_bytes=network.request_reserved,
                      response_body_reserved_bytes=network.response_reserved,
                      source_checkout_sha=os.environ.get("SOURCE_SHA"), wall_ns=time.monotonic_ns() - base.START)
        if before != after:
            result["status"] = "SOURCE_CHANGED_OR_CAPTURE_INCOMPLETE"
            exit_code = 1
        base.write_json(out / "RESULT.json", result)
        print(json.dumps({"status": result["status"], "target": base.TARGET, "commit": base.COMMIT,
                          "native_push_invocations": result["native_push_invocations"], "scientific_executions": 0}))
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())
