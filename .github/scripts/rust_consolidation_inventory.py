#!/usr/bin/env python3
"""Metadata-only ref/graph/source-state audit in a new isolated bare repository.
Remote operations are ls-remote and immutable-SHA fetch only. Historical source,
archives, tests and Git hooks are never executed. Output is evidence, not deletion
authorization. Only brand-new refs/audit/inventory/* are written locally.
"""

import argparse, atexit, base64, collections, datetime, functools, gzip, hashlib
import json, os, pathlib, re, resource, shutil, signal, subprocess, sys, time
import io


MAX_INPUT_BYTES = 2 * 1024 * 1024


def read_inventory_input(path, expected_sha256, max_bytes=MAX_INPUT_BYTES):
    """Read bounded JSON or gzip input, binding the original JSON bytes."""
    with pathlib.Path(path).open("rb") as stream:
        data = stream.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("Input bundle exceeds the size limit")
    if data.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as stream:
            data = stream.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError("Expanded input bundle exceeds the size limit")
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("Input bundle digest mismatch")
    return data


P = argparse.ArgumentParser(description=__doc__)
P.add_argument(
    "--inputs", required=True, help="JSON or gzip bundle; at most 2 MiB expanded"
)
P.add_argument(
    "--inputs-sha256",
    required=True,
    help="SHA256 of the original uncompressed JSON bytes",
)
P.add_argument("--repo", required=True)
P.add_argument("--out", required=True)
P.add_argument("--main", required=True)
P.add_argument("--stage", required=True)
P.add_argument("--batch-size", type=int, default=32)
P.add_argument("--max-git-gib", type=float, default=6)
P.add_argument("--min-free-gib", type=float, default=4)
P.add_argument("--max-output-gib", type=float, default=1)
P.add_argument("--max-rss-gib", type=float, default=4)
P.add_argument("--time-budget-seconds", type=int, default=3000)
P.add_argument("--fetch-timeout-seconds", type=int, default=180)
P.add_argument("--local-test-remote", help=argparse.SUPPRESS)
ARGS = P.parse_args()
HEX = re.compile(r"^[0-9a-f]{40}$")
GIB = 1024**3
if not 1 <= ARGS.batch_size <= 64:
    P.error("batch size must be between 1 and64")
if not HEX.fullmatch(ARGS.main) or not HEX.fullmatch(ARGS.stage):
    P.error("immutable40-character target IDs required")
REPO = pathlib.Path(ARGS.repo).resolve()
OUT = pathlib.Path(ARGS.out).resolve()
ROOT = OUT
if REPO.exists() or OUT.exists():
    raise RuntimeError("Repository and output paths must both be new")
OUT.mkdir(parents=True)
REPO.parent.mkdir(parents=True, exist_ok=True)
PREFIX = "inventory"
MAIN = ARGS.main
STAGE = ARGS.stage
START = datetime.datetime.now(datetime.timezone.utc).isoformat()
MONO_START = time.monotonic()
artifacts = []
missing = collections.defaultdict(set)
issues = []
fetch_receipts = []
local_refs = []
ib = read_inventory_input(ARGS.inputs, ARGS.inputs_sha256)
INPUTS = json.loads(ib)
if INPUTS["schema"] != "portable-readonly-inventory-inputs-v1":
    raise ValueError("Unknown input schema")
FROZEN_MAIN = INPUTS["frozen_main"]
assert HEX.fullmatch(FROZEN_MAIN)
frozen = {r[0]: dict(zip(INPUTS["columns"], r)) for r in INPUTS["rows"]}
EXCEPTIONS = set(INPUTS["reviewed_historical_observation_branch_exceptions"])
HELD_NAMES = set(INPUTS.get("explicit_held_wrapper_branches", []))
GUARD_HEADS = {
    r["sha"]
    for n, r in frozen.items()
    if r.get("classification", "").startswith("preserve_hia") and n not in EXCEPTIONS
}

ENV = dict(os.environ)
for key in list(ENV):
    if key in (
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_COUNT",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_OBJECT_DIRECTORY",
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
    ) or key.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")):
        ENV.pop(key, None)
ENV.update(
    GIT_NO_LAZY_FETCH="1",
    GIT_OPTIONAL_LOCKS="0",
    GIT_NO_REPLACE_OBJECTS="1",
    GIT_TERMINAL_PROMPT="0",
    GIT_CONFIG_NOSYSTEM="1",
    GIT_CONFIG_GLOBAL=os.devnull,
    GIT_TRACE="0",
    GIT_TRACE_PACKET="0",
    GIT_TRACE_CURL="0",
    GIT_CURL_VERBOSE="0",
    GIT_TRACE2_EVENT="0",
    GIT_TRACE_REDACT="1",
)
NETENV = dict(ENV)
SECRETS = []
token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
if token:
    auth = base64.b64encode(("x-access-token:" + token).encode()).decode()
    SECRETS = [token, auth]
    NETENV.update(
        GIT_CONFIG_COUNT="1",
        GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
        GIT_CONFIG_VALUE_0="AUTHORIZATION: basic " + auth,
    )
for env in (ENV, NETENV):
    env.pop("GH_TOKEN", None)
    env.pop("GITHUB_TOKEN", None)
token = None
auth = None
GITBASE = [
    shutil.which("git") or "git",
    "-c",
    "gc.auto=0",
    "-c",
    "maintenance.auto=false",
    "-c",
    "core.hooksPath=" + os.devnull,
    "-c",
    "core.fsmonitor=false",
    "-c",
    "credential.helper=",
    "-c",
    "pack.threads=1",
    "-c",
    "pack.windowMemory=64m",
    "-c",
    "fetch.writeCommitGraph=false",
    "-c",
    "protocol.version=2",
    "-C",
    str(REPO),
]
GIT = GITBASE + ["-c", "remote.origin.promisor=false"]


