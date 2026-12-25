# Objective and Makepad historical evidence — 2026-10-23

These five complete historical packages are available at the immutable original commits below. The companion [JSON inventory](2026-10-23-objective-makepad-history.json) records all 76 original paths, modes, Git blobs, byte counts and SHA-256 values.

The current checkout carries this navigation and inventory. The complete original files are preserved through normal integration of their original Git ancestry. Two archives are larger than the unchanged 512,000-byte current blob limit; no new allowlist exception is introduced. All five packages are treated as complete historical units, so a small README or script is not presented beside a missing relative archive.

## Original complete packages

| Package | Original evidence commit | Files | Bytes | Historical scope |
| --- | --- | ---: | ---: | --- |
| [Agentd active objective bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/45f1e7d471c9e0720ce2c149da92629f785a01a4/results/integration/2026-10-23-agentd-active-objective-bridge) | [45f1e7d471c9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/45f1e7d471c9e0720ce2c149da92629f785a01a4) | 3 | 10160 | Original helper visibility and two three-argument bridge call sites; the retained record explicitly reports source/format review and no Agentd package execution. |
| [Objective owner CI proposal](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a3ffeb70afaa56c4390551f740073b68ec539e3/results/integration/2026-10-23-objective-owner-ci) | [5a3ffeb70afa](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5a3ffeb70afaa56c4390551f740073b68ec539e3) | 10 | 94295 | Original fixed compiler/package workflow, syntax records and validator source. Its original receipt does not claim that the proposed GitHub workflow or owning packages ran. |
| [Objective sender checked and acknowledged stages](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cc5cb3ab71c48d387fcdd660ef0e42e9319d9b18/results/integration/2026-10-23-objective-sender-final) | [cc5cb3ab71c4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cc5cb3ab71c48d387fcdd660ef0e42e9319d9b18) | 46 | 697112 | Original successive memory-package overlays, runners, logs and receipts. Stage-specific results remain separate; they are not additive and do not qualify the present checkout. |
| [Original current-checkpoint evidence](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aaf5fd45385842e877feb8933e3074de5b70de8b/results/integration/2026-10-23-original-current-checkpoint) | [aaf5fd453858](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/aaf5fd45385842e877feb8933e3074de5b70de8b) | 7 | 1195697 | Original checkpoint source snapshots, successful and stopped memory-package runs, SQLite fixture correction, scoped quality records and explicit Agentd/production-backend limitations. |
| [Original Makepad composition and context follow-up](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/299ae385c8991f5de50fa6f94d8d406278c50b37/results/integration/2026-10-23-original-makepad-composition) | [299ae385c899](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/299ae385c8991f5de50fa6f94d8d406278c50b37) | 10 | 3112046 | Original presentation-only source stages, notices, static/Python checks, historical image fixtures and runner-context repair. The records do not claim native rendering, Rust package tests or physical UI qualification. |

The commits in this table are evidence-publication snapshots. A source commit named inside an original manifest identifies that historical experiment's source input and may differ from the evidence-publication commit. The JSON inventory preserves both identities.

## Verification and execution boundary

The retained archive manifests account for 308 checkpoint members, 352 composition members and 10 runner-context follow-up members: 670 members in total. Their complete membership, byte counts, SHA-256 values and Git blob identities were checked against the original archives. The original README files, failed attempts, warnings, skipped-test reports, source stages and receipts remain unchanged.

These are historical records. Their test counts and qualification claims apply only to their original pinned sources, commands and environments. They do not establish current-workspace, Agentd, native-renderer or device qualification. Stages must not be added together as though they were independent tests. The original scripts may contain absolute paths, cache-management operations and historical input dependencies; read them as records rather than running them in the current checkout.

## Recover all original package files

Use a repository containing the five original commits, and choose a new directory outside the checkout. This command reads Git objects, verifies the complete package trees and restores the original paths and modes. It does not execute any retained program. A missing original object is an error and is not replaced with a current file.

