"""B pays twice for explicit structure. H uses the paid prefix. L has only one prior activation."""
from stream_owner import require
from ..allocation.policy import RULES, values
from ..frames.codec import audit_body, take, unpack
from ..frames.reader import Capture
from ..insertion.model import decode, payload, rows
from ..solo.codec import INACTIVE, packet, unpack_packet
from ..solo.verifier import windows


CASES = ("B", "H", "L")
ARMS = (*RULES, "Fc", "Xc", "T")
NO_END = b"\xe0"


def rule(k):
    return "D" if k == "T" else k


def implied(states):
    require(1 <= len(states) <= 64 and states[0] == 0, "initial state")
    records = windows([0 if s == 0 else 2-s % 2 for s in states[1:]]+[0])
    require([s for s, _ in rows(records)] == list(states), "bad context shift")
    return records


def data_for(k, records, mode):
    if k == "T":
        symbols = [y for _, y in rows(records)]
        return audit_body(symbols), (3**(len(symbols)-1)-1).bit_length()
    return payload(records, values(mode))


def request(case, k, seq, observed, mode, status):
    require(case in CASES and k in ARMS and 1 <= seq <= 120 and status in range(4), "delivery")
    label = rule(k)
    fixed = label in RULES
    require(not fixed or status == INACTIVE, "fixed status")
    if case == "H":
        head = b"" if fixed or status == 0 else bytes([240+status])
        return head+bytes([seq-1]), 0, 0
    body, bits = data_for(k, observed, mode)
    if case == "B":
        raw = packet(label, seq, body, status)
    else:
        s = sum(1+len(w) for w in observed)
        require(1 <= s <= 64, "symbol count")
        ordinal = (seq-1)*64+s-1
        head = ordinal if fixed else ordinal*4+status
        raw = head.to_bytes(2, "big")+body
    return raw, bits, len(body)


def ternary(stream, s):
    require(1 <= s <= 64, "symbol bound")
    return windows((unpack(stream, s-1) if s > 1 else [])+[0])


def local(stream, s, mode):
    """Read only the padded bytes containing s complete symbols. No record boundaries assumed."""
    require(1 <= s <= 64, "count")
    byte = left = 0

    def bit():
        nonlocal byte, left
        if not left:
            byte = take(stream, 1)[0]
            left = 8
        left -= 1
        return byte >> left & 1

    state = 0
    symbols = []
    for _ in range(s):
        decision = mode >> state & 1
        y = decision if bit() == 0 else 2 if bit() else 1-decision
        symbols.append(y)
        state = 0 if not y else y+2*int(state > 0)
    require(not (byte & ((1 << left)-1)), "padding")
    return windows(symbols)


def parse(stream, first, case, k, mode, states):
    """Consume one precisely framed request. Resolve state and authorization separately."""
    require(len(first) == 1, "no completion")
    key = rule(k)
    body = Capture(stream)
    if case == "H":
        if first[0] > 240:
            status, seq = first[0]-240, take(body, 1)[0]+1
            require(1 <= status <= 3 and key not in RULES, "escape")
        else:
            seq, status = first[0]+1, INACTIVE if key in RULES else 0
        observed = implied(states)
    else:
        seq, length, status = unpack_packet(key, first+take(body, 1))
        if case == "B":
            raw = take(body, length)
            if k == "T":
                from io import BytesIO
                observed = ternary(BytesIO(raw), len(states))
            else:
                observed = decode(states.count(0), raw, values(mode))
        else:
            observed = ternary(body, length+1) if k == "T" else local(body, length+1, mode)
    actual = [s for s, _ in rows(observed)]
    require((actual[:1] if case == "L" else actual) == list(states), "mismatched transcript")
    raw = first+bytes(body.packet)
    require(request(case, k, seq, observed, mode, status)[0] == raw, "noncanonical request")
    return raw, seq, status, observed
