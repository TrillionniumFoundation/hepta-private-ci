"""Verify the published Git tree equality, optionally against local Git objects. No network."""
import argparse
from collections import Counter
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import subprocess
import tomllib

HERE = Path(__file__).resolve().parent


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def object_id(kind, body):
    return sha1(kind+b" "+str(len(body)).encode()+b"\0"+body).hexdigest()


def tree_id(rows):
    raw = bytearray()
    for mode, name, digest in sorted(rows, key=lambda t: (t[1]+("/" if t[0]=="040000" else "")).encode()):
        check("/" not in name and "\0" not in name and len(digest)==40, "entry")
        raw += mode.lstrip("0").encode()+b" "+name.encode()+b"\0"+bytes.fromhex(digest)
    return object_id(b"tree", raw)


def paths(rows):
    return {name: digest for _, name, digest in rows}


def crate(rows, top):
    children = {"": []}
    expected = {"": top}
    count = rust = 0
    for mode, name, digest in rows:
        parent, _, base = name.rpartition("/")
        children.setdefault(parent, []).append([mode, base, digest])
        if mode == "040000":
            expected[name] = digest
        else:
            check(mode in ("100644", "100755", "120000"), "unexpected mode")
            count += 1
            rust += name.endswith(".rs")
    check(set(expected) == set(children), "truncated subtree")
    for parent in children:
        check(tree_id(children[parent]) == expected[parent], "subtree "+parent)
    return dict(tree=top, files=count, rust_files=rust)


def changes(rows):
    statuses = Counter()
    groups = Counter()
    stream = bytearray()
    for status, name in sorted(rows, key=lambda r:r[1]):
        check(status in ("A","M","D","T"), status)
        stream += status.encode() + b"\0" + name.encode() + b"\0"
        statuses[status] += 1
        tokens = name.split("/")
        depth = 3 if tokens[0] in ("experiments","tools") or tokens[1].startswith("cell_system_") else 2
        groups["/".join(tokens[:depth])] += 1
    return dict(total=len(rows), statuses=dict(statuses), groups=dict(groups),
                rust_files=sum(path.endswith(".rs") for _, path in rows),
                workspace_files=sum(path.startswith("codex-rs/") for _, path in rows),
                status_path_sha256=sha256(stream).hexdigest())


def deps(lock, manifest, info):
    workspace = paths(info["workspace"])
    check(object_id(b"blob", lock) == workspace["Cargo.lock"], "lock")
    check(object_id(b"blob", manifest) == info["neuron_manifest_blob"], "manifest")
    entries = tomllib.loads(lock.decode())["package"]
    def one(name):
        values = [p for p in entries if p["name"] == name]
        check(len(values) == 1, name)
        return values[0]
    desc = tomllib.loads(manifest.decode())
    direct = sorted([*desc["dependencies"], *desc["dev-dependencies"]])
    check(sorted(one("codex-hepta-neuron")["dependencies"]) == direct, "dependency set")
    return {n: ({"tree":workspace[n.removeprefix("codex-")]} if n.startswith("codex-hepta-")
                else {"version":one(n)["version"], "checksum":one(n)["checksum"]}) for n in direct}


def compare_repo(info, root):
    env = {**os.environ, "GIT_NO_LAZY_FETCH":"1", "GIT_ALLOW_PROTOCOL":"",
           "GIT_TERMINAL_PROMPT":"0", "GIT_NO_REPLACE_OBJECTS":"1"}
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], env=env, timeout=45)
    base, tip = info["base"], info["tip"]
    check(git("rev-list","--left-right","--count",f"{base}...{tip}").split() ==
          [b"0",str(info["ahead"]).encode()], "ancestry")
    for rev in (base,tip):
        check(git("rev-parse",rev+"^{tree}").decode().strip()==info["roots"][rev]["tree"], "commit")
    raw = git("diff-tree","--no-commit-id","--no-renames","--no-ext-diff",
              "--no-textconv","-r","--name-status","-z",base,tip).decode().split("\0")[:-1]
    check(changes(list(zip(raw[::2],raw[1::2],strict=True))) == info["delta"], "changed paths")
    for name, stats in info["packages"].items():
        rows = []
        for entry in git("ls-tree","-r","-t","-z",stats["tree"]).split(b"\0")[:-1]:
            head, path = entry.decode().split("\t",1)
            mode, _, ref = head.split()
            rows.append([mode, path, ref])
        check(crate(rows, stats["tree"]) == stats, name)
    check(deps(git("cat-file","blob",tip+":codex-rs/Cargo.lock"),
               git("cat-file","blob",tip+":codex-rs/hepta-neuron/Cargo.toml"), info) ==
          info["direct"], "manifest check")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, help="Optional local checkout containing both complete commits")
    p.add_argument("--source", type=Path, help="Optional original pinned pre-patch host source tree")
    args = p.parse_args()
    data = json.loads((HERE/"SNAPSHOT.json").read_bytes())
    for root in data["roots"].values():
        check(tree_id(root["entries"]) == root["tree"], "root")
    a,b = [paths(data["roots"][data[k]]["entries"]) for k in ("base","tip")]
    workspace = tree_id(data["workspace"])
    check(a["codex-rs"] == b["codex-rs"] == workspace, "Rust drift")
    changed = sorted(n for n in set(a)|set(b) if a.get(n) != b.get(n))
    check(changed == sorted({n.split("/")[0] for n in data["delta"]["groups"]}), "roots")
    for n, stats in data["packages"].items():
        check(stats["tree"] == paths(data["workspace"])[n], n)
    if args.source:
        src = args.source/"codex-rs"
        lock = (src/"Cargo.lock").read_bytes()
        manifest = (src/"hepta-neuron"/"Cargo.toml").read_bytes()
        check(deps(lock, manifest, data) == data["direct"], "dependencies")
    if args.repo:
        compare_repo(data,args.repo)
    print(json.dumps(dict(base=data["base"], tip=data["tip"], commits=data["ahead"],
        changed_roots=changed, net_changed_files=data["delta"]["total"],
        common_rust_workspace=workspace, matching_direct_dependencies=len(data["direct"]),
        summary_crates=len(data["packages"]), rust_workspace_changes=data["delta"]["workspace_files"],
        lock_and_manifest_rechecked=bool(args.source or args.repo),
        git_history_and_files_rechecked=bool(args.repo), new_rust_runs=0, external_actions=0), indent=2))


if __name__ == "__main__":
    main()
