"""Transport exactly eleven frozen Natural36 files through an isolated Git graph."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
SCIENCE = ROOT / "science"
OUT = ROOT / "artifact_archive_isolated_v3"
REPO = OUT / "objects.git"
URL = "https://github.com/TrillionniumFoundation/hepta-private-ci"
REF = "refs/heads/artifacts/ndu-natural36-originals-20261218-v3"
TOTAL_BYTES = 5469231
WHOLE_SECONDS = 120
COMMAND_SECONDS = 60
OUTPUT_BYTES = 262144
PINS = [{"path":"artifact-manifest.json","bytes":1650,"sha256":"abd0bedbe4b74e8459e9e819ae36164f9084e159d000694eb56e76f570eee153","git_blob":"b47526826e25e68866a5b747c8be127f6a8199e1"},{"path":"clip_weight_bindings.json","bytes":190782,"sha256":"23065252201057940441bf3fdfecd922de2b51172fee37d3698375275324686c","git_blob":"97da71c9ab502d8d2d8cf5b4511f9f4b0c9e02bd"},{"path":"executed_ledger.json","bytes":586621,"sha256":"d225218698a98f4f5c2a5fc8f73894f48e580d6c8b538a6199891a1b682bbfbe","git_blob":"01a010123988426570f6cabb0628e8159e369e22"},{"path":"image_metadata.json","bytes":5882,"sha256":"68e0be102cea21aa5879f5bf5e658f3b282d0d03fed19cc0a55b09ef5082f2cc","git_blob":"38ab722bfa3531142a2feee3e753cdbdd3582685"},{"path":"inputs.npz","bytes":1423721,"sha256":"0a6de5147e43c50a3f347b55cb8060e096d3a5b979b2a498e8136c2027d533be","git_blob":"fd1e4ede7fd6c857fddc853c810246ae38bbb5ac"},{"path":"muni_weight_bindings.json","bytes":32548,"sha256":"ff639200849f34e0d19481a54f2ecf47fe095c1f9676b9c2d4a5cf8f9b581fc4","git_blob":"c2215ae305e582a1596d5fac61ef9b147999eb8e"},{"path":"noises.npz","bytes":158885,"sha256":"3b7244ad127dc18abecd9a535934b29f381c757d6e909a5d12b1180ee2e55928","git_blob":"08b650b0cb71198305e249d7f8672e0eaaf45e79"},{"path":"outputs.npz","bytes":2945275,"sha256":"a39b7070922800b53f3abd8434d623e5bda7eb5f156d87b9f084013250380531","git_blob":"492715047b3f448c281059a56ffc81c21ef2d2d9"},{"path":"paired_effects.npz","bytes":40478,"sha256":"d0f1d68867ed2fbaf54a6c9c322f575d538e0bb88ed30d9f97651eb7b84ede26","git_blob":"0edccac5910a1a97cf65e7f18150e026636074e8"},{"path":"progress.json","bytes":111,"sha256":"8d03a84039b54c380af13c08162a19bd8be878a314bfb8203fb8a2bdd2f0eadf","git_blob":"adeb53882002941bf05069ba1e83458c884b386c"},{"path":"result.json","bytes":83278,"sha256":"86facfde1fb698b71768d0862239fb775e2279f433b0d3295bfa5c72d60b9819","git_blob":"962107653e30439a7a1bf80d42f8d40699bc3da1"}]
START = time.monotonic()
START_UNIX = time.time()
CREATED = False
ACTIVE = None
EVENTS = []

def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)

def remaining():
    value = WHOLE_SECONDS - (time.monotonic() - START)
    require(value > 2, "transport deadline exhausted; no retry")
    return value - 2

def write_json(name, value):
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    require(len(data) <= OUTPUT_BYTES, "metadata exceeds fixed bound")
    with (OUT / name).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())

def opened_dir(path):
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for name in path.parts[1:]:
            child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise

def read_member(directory, pin):
    remaining()
    fd = os.open(pin["path"], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                "source is not a single-link regular file")
        require(before.st_size == pin["bytes"] <= 3000000, "source size mismatch")
        data = stream.read(pin["bytes"] + 1)
        after = os.fstat(stream.fileno())
    signature = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    require(signature(before) == signature(after), "source changed during read")
    require(len(data) == pin["bytes"], "source read length mismatch")
    require(hashlib.sha256(data).hexdigest() == pin["sha256"], "source SHA256 mismatch")
    oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    require(oid == pin["git_blob"], "source Git object mismatch")
    return data

def group_exists(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False

def stop_group(process):
    started = time.monotonic()
    deadline = started + 2
    sent = []
    for signum in (signal.SIGTERM, signal.SIGKILL):
        if group_exists(process.pid):
            try:
                os.killpg(process.pid, signum)
                sent.append(int(signum))
            except ProcessLookupError:
                pass
        try:
            process.wait(timeout=max(0.001, min(0.5, deadline - time.monotonic())))
        except subprocess.TimeoutExpired:
            pass
        if not group_exists(process.pid):
            break
    while group_exists(process.pid) and time.monotonic() < deadline:
        process.poll()
        time.sleep(min(0.01, max(0, deadline - time.monotonic())))
    return {"process_group_absent": not group_exists(process.pid),
            "elapsed_seconds": time.monotonic() - started, "signals": sent}

def interrupted(signum, frame):
    raise RuntimeError("transport interrupted by signal %d" % signum)

def git(args, data=None, seconds=10):
    global ACTIVE
    deadline = min(seconds, COMMAND_SECONDS, remaining())
    process = subprocess.Popen(
        ["/usr/bin/git", *args], cwd=REPO if REPO.exists() else OUT,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
    )
    ACTIVE = process
    try:
        stdout, stderr = process.communicate(input=data, timeout=deadline)
    except BaseException as error:
        cleanup = stop_group(process)
        partial_out = getattr(error, "output", None) or b""
        partial_err = getattr(error, "stderr", None) or b""
        event = {"argv": args, "error_type": type(error).__name__,
                 "process_group_absent": cleanup["process_group_absent"],
                 "cleanup": cleanup, "captured_complete": False,
                 "partial_stdout_prefix": partial_out[:32768].decode("utf-8", "replace"),
                 "partial_stderr_prefix": partial_err[:32768].decode("utf-8", "replace"),
                 "partial_stdout_observed_bytes": len(partial_out),
                 "partial_stderr_observed_bytes": len(partial_err)}
        EVENTS.append(event)
        write_json("git_step_%02d.json" % len(EVENTS), event)
        raise
    finally:
        ACTIVE = None
    cleanup = None if not group_exists(process.pid) else stop_group(process)
    absent = not group_exists(process.pid)
    require(len(stdout) + len(stderr) <= OUTPUT_BYTES, "Git output exceeds fixed bound")
    event = {"argv": args, "exit_code": process.returncode,
             "stdout": stdout.decode("utf-8", "replace"),
             "stderr": stderr.decode("utf-8", "replace"),
             "process_group_absent": absent, "cleanup": cleanup,
             "captured_complete": True}
    EVENTS.append(event)
    write_json("git_step_%02d.json" % len(EVENTS), event)
    require(absent, "Git process group remained after bounded cleanup")
    require(process.returncode == 0, "Git step %d failed; no retry" % len(EVENTS))
    return stdout

def limits():
    require(sys.platform == "linux", "only the admitted desktop Linux profile")
    conflicts = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                 "GIT_SHALLOW_FILE", "GIT_NAMESPACE", "GIT_REPLACE_REF_BASE",
                 "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")
    require(not any(os.environ.get(key) for key in conflicts),
            "inherited Git object/config override; no environment repair")
    group = Path("/proc/self/cgroup").read_text().strip().splitlines()
    paths = [line[3:] for line in group if line.startswith("0::/")]
    require(len(paths) == 1 and ".." not in Path(paths[0]).parts, "missing cgroup v2")
    cg = Path("/sys/fs/cgroup") / paths[0].lstrip("/")
    memory = (cg / "memory.max").read_text().strip()
    quota, period = (cg / "cpu.max").read_text().split()
    require(memory.isdecimal() and int(memory) <= 1073741824, "MemoryMax not admitted")
    require(quota.isdecimal() and 0 < int(quota) <= int(period), "CPU quota not admitted")
    priority = os.getpriority(os.PRIO_PROCESS, 0)
    require(priority >= 15, "nice priority not admitted")
    old_soft, old_hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    bound = 8388608
    if old_hard != resource.RLIM_INFINITY:
        bound = min(bound, old_hard)
    if old_soft != resource.RLIM_INFINITY:
        bound = min(bound, old_soft)
    resource.setrlimit(resource.RLIMIT_FSIZE, (bound, bound))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    return {"memory_max_bytes": int(memory), "cpu_quota": int(quota),
            "cpu_period": int(period), "nice": priority, "rlimit_fsize": bound}

def main():
    global CREATED
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    observed_limits = limits()
    root_fd = opened_dir(ROOT)
    try:
        os.mkdir(OUT.name, mode=0o700, dir_fd=root_fd)
    finally:
        os.close(root_fd)
    CREATED = True
    science_fd = opened_dir(SCIENCE)
    try:
        payloads = {pin["path"]: read_member(science_fd, pin) for pin in PINS}
    finally:
        os.close(science_fd)
    require(sum(map(len, payloads.values())) == TOTAL_BYTES, "total original byte mismatch")
    manifest = json.loads(payloads["artifact-manifest.json"])
    require(manifest["schema"] == "muni-natural-feature-science-manifest-v1"
            and manifest["complete"] is True and manifest["weights_bundled"] is False,
            "unexpected science manifest")
    expected = [{k: p[k] for k in ("path", "bytes", "sha256")}
                for p in PINS if p["path"] != "artifact-manifest.json"]
    require(manifest["files"] == expected, "manifest differs from frozen input pins")
    result = json.loads(payloads["result.json"])
    require(result["complete"] is True and result["failures"] == [], "science incomplete")
    write_json("transport_intent.json", {
        "schema": "natural36-isolated-git-transport-intent-v3",
        "remote": URL, "temporary_ref": REF, "members": PINS,
        "original_bytes": TOTAL_BYTES, "science_job": "1a286f5a904-774e-3f92",
        "science_rerun": False, "model_loaded": False, "retry": False,
        "research_ref_mutation": False, "deletes_anything": False,
        "limits": observed_limits, "started_unix_seconds": START_UNIX,
    })
    git(["init", "--bare", "--object-format=sha1", "--initial-branch=archive", str(REPO)])
    require(not (REPO / "objects/info/alternates").exists(), "unexpected alternates")
    require(not (REPO / "shallow").exists(), "unexpected shallow history")
    require(not list((REPO / "objects/pack").glob("*.promisor")), "unexpected promisor")
    for pin in PINS:
        oid = git(["hash-object", "-w", "--stdin"], payloads[pin["path"]]).decode().strip()
        require(oid == pin["git_blob"], "stored Git object mismatch")
    tree_input = b"".join(("100644 blob %s\t%s\0" % (p["git_blob"], p["path"])).encode()
                          for p in PINS)
    tree = git(["mktree", "-z"], tree_input).decode().strip()
    require(git(["ls-tree", "-z", tree]) == tree_input, "tree is not exact eleven originals")
    check_input = ("\n".join(p["git_blob"] for p in PINS) + "\n").encode()
    checked = git(["cat-file", "--batch-check"], check_input).decode().splitlines()
    require(checked == ["%s blob %d" % (p["git_blob"], p["bytes"]) for p in PINS],
            "stored object size/type mismatch")
    commit = git(["-c", "user.name=Hepta Research Automation",
                  "-c", "user.email=hepta-research@users.noreply.github.com",
                  "commit-tree", tree],
                 b"research(ndu): transport eleven frozen Natural36 originals\n").decode().strip()
    headers = git(["cat-file", "-p", commit]).decode().split("\n\n", 1)[0].splitlines()
    require(headers[0] == "tree " + tree and not any(x.startswith("parent ") for x in headers),
            "archive commit unexpectedly has history")
    write_json("candidate.json", {"commit": commit, "tree": tree, "temporary_ref": REF,
                                  "parents": [], "members": PINS})
    absent = git(["ls-remote", "--heads", URL, REF], seconds=20)
    require(absent == b"", "temporary ref already exists; stop without overwrite")
    write_json("push_intent.json", {"commit": commit, "tree": tree, "temporary_ref": REF,
                                    "non_force": True, "single_attempt": True})
    git(["-c", "pack.window=0", "-c", "pack.threads=1",
         "push", "--porcelain", "--no-thin", URL, commit + ":" + REF], seconds=60)
    observed = git(["ls-remote", "--heads", URL, REF], seconds=20).decode().split()
    require(observed == [commit, REF], "remote result needs reconciliation; no retry")
    receipt = {"schema": "natural36-isolated-git-transport-v3", "complete": True,
               "commit": commit, "tree": tree, "temporary_ref": REF, "parents": [],
               "members": PINS, "original_bytes": TOTAL_BYTES,
               "elapsed_seconds": time.monotonic() - START,
               "internal_deadline_seconds": WHOLE_SECONDS,
               "h_outer_timeout_seconds": 150, "command_timeout_max_seconds": 60,
               "strict_internal_final_publication_bound_claim": False,
               "limits": observed_limits, "research_branch_published": False,
               "science_rerun": False, "model_loaded": False,
               "force_push": False, "retry": False, "temporary_ref_deleted": False,
               "git_command_groups_observed_absent": all(
                   e["process_group_absent"] for e in EVENTS),
               "group_absence_scope": "at each command observation, before final H job exit"}
    write_json("receipt.json", receipt)
    print(json.dumps({k: receipt[k] for k in
                      ("complete", "commit", "tree", "temporary_ref", "original_bytes")}), flush=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if CREATED and not (OUT / "failure.json").exists():
            write_json("failure.json", {"error_type": type(error).__name__,
                        "message": str(error), "elapsed_seconds": time.monotonic() - START,
                        "push_may_have_occurred": (OUT / "push_intent.json").exists(),
                        "science_rerun": False, "retry": False})
        raise
