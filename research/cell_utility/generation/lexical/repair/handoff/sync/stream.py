"""Each endpoint sees only its current questions, past verified labels and peer updates."""
import struct
import numpy as np

from .....data import require
from ... import fit
from ...context.explore import pack
from ..learn import initial, decision, learn
from ..service import Ordinary, order
from ..train import N, CACHE, PERIODS
from .codec import send, receive

CONFIGS = tuple(("P", b) for b in PERIODS) + tuple(("E", q) for q in (1, 2, 4, 8))
COUNTERS = ("teacher", "student", "teacher_writes", "student_writes", "changes",
            "drift", "passed", "independent", "sent", "received", "waits")
# Stage lengths are timing instrumentation only. They never enter the next policy decision.
AUDIT = struct.Struct("<" + "H"*len(COUNTERS) + "41B")


def run(client, indices, family, quota, mode, reader, writer):
    state = dict.fromkeys(COUNTERS, 0)
    cursor = 0
    trace, stages = [], []
    common = initial()
    solo = False
    while cursor < len(indices):
        live = common
        start = cursor
        counted = 0
        while cursor < len(indices):
            i = indices[cursor]
            bits = client.ask(i)
            p = decision(live, bits)
            consult = p < 0
            act = fit.hand(bits) if consult else p
            result = client.execute(i, act)
            role = "teacher" if consult else "student"
            state[role] += 1
            state[role+"_writes"] += int(act).bit_count()
            if consult:
                new = learn(live, bits, act, result.reported)
                if not np.array_equal(live, new):
                    counted += 1
                    state["changes"] += 1
                live = new
            cursor += 1
            stop = (cursor-start if family == "P" else counted) >= quota
            # Only for offline equality checks after the learner has acted and updated.
            _, reference, target = client.routine(i)
            changed = act != reference or result.final != target.final
            passed = result.success and not changed
            state["drift"] += int(changed)
            state["passed"] += int(passed)
            state["independent"] += int(passed and not consult)
            trace.append((consult, act, passed, pack(live)))
            if stop and not solo:
                break
        stages.append(cursor-start)
        end = cursor == len(indices)
        state["sent"] += send(writer, mode, common, live, end)
        if solo:
            require(end, "solo endpoint completes stream")
            common = live
            break
        # A final incoming message means the peer is done and has no further updates.
        common, peer_done, size = receive(reader, mode, live)
        state["received"] += size
        state["waits"] += 1
        trace.append((peer_done, pack(common)))
        if end and not peer_done:
            common, terminal, size = receive(reader, mode, common)
            require(terminal, "last catch-up")
            state["received"] += size
            state["waits"] += 1
        solo = peer_done
    trace.append((tuple(stages), pack(common)))
    return state, stages, trace, common


def endpoint(repo, side, reader, writer):
    client = Ordinary(repo)
    for r in range(N):
        local = order(r).reshape(2, 41)[side]
        for family, limit in CONFIGS:
            for mode in ("F", "D"):
                counts, lengths, trace, _ = run(client, local, family, limit, mode, reader, writer)
                if mode == "F":
                    reference = trace
                else:
                    require(reference == trace, "identical local decisions, updates and versions")
                data = AUDIT.pack(*(counts[k] for k in COUNTERS), *lengths, *([0]*(41-len(lengths))))
                require(writer.write(data) == AUDIT.size, "post-run counters")
                writer.flush()
    require(writer.write(CACHE.pack(*client.cache())) == CACHE.size, "cache counters")
    writer.flush()
