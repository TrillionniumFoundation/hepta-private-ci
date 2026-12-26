"""Verify the fixed cold-start evidence snapshot. Run all legacy writers only in a copy."""

from pathlib import Path
from hashlib import sha256
import argparse, json, os, shutil, subprocess, sys, tempfile

HERE = Path(__file__).resolve().parent
ACTIVE = "675fa9e0ebf4308df932141aecafae2daf03380d79aaef7104081e04c2fbc6ae"
PARENT = "b983626a121056d980e19399388c33d64931293e0fb783ff35a64d86df3b51d8"
WRITERS = set(
    "expert_summary latent_summary quote_summary second_summary selective_summary shd_summary book_results byte_results long_results".split()
)
OPTION = """import json
import option_net as net, option_results as stats
from pathlib import Path
def read(file):
    return json.loads(Path(file+".json").read_bytes())
assert net.check()==read("option_table")
d=read("option_cpu")
r=read("option_results")
stats.prefix_hashes(d,r.pop("resumed"))
assert stats.summary(d)==r
print(json.dumps(r,allow_nan=False))
"""


def check_manifest(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(str(path))
    names = []
    for line in path.read_text().splitlines():
        h, name = line.split("  ", 1)
        p = path.parent / name
        if (
            name != p.name
            or name in names
            or p.is_symlink()
            or sha256(p.read_bytes()).hexdigest() != h
        ):
            raise ValueError(name)
        names.append(name)
    return names


def invoke(args, folder, compatible=False, expect_error=None):
    env = dict(
        os.environ,
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=str(folder.parent) + os.pathsep + os.getenv("PYTHONPATH", ""),
    )
    env.pop("PYTHONOPTIMIZE", None)
    if compatible:
        env["MKL_CBWR"] = "COMPATIBLE"
    p = subprocess.run(
        [sys.executable, *args], cwd=folder, env=env, capture_output=True
    )
    if expect_error is not None:
        if p.returncode == 0 or expect_error not in p.stderr.decode(errors="replace"):
            raise RuntimeError(
                "negative fixture returned an unexpected result", args, p.stderr[-900:]
            )
    elif p.returncode:
        raise RuntimeError(args, p.stderr[-1400:])
    return p.stdout


def replay(folder, scripts):
    for script in scripts:
        name = script[:-3]
        dest = folder / (name + ".json")
        expect = dest.read_bytes()
        if name == "option_results":
            result = json.loads(invoke(["-c", OPTION], folder, True))
            original = json.loads(expect)
            original.pop("resumed")
            if result != original:
                raise ValueError(name)
        else:
            written = name in WRITERS
            if written:
                dest.unlink()
            result = invoke([script], folder)
            if written:
                result = dest.read_bytes()
            if expect != result:
                raise ValueError(name)
        print("ok", name, flush=True)


def negatives(folder):
    p = folder / "ce_431_pca_reachable.json"
    raw = p.read_bytes()
    for part, reason in [
        ("source", "ValueError: ce_head.py"),
        ("packed", "ValueError: entry"),
        ("count", "AssertionError"),
        ("status", "AssertionError"),
    ]:
        d = json.loads(raw)
        r = d["results"]["accelerated"]
        if part == "source":
            d["fixed"]["sources"]["ce_head.py"] = "0" * 64
        if part == "packed":
            r["test"]["prediction"]["sha256"] = "0" * 64
        if part == "count":
            r["test"]["hits"] += 1
        if part == "status":
            r["trace"]["converged"] = False
        p.write_text(json.dumps(d))
        invoke(["ce_results.py"], folder, expect_error=reason)
    p.write_bytes(raw)
    print("rejected 4 altered copies", flush=True)


def main():
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--negative", action="store_true")
    args = parser.parse_args()
    current = check_manifest(HERE / "evidence_cold.sha256", ACTIVE)
    parent = check_manifest(HERE.parent / "MANIFEST.sha256", PARENT)
    scripts = sorted(n for n in current if n.endswith(("_summary.py", "_results.py")))
    if len(scripts) != 36:
        raise ValueError("script set")
    for name in current:
        path = HERE / name
        if name.endswith(".py"):
            compile(path.read_bytes(), name, "exec")
        if name.endswith(".json"):
            json.loads(path.read_bytes())
    print(
        "frozen files",
        len(current),
        "parent",
        len(parent),
        "replay programs",
        len(scripts),
        flush=True,
    )
    if args.replay or args.negative:
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "active"
            folder.mkdir()
            for src, out, names in [
                (HERE.parent, folder.parent, parent),
                (HERE, folder, current),
            ]:
                for name in names:
                    shutil.copyfile(src / name, out / name)
            if args.replay:
                replay(folder, scripts)
            if args.negative:
                negatives(folder)


if __name__ == "__main__":
    main()
