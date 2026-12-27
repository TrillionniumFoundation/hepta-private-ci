"""A local writer sees its own source fixture only, without any test request."""
import json
from pathlib import Path
from socket import socket
import sys
from time import process_time_ns, perf_counter_ns

from .state import check, request, bit, HEADER, CATALOG, REV, ALL, PUSH, PULL, HAVE, MAP, GET, PART


def catalog(generation, tick):
    # Workload fixture. The model only sees framed responses to its polls.
    check(1 <= tick <= 8)
    half = (generation-1)//6 % 2
    if tick <= 2:
        return ALL
    if tick <= 4:
        return (1+int(half==0), 1+int(half==1), 3^(1<<half))
    if tick <= 7:
        return (1+2*int(half==0), 1+2*int(half==1), 3)
    return (4, 4, 0)


def respond(source, content, data):
    kind, generation, tick = HEADER.unpack_from(data)
    check(1 <= generation <= len(content)//56)
    current = catalog(generation, tick)

    def frame(i):
        check(bit(current[2], i))
        start = (generation-1)*56 + 28*i
        return (request(PART+2*source+i, generation, tick)
                + REV.pack(current[i])+content[start:start+28])

    if kind in (GET+2*source, GET+2*source+1):
        i = kind-GET-2*source
        check(len(data) == 7 and REV.unpack_from(data, 5)[0] == current[i])
        return [frame(i)]
    policy = kind-source
    check(policy in (PUSH, PULL, HAVE) and len(data) == (10 if policy == HAVE else 5))
    response = [request(MAP+source, generation, tick)+CATALOG.pack(*current)]
    if policy != PULL:
        previous = CATALOG.unpack_from(data, 5) if policy == HAVE else (0, 0, 0)
        for i in range(2):
            if bit(current[2], i) and (current[i] != previous[i] or not bit(previous[2], i)):
                response.append(frame(i))
    return response


def serve(channel, source, path):
    before = process_time_ns(), perf_counter_ns()
    content = path.read_bytes()
    check(len(content) == 56*2808)
    received = sent = commands = replies = 0
    while True:
        data = channel.recv(64)
        if not data:
            break
        received += len(data)
        commands += 1
        for answer in respond(source, content, data):
            check(channel.send(answer) == len(answer))
            replies += 1
            sent += len(answer)
    print(json.dumps(dict(rx=received, tx=sent, commands=commands, replies=replies,
                          fixture=len(content), time=[process_time_ns()-before[0],
                                                     perf_counter_ns()-before[1]])))


if __name__ == "__main__":
    with socket(fileno=int(sys.argv[1])) as out:
        serve(out, int(sys.argv[2]), Path(sys.argv[3]))