```sh
python3 - results/integration/2026-10-23-objective-makepad-history.json ../hepta-historical-review-20261023 <<'PY'
import hashlib, json, pathlib, subprocess, sys

def require(ok, message):
    if not ok:
        raise ValueError(message)

def git(*args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "--literal-pathspecs", *args]
    )

index = json.loads(pathlib.Path(sys.argv[1]).read_bytes())
destination = pathlib.Path(sys.argv[2])
require(not destination.exists(), "Use a new empty review directory")
files = index["files"]
require(len(files) == 76 and len({r["path"] for r in files}) == 76,
        "Unexpected index membership")
ready = []
for package in index["packages"]:
    commit = package["original_commit"]
    require(git("rev-parse", commit + "^{tree}").decode().strip()
            == package["original_tree"], "Original tree mismatch")
    expected = {r["path"]: (r["mode"], r["git_blob"])
                for r in files if r["package"] == package["id"]}
    actual = {}
    for entry in git("ls-tree", "-r", "-z", commit, "--",
                     package["path"]).split(b"\0"):
        if entry:
            header, raw_path = entry.split(b"\t", 1)
            mode, kind, blob = header.decode().split()
            require(kind == "blob", "Unexpected non-file object")
            actual[raw_path.decode()] = (mode, blob)
    require(actual == expected, "Whole package inventory mismatch")
for row in files:
    path = pathlib.PurePosixPath(row["path"])
    require(not path.is_absolute() and ".." not in path.parts,
            "Unsafe output path")
    require(row["mode"] in ("100644", "100755"), "Unsupported file mode")
    raw = git("cat-file", "blob", row["git_blob"])
    require(len(raw) == row["bytes"] and
            hashlib.sha256(raw).hexdigest() == row["sha256"],
            "Original content mismatch: " + row["path"])
    ready.append((path, row["mode"], raw))
destination.mkdir()
for path, mode, raw in ready:
    target = destination.joinpath(*path.parts)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(raw)
    target.chmod(int(mode[-3:], 8))
print("Recovered 76 exact original files; no original program was executed.")
PY
```

## Inspect a retained archive

The recovered original directories include their matching manifest.json and raw-evidence.tar.gz files. This example validates every checkpoint archive member before writing into another new directory. Apply the same command to either composition archive and its adjacent manifest. It rejects links and special files and does not execute extracted scripts.

```sh
python3 - ../hepta-historical-review-20261023/results/integration/2026-10-23-original-current-checkpoint/raw-evidence.tar.gz ../hepta-checkpoint-archive-review <<'PY'
import hashlib, json, pathlib, sys, tarfile

def require(ok, message):
    if not ok:
        raise ValueError(message)

archive = pathlib.Path(sys.argv[1])
destination = pathlib.Path(sys.argv[2])
require(not destination.exists(), "Use a new empty extraction directory")
manifest = json.loads(archive.with_name("manifest.json").read_bytes())
raw = archive.read_bytes()
require(len(raw) == manifest["archive"]["bytes"] and
        hashlib.sha256(raw).hexdigest() == manifest["archive"]["sha256"],
        "Archive checksum mismatch")
expected = {row["path"]: row for row in manifest["members"]}
ready = []
with tarfile.open(archive, "r:gz") as source:
    members = source.getmembers()
    require(all(m.isfile() or m.isdir() for m in members),
            "Archive contains a link or special file")
    require(all(not pathlib.PurePosixPath(m.name).is_absolute()
                and ".." not in pathlib.PurePosixPath(m.name).parts
                for m in members), "Unsafe archive path")
    regular = [m for m in members if m.isfile()]
    require(len(regular) == len(expected) == manifest["archive"]["members"]
            and {m.name for m in regular} == set(expected),
            "Archive membership mismatch")
    for member in regular:
        content = source.extractfile(member).read()
        row = expected[member.name]
        blob = hashlib.sha1(b"blob " + str(len(content)).encode()
                            + b"\0" + content).hexdigest()
        require(len(content) == row["bytes"]
                and hashlib.sha256(content).hexdigest() == row["sha256"]
                and blob == row["git_blob"], "Member checksum mismatch")
        ready.append((member.name, member.mode, content))
destination.mkdir()
for name, mode, content in ready:
    target = destination.joinpath(*pathlib.PurePosixPath(name).parts)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(content)
    target.chmod(mode & 0o777)
print("Recovered exact historical archive members; no program was executed.")
PY
```

## Archive identities

| Original path | Bytes | Members | SHA-256 |
| --- | ---: | ---: | --- |
| results/integration/2026-10-23-original-current-checkpoint/raw-evidence.tar.gz | 1082921 | 308 | 964fa04e5ed647c66f1ccb74c209bab171adfd5ee3d809d6ea84733fe898fecf |
| results/integration/2026-10-23-original-makepad-composition/raw-evidence.tar.gz | 2973624 | 352 | 76c57ce7ad39ea1badda33caa8ffc347ee565183dec35ee0ba271403abf7a515 |
| results/integration/2026-10-23-original-makepad-composition/runner-context-followup/raw-evidence.tar.gz | 20976 | 10 | e74c4aa0377287125d534efb59da7066e9750774994f2296ced5f28ee73fda01 |

All original outer-file identities and immutable links are in the companion JSON. Normal history integration must retain all five original commits before these packages are considered integrated; adding this index by itself does not satisfy that condition.