def clean(s):
    for secret in SECRETS:
        s = s.replace(secret, "[REDACTED]")
    return s


def log(s):
    print(
        datetime.datetime.now(datetime.timezone.utc).isoformat(),
        clean(str(s)),
        flush=True,
    )


def write(name, obj, jsonl=False):
    p = OUT / (PREFIX + "." + name)
    text = (
        "".join(
            json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n" for x in obj
        )
        if jsonl
        else json.dumps(obj, sort_keys=True, indent=2) + "\n"
    )
    data = clean(text).encode()
    with p.open("xb") as f:
        f.write(data)
    rec = {
        "file": p.name,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    artifacts.append(rec)
    return rec


def register(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1024 * 1024), b""):
            h.update(c)
    rec = {"file": p.name, "bytes": p.stat().st_size, "sha256": h.hexdigest()}
    artifacts.append(rec)
    return rec


def disk():
    size = 0
    if REPO.exists():
        for root, dirs, files in os.walk(REPO):
            for name in files:
                try:
                    size += os.stat(os.path.join(root, name)).st_size
                except FileNotFoundError:
                    pass
    return {"free_bytes": shutil.disk_usage(OUT).free, "repository_bytes": size}


class Budget(Exception):
    pass


def budget(check_disk=False):
    if time.monotonic() - MONO_START > ARGS.time_budget_seconds:
        raise Budget("overall_time_budget")
    if (
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        > ARGS.max_rss_gib * GIB
    ):
        raise Budget("resident_memory_budget")
    if check_disk:
        d = disk()
        if d["free_bytes"] < ARGS.min_free_gib * GIB:
            raise Budget("free_disk_reserve")
        if d["repository_bytes"] > ARGS.max_git_gib * GIB:
            raise Budget("repository_disk_budget")


def run(args, data=None, network=False, timeout=120, check=False):
    q = subprocess.run(
        (GITBASE if network else GIT) + args,
        input=data,
        capture_output=True,
        env=NETENV if network else ENV,
        timeout=timeout,
    )
    if check and q.returncode:
        raise RuntimeError(
            "Git "
            + repr(args[:3])
            + ": "
            + clean(q.stderr.decode(errors="replace"))[:2000]
        )
    return q


def failhook(kind, error, tb):
    message = clean(kind.__name__ + ": " + str(error))
    log("INVENTORY_INCOMPLETE " + message)
    try:
        write(
            "failure.json",
            {
                "status": "unknown_incomplete",
                "error": message,
                "issues": issues,
                "artifacts": artifacts.copy(),
                "remote_mutations": False,
                "deletion_authorized": False,
            },
        )
        write("failure_receipt.json", {"artifacts": artifacts.copy()})
    except Exception:
        pass


sys.excepthook = failhook
initial_disk = disk()
if initial_disk["free_bytes"] < (ARGS.min_free_gib + min(1.0, ARGS.max_git_gib)) * GIB:
    raise Budget("initial_disk_preflight")
subprocess.run(
    [GITBASE[0], "-c", "core.hooksPath=" + os.devnull, "init", "--bare", str(REPO)],
    env=ENV,
    capture_output=True,
    check=True,
)
remote = "https://github.com/" + INPUTS["repository"] + ".git"
if ARGS.local_test_remote:
    remote = str(pathlib.Path(ARGS.local_test_remote).resolve())
run(["remote", "add", "origin", remote], check=True)
run(["config", "remote.origin.promisor", "true"], check=True)
run(["config", "remote.origin.partialclonefilter", "blob:none"], check=True)
run(["config", "gc.auto", "0"], check=True)
run(["config", "maintenance.auto", "false"], check=True)
snapshot = run(
    ["ls-remote", "--heads", "origin"], network=True, timeout=90, check=True
).stdout
sp = OUT / "remote-heads.tsv"
sp.write_bytes(snapshot)
register(sp)
current_refs = {}
for line in snapshot.decode().splitlines():
    sha, ref = line.split()
    assert (
        HEX.fullmatch(sha)
        and ref.startswith("refs/heads/")
        and ref[11:] not in current_refs
    )
    current_refs[ref[11:]] = sha
if not current_refs:
    raise ValueError("Empty branch advertisement")


def hia(path):
    return any(
        "hia" in c.casefold() or c.casefold().endswith((".hia", ".hepta"))
        for c in path.split("/")
    )


def protected(name, head):
    old = frozen.get(name)
    return (
        hia(name)
        or name in HELD_NAMES
        or (
            name not in EXCEPTIONS
            and (
                bool(old and old.get("classification", "").startswith("preserve_hia"))
                or head in GUARD_HEADS
            )
        )
    )


inventory = []
for name, head in sorted(current_refs.items()):
    old = frozen.get(name)
    inventory.append(
        {
            "branch": name,
            "current_head": head,
            "frozen_head": old.get("sha") if old else None,
            "hia_protected": protected(name, head),
            "ref_change": "new"
            if old is None
            else "unchanged"
            if old["sha"] == head
            else "moved",
        }
    )
