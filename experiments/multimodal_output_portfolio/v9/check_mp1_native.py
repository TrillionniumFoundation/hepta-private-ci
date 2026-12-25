"""Exhaustively replay all ADAPTIVE path shapes at all eight q indices.

Usage: python3 check_mp1_native.py /path/to/ndu-modality-portfolio
The digests are deterministic fixtures. No model or generated media is required.
"""
import itertools
import json
from pathlib import Path
import subprocess
import sys

from mp1 import Trace, digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fixture(sid, q, path):
    def key(*items):
        return digest(repr((sid, q, *items)).encode("ascii"))

    latent = [key("latent", i) for i in range(4)]
    trace = Trace(sid, q, key("preference"), latent)
    for depth, action in enumerate((*path, 0)):
        values = [-8.0] * 5 if depth < 2 else [0.0] * 5
        # The unique feasible winner is negative even at mandatory emission.
        values[action] = -2.0
        require(trace.choose(values) == action, "wrong action")
        require(trace.remaining == 347648 - 8704 * sum(trace.counts)
                - (330240 if action == 0 else 0), "budget accounting")
        if action:
            latent[action - 1] = key("refined", action, depth)
            trace.refined(latent)
        else:
            trace.emitted([key("output", i) for i in range(4)])
    return trace


def run(binary):
    paths = [p for k in range(3) for p in itertools.product(range(1, 5), repeat=k)]
    requests, outcomes, sessions = [], [], []

    def send(tokens, error=None):
        requests.append("\t".join(tokens) + "\n")
        outcomes.append(error)

    def fault(tokens, at, value, error):
        changed = tokens.copy()
        changed[at] = value
        send(changed, error)

    for sid, (q, path) in enumerate(itertools.product(range(8), paths), 1):
        trace = fixture(sid, q, path)
        start = len(requests)
        for row in trace.tsv().splitlines():
            fields = row.split("\t")
            op = fields[1]
            if op == "CHOOSE":
                fault(fields, 3, "77", "SnapshotMismatch")
                fault(fields, 7, "330239", "CostMismatch")
                fault(fields, 6, "NaN", "NonFiniteValue")
                if fields[3] == "2":
                    fault(fields, 9, "1", "NonZeroIneligible")
                # Transport table order cannot determine the winning head.
                entries = [fields[i:i+3] for i in range(5, 20, 3)]
                fields = fields[:5] + [v for entry in reversed(entries) for v in entry]
            elif op == "REFINED":
                other = 5 if fields[4] != "REFINE_text" else 6
                fault(fields, other, "fa" * 32, "UnrelatedLatentChanged")
            elif op == "EMITTED":
                fault(fields, 6, "00" * 32, "InvalidOutputs")
            send(fields)
        sessions.append((trace, start, len(requests)))
    payload = "".join(requests).encode("ascii")
    proc = subprocess.run([str(binary.resolve())], input=payload, capture_output=True,
                          timeout=30, check=True)
    lines = proc.stdout.decode("ascii").splitlines()
    require(len(lines) == len(outcomes), "unexpected number of responses")
    for i, (line, error) in enumerate(zip(lines, outcomes, strict=True)):
        if error:
            require(line == f"MP1\tERR\t{error}", f"row {i} rejection differs")
    for trace, start, stop in sessions:
        trace.verify("\n".join(lines[i] for i in range(start, stop) if not outcomes[i]))
    counts = {k: outcomes.count(k) for k in sorted(set(outcomes) - {None})}
    return {
        "paths_per_q": len(paths), "q_count": 8, "verified_sessions": len(sessions),
        "accepted_commands": outcomes.count(None), "rejected_before_retry": counts,
        "request_sha256": digest(payload), "response_sha256": digest(proc.stdout),
    }


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True))
