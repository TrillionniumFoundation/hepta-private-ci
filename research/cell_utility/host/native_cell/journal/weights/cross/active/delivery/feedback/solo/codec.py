"""Known sole route, one outstanding request. Reject is separate from every allowed status."""
from stream_owner import require
from ..allocation.policy import RULES
from ..frames.codec import audit_body, take, unpack


SELF = ("Fs", "Xs")
CONTEXT = ("Fc", "Xc")
ROUTES = (*RULES, *SELF, *CONTEXT)
FAIL = b"\xff"
CONTROL = b"\xf0"
STEP = 128
INACTIVE = 3


def state_for(k, seq, retired):
    if k in RULES or retired:
        return INACTIVE
    if k.startswith("X"):
        return (seq-1) % 3
    return 0


def packet(k, seq, data, status):
    require(1 <= seq <= 120 and len(data) <= 63 and 0 <= status < 4, "packet")
    head = 64*(seq-1)+len(data)
    if k in RULES:
        require(status == INACTIVE, "fixed status")
    else:
        head = 4*head+status
    return head.to_bytes(2, "big")+data


def unpack_packet(k, head):
    n = int.from_bytes(head, "big")
    if k in RULES:
        flag = INACTIVE
    else:
        n, flag = divmod(n, 4)
    index, size = divmod(n, 64)
    require(index < 120, "request ordinal")
    return index+1, size, flag


def stamp(k, seq, mask, status, duplicate):
    require(1 <= seq <= 120 and 0 <= mask < 32 and 0 <= status < 4, "receipt")
    require(k not in RULES or (mask == RULES[k] and status == INACTIVE), "static certificate")
    ordinal = 2*(seq-1)+int(duplicate)
    if k in SELF:
        return (ordinal*128+4*mask+status).to_bytes(2, "big")
    return bytes([ordinal])


def context(k, mask, status):
    return bytes([4*mask+status]) if k in CONTEXT else b""


def receipt(k, seq, mask, status, duplicate, symbols):
    return stamp(k, seq, mask, status, duplicate)+audit_body(symbols)


def extract(stream, k, count, extra=None):
    first = take(stream, 1)
    if first == FAIL:
        return FAIL
    if k in SELF:
        ordinal, fields = divmod(int.from_bytes(first+take(stream, 1), "big"), 128)
        mode, status = divmod(fields, 4)
    else:
        ordinal = first[0]
        if k in CONTEXT:
            require(extra is not None and len(extra) == 1 and extra[0] < 128, "missing context")
            mode, status = divmod(extra[0], 4)
        else:
            mode, status = RULES[k], INACTIVE
    number, repeat = divmod(ordinal, 2)
    require(number < 120 and 1 <= count <= 64, "receipt range")
    symbols = unpack(stream, count-1) if count > 1 else []
    return number+1, mode, status, repeat, symbols+[0]
