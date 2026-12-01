"""Exercise exact successor bytes against the independently checked-out predecessor."""
import argparse
import json
import os
from pathlib import Path
import tempfile

from file_update_oracle import chrono_four_edge_source_history as c


def require(value, message):
    if not value:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--predecessor", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    repo, predecessor = args.repo.resolve(strict=True), args.predecessor.resolve(strict=True)
    h, _ = c.history()
    actual = {p: (repo / p).read_bytes() for p in h["current"]}
    old = {p: (predecessor / p).read_bytes() for p in h["old"]}
    proof = c.capture(repo)
    require(proof["restored"] == old, "actual immutable predecessor differs")
    controls = ["physical-exact-inverse"]

    def rejected(fn, name, expected):
        try:
            fn()
        except (RuntimeError, FileNotFoundError) as exc:
            require(expected in str(exc), f"{name}: unexpected rejection {exc}")
            controls.append(name)
        else:
            raise RuntimeError("accepted invalid input: " + name)

    for path in actual:
        drift = dict(actual)
        drift[path] += b"\n"
        rejected(lambda: c.project(drift, h), "byte-drift-" + path, "unreviewed or mixed")
        if actual[path] != old[path]:
            mixed = dict(actual)
            mixed[path] = old[path]
            rejected(lambda: c.project(mixed, h), "mixed-" + path, "unreviewed or mixed")
        with tempfile.TemporaryDirectory(prefix="chrono-four-edge-") as tmp:
            root = Path(tmp)
            for p, data in actual.items():
                target = root / p
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            initial = c.capture(root)
            replacement = root / "replacement"
            replacement.write_bytes(actual[path])
            os.replace(replacement, root / path)
            rejected(lambda: c.verify(initial), "terminal-inode-" + path, "captured Chrono four-edge source identity changed")
            target = root / path
            target.unlink()
            rejected(lambda: c.capture(root), "missing-" + path, "No such file")
            target.symlink_to(repo / path)
            rejected(lambda: c.capture(root), "symlink-" + path, "physical regular")
    c.verify(proof)
    require(len(actual) == 12 and len(controls) == 59, "control inventory changed")
    with args.report.open("x") as handle:
        json.dump({"passed": True, "tests": len(controls), "controls": controls,
                   "proof": proof["report"]}, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"passed": True, "tests": len(controls)}))


if __name__ == "__main__":
    main()