byname = {r["branch"]: r for r in inventory}
write(
    "advertised_ref_classification.json",
    {
        "rows": inventory,
        "fixed_main": MAIN,
        "fixed_stage": STAGE,
        "advertised_main": current_refs.get("main"),
        "main_moved": current_refs.get("main") != MAIN,
        "deleted_since_frozen": sorted(set(frozen) - set(current_refs)),
        "frozen_catalog_sha256": INPUTS["frozen_catalog_source_sha256"],
        "input_bundle_sha256": ARGS.inputs_sha256,
    },
)
priority = list(dict.fromkeys([MAIN, STAGE, FROZEN_MAIN]))
eligible = {
    r["current_head"]
    for r in inventory
    if not r["hia_protected"] and r["branch"] != "main"
}
requested = priority + sorted(eligible - set(priority))
head_index = {h: i for i, h in enumerate(requested)}
write(
    "fetch_plan.json",
    {
        "requested_unique_heads": requested,
        "candidate_unique_heads": len(eligible),
        "filter": "blob:none",
        "batch_size": ARGS.batch_size,
        "initial_disk": initial_disk,
        "max_git_gib": ARGS.max_git_gib,
        "min_free_gib": ARGS.min_free_gib,
        "max_output_gib": ARGS.max_output_gib,
        "max_rss_gib": ARGS.max_rss_gib,
        "time_budget_seconds": ARGS.time_budget_seconds,
        "remote_mutations": False,
    },
)


def have(heads):
    q = run(
        ["cat-file", "--batch-check=%(objectname) %(objecttype)"],
        ("\n".join(heads) + "\n").encode(),
        check=True,
    )
    lines = q.stdout.decode().splitlines()
    assert len(lines) == len(heads)
    return {h for h, s in zip(heads, lines) if s == h + " commit"}


def retain_local(heads):
    cmds = []
    for sha in sorted(heads):
        ref = "refs/audit/inventory/" + str(head_index[sha]).zfill(6)
        cmds.append("create " + ref + " " + sha)
        local_refs.append({"ref": ref, "sha": sha})
    if cmds:
        run(["update-ref", "--stdin"], ("\n".join(cmds) + "\n").encode(), check=True)


def fetch_batch(number, heads):
    budget(True)
    p = OUT / ("fetch-%04d.log" % number)
    stopped = None
    started = time.monotonic()
    args = [
        "fetch",
        "--atomic",
        "--no-tags",
        "--no-write-fetch-head",
        "--no-recurse-submodules",
        "--no-auto-maintenance",
        "--filter=blob:none",
    ]
    if local_refs:
        args += ["--negotiation-tip=refs/audit/inventory/*"]
    args += ["origin"] + heads
    with p.open("xb") as logf:
        proc = subprocess.Popen(
            GITBASE + args,
            stdout=logf,
            stderr=subprocess.STDOUT,
            env=NETENV,
            start_new_session=True,
        )
        while proc.poll() is None:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    budget(True)
                    if time.monotonic() - started > ARGS.fetch_timeout_seconds:
                        raise Budget("fetch_batch_timeout")
                except Budget as e:
                    stopped = str(e)
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.wait(timeout=5)
    p.write_text(clean(p.read_text(errors="replace")))
    register(p)
    available = have(heads)
    retain_local(available)
    receipt = {
        "batch": number,
        "requested": heads,
        "verified_commit_objects": sorted(available),
        "missing_commit_ids": sorted(set(heads) - available),
        "returncode": proc.returncode,
        "stopped": stopped,
        "seconds": round(time.monotonic() - started, 3),
        "log": p.name,
        "disk": disk(),
    }
    fetch_receipts.append(receipt)
    write("fetch-%04d.receipt.json" % number, receipt)
    log(
        "Fetch batch%d verified%d/%d exit%d"
        % (number, len(available), len(heads), proc.returncode)
    )
    if stopped and stopped != "fetch_batch_timeout":
        raise Budget(stopped)
    return receipt


chunks = [priority] + [
    requested[i : i + ARGS.batch_size]
    for i in range(len(priority), len(requested), ARGS.batch_size)
]
consecutive_failures = 0
batch_id = 0
for chunk in chunks:
    try:
        budget(True)
        present = have(chunk)
        retain_local(present)
        absent = [h for h in chunk if h not in present]
        if absent:
            receipt = fetch_batch(batch_id, absent)
            batch_id += 1
            consecutive_failures = (
                consecutive_failures + 1 if receipt["missing_commit_ids"] else 0
            )
            if consecutive_failures >= 3:
                raise Budget("consecutive_fetch_failures")
    except Budget as e:
        issues.append({"phase": "fetch", "status": "incomplete", "reason": str(e)})
        break
available_commits = have(requested)
write("local_audit_refs.json", local_refs)
write(
    "fetch_summary.json",
    {
        "requested_count": len(requested),
        "available_commit_count": len(available_commits),
        "missing_commit_ids": sorted(set(requested) - available_commits),
        "all_available": len(requested) == len(available_commits),
        "issues": issues,
        "disk": disk(),
    },
)
# A graph checkpoint precedes expensive full-tree/source projection work.
early = run(
    ["rev-list", "--topo-order", "--parents", "--stdin"],
    ("\n".join(sorted(available_commits)) + "\n").encode(),
    timeout=300,
)
ep = OUT / "commit_graph_initial.parents.tsv.gz"
with ep.open("xb") as ef:
    with gzip.GzipFile(
        filename="", mode="wb", fileobj=ef, mtime=0, compresslevel=3
    ) as gz:
        gz.write(early.stdout)
register(ep)
write(
    "initial_graph_checkpoint.json",
    {
        "fixed_targets": {"main": MAIN, "stage": STAGE},
        "available_input_heads": len(available_commits),
        "requested_heads": len(requested),
        "returncode": early.returncode,
        "emitted_commit_rows": len(early.stdout.splitlines()),
        "stderr": clean(early.stderr.decode(errors="replace"))[:4000],
        "scope": "Commit graph before complete HIA/path classification; no retention or ordinary-head completeness claim.",
    },
)


