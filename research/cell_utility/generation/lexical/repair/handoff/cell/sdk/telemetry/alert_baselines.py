"""Prespecified hand-written prospective checks, separate from learned scores."""
from collections import Counter
import json
import os
import struct
import zlib
from pathlib import Path
import sys

from . import corpus
from .teach import train
from .model import directory

HERE = Path(__file__).resolve().parent
RULES = ("first", "unknown", "earlier_failure", "either", "none")


def assess(groups):
    counts = Counter()
    rows = {k: Counter() for k in RULES}
    for task in groups:
        for trial in task:
            selected = set()
            known = set()
            bad = False
            for batch in trial:
                # Choose every review slot from the previous batches and current method types only.
                picks = {}
                for i, (method, _) in enumerate(batch):
                    foreign = method == corpus.WIDTH-1
                    previous = method in known
                    for name, flag in zip(RULES, (True, foreign, previous, foreign or previous, False)):
                        if flag and name not in selected:
                            picks[name] = i
                            selected.add(name)
                for name, i in picks.items():
                    rows[name].update(alerts=1, hits=int(batch[i][1] == 0))
                for method, y in batch:
                    counts.update(events=1, unknown=int(method == corpus.WIDTH-1), errors=int(y == 0))
                    if y == 0:
                        known.add(method)
                        bad = True
            counts.update(nonempty_trials=int(bool(trial)), trials_with_error=int(bad))
    for row in rows.values():
        row.update(alerts=0, hits=0, missed=counts["errors"]-row["hits"])
    return dict(coverage=counts, rules=rows)


def send_metadata(raw):
    """Exact local pipe bytes for independent public directory components plus ack."""
    packet = struct.pack(">cI", b"D", len(raw))+raw
    a, b = os.pipe()
    try:
        sent = 0
        for i in range(0, len(packet), 4096):
            fragment = packet[i:i+4096]
            sent += os.write(b, fragment)
            if os.read(a, len(fragment)) != fragment:
                raise ValueError("local metadata")
        sent += os.write(b, b"K")
        if os.read(a, 1) != b"K":
            raise ValueError("ack")
        return sent
    finally:
        os.close(a)
        os.close(b)


def directory_cost(groups):
    raw = directory(groups)
    names = zlib.compress(b"\0".join(m.encode("ascii") for m in corpus.METHODS), 9)
    def reduced(binary):
        return zlib.compress(bytes((v if v > 31 else
                         ((v & 16)+int(binary and (v & 15) == corpus.WIDTH-1)))
                         for v in zlib.decompress(raw)), 9)
    return dict(catalogue=send_metadata(names), methods=send_metadata(raw),
                boundaries=send_metadata(reduced(False)), outside_bit=send_metadata(reduced(True)))


def main(repo):
    training, audit = corpus.load(repo, True)
    if train(training, audit) != json.loads((HERE/"lock.json").read_text()):
        raise ValueError("training profile changed")
    test, _ = corpus.load(repo, False)
    return {k: dict(**assess(v), metadata=directory_cost(v)) for k, v in test.items()}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), indent=2, sort_keys=True))
