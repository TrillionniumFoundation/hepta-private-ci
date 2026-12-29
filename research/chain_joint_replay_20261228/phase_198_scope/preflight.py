"""Read the existing index and tracked files. No Git writes, test runs, builds or fetches."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from collections import defaultdict

REF = {
    "c1": ("9a3a840ad20dd0a01a04486b4610028d36660c72", "f61fc3b553db921124fd7668f30d43896c113a07"),
    "883": ("8838165a075d923103098eff8438a61e64bfbfdd", "15075b208bc4e39fe034aced83775f62954987c5"),
    "185": ("cdd4717203fa61fa8e0400eb6accf547bbf700a3", "a1dc45bacc23bceb407d20f25e43be53a8fed2c4"),
    "192": ("26b5b860643ba82f8ce475b364257d4a92e355b2", "a474b0d5f624ec256488648ec7c3bd5122c76e6d"),
    "193": ("29adbe859ff80bbc96b52dc3bcc7f68fd6f120d0", "ead2cd2766b4ac3c2f93129960a5613bfe1ef323"),
    "197": (None, "92e944589ce1ff2162bd81bc3e4f4a70a2972697"),
}
JOINT = ("883", "185", "193", "197")
TRACKED = {"c1":22659, "883":22708, "185":22708, "192":22789, "193":22708, "197":22838}
CHAIN = "878b8f9bbdd03b642ff9745283126232fa83210e"
LOCKS = {"MODULE.bazel.lock":"8e79248692971fec2e3f1bf04b70110286eaf17cc3a64537361bdae4ac47fd71",
         "codex-rs/Cargo.lock":"73bf08bad9cbc84754a5b67d11fc85128ddb7161a859f33d3148cc4f85df82d0"}
LIB = "codex-rs/hepta-agentd/src/lib.rs"
SAVED = "a030fbd7eca57d8811893690300a385af9bc251a"
MAIN = {
    LIB: "5315c43fa5eb774ae2fce2f477e05a0ab2b62df3",
    "codex-rs/hepta-agentd/src/research_joint_portfolio.rs": "c17db24407659289285e2c3fc6e6def03346a70f",
    "codex-rs/hepta-agentd/src/research_joint_portfolio_tests.rs": "97c7af252e4f3263f31b93f0a501610c9d861f5c",
    "codex-rs/hepta-bellman-operator/src/joint_entropic.rs": "b738d45f89f134367ca98eafdfb2259ccb71d79e",
    "codex-rs/hepta-bellman-operator/src/joint_world_model.rs": "d7710dcc7906e9469cc41f3ebb2a24d0844c6185",
    "codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs": "714ac26c4c901a0d34abb8825ed564c818a81eae",
    "codex-rs/hepta-ndu/src/lib.rs": "ba324815c33cff7756b013353749a877dcceed1d",
    "codex-rs/hepta-ndu/src/modality_portfolio.rs": "d4f5089bbaa9592a4b952df86fe2c278543bac74",
    "codex-rs/hepta-ndu/src/modality_portfolio_protocol.rs": "b8c53cb4bd67b6f90dd0983431f5179bb58d5d05",
}
TESTS = "codex-rs/hepta-agentd/tests/"
SUPPORT = TESTS + "support/native_capture_driver_host.rs"
TARGETS = tuple("native_terminal_capture_" + s for s in ("driver", "durable_driver", "durable_history"))
CRATES = ("codex-hepta-ndu", "codex-hepta-bellman-operator", "codex-hepta-agentd")
BINS = (("codex-cli","codex"),("codex-hepta-ndu","ndu-modality-portfolio"))
INCLUDE = "docs/modules/"
COMMAND = ["just", "test", "--locked"] + [a for name in CRATES for a in ("-p",name)]
DRIVER = ["just", "test", "--locked", "-p",CRATES[-1]] + [a for name in TARGETS for a in ("--test",name)]


def need(c, message):
    if not c:
        raise ValueError(message)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def oid(kind, b):
    return hashlib.sha1(kind.encode() + b" " + str(len(b)).encode() + b"\0" + b).hexdigest()


def tree(children):
    entries = {}
    for name, (mode, blob) in children.items():
        key = name.encode()
        entries[key + (b"/" if mode == "40000" else b"")] = (
            mode.encode() + b" " + key + b"\0" + bytes.fromhex(blob))
    return oid("tree", b"".join(entries[k] for k in sorted(entries)))


def root(nodes, links=False):
    work = {d: dict(children) for d, children in nodes.items()}
    for d in sorted(work, key=lambda p: -len(Path(p).parts)):
        node = work[d]
        h = tree(node)
        if d == ".":
            return h
        name, parent = Path(d).name, work[str(Path(d).parent)]
        if links:
            need(parent.get(name) == (["40000",h] if node else None), "inconsistent directory link")
        if node:
            parent[name] = ["40000",h]
        else:
            parent.pop(name, None)
    raise ValueError("index does not contain a root")


def index(raw):
    nodes = defaultdict(dict)
    seen = {}
    need(raw.endswith(b"\0"), "invalid index output")
    for line in raw[:-1].split(b"\0"):
        head, name = line.split(b"\t", 1)
        mode, h, stage = head.decode().split()
        path = name.decode()
        p = Path(path)
        need(stage == "0" and mode in ("100644","100755","120000"), "unsupported or unresolved entry")
        need(path not in seen and p.as_posix()==path and not p.is_absolute() and ".." not in p.parts,
             "index paths")
        seen[path] = [mode, h]
        for parent in p.parents:
            nodes.setdefault(str(parent), {})
        nodes[str(p.parent)][p.name] = [mode,h]
    return root(nodes), seen


def git_index(repo):
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git","--no-optional-locks","-c","core.fsmonitor=false",
                          "ls-files","--stage","-z"], env=env, cwd=repo,
                          capture_output=True, check=True, timeout=120).stdout


def metadata(doc, repo, tag):
    packages = doc["packages"]
    workspace = {p["name"]:p for p in packages if p["id"] in doc["workspace_members"]}
    need(Path(doc["workspace_root"]).resolve() == (repo/"codex-rs").resolve(), "different workspace")
    for p in CRATES:
        need(p in workspace and any("lib" in t["kind"] for t in workspace[p]["targets"]), p)
    for p, binary in BINS:
        need(any("bin" in t["kind"] and t["name"] == binary for t in workspace[p]["targets"]),
             "missing bin " + binary)
    targets = {t["name"] for t in workspace[CRATES[-1]]["targets"] if "test" in t["kind"]}
    need(set(TARGETS) <= targets, "missing driver target")
    trnm = [p for p in packages if p["name"].startswith("trnm-")]
    if tag in JOINT:
        need(sorted(p["name"] for p in trnm) ==
             ["trnm-crypto-primitives", "trnm-protocol", "trnm-release-bundle"]
             and all((p["source"] or "").endswith("#"+CHAIN) for p in trnm), "joint graph")
    return {"packages":list(CRATES), "driver_targets":list(TARGETS), "bins":list(BINS),
            "chain_packages":len(trnm), "joint_revision_checked": CHAIN if tag in JOINT else None}


def inspect(repo, tag, full=False, meta=None, exe=None):
    need(os.name=="posix", "native capture requires Unix")
    raw = git_index(repo)
    tree_id, seen = index(raw)
    need(tree_id == REF[tag][1], "wrong index tree " + tree_id)
    expected = dict(MAIN)
    if tag in JOINT:
        expected[LIB] = SAVED
    need(len(seen)==TRACKED[tag], "wrong tracked file count")
    for name,h in expected.items():
        need(seen.get(name)==["100644",h], "wrong C1 path " + name)
    files = set(expected) | set(LOCKS) | {"AGENTS.md","justfile","scripts/run-nextest.py",
        "codex-rs/cli/Cargo.toml", "codex-rs/hepta-agentd/Cargo.toml", "codex-rs/rust-toolchain.toml",
        "codex-rs/hepta-ndu/Cargo.toml", "codex-rs/hepta-bellman-operator/Cargo.toml",
        "codex-rs/Cargo.toml", "codex-rs/.config/nextest.toml", SUPPORT}
    files.update(TESTS+x+".rs" for x in TARGETS)
    docs = {k for k in seen if k.startswith(INCLUDE)}
    need(len(docs)==114 and files <= seen.keys(), "missing prerequisites in index")
    entries = {}
    for p in sorted(set(seen) if full else files|docs):
        f = repo / p
        if f.is_symlink():
            mode, b = "120000", os.fsencode(os.readlink(f))
        else:
            need(f.is_file(), "tracked path not materialized")
            mode, b = ("100755" if f.stat().st_mode&0o111 else "100644"), f.read_bytes()
        need([mode,oid("blob",b)]==seen[p], "mode or tracked bytes differ")
        if p in files:
            entries[p] = {"blob":seen[p][1], "sha256":sha(b), "bytes":len(b)}
    if tag in JOINT:
        need(all(entries[k]["sha256"]==v for k,v in LOCKS.items()), "wrong joint lock")
    support = (repo/SUPPORT).read_text()
    helper = {k: [i for i, s in enumerate(support.splitlines(),1) if k in s]
              for k in ("HEPTA_COGNITIVE_TEST_CODEX_EXE", 'cargo_bin("codex")', "codex_self_exe")}
    info = {"tag":tag, "tree":tree_id,"reference_commit":REF[tag][0],"tracked":len(seen),
            "all_tracked_verified":full, "docs_modules_verified":len(docs),
            "index_sha256":sha(raw), "selected_files":entries, "helper_line_hits":helper,
            "c1_exact":sum(seen[k][1]==h for k,h in MAIN.items()), "executed_tests":0}
    if meta is not None:
        info["metadata"] = metadata(meta, repo, tag)
    if exe is not None:
        need(exe.is_absolute() and exe.name=="codex" and exe.is_file() and os.access(exe,os.X_OK),
             "require an absolute executable codex")
        info["codex"] = {"bytes":exe.stat().st_size,"sha256":sha(exe.read_bytes())}
    need(raw==git_index(repo), "tracked index changed during observation")
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", choices=sorted(REF))
    parser.add_argument("repo", type=Path)
    parser.add_argument("--all-tracked", action="store_true")
    parser.add_argument("--metadata-stdin", action="store_true")
    parser.add_argument("--codex", type=Path)
    args = parser.parse_args()
    meta = json.load(sys.stdin) if args.metadata_stdin else None
    print(json.dumps(inspect(args.repo.resolve(), args.tag, args.all_tracked, meta, args.codex),
                     sort_keys=True, indent=1))
