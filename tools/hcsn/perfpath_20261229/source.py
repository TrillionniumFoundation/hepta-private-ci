"""Recreate the self-contained offline restore script from a complete historical clone."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import subprocess
import sys

from assemble import BASE, TARGET, assemble, check, git
HERE = Path(__file__).resolve().parent
BEFORE = "c85ff8b89a7111f5deb37e0c42434ab78dac2026"
AFTER = "f564ad396e3142fa306b6a40305c6c24b33f539d"
# Include a few public files even when the old and new versions are identical.
SPARES = """hepta-bellman-operator/NATIVE_MAPPING.md
hepta-bellman-operator/src/dataset_bound.rs
hepta-bellman-operator/src/dataset_bound_tests.rs
hepta-bellman-operator/src/joint_action_table.rs
hepta-bellman-operator/src/joint_action_table_tests.rs
hepta-bellman-operator/src/joint_entropic.rs
hepta-bellman-operator/src/joint_entropic_tests.rs
hepta-bellman-operator/src/joint_world_model.rs
hepta-bellman-operator/src/joint_world_model_tests.rs
hepta-plasticity/src/parameter_mutation_policy_v1.rs""".splitlines()


def recreate(repository, destination, prior):
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_ALLOW_PROTOCOL="file", GIT_ATTR_NOSYSTEM="1", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL="/dev/null")
    def repo(*args):
        return subprocess.check_output(["git", "-C", repository, *args], env=env)
    def index(commit, subtree, table):
        check(repo("rev-parse", commit + ":codex-rs").decode().strip() == subtree)
        rows = {}
        for line in repo("ls-tree", "-rz", "--full-tree", subtree).decode().rstrip("\0").split("\0"):
            head, name = line.split("\t", 1)
            mode, kind, h = head.split()
            check(kind == "blob" and "\n" not in name and "\t" not in name)
            rows[name] = (mode, h)
        table.write_text("".join(f"{p}\t{m}\t{h}\t0\n" for p,(m,h) in rows.items()))
        return rows
    with TemporaryDirectory() as dirname:
        work = Path(dirname)
        old = index(BEFORE, BASE, work/"old.tsv")
        new = index(AFTER, TARGET, work/"tree.tsv")
        blobs = work/"blob"
        blobs.mkdir()
        for path, pair in new.items():
            if pair != old.get(path) or path in SPARES:
                value = repo("cat-file", "blob", pair[1])
                check(git("blob", value) == pair[1])
                (blobs/pair[1]).write_bytes(value)
        for path in ("justfile", ".cargo/config.toml", "scripts/just-shell.py",
                     "scripts/run-nextest.py"):
            file = work/path
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(repo("cat-file", "blob", AFTER + ":" + path))
        historical = work/"public"
        pins = json.loads((prior/"perf130_20261229/pins.json").read_bytes())
        check(pins["commit"] == AFTER)
        for path, expected in pins["sha256"].items():
            raw = repo("cat-file", "blob", AFTER + ":" + path)
            check(hashlib.sha256(raw).hexdigest() == expected)
            (historical/path).parent.mkdir(parents=True, exist_ok=True)
            (historical/path).write_bytes(raw)
        overlay = prior/"perfnext_20261229/overlay.py"
        subprocess.run([sys.executable, "-BS", overlay, historical, work/"staged",
                        prior/"perf130_20261229"], env=env, check=True, stdout=subprocess.DEVNULL)
        return assemble(work, work/"staged", destination)


if __name__ == "__main__":
    print(json.dumps(recreate(Path(sys.argv[1]), Path(sys.argv[2]),
                              Path(sys.argv[3]) if len(sys.argv)>3 else HERE.parent),
                     indent=2, sort_keys=True))
