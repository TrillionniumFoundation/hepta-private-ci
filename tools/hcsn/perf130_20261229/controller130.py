"""One explicit operator launch per slot, using only the original relay transport."""
import json
from pathlib import Path
import re
import sys

from history import HERE, MODE, check
from prepare130 import sha, verify_installation, write

ORDER = [(6, 0), (6, 1), *((8, x) for x in MODE)]


def sequence(root, pin, package):
    """Refuse to resume an interrupted launch or replace a started batch."""
    files = sorted(root.glob("*.intent"))
    results = []
    attempt = 0
    previous_total = set()
    for number, name in enumerate(files):
        slot = len(results)
        check(slot < len(ORDER), "extra trial")
        intent = json.loads(name.read_bytes())
        code = f"{number:04d}"
        label = f"Pair{slot:02d}Try{attempt:02d}"
        ix, v = ORDER[slot]
        check(name.stem == code and intent == dict(pin=pin, label=label, ix=ix,
                                                  package=package, variant=v), "journal order")
        result = root / (code + ".result")
        row = json.loads(result.read_bytes())
        check(all(row[k] == val for k, val in intent.items()), "result identity")
        previous_total.add(result)
        if row.get("complete") is True:
            results.append(row)
            attempt = 0
        else:
            check("startup_ns" not in row and len(row["status"]) < 2 and row["marks"] == []
                  and "failure" in row and "streams" in row
                  and any(q[0] == 255 for q in row["streams"].values()),
                  "keep failed result, no replacement")
            attempt += 1
    check(set(root.glob("*.result")) == previous_total, "orphan results")
    return results, len(files), attempt


def launch(journal, pin, package, routes):
    from relay130 import run
    check(re.fullmatch("[A-Za-z0-9]{3,48}", package), "package")
    record = verify_installation("controller", None, pin)
    check(journal.is_dir() and journal.resolve() != HERE, "journal must be separate")
    rows, number, attempt = sequence(journal, pin, package)
    slot = len(rows)
    check(slot < len(ORDER), "sequence complete")
    ix, v = ORDER[slot]
    label = f"Pair{slot:02d}Try{attempt:02d}"
    intent = dict(pin=pin, label=label, ix=ix, package=package, variant=v)
    write(journal / f"{number:04d}.intent", intent)
    result = run(dict(intent, routes=routes, program=record["program"], images=True))
    write(journal / f"{number:04d}.result", result)
    print(json.dumps({"slot": slot, "label": label, "complete": result["complete"],
                      "elapsed_ns": result.get("elapsed_ns"), "result_sha256":
                      sha(journal / f"{number:04d}.result")}))
    check(result["complete"], "result preserved")


if __name__ == "__main__":
    check(len(sys.argv) == 5 and sys.argv[1] == "launch-one", "explicit operator invocation only")
    launch(Path(sys.argv[2]), sys.argv[3], sys.argv[4], json.load(sys.stdin))
