"""Replay frozen HRS1 data from a random-access callback. No training or source tree."""
from hashlib import sha256
from pathlib import Path
import json
import runpy
import sys

HERE = Path(__file__).resolve().parent
Reader = runpy.run_path(str(HERE / "reader408.py"))["Reader"]


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return sha256(data).hexdigest()


def args(pins):
    return tuple(pins[k] for k in ("size", "expected_sha256", "pin", "frame_sha256"))


def evidence(view, pins):
    row_bytes = view.frame[285:-32]
    check(tuple(map(len, (view.frame, view.hidden, view.visible))) == (6973, 4096, 2048),
          "lengths")
    item = dict(checkpoint=sha(view.frame), checkpoint_id=view.frame[-32:].hex(),
                sequence=view.sequence, micros=view.micros, rows=sha(row_bytes),
                hidden=sha(view.hidden), visible=sha(view.visible))
    check(item == pins["frames"][view.sequence-1], "all original Rust identities")
    return item


def audit(view):
    return dict(sequence=view.sequence, micros=view.micros, reused=view.reused_sequence,
                ranges=[list(span) for span in view.ranges], read_bytes=view.read_bytes)


def compare(before, after):
    def count(a, b, unit):
        return sum(a[i:i+unit] != b[i:i+unit] for i in range(0, len(a), unit))
    return dict(start=before.sequence, end=after.sequence,
                rows=count(before.frame[285:-32], after.frame[285:-32], 26),
                hidden=count(before.hidden, after.hidden, 16),
                visible=count(before.visible, after.visible, 8))


def run(read, pins):
    """Replay directly from an object callback. Whole-object admission is charged once."""
    calls = []

    def observed(offset, n):
        data = read(offset, n)
        calls.append((offset, n))
        return data

    reader = Reader(observed, *args(pins))
    check(reader.complete and len(calls) == 1 and calls[0] == (0, pins["size"]), "admission")
    old, hot = [], []
    for seq in range(1, 5):
        earlier = reader.current()
        last = len(calls)
        view = reader.switch(seq)
        check(view.ranges == tuple(calls[last:]), "recorded reads")
        check(reader.current() is view and view.sequence == seq, "switch")
        if earlier is not None:
            check(earlier is old[-1] and earlier.frame[-32:] == view.frame[69:101], "lineage")
        evidence(view, pins)
        old.append(view)
        hot.append(audit(view))
    check([v.read_bytes for v in old] == [1383, 389, 318, 809], "hot exact records")
    random_loads = []
    for n in (4, 1, 3, 2):
        previous = reader.current()
        view = reader.load(n)
        check(previous is reader.current() and view.sequence == n, "read without installing")
        check(view.frame == old[n-1].frame and view.hidden == old[n-1].hidden and
              view.visible == old[n-1].visible, "byte-identical random read")
        evidence(view, pins)
        random_loads.append(audit(view))
    replay = []
    for n in (2, 4):
        view = reader.switch(n)
        check(reader.current() is view and view.sequence == n, "reselect")
        evidence(view, pins)
        replay.append(audit(view))
    frames = [evidence(view, pins) for view in old]
    changes = [compare(a, b) for a, b in zip(old, old[1:])]
    check(changes[1] == dict(start=2, end=3, rows=0, hidden=73, visible=52), "distinct readouts")
    size = sum(n for _, n in calls)
    check(size == pins["size"] + sum(x["read_bytes"] for x in hot + random_loads + replay),
          "complete accounting")
    return dict(archive=pins["expected_sha256"], sample=pins["sample_sha256"],
                pin=pins["pin"], admission=pins["size"], frames=frames, original_views_retained=4,
                sequential_switch=hot, random_reads_after_switch=random_loads, reselect=replay,
                distinct_frame_count=len(frames), resolved_frames=10, recomputed_coordinates=2560,
                transitions=changes, logical_read_bytes=size, logical_read_calls=len(calls))


def main():
    pins = json.loads((HERE / "pins408.json").read_bytes())
    path = Path(sys.argv[1]) if sys.argv[1:] else HERE / "archive404.hrs"
    check(path.stat().st_size == pins["size"], "file size")
    with path.open("rb", buffering=0) as f:
        def at(offset, n):
            f.seek(offset)
            return f.read(n)
        print(json.dumps(run(at, pins), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
