"""Additional request variants. The four original wire structures remain unchanged."""
from pathlib import Path
import json
from socket import socket
import sys
from time import process_time_ns, perf_counter_ns

from ..student_teacher_crosssync.state import (HEADER, CATALOG, REV, MAP, PART, GET, HAVE, PUSH,
                                              PULL, bit, check, request)
from ..student_teacher_crosssync.writer import catalog

EMPTY = 112


def offer(m, s):
    check(m.armed and s in range(3))
    return request(EMPTY+4*s+(3 ^ m.present(s)), m.generation, m.query)


def deliver(s, stamp, data, bodies):
    tag, g, q = HEADER.unpack_from(data)

    def body(i):
        check(bit(stamp[2], i) and len(bodies[i]) == 28)
        return request(PART+2*s+i, g, q)+REV.pack(stamp[i])+bodies[i]

    if tag in (GET+2*s, GET+2*s+1):
        i = tag-GET-2*s
        check(len(data) == 7 and REV.unpack_from(data, 5)[0] == stamp[i])
        return [body(i)]
    answer = [request(MAP+s, g, q)+CATALOG.pack(*stamp)]
    check(len(data) == (10 if tag == HAVE+s else 5))
    if tag == HAVE+s:
        inventory = CATALOG.unpack_from(data, 5)
        want = sum(1<<i for i in (0, 1) if not bit(inventory[2], i) or inventory[i] != stamp[i])
    elif tag == PUSH+s:
        want = 3
    elif tag == PULL+s:
        want = 0
    else:
        want = tag-EMPTY-4*s
        check(0 <= want <= 3)
    answer.extend(body(i) for i in (0, 1) if bit(want & stamp[2], i))
    return answer


def serve(channel, source, path):
    begin = process_time_ns(), perf_counter_ns()
    content = path.read_bytes()
    check(len(content) == 56*2808)
    incoming = outgoing = commands = replies = 0
    while True:
        data = channel.recv(64)
        if not data:
            break
        _, g, q = HEADER.unpack_from(data)
        check(1 <= g <= 2808)
        base = (g-1)*56
        current = (content[base:base+28], content[base+28:base+56])
        incoming += len(data)
        commands += 1
        for payload in deliver(source, catalog(g, q), data, current):
            check(channel.send(payload) == len(payload))
            replies += 1
            outgoing += len(payload)
    print(json.dumps(dict(rx=incoming, tx=outgoing, commands=commands, replies=replies,
                          fixture=len(content), time=[process_time_ns()-begin[0],
                                                     perf_counter_ns()-begin[1]])))


if __name__ == "__main__":
    with socket(fileno=int(sys.argv[1])) as endpoint:
        serve(endpoint, int(sys.argv[2]), Path(sys.argv[3]))
