"""Isolated local final-publication checks. No simulator calls in these fixtures."""
from concurrent.futures import ThreadPoolExecutor
import socket

from ..direct_flight.simulator import check
from .protocol import Link


def final_case(fault):
    with ThreadPoolExecutor(1) as pool:
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
        with left, right:
            sender = Link(left, 0, 1, {})
            receiver = Link(right, 1, 0, {})
            future = pool.submit(receiver.consume, 4, None, 576, bytes(48), fault)
            try:
                sender.publish(4, None, {0: 1}, 576)
                completed = True
            except (EOFError, ValueError):
                completed = False
            received = future.result(timeout=5)
            check(received == b"\x01"+bytes(47), "local state")
            outcome = dict(attempted=sender.stats["proposed"], applied=receiver.stats["applied"],
                           confirmed=sender.stats["confirmed"], delivered=completed,
                           wire=sender.stats["sent"]+receiver.stats["sent"])
            check(outcome["confirmed"] == completed == (fault is None), "receipt accounting")
            return outcome


def fixtures():
    return {k or "complete": final_case(k) for k in (None, "missing", "wrong")}
