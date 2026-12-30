"""Rebuild the pinned Java sources in a temporary sibling and report only counts."""
import hashlib
import json
import pathlib
import subprocess
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
OTHER = HERE.parent / "pixel_cell"
FILES = [OTHER / f"{name}.java" for name in ("Eye", "Lab", "Lens", "Screen")]
FILES += [HERE / name for name in ("PROTOCOL_ZH.md", "CASES_ZH.md", "Audit.java", "run.py")]
JAVA = ["java", "-Djava.awt.headless=true", "-Xmx192m"]
ARMS = "FULL NO_EDIT DIRECT LAST MAJORITY ATTENTION SCRIPT".split()
LAB = ("n good wrong stores taps clears undo edits seen empty done reset "
       "falseDone sameTaps sameAll").split()
WORLD = ("n good done falseDone stop limit wrong wrongLegal wrongObject stores undo "
         "missedUndo stateChanged recordsChanged draftChanged historyLost doneChanged "
         "doneNoStore taps edits seen reset sameActions sameActionsEdits "
         "saveAttempts clearCalls sameAll").split()
LIFECYCLE = ("n cleanDoneAndReverse reusedDone freshStarts probe pendingReverse "
             "editAfterReverse freshStops counterPersists").split()


def hashes():
    return {p.relative_to(HERE.parent).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in FILES}


def parse(raw):
    result = {"schema": {"world": WORLD, "lab": LAB, "lifecycle": LIFECYCLE,
                         "geometry": ["digit_ones", "min_hamming", "hamming_0_1"],
                         "matched_lab": ["pairs", "equal_frames", "equal_taps",
                                         "both_done_opposite_truth", "pixel_comparisons"],
                         "witness": ["step", "next", "draft|flag|saved0|saved1",
                                     "active_slot", "stores", "undo", "edits"]},
              "lab": {}, "world": {}, "check": {}, "witness": {}}
    for line in raw.splitlines():
        group, key, arm, *data = line.split("\t")
        if group == "witness":
            data = [val if i == 2 else int(val) for i, val in enumerate(data)]
            result[group].setdefault(key + "_" + arm, []).append(data)
            continue
        target = result[group].setdefault(key, {})
        assert arm in ARMS and arm not in target
        target[arm] = list(map(int, data))
    assert len(result["world"]) == 61 and len(result["lab"]) == 10
    for group, schema in (("world", WORLD), ("lab", LAB)):
        for key, rows in result[group].items():
            assert set(rows) == set(ARMS)
            for arm, row in rows.items():
                assert len(row) == len(schema)
                d = dict(zip(schema, row))
                assert d["n"] == rows["FULL"][0] == d["reset"]
                assert d["done"] == d["good"] + d["falseDone"]
                if group == "lab":
                    assert d["n"] == 64
                else:
                    assert d["n"] == 8 * {"duplicate": 66, "transpose": 66,
                                          "echoTrain": 45, "echoAlways": 45, "alias": 45,
                                          "eraseCenter": result["check"]["geometry"]["FULL"][0],
                                          "eraseBlock": result["check"]["geometry"]["FULL"][0],
                                          "rotate": 11}.get(key, 1)
                    assert d["done"] + d["stop"] + d["limit"] == d["n"]
    return result


def main():
    lock = json.loads((HERE / "FROZEN.json").read_text(encoding="utf-8"))
    if hashes() != lock:
        raise RuntimeError("Files differ from frozen sources")
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        subprocess.run(JAVA + ["-m", "jdk.compiler/com.sun.tools.javac.Main", "-source", "8",
                               "-target", "8", "-Xlint:all,-options", "-proc:none",
                               "-classpath", temp, "-d", temp, *map(str, FILES[:3]),
                               str(HERE / "Audit.java")], cwd=HERE, check=True)
        run = subprocess.run(JAVA + ["-cp", temp, "lab.hepta.eye.Audit"],
                             cwd=HERE, check=True, text=True, stdout=subprocess.PIPE)
        result = parse(run.stdout)
    assert lock == hashes()
    result["lock_sha256"] = hashlib.sha256((HERE / "FROZEN.json").read_bytes()).hexdigest()
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