class Missing(Exception):
    pass


class Cat:
    def __init__(self):
        self.p = subprocess.Popen(
            GIT + ["cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=ENV,
        )
        self.objects = {}
        self.trees = collections.OrderedDict()
        self.verified = set()
        self.context = "initial"

    def get(self, sha, kind=None):
        if sha not in self.objects:
            self.p.stdin.write((sha + "\n").encode())
            self.p.stdin.flush()
            fields = self.p.stdout.readline().strip().split()
            if len(fields) == 2 and fields[1] in (b"missing", b"ambiguous"):
                self.objects[sha] = None
            elif len(fields) == 3:
                got, typ, n = fields
                n = int(n)
                data = self.p.stdout.read(n)
                if len(data) != n or self.p.stdout.read(1) != b"\n":
                    raise RuntimeError("Malformed cat-file stream")
                actual = hashlib.sha1(
                    typ + b" " + str(n).encode() + b"\0" + data
                ).hexdigest()
                if actual != sha or got.decode() != sha:
                    raise RuntimeError("Git object hash mismatch")
                self.objects[sha] = (typ.decode(), data)
                self.verified.add(sha)
            else:
                raise RuntimeError("Malformed cat-file header " + repr(fields))
        obj = self.objects[sha]
        if obj is None:
            missing[sha].add(self.context)
            raise Missing(sha)
        if kind and obj[0] != kind:
            raise RuntimeError("Wrong object type " + sha)
        return obj[1]

    def commit_tree(self, sha):
        data = self.get(sha, "commit")
        line = data.splitlines()[0]
        if not line.startswith(b"tree "):
            raise RuntimeError("Missing commit tree")
        return line[5:].decode()

    def tree(self, sha):
        if sha is None:
            return {}
        if sha not in self.trees:
            raw = self.get(sha, "tree")
            out = {}
            p = 0
            while p < len(raw):
                space = raw.index(b" ", p)
                nul = raw.index(b"\0", space + 1)
                mode = raw[p:space].decode()
                name = raw[space + 1 : nul].decode("utf-8", "surrogateescape")
                oid = raw[nul + 1 : nul + 21].hex()
                p = nul + 21
                typ = (
                    "tree"
                    if mode == "40000"
                    else ("commit" if mode == "160000" else "blob")
                )
                out[name] = ["040000" if mode == "40000" else mode, typ, oid]
            self.trees[sha] = out
            self.objects.pop(sha, None)
            if len(self.trees) > 20000:
                self.trees.popitem(last=False)
        self.trees.move_to_end(sha)
        return self.trees[sha]

    def state(self, root, path):
        tree = root
        parts = path.split("/")
        for i, name in enumerate(parts):
            e = self.tree(tree).get(name)
            if e is None:
                return None
            if i == len(parts) - 1:
                return e
            if e[1] != "tree":
                return None
            tree = e[2]
        return None


cat = Cat()


def close_cat():
    if cat.p.poll() is None:
        try:
            cat.p.stdin.close()
            cat.p.wait(timeout=5)
        except Exception:
            cat.p.kill()


atexit.register(close_cat)


def hia(path):
    return any(
        "hia" in c.casefold() or c.casefold().endswith((".hia", ".hepta"))
        for c in path.split("/")
    )


def all_tree_paths(tree):
    for name, e in cat.tree(tree).items():
        yield name
        if e[1] == "tree":
            for p in all_tree_paths(e[2]):
                yield name + "/" + p


@functools.lru_cache(maxsize=12000)
def scan_tree(tree):
    count = 0
    files = 0
    hits = []
    for name, e in cat.tree(tree).items():
        count += 1
        if hia(name):
            hits.append(name)
        if e[1] == "tree":
            c, f, sub = scan_tree(e[2])
            count += c
            files += f
            hits.extend(
                name + "/" + p for p in (all_tree_paths(e[2]) if hia(name) else sub)
            )
        else:
            files += 1
    return count, files, tuple(hits)


@functools.lru_cache(maxsize=16)
def tree_delta(left, right):
    if left == right:
        return ()
    a = cat.tree(left)
    b = cat.tree(right)
    out = []
    for name in sorted(set(a) | set(b)):
        x = a.get(name)
        y = b.get(name)
        if x == y:
            continue
        xt = x is not None and x[1] == "tree"
        yt = y is not None and y[1] == "tree"
        if xt or yt:
            if x is not None and not xt:
                out.append((name, tuple(x), None))
            if y is not None and not yt:
                out.append((name, None, tuple(y)))
            out.extend(
                (name + "/" + p, l, r)
                for p, l, r in tree_delta(x[2] if xt else None, y[2] if yt else None)
            )
        else:
            out.append((name, tuple(x) if x else None, tuple(y) if y else None))
    return tuple(out)


import sys

TARGET_STAGE = ARGS.stage
root_snapshot = OUT / "remote-heads.tsv"
snapshot_bytes = root_snapshot.read_bytes()
historical = {
    "rows": [{"branch": n} for n in EXCEPTIONS],
    "required_observation_states": INPUTS["exact_historical_observation_states"],
}
historical_names = {r["branch"] for r in historical["rows"]}
observations = historical["required_observation_states"]
policy_names = {r["branch"] for r in inventory if r["hia_protected"]}
policy_heads = {
    r["frozen_head"]
    for r in inventory
    if r["hia_protected"] and r["frozen_head"] and r["branch"] not in historical_names
}


def allowed_historical_hits(tree, hits):
    return bool(hits) and all(cat.state(tree, p) == observations.get(p) for p in hits)


@functools.lru_cache(maxsize=16000)
def rust_state(tree):
    out = bytearray()
    total = 0
    for name, e in cat.tree(tree).items():
        if e[1] == "tree":
            fingerprint, count = rust_state(e[2])
            if not count:
                continue
            total += count
            value = fingerprint
        elif name.endswith(".rs"):
            total += 1
            value = e[2]
        else:
            continue
        out.extend(
            e[0].lstrip("0").encode()
            + b" "
            + name.encode("utf-8", "surrogateescape")
            + b"\0"
            + value.encode()
            + b"\n"
        )
    return hashlib.sha256(out).hexdigest(), total


records = []
source_heads = collections.defaultdict(list)
held_originals = [
    "fc25da5873b6b99a2bbda46a584233ed5be0f0c8",
    "c2ca6a2e322c7a7af955b1d3bccd53eab3d6980b",
    "8c6f18651f96432474dfe085c8e74f543aede0bb",
    "ec7844c3a0bc757e29ee69ee5e6d6e91b394721d",
    "20285668d099cd45a68a3adbbf03a13138d5ebdf",
    "64bd567be4ef88261e105624b1f01ffcfb671ba8",
    "6d53add8326d1a8114e2613ce0b57fea27e168e3",
    "9f1e9ccc9e34cdffee22aaf279b7bf400749038c",
    "cb62ffb05db62f64f1b79a9b5339c382cff85e30",
    "27a5423b3ba2c579ccb369fe0f4370ef3223e3e8",
]
held_wrappers = [
    "2b2d592c1baaa3a5960a8798e027ac1d400de7a8",
    "5d5618875cb1e6f4a909e62367d2ba6c647a618d",
    "6bda07428a575c4980b8ede5f9e658b87a484cf4",
    "3ea5835a5919da1d70fac848394760e8dd60ea9e",
    "960f8281f0e787d151c019b7ad4ffb2a71784401",
    "d237d7b8a0f90cca8f205e8dc870fa679d17f14a",
    "b9b429ab218596e79ffaf07cbbf441a5e6546958",
    "d0390d8c88d52463706f90fc4604fe869bd4d243",
    "b1411edd602d495f5896d010f265ac0479eb5038",
    "6329ddfc3bab9a137c19aec4889d6df0fab259be",
    "55ac0299a6776933f7898568edecf9828f6ecc20",
]
held_ids = {h: i for i, h in enumerate(held_originals + held_wrappers)}
log(
    "Full audit input heads="
    + str(len(current_refs))
    + " snapshot="
    + str(root_snapshot)
)
for index, (branch, head) in enumerate(sorted(current_refs.items())):
    if branch == "main":
        continue
    initial = byname.get(branch)
    old = frozen.get(branch)
    r = {
        "branch": branch,
        "head": head,
        "initial_snapshot_head": initial.get("current_head") if initial else None,
        "frozen_head": old.get("sha") if old else None,
        "frozen_classification": old.get("classification") if old else None,
        "source_scope_frozen_rs_count": old.get("changedRustPathCount")
        if old
        else None,
        "ref_changed_after_initial_snapshot": initial is None
        or initial.get("current_head") != head,
        "historical_observation_review_group": branch in historical_names,
        "deletion_authorized": False,
    }
    protected = (
        branch in HELD_NAMES
        or hia(branch)
        or (branch in policy_names and branch not in historical_names)
        or (head in policy_heads and branch not in historical_names)
    )
    if protected:
        r["scope"] = "protected_hia_or_frozen_unresolved"
        records.append(r)
        continue
    cat.context = "full-metadata:" + branch
    try:
        budget(index % 100 == 0)
        tree = cat.commit_tree(head)
        r["tree"] = tree
        r["commit_metadata_complete"] = True
        unchanged = False  # Independent complete current tree scan, including unchanged ordinary tips.
        if unchanged:
            r["hia_scan"] = {
                "complete": True,
                "basis": "sha_bound_frozen_full_scan",
                "matches": [],
            }
        else:
            count, files, hits = scan_tree(tree)
            known_only = allowed_historical_hits(tree, hits)
            r["hia_scan"] = {
                "complete": True,
                "basis": "current_full_tree_scan",
                "entry_count": count,
                "file_count": files,
                "matches": list(hits),
                "only_exact_reviewed_historical_observations": known_only,
            }
            if hits and not known_only:
                r["scope"] = (
                    "protected_current_hia_path_requires_content_classification"
                )
                records.append(r)
                continue
        rs, count = rust_state(tree)
        codex = cat.tree(tree).get("codex-rs")
        r.update(
            complete_tree_metadata=True,
            rust_rs_merkle_sha256=rs,
            rust_rs_path_count=count,
            codex_rs_tree=codex[2] if codex and codex[1] == "tree" else None,
        )
        r["scope"] = "ordinary_or_reviewed_historical_observation_rust_source"
        source_heads[head].append(branch)
    except Missing as e:
        r.update(
            scope="unknown_missing_object",
            missing_object=str(e),
            complete_tree_metadata=False,
        )
    except Budget as e:
        r.update(
            scope="unknown_budget_not_scanned",
            reason=str(e),
            complete_tree_metadata=False,
        )
    records.append(r)
    if (index + 1) % 250 == 0:
        log(
            "Metadata rows "
            + str(index + 1)
            + " verified objects "
            + str(len(cat.verified))
        )
write("metadata_refs.jsonl", records, True)
ordinary = [
    r
    for r in records
    if r["scope"] == "ordinary_or_reviewed_historical_observation_rust_source"
]
unknown = [r for r in records if r["scope"].startswith("unknown_")]
groups = {}
for key in ["tree", "rust_rs_merkle_sha256", "codex_rs_tree"]:
    grouped = collections.defaultdict(list)
    for r in ordinary:
        grouped[r[key]].append({"branch": r["branch"], "head": r["head"]})
    groups[key] = [
        {"state": state, "count": len(refs), "refs": refs}
        for state, refs in sorted(
            grouped.items(), key=lambda x: (-len(x[1]), str(x[0]))
        )
    ]
write("source_state_groups.json", groups)

targets = {"main": MAIN, "stage": TARGET_STAGE}
target_trees = {label: cat.commit_tree(head) for label, head in targets.items()}
head_ids = {head: i for i, head in enumerate(sorted(source_heads))}
requested_heads = sorted(set(source_heads) | set(targets.values()))
q = subprocess.run(
    GIT + ["rev-list", "--topo-order", "--parents", "--stdin"],
    input=("\n".join(requested_heads) + "\n").encode(),
    capture_output=True,
    env=ENV,
    timeout=300,
)
shallow = (
    run(["rev-parse", "--is-shallow-repository"], check=True).stdout.strip() != b"false"
)
replace_refs = run(["for-each-ref", "refs/replace/"], check=True).stdout.strip()
graph_complete = (
    q.returncode == 0
    and not shallow
    and not replace_refs
    and not (REPO / "info/grafts").exists()
)
nodes = []
for line in q.stdout.decode().splitlines():
    fields = line.split()
    nodes.append((fields[0], fields[1:]))
coverage = {}
held_coverage = {}
graph_missing_parents = set()
for head, parents in reversed(nodes):
    bits = (1 << head_ids[head]) if head in head_ids else 0
    held_bits = (1 << held_ids[head]) if head in held_ids else 0
    for parent in parents:
        if parent not in coverage:
            graph_missing_parents.add(parent)
        bits |= coverage.get(parent, 0)
        held_bits |= held_coverage.get(parent, 0)
    coverage[head] = bits
    held_coverage[head] = held_bits
graph_complete = graph_complete and not graph_missing_parents
target_coverage = {label: coverage.get(head, 0) for label, head in targets.items()}
ordered_heads = sorted(head_ids, key=head_ids.get)


def heads_for(bits):
    result = []
    while bits:
        low = bits & -bits
        result.append(ordered_heads[low.bit_length() - 1])
        bits ^= low
    return result


def ref_count(bits):
    return sum(len(source_heads[h]) for h in heads_for(bits))


covered_by_other = 0
for head, i in head_ids.items():
    covered_by_other |= coverage.get(head, 0) & ~(1 << i)
head_graph = []
for head, i in head_ids.items():
    bits = coverage.get(head, 0)
    new = bits & ~target_coverage["stage"]
    main_new = bits & ~target_coverage["main"]
    head_graph.append(
        {
            "head": head,
            "refs": source_heads[head],
            "maximal_among_known_ordinary_heads": (
                not bool(covered_by_other & (1 << i))
            )
            if graph_complete
            else None,
            "covered_head_count": bits.bit_count(),
            "covered_ref_count": ref_count(bits),
            "new_vs_stage_head_count": new.bit_count(),
            "new_vs_stage_ref_count": ref_count(new),
            "new_vs_main_ref_count": ref_count(main_new),
            "covered_heads": heads_for(bits),
            "ancestor_main": bool(target_coverage["main"] & (1 << i))
            if graph_complete
            else None,
            "ancestor_stage": bool(target_coverage["stage"] & (1 << i))
            if graph_complete
            else None,
            "coverage_complete_for_available_input_heads": graph_complete,
            "all_source_heads_available": not unknown,
        }
    )
head_graph.sort(
    key=lambda r: (-r["new_vs_stage_ref_count"], -r["covered_ref_count"], r["head"])
)
parent_map = dict(nodes)


def ancestors_not_in(head, stop):
    seen = set()
    stack = [head]
    while stack:
        h = stack.pop()
        if h in seen or h in stop:
            continue
        seen.add(h)
        stack.extend(parent_map.get(h, []))
    return seen


target_ancestors = {
    label: ancestors_not_in(head, set()) for label, head in targets.items()
}
unique_count_budget_exceeded = False
for row in head_graph:
    row["unique_commits_vs_main"] = None
    row["unique_commits_vs_stage"] = None
    if not graph_complete or unique_count_budget_exceeded:
        continue
    try:
        budget()
    except Budget:
        unique_count_budget_exceeded = True
        continue
    for label in targets:
        row["unique_commits_vs_" + label] = len(
            ancestors_not_in(row["head"], target_ancestors[label])
        )

write("head_ancestry_coverage.jsonl", head_graph, True)
write(
    "maximal_unmerged_heads.json",
    [
        r
        for r in head_graph
        if r["maximal_among_known_ordinary_heads"] and r["new_vs_stage_ref_count"]
    ],
)
held_rows = []
for h, i in held_ids.items():
    held_rows.append(
        {
            "commit": h,
            "type": "original_research"
            if h in held_originals
            else "integration_wrapper",
            "is_known_graph_node": h in coverage,
            "graph_complete": graph_complete,
            "current_exact_tip_refs": [
                name for name, sha in current_refs.items() if sha == h
            ],
            "known_ordinary_refs_containing_commit": [
                r["branch"]
                for r in ordinary
                if held_coverage.get(r["head"], 0) & (1 << i)
            ],
            "ancestor_main": bool(held_coverage.get(targets["main"], 0) & (1 << i))
            if graph_complete
            else None,
            "ancestor_stage": bool(held_coverage.get(targets["stage"], 0) & (1 << i))
            if graph_complete
            else None,
            "hold_reclassified": False,
            "remote_mutation_authorized": False,
        }
    )
write(
    "held_21_ancestry.json",
    {
        "targets": targets,
        "records": held_rows,
        "source": "Frozen hia-excluded-history.json / PR8448 / PR8459. Original content-derived HIA archive hold remains preserved; topology alone does not resolve source composition.",
    },
)
write(
    "graph_checkpoint.json",
    {
        "targets": targets,
        "head_count": len(current_refs),
        "scope_counts": dict(collections.Counter(r["scope"] for r in records)),
        "ordinary_complete_metadata_refs": len(ordinary),
        "ordinary_unique_heads": len(source_heads),
        "state_group_counts": {k: len(v) for k, v in groups.items()},
        "graph_complete": graph_complete,
        "graph_commit_count": len(nodes),
        "ancestor_coverage_refs": {k: ref_count(v) for k, v in target_coverage.items()},
        "largest_unmerged_coverage": [
            {k: v for k, v in x.items() if k != "covered_heads"}
            for x in head_graph[:25]
        ],
        "artifacts": artifacts.copy(),
    },
)
log(
    "Graph commits="
    + str(len(nodes))
    + " complete="
    + str(graph_complete)
    + " ordinary refs="
    + str(len(ordinary))
    + " stage coverage="
    + str(ref_count(target_coverage["stage"]))
)

mapping_path = OUT / (PREFIX + ".all_source_postimage_mappings.jsonl.gz")
mapping_file = mapping_path.open("xb")
stream = gzip.GzipFile(
    filename="", mode="wb", fileobj=mapping_file, mtime=0, compresslevel=3
)
mapping_count = 0
assessments = []
exact_queue = []
byheadgraph = {r["head"]: r for r in head_graph}
fork_cache = {}
for index, r in enumerate(ordinary):
    branch = r["branch"]
    head = r["head"]
    old = frozen.get(branch)
    cat.context = "full-source-proof:" + branch
    a = {
        "branch": branch,
        "head": head,
        "source_tree": r["tree"],
        "scope": r["scope"],
        "historical_observation_review_group": r["historical_observation_review_group"],
        "ancestor_main": byheadgraph[head]["ancestor_main"] if graph_complete else None,
        "ancestor_stage": byheadgraph[head]["ancestor_stage"]
        if graph_complete
        else None,
        "new_held_wrapper_ancestry_vs_main": [
            h
            for h in held_wrappers
            if held_coverage.get(head, 0) & (1 << held_ids[h])
            and not held_coverage.get(targets["main"], 0) & (1 << held_ids[h])
        ]
        if graph_complete
        else None,
        "deletion_authorized": False,
    }
    try:
        budget(index % 100 == 0)
    except Budget as e:
        a.update(proof_status="unknown_budget_not_projected", reason=str(e))
        assessments.append(a)
        continue
    forks = (
        None  # Recompute every merge-base set against the immutable frozen baseline.
    )
    if forks is None:
        if head not in fork_cache:
            try:
                p = subprocess.run(
                    GIT + ["merge-base", "--all", FROZEN_MAIN, head],
                    capture_output=True,
                    env=ENV,
                    timeout=60,
                )
            except subprocess.TimeoutExpired:
                a.update(proof_status="unknown_merge_base_timeout")
                assessments.append(a)
                continue
            fork_cache[head] = (
                p.stdout.decode().splitlines() if p.returncode == 0 else []
            )
        forks = fork_cache[head]
    a["true_fork_candidates"] = forks
    try:
        if len(forks) != 1:
            a["proof_status"] = "unknown_nonunique_or_missing_true_fork"
            assessments.append(a)
            continue
        fork = forks[0]
        delta = tree_delta(cat.commit_tree(fork), r["tree"])
        a["true_fork"] = fork
        a["delta_path_count"] = len(delta)
        a["rust_rs_delta_path_count"] = sum(p.endswith(".rs") for p, x, y in delta)
        a["rust_related_delta_path_count"] = sum(
            p.startswith("codex-rs/") or p.endswith(".rs") for p, x, y in delta
        )
        a["frozen_delta_count_matches"] = (
            (len(delta) == old["changedPathCount"])
            if old
            and old.get("sha") == head
            and old.get("changedPathCount") is not None
            else None
        )
        totals = {label: collections.Counter() for label in targets}
        for path, before, source in delta:
            m = {
                "branch": branch,
                "head": head,
                "fork_commit": fork,
                "path": path,
                "fork": before,
                "source": source,
                "source_state_at_path": cat.state(r["tree"], path),
            }
            for label in targets:
                try:
                    actual = cat.state(target_trees[label], path)
                    if actual is not None and actual[1] == "tree":
                        m[label + "_directory_at_non_tree_delta_path"] = actual
                    same = m["source_state_at_path"] == actual
                    m[label] = actual
                    m[label + "_exact"] = same
                    totals[label]["exact" if same else "different"] += 1
                except Missing as e:
                    m[label] = {"unknown_missing_object": str(e)}
                    m[label + "_exact"] = None
                    totals[label]["unknown"] += 1
            stream.write(
                (json.dumps(m, sort_keys=True, separators=(",", ":")) + "\n").encode()
            )
            mapping_count += 1
            if mapping_count % 1024 == 0:
                budget()
                if mapping_file.tell() > ARGS.max_output_gib * GIB:
                    raise Budget("compressed_source_mapping_output_budget")
        a["proof_status"] = "complete_source_postimage_mapping"
        a["target_counts"] = {k: dict(v) for k, v in totals.items()}
        for label, count in totals.items():
            exact = (
                count["different"] == 0
                and count["unknown"] == 0
                and a["frozen_delta_count_matches"] is not False
            )
            a[label + "_all_source_postimages_exact"] = exact
            if exact:
                exact_queue.append(
                    {
                        "branch": branch,
                        "head": head,
                        "true_fork": fork,
                        "delta_path_count": len(delta),
                        "target": label,
                        "target_head": targets[label],
                        "ancestor_of_target": a["ancestor_" + label],
                        "disposition": (
                            "content_retained_pending_final_main_lease"
                            if a["ancestor_" + label] is True
                            else "content_exact_history_merge_needed"
                            if a["ancestor_" + label] is False
                            else "content_exact_ancestry_unknown"
                        ),
                        "new_held_wrapper_ancestry_vs_main": a[
                            "new_held_wrapper_ancestry_vs_main"
                        ],
                        "held_disposition_review_pending": bool(
                            a["new_held_wrapper_ancestry_vs_main"]
                        ),
                        "historical_observation_review_group": r[
                            "historical_observation_review_group"
                        ],
                        "deletion_authorized": False,
                    }
                )
    except Missing as e:
        a.update(proof_status="unknown_missing_object", missing_object=str(e))
    except Budget as e:
        a.update(proof_status="unknown_budget_incomplete_projection", reason=str(e))
    assessments.append(a)
    if (index + 1) % 200 == 0:
        log(
            "Postimage proofs "
            + str(index + 1)
            + "/"
            + str(len(ordinary))
            + " mapped paths="
            + str(mapping_count)
            + " exact queues="
            + str(len(exact_queue))
        )
stream.close()
mapping_file.close()
digest = hashlib.sha256()
with mapping_path.open("rb") as f:
    for chunk in iter(lambda: f.read(1024 * 1024), b""):
        digest.update(chunk)
artifacts.append(
    {
        "path": str(mapping_path),
        "bytes": mapping_path.stat().st_size,
        "sha256": digest.hexdigest(),
    }
)
write("source_postimage_assessments.jsonl", assessments, True)
write("exact_content_queue.json", exact_queue)
write(
    "missing_objects.json",
    [{"sha": sha, "contexts": sorted(ctx)} for sha, ctx in sorted(missing.items())],
)
summary = {
    "input_bundle_sha256": ARGS.inputs_sha256,
    "frozen_catalog_sha256": INPUTS["frozen_catalog_source_sha256"],
    "fetch_issues": issues,
    "requested_unique_commit_count": len(requested),
    "available_commit_count": len(available_commits),
    "disk": disk(),
    "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    "verified_metadata_objects": len(cat.verified),
    "snapshot_path": str(root_snapshot),
    "snapshot_sha256": hashlib.sha256(snapshot_bytes).hexdigest(),
    "head_count": len(current_refs),
    "targets": targets,
    "target_trees": target_trees,
    "scope_counts": dict(collections.Counter(r["scope"] for r in records)),
    "ordinary_complete_metadata_refs": len(ordinary),
    "ordinary_unique_heads": len(source_heads),
    "state_group_counts": {k: len(v) for k, v in groups.items()},
    "commit_graph": {
        "complete_for_available_input_heads": graph_complete,
        "all_source_heads_available": not unknown,
        "commits": len(nodes),
        "missing_parents": sorted(graph_missing_parents),
        "returncode": q.returncode,
        "stderr": q.stderr.decode(errors="replace")[:4000],
    },
    "ancestor_coverage_refs": {k: ref_count(v) for k, v in target_coverage.items()},
    "maximal_unmerged_head_count": (
        sum(
            x["maximal_among_known_ordinary_heads"] is True
            and x["new_vs_stage_ref_count"] > 0
            for x in head_graph
        )
        if graph_complete
        else None
    ),
    "largest_unmerged_coverage": [
        {k: v for k, v in x.items() if k != "covered_heads"} for x in head_graph[:25]
    ],
    "source_proof_status_counts": dict(
        collections.Counter(r["proof_status"] for r in assessments)
    ),
    "full_postimage_mapping_path_count": mapping_count,
    "exact_content_queue_counts": dict(
        collections.Counter(x["target"] + ":" + x["disposition"] for x in exact_queue)
    ),
    "rust_fingerprint_scope": "All .rs path/mode/blob state; excludes manifests and other relevant files. Grouping only, never a retention proof.",
    "remote_ref_mutations": False,
    "local_ref_mutations": "new refs/audit/inventory/* only",
    "worktree_mutations": False,
    "no_retirement_authorized": True,
    "limits": [
        "Coverage is graph topology, not proof of behavioral preservation.",
        "Nonunique merge bases remain unresolved unless another explicit whole-source semantic proof is joined.",
        "Exact postimage candidates without ancestry need a normal history merge and final main recheck.",
        "Fresh remote leases are mandatory before any final retirement.",
        "Historical observation JSON exceptions preserve exact allowed mode/blob states.",
    ],
}
write("summary.json", summary)
write("receipt.json", {"artifacts": artifacts.copy()})
close_cat()
log(
    json.dumps(
        {
            k: summary[k]
            for k in [
                "head_count",
                "scope_counts",
                "ordinary_complete_metadata_refs",
                "ordinary_unique_heads",
                "state_group_counts",
                "ancestor_coverage_refs",
                "maximal_unmerged_head_count",
                "source_proof_status_counts",
                "full_postimage_mapping_path_count",
                "exact_content_queue_counts",
            ]
        },
        sort_keys=True,
    )
)
log(json.dumps({"artifacts": artifacts}, sort_keys=True))

if (
    not graph_complete
    or unknown
    or len(requested) != len(available_commits)
    or any(a["proof_status"].startswith("unknown_budget") for a in assessments)
):
    sys.exit(
        2
    )  # Incomplete metadata/budget; a successful run still does not authorize retirement.
