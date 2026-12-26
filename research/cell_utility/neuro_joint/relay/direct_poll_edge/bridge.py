"""Preloaded reliable snapshots, with a strict earlier-release rule."""
from bisect import bisect_left
from datetime import timedelta
from ..direct_repeated.study import check


MASKS = ("heartbeat","polls","arrivals","success")
DELAYS = (0,1,10,60)


def frame(mode,polls,arrived,success):
    check(mode in MASKS and 0<=polls<=3 and 0<=success<=arrived<=36,"summary")
    check(polls or not arrived,"no arrival without poll")
    mask = MASKS.index(mode)
    return bytes([(polls if mask>=1 else 0)*64+(arrived if mask>=2 else 0),
                  (success if mask>=3 else 0)])


def decode(mode,raw):
    check(len(raw)==2,"one frame")
    item = (*divmod(raw[0],64),raw[1])
    check(frame(mode,*item)==raw,"noncanonical")
    return item


def summarize(tape,n):
    counts = [[0,0,0] for _ in range(n)]
    for event,options,reply in tape:
        if event[0]!="poll":
            continue
        j = event[1]
        k = reply[0]
        z = int.from_bytes(reply[1:],"big")&((1<<k)-1)
        counts[j][0] += 1
        counts[j][1] += k
        counts[j][2] += z.bit_count()
    # The source always activates the proposal. A guard node only has fallback.
    action = tape[-1][1][-1]
    return tuple(map(tuple,counts)),action


def placement(source,target,delay):
    shifted = [s+timedelta(seconds=delay) for s in source]
    return [bisect_left(shifted,t) for t in target]


def feed(receipts,tape,positions):
    # A complete ordered burst may be seen at the next receiver release.
    pos = 0
    arrival = -1
    result = []
    for event,options,reply in tape:
        j = event[1]
        if j!=arrival:
            arrival = j
            k = positions[j]
            check(pos<=k<=len(receipts),"ordered")
            if k>pos:
                result.append((("bridge",j),options[:1],b"".join(receipts[pos:k])))
                pos = k
        result.append((event,options,reply))
    return result


def expense(n):
    # Matched START and END tokens, two one-byte acknowledgments.
    return 2*n+4,2
