"""Independent lengths on synthetic inputs and a real stale-frame example."""
from io import BytesIO
import socket

from ..direct_flight.simulator import check
from ..direct_flight_credit.replay import update
from ..direct_flight_rank import rank
from ..direct_flight_delta.codec import combine
from .channel import Coded
from .code import Code, PROFILES, END


def stale(limit, mode):
    code = Code.make(limit, mode)
    n = min(limit-1, code.period)
    first = code.encode(1, 1)
    left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    with left, right:
        root = Coded(left, 0, 1, {}, mode, limit)
        for i in range(1, n+1):
            right.sendall(code.encode(i, 1))
            check(root.accept(i, None) == 1, "clean upload")
            root.offer(i, 0)
            if i < n:
                expected = code.encode(i, 0)
                check(right.recv(len(expected), socket.MSG_WAITALL) == expected, "clean reply")
        # The last reply is still unread. Inject a duplicate first upload.
        right.sendall(first)
        try:
            root.accept(n+1, None)
            check(code.period < limit and root.path.confirmed == n, "alias not witnessed")
        except ValueError:
            check(code.period == limit and root.path.confirmed == n-1, "unexpected rejection")
        return dict(period=code.period, installed=n-1, counted=root.path.confirmed,
                    rejected=int(root.path.stopped), aliases=limit//code.period-1)


def coverage(limit, mode):
    code = Code.make(limit, mode)
    count = [0]*3
    for x in range(256*code.period):
        tag, p = divmod(x, code.period)
        data = code.header(p+1, tag)
        check(code.tag(p+1, BytesIO(data).read) == (tag, len(data)), "roundtrip")
        check(not data.startswith(END) and not END.startswith(data), "terminal namespace")
        count[len(data)-1] += 1
    return count


def reference(seeds, schedule):
    # Recompute header widths from group counts, without calling Code.header.
    lengths = {"rank": (0, 3), "full": (113, 2), "day": (4, 1),
               "alternating": (127, 1), "implicit": (255, 1)}
    # Each direction includes a constant offset so check_paired can subtract
    # the previous explicit-echo charges using its original accounting.
    amounts = {k: [[1152, 1152] for _ in range(7)] for k in lengths}
    base = sum(seeds)
    for seq, group in enumerate(zip(*schedule, strict=True), 1):
        up = [base ^ update(base, record) for record in group]
        base, _, *down = combine(base, up)
        for i in range(1, 8):
            for lane, value in enumerate((up[i], down[i])):
                frame = rank.packet(seq, value)
                for mode, (cut, n) in lengths.items():
                    width = n+int(mode != "rank" and frame[2] >= cut)
                    amounts[mode][i-1][lane] += len(frame)-3+width
    return amounts
