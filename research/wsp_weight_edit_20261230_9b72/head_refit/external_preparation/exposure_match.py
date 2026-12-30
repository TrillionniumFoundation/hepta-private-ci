"""Bounded literal identity scan of accessible historical metadata."""
from pathlib import Path
import stat
import subprocess
import time

from preparation_io import encode, publish, require, sha
from selection import CONTENT_KEYS

GLOBS = ["*.json", "*.jsonl", "*.ndjson", "*.md", "*.txt", "*.csv", "*.tsv", "*.yaml", "*.yml", "*.toml", "*.py", "*.sh", "*.rs", "*.hia"]
EXCLUDED = [".git", ".venv", "venv", "node_modules", "target", "__pycache__", "site-packages", ".mypy_cache", ".pytest_cache", ".cache/pip"]


def scan(records, own_root, output):
    started = time.monotonic()
    fields = ("id", *CONTENT_KEYS, "length_plus_prefix_sha256")
    needles = {r["id"]: tuple(r[k].encode("ascii") for k in fields) for r in records}
    patterns = sorted(set(x for values in needles.values() for x in values))
    pattern_path = output / "IDENTITY_QUERY_PATTERNS.private.txt"
    pattern_pin = publish(pattern_path, b"\n".join(patterns) + b"\n")
    argv = ["rg", "--hidden", "--no-ignore", "-l", "-F", "-f", str(pattern_path)]
    for glob in GLOBS:
        argv.extend(["-g", glob])
    for name in EXCLUDED:
        argv.extend(["-g", "!**/" + name + "/**"])
    argv.append("/workspace/scratch")
    result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    require(result.returncode in (0, 1) and not result.stderr and len(result.stdout) <= 262144,
            "complete bounded historical identity scan")
    paths = sorted(set(result.stdout.decode("utf-8").splitlines()))
    require(len(paths) <= 512, "bounded historical match files")
    matches, hits = set(), []
    for name in paths:
        path = Path(name)
        if path.is_relative_to(own_root):
            continue
        before = path.lstat()
        require(path.is_absolute() and path.resolve() == path and path.is_relative_to("/workspace/scratch")
                and stat.S_ISREG(before.st_mode) and before.st_size <= 67108864, "bounded real historical file")
        raw = path.read_bytes()
        after = path.stat()
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "stable historical source")
        ids = sorted(id for id, values in needles.items() if any(value in raw for value in values))
        require(ids, "every rg hit independently matched")
        matches.update(ids)
        hits.append({"path": str(path), "bytes": len(raw), "sha256": sha(raw), "matching_ids": ids,
                     "adjudication": "conservative_known_or_unresolved_exclusion"})
    report = {"schema": "hepta.speech-stage-e.candidate-exposure-query.v1", "status": "COMPLETE_ACCESSIBLE_SCOPE",
        "argv": argv, "exit_code": result.returncode, "pattern_file": pattern_pin, "candidate_count": len(records),
        "matches": hits, "excluded_ids": sorted(matches), "wall_seconds": time.monotonic() - started,
        "global_historical_nonexposure_proven": False,
        "uncovered": ["remote/cloud history", "unindexed or binary archives", "deleted inputs", "excluded dependency/build directories"]}
    pin = publish(output / "CANDIDATE_EXPOSURE_QUERY.private.json", encode(report))
    return matches, pin
