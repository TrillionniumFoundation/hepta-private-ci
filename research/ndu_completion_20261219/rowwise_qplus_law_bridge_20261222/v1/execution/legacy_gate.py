"""Fixed byte and input provenance gates; standard library only."""
import hashlib
import json
import os
from pathlib import Path
import sys

CPU_SITE = "/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages/"
RUNTIME_NLINK = {CPU_SITE + "numpy-2.3.5.dist-info/METADATA": 10,
                 CPU_SITE + "torch/lib/libc10.so": 3}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path, expected_nlink=1):
    before = path.stat()
    need(path.is_file() and not path.is_symlink() and before.st_nlink == expected_nlink,
         "ordinary file with declared link count: " + str(path))
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    after = path.stat()
    need((before.st_dev, before.st_ino, before.st_nlink, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
         == (after.st_dev, after.st_ino, after.st_nlink, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         "file changed while reading")
    return dict(bytes=after.st_size, sha256=digest.hexdigest())


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def inventory(root):
    result = {}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink() and (path.is_file() or path.is_dir()), "ordinary closed tree")
        if path.is_file():
            result[str(path.relative_to(root))] = identity(path)
    return result


def runtime_check(runtime):
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
         and sys.flags.dont_write_bytecode == 1, "isolated assertions and no bytecode")
    need(sys.version == runtime["python_version"] and sys.executable == runtime["executable"],
         "retained CPU interpreter")
    for row in runtime["link_chain"]:
        need(os.readlink(row["path"]) == row["target"], "interpreter link")
    rows = [runtime["python_binary"], runtime["venv_config"]]
    if "libpython" in runtime:
        rows.append(runtime["libpython"])
    rows += [row for package in runtime["packages"].values() for row in package["files"]]
    actual = {}
    for row in rows:
        for link in row.get("links", []):
            need(os.readlink(link["path"]) == link["target"], "runtime library link")
        need(str(Path(row["path"]).resolve(strict=True)) == row["resolved"], "runtime resolution")
        actual[row["path"]] = identity(Path(row["resolved"]), RUNTIME_NLINK.get(row["resolved"], 1))
        need(actual[row["path"]] == {k: row[k] for k in ("bytes", "sha256")}, "runtime bytes")
    return actual


def snapshot(root, freeze_sha256, publication, receipt_path, receipt_sha256):
    need(root == root.resolve(strict=True), "canonical frozen root")
    freeze_id = identity(root / "SOURCE_FREEZE.json")
    need(freeze_id["sha256"] == freeze_sha256, "source freeze bytes")
    frozen = json.loads((root / "SOURCE_FREEZE.json").read_text())
    need(frozen["schema"] == "hepta.state-flag-grid.freeze.v1", "source freeze schema")
    expected = frozen["files"]
    need(all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in expected), "local members")
    actual = inventory(root)
    need(actual == expected | {"SOURCE_FREEZE.json": freeze_id}, "complete fixed source/input tree")
    originals = {name: identity(Path(row["path"])) for name, row in frozen["originals"].items()}
    need(all(originals[n] == expected[n] for n in originals), "unchanged original inputs")
    old_manifest = json.loads((root / "evidence/OLD_SCIENCE_MANIFEST.json").read_text())
    for seed in (7103, 8207, 9301):
        for name in ("actor.npz", "generator.npz", "STEP600.npz"):
            need(old_manifest[str(seed) + "/" + name] == expected[f"inputs/{seed}/{name}"],
                 "original selected output manifest")
        old = json.loads((root / f"evidence/{seed}_RESULT.json").read_text())
        need(old["completed"] is True and old["seed"] == seed and old["updates"] == 600
             and old["final_checkpoint"]["step"] == 600
             and old["final_checkpoint"]["checkpoint"] == expected[f"inputs/{seed}/STEP600.npz"],
             "original complete STEP600 fit")
    terminal_raw = json.loads((root / "evidence/OLD_TOOL_TERMINAL.private.json").read_text())
    terminal = terminal_raw.get("structuredContent") or json.loads(terminal_raw["content"][0]["text"])
    need(terminal["job_id"] == "1a2a177e79f-d253-10685" and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["timed_out"] is False
         and all(terminal[k] for k in ("output_complete", "output_durable", "terminal_publication_confirmed")),
         "original actual training exit")
    runtime = runtime_check(json.loads((root / "execution/RUNTIME.json").read_text()))
    need(identity(receipt_path)["sha256"] == receipt_sha256, "publication receipt bytes")
    receipt = json.loads(receipt_path.read_text())
    published = {n: row for n, row in actual.items() if not n.startswith(("inputs/", "evidence/"))}
    need(receipt["schema"] == "hepta.state-flag-grid.publication.v1"
         and receipt["publication"] == publication and receipt["files"] == published
         and receipt["readback_all_equal"] is True
         and receipt["actual_ls_remote"] == dict(exit_code=0, observed_commit=publication),
         "actual publication and source readback")
    return dict(files=actual, originals=originals, runtime=runtime,
                publication=publication, publication_receipt=identity(receipt_path))
