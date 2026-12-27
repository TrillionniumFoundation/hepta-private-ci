"""Reduce the sealed decisions to per-state sufficient counts before archive scoring."""
from hashlib import sha256
import json
from pathlib import Path
from itertools import permutations
from struct import unpack
from time import process_time_ns, perf_counter_ns
import sys
import numpy as np

HERE = Path(__file__).parent
PRIOR = HERE.parent/"student_teacher_crosscert"/"actions.json"
META = HERE.parent/"student_teacher_crossedits"/"input.json"
PERM = HERE.parent/"student_teacher_crossprotected"/"actions.json"
MODES = ("service_lookup", "lookup")
GAPS = (3, 12, 48, 1, 2, 4, 8, 16, 32)
FIELDS = ("opportunities", "confirmed", "cold", "mismatch", "wait_dictionary", "wait_full", "early_alert")
ROUTES = tuple(permutations(range(3)))


def require(value):
    if not value:
        raise ValueError("future comparison mismatch")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(summary, start):
    spent = process_time_ns()-start[0], perf_counter_ns()-start[1]
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=spent)), file=out)
    print(json.dumps(summary, sort_keys=True, indent=2))


def vote(rows, requests):
    accepted = np.zeros(145, dtype=np.uint8)
    for row in rows:
        for key in row[:6]:
            if row[6] or not accepted[key]:
                accepted[key] = 1+row[6]
    active = np.zeros(len(requests), dtype=np.uint8)
    for col in requests.T:
        choice = accepted[col]
        np.copyto(active, choice, where=choice!=0)
    return (active == 1).astype(np.uint8)


def reduce(early, final):
    current, bare, committed = early.T
    require(np.all((bare == 0) | (bare == 2)))
    require(np.all((bare == 2) | (committed == 0)))
    require(np.all((committed == 2) | (committed == final)))
    return np.column_stack((np.ones_like(final), current, final, current != final,
                            bare == 2, committed == 2, committed == 1))


def run(packet, frozen, output):
    labels = sha256()
    expected = json.loads(PRIOR.read_bytes())
    check = json.loads(PERM.read_bytes())
    meta = json.loads(META.read_bytes())
    require(digest(packet) == expected["packet"] == check["packet"] == meta["packet"])
    require(digest(frozen) == expected["early"])
    scopes = np.arange(64)
    records = []
    rank = 0
    with packet.open("rb") as stream, frozen.open("rb") as reference, output.open("xb") as out:
        require(stream.read(4) == b"HED1")
        out.write(b"DLC1")
        for panel in meta["records"]:
            header = stream.read(10)
            n, u, jobs = unpack("<IIH", header)
            require((n, u, jobs) == (panel["opportunities"], panel["states"], 468))
            out.write(header)
            linear = stream.read(2*n)
            alternate = stream.read(2*n)
            require(np.array_equal(np.sort(np.frombuffer(linear, "<u2")),
                                   np.sort(np.frombuffer(alternate, "<u2"))))
            out.write(linear)
            distribution = np.zeros((u, 9, len(FIELDS)), dtype=np.uint16)
            for _ in range(jobs):
                stream.seek(1, 1)
                rows = np.frombuffer(stream.read(168), np.uint8).reshape(6, 4, 7)
                requests = np.frombuffer(stream.read(6*u), np.uint8).reshape(u, 6)
                all_active = np.frombuffer(stream.read(u), np.uint8) >> 7
                a, b, _ = ROUTES[rank%6]
                h = rank//6%2
                rank += 1
                for stage in (3, 5):
                    if stage == 3:
                        gap = 3 << (2*b)
                        present = [2*j+1-h for j in range(3)]
                    else:
                        gap = 1 << (2*a+h)
                        present = list(range(6))
                    visible = [j for j in present if not gap >> j & 1]
                    original = np.frombuffer(reference.read(u*3), np.uint8).reshape(u, 3)
                    require(np.array_equal(vote(rows[visible].reshape(-1, 7), requests), original[:, 0]))
                    labels.update(np.ascontiguousarray(original[:, np.where(scopes & gap, 1, 2)].T))
                    # Cold controls use the later completion only after hashing all early policies.
                    final = vote(rows[present].reshape(-1, 7), requests)
                    if stage == 5:
                        require(np.array_equal(final, all_active))
                    distribution[:, GAPS.index(gap)] += reduce(original, final)
            require(np.all(distribution[:, :, 0] == np.array([156]*3+[78]*6)))
            require(np.all(distribution <= 156))
            packed = distribution.astype(np.uint8).tobytes()
            out.write(packed)
            records.append(dict(mode=panel["mode"], intent=panel["scope"], states=u,
                                events=n, queue=sha256(linear).hexdigest(), table=sha256(packed).hexdigest()))
        require(not stream.read(1) and not reference.read(1) and rank==2808)
    require(labels.hexdigest() == check["decisions"])
    return dict(inputs=dict(meta=digest(META), prior=digest(PRIOR), grants=digest(PERM)),
                files={k:digest(HERE/k) for k in ("PLAN.md","actions.py","test_actions.py")},
                panels=records, gaps=GAPS, fields=FIELDS, grants=labels.hexdigest(),
                ledger=digest(output), bytes=output.stat().st_size)


if __name__ == "__main__":
    require(len(sys.argv) == 5)
    t = process_time_ns(), perf_counter_ns()
    save(run(*map(Path, sys.argv[2:])), t)
