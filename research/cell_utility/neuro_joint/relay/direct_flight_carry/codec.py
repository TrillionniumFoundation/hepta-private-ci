"""Canonical optional price prefix and a complete K=4 support ordinal."""
from io import BytesIO
from ..direct_flight.simulator import check
from ..direct_flight_bucket.bucket import CODES, exact
from ..direct_flight_witness.price import INF, SLOTS

SUPPORT = CODES["bucket"]
BASE = 233
check(SUPPORT.starts[-1] <= 256*BASE and BASE+4 < 255, "available prefix interval")


def prefix(prices):
    count = len(prices)
    check(count <= SLOTS, "too many prices")
    if not count:
        return b""
    word = 0
    for slot, price in sorted(prices.items()):
        check(0 <= slot < SLOTS and 0 <= price < INF, "invalid price")
        word = (word << 41) | (slot << 32) | price
    if count == 1:
        return ((BASE << 40)+word).to_bytes(6, "big")
    first = bytes([BASE+min(4, count)])
    length = count.to_bytes(2, "big") if count >= 4 else b""
    return first+length+word.to_bytes((count*41+7)//8, "big")


def entries(first, read):
    marker = first-BASE
    check(0 <= marker <= 4, "reserved prefix")
    if marker < 2:
        count, size = 1, 6
        word = (marker << 40)+int.from_bytes(exact(read, 5), "big")
    else:
        count = marker
        if marker == 4:
            count = int.from_bytes(exact(read, 2), "big")
            check(4 <= count <= SLOTS, "count")
        width = (41*count+7)//8
        size = 1+2*int(marker == 4)+width
        word = int.from_bytes(exact(read, width), "big")
    last = SLOTS
    out = {}
    for _ in range(count):
        slot, price = word >> 32 & 511, word & INF
        check(slot < last and price < INF, "noncanonical price pair")
        out[slot] = price
        word >>= 41
        last = slot
    check(not word and size <= 6*count, "padding or length")
    return out, size


def encode(seq, mask, prices):
    check(not prices or seq % 12, "end of date")
    return prefix(prices)+SUPPORT.encode(seq, mask)


def receive(seq, read):
    first = exact(read, 1)[0]
    if first < BASE:
        seen = False

        def buffered(n):
            nonlocal seen
            if not seen:
                check(n == 1, "first support byte")
                seen = True
                return bytes([first])
            return read(n)

        prices, cost, reader = {}, 0, buffered
    else:
        check(seq % 12, "expired")
        prices, cost = entries(first, read)
        reader = read
    value, n = SUPPORT.receive(seq, reader)
    return value, prices, n+cost


def decode(seq, raw):
    value, prices, n = receive(seq, BytesIO(raw).read)
    check(n == len(raw), "trailing data")
    return value, prices
