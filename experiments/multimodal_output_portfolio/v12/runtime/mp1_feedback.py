"""Finite joint entropic Bellman tables, HIA Q32 and live MP1 ACKs on all sensor words."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np

from guard import SCALE, bounds, checked
from native import build

V9 = Path(__file__).resolve().parents[2] / "v9"
sys.path.insert(0, str(V9))
from law_control import BITS, ACCURACY, COST, ETA, law, losses, cost
from mp1 import Trace, digest, BUDGET, EMIT, INIT, REFINE, ACTIONS

FEES = (0., .01, .025, .05, .10, .125, .15, .20)


def tables(fee, call):
    """Back up only observable prefixes. Negative CE loss is maximized."""
    prior, loss = law(), losses()
    result = {}
    fixed = {mask: 0. for mask in range(16) if mask.bit_count() <= 2}

    @lru_cache(None)
    def visit(mask, word):
        likelihood = np.where(BITS[word] == BITS, ACCURACY, 1-ACCURACY)
        joint = prior * np.where(BITS[mask], likelihood, 1).prod(axis=-1)
        total = joint.sum()
        stop = (joint * np.exp(ETA*(loss[word] + fee*cost(mask)))).sum()
        fixed[mask] += float(stop)
        depth = mask.bit_count()
        live = (15 ^ mask) if depth < 2 else 0
        moments = {0: stop}
        for j in range(4):
            if live & (1 << j):
                moments[j+1] = sum(visit(mask | (1 << j), word | (bit << j))
                                   for bit in (0, 1))
        values = [-math.log(moments[i]/total)/ETA if i in moments else 0.
                  for i in range(5)]
        q = bounds(values, [0.]*5)
        ledger = (BUDGET-INIT-depth*REFINE, EMIT, 0, live, *([REFINE]*4))
        enabled, winner = checked(call, (*ledger, *q))
        if enabled != live or winner != min(moments, key=moments.get):
            raise ValueError("HIA differs from unquantized Bellman table")
        # MP1 physically accepts repeats. An excluded repeat is strictly below
        # emit. At depth two all refinement fields must be zero.
        wire = [q[0]] + [q[j] if j in moments else q[0]-1 if depth < 2 else 0
                         for j in range(1, 5)]
        if max(map(abs, wire)) >= 2**53:
            raise ValueError("Q32 wire precision")
        result[mask, word] = winner, [x/SCALE for x in wire]
        return moments[winner]

    objective = visit(0, 0)
    return result, objective, min(fixed.values())


def replay(binary, call):
    req, resp = sha256(), sha256()
    counts, rows = Counter(), []
    sid = 0
    with subprocess.Popen([str(binary.resolve())], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as process:
        for q, fee in enumerate(FEES):
            table, moment, committed = tables(fee, call)
            actual, paths = 0., Counter()
            pref = digest(repr((fee, ETA, COST)).encode())
            for sensor in range(16):
                sid += 1
                mask = word = 0
                latents = [digest(bytes((j, 0, 0))) for j in range(4)]
                trace = Trace(sid, q, pref, latents)
                lines, path = [], []

                def ack():
                    command = (trace._requests[len(lines)] + "\n").encode("ascii")
                    req.update(command)
                    process.stdin.write(command)
                    process.stdin.flush()
                    reply = process.stdout.readline()
                    if not reply.startswith(b"MP1\tOK\t"):
                        raise ValueError("MP1 rejected a command")
                    resp.update(reply)
                    lines.append(reply.decode("ascii"))
                    return lines[-1]

                ack()
                while True:
                    action, scores = table[mask, word]
                    if action != trace.choose(scores):
                        raise ValueError("wire action mismatch")
                    result = ack().split("\t")
                    if (result[-2] != ACTIONS[action] or float(result[-1]) != scores[action]
                            or int(result[5]) != trace.remaining):
                        raise ValueError("live score or ledger mismatch")
                    counts["decisions"] += 1
                    if not action:
                        trace.emitted([digest(bytes((j, (word >> j) & 1))) for j in range(4)])
                        ack()
                        break
                    j = action-1
                    path.append(str(j))
                    # This is the only controller access to the realized sensor.
                    bit = (sensor >> j) & 1
                    mask |= 1 << j
                    word |= bit << j
                    latents[j] = digest(bytes((j, 1, bit)))
                    trace.refined(latents)
                    ack()
                trace.verify("".join(lines))
                counts["commands"] += len(lines)
                paths["".join(path) or "emit"] += 1
                # Independent ex post integration of all four observed/unobserved bits.
                channel = np.where(BITS[sensor] == BITS, ACCURACY, 1-ACCURACY)
                actual += (law() * channel.prod(-1)
                           * np.exp(ETA*(losses()[word]+fee*cost(mask)))).sum()
            if abs(actual-moment) > 1e-12:
                raise ValueError("realized joint moment differs from Bellman value")
            if committed + 1.e-12 < moment:
                raise ValueError("fixed plan beats full menu")
            rows.append(dict(fee=fee, prefixes=len(table), paths=dict(paths),
                             fixed_ce_loss=math.log(committed)/ETA,
                             feedback_gain=math.log(committed/moment)/ETA,
                             ce_loss=math.log(moment)/ETA, moment_gap=float(abs(actual-moment))))
        process.stdin.close()
        if process.wait(timeout=10) != 0:
            raise ValueError("unfinished protocol")
    return dict(binary=digest(binary.read_bytes()), sessions=sid, counts=dict(counts),
                request=req.hexdigest(), response=resp.hexdigest(), profiles=rows)


if __name__ == "__main__":
    with build(sys.argv[1]) as (call, _, report):
        result = replay(Path(sys.argv[2]), call)
        result["build"] = report
        print(json.dumps(result, indent=2, allow_nan=False))
