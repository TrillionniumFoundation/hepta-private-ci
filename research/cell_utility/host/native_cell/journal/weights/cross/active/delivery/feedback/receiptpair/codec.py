"""Common explicit setup and exact wire fields, no implicit grants."""
from prefix import DOMAINS
from stream_owner import require
from ..allocation.policy import RULES
from ..frames.codec import grants, take
from ..ordered.codec import CASES
from ..ranking.policy import Policy
from ..solo.codec import INACTIVE


ARMS = ("A", "P", "R", "X")
ORDERS = (31, 11)
STOP, RETIRE, RESET = b"\xf8", b"\xf9", b"\xfa"
APPROVE = 0x31  # Agreed purpose EXTRA, explicit yes. Scope in the following byte.


def hello(domain, case, arm, scope, full=False):
    require(scope in range(4), "scope 0/1/2 or pre-approved group")
    return bytes([64*int(full)+32*DOMAINS.index(domain)+16*CASES.index(case)+4*ARMS.index(arm)+scope])


def open_route(byte):
    full, code = divmod(byte, 64)
    require(full <= 1, "role")
    domain, code = divmod(code, 32)
    case, code = divmod(code, 16)
    arm, slot = divmod(code, 4)
    return DOMAINS[domain], CASES[case], ARMS[arm], slot, bool(full)


def begin(scope):
    return 0 if scope == 3 else scope


def last(scope):
    return 2 if scope == 3 else scope


def policy(case, arm):
    result = Policy(case, arm)
    if arm == "X":
        result.bills = dict.fromkeys(ORDERS, 0)
    return result


def grant_packet(grant, scope):
    return b"G"+bytes([APPROVE, scope])+grants(grant)


def grant_fields(data, scope):
    require(len(data) == 98 and data[:2] == bytes([APPROVE, scope]), "grant scope")
    return [data[i:i+32].hex() for i in (2, 34, 66)]


def summary(arm, n, mask, flag):
    require(1 <= n <= 64, "count")
    if arm in RULES:
        require(mask == RULES[arm] and flag == INACTIVE, "fixed")
        return bytes([n-1])
    if flag == INACTIVE:
        require(arm == "X" and mask == 9, "retired")
        return b"\x82"+bytes([n-1])
    require(flag in (0, 1, 2) and mask in ORDERS, "ordinary feedback")
    return (bytes([127+flag]) if flag else b"")+bytes([64*ORDERS.index(mask)+n-1])


def read_summary(stream, arm, head):
    if arm in RULES:
        require(head < 64, "fixed")
        return head+1, RULES[arm], INACTIVE
    flag = 0
    if head >= 128:
        require(head <= 130, "header")
        flag, head = head-127, take(stream, 1)[0]
    index, s = divmod(head, 64)
    require(index < 2, "no such order")
    mask = ORDERS[index]
    if flag == INACTIVE:
        require(arm == "X" and index == 0, "retired scope")
        mask = 9
    return s+1, mask, flag
