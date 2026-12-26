"""One trusted relay. Drop, duplicate or delay a protocol message at a chosen transaction edge."""
from contextlib import contextmanager
import os
import resource
import socket
import subprocess
import sys
from time import perf_counter_ns as clock

from ..hidden_hot import wire
from . import node


def check(ok):
    if not ok:
        raise AssertionError("wrong phase, receipt, or effect")


def ms(begin):
    return (clock()-begin)/1e6


class Peer(wire.Peer):
    def __init__(self, role, path):
        self.sock, right = socket.socketpair()
        self.sock.settimeout(60.)
        with right:
            args = [sys.executable, "-B", "-S", "-m", "gradient_free.hidden_dual.node",
                    str(right.fileno()), role, str(path)]
            self.proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         pass_fds=(right.fileno(),), env=os.environ.copy())


class Pair:
    def __init__(self, folder):
        self.home, self.peers = folder, {}
        self.sent = self.calls = 0

    def spawn(self, role):
        self.peers[role] = Peer(role, self.home/(role+".db"))

    def close(self):
        for peer in self.peers.values():
            check(peer.close() == 0)

    def rpc(self, role, doc, blocked=False):
        result, body, amount = self.peers[role].request(doc)
        self.calls += 1
        self.sent += amount
        check(not body and (result.get("status") == "blocked") == blocked)
        return result

    def reg(self, doc, blocked=False):
        return self.rpc("registry", doc, blocked)

    def exe(self, doc, blocked=False):
        return self.rpc("executor", doc, blocked)

    def crash(self, role, doc, moment):
        proc = self.peers.pop(role)
        try:
            proc.request(dict(doc, _cut=moment))
        except EOFError:
            pass
        else:
            raise AssertionError("missing interruption")
        check(proc.close() == node.EXIT)
        self.spawn(role)

    def complete(self, stage):
        rounds = 0
        while stage["phase"] != "live" and rounds < 3:
            stage = self.reg(self.exe(stage["dispatch"]))
            rounds += 1
        check(stage["phase"] == "live")
        return rounds

    def live(self, epoch):
        for role in ("registry", "executor"):
            state = self.rpc(role, dict(op="inspect"))
            check(state["phase"] == "live" and state["epoch"] == epoch)


@contextmanager
def linked(folder, choices, strict):
    folder.mkdir(mode=0o700)
    pair = Pair(folder)
    for role in ("registry", "executor"):
        node.install(folder/(role+".db"), choices if role == "registry" else None, strict)
    try:
        for role in ("registry", "executor"):
            pair.spawn(role)
        yield pair
    finally:
        pair.close()


def offer(ref, epoch=1, slot=0):
    return dict(op="offer", event=ref, epoch=epoch, actor=0, slot=slot)


def task(ticket):
    return dict(op="perform", event=ticket["event"], actor=ticket["actor"], token=ticket["token"])


def deliver(pair, event, epoch=1, slot=0):
    proposal = pair.reg(offer(event, epoch, slot))
    check(pair.exe(proposal) == dict(status="prepared", epoch=epoch))
    return task(proposal)


def audit(pair, ref, expected):
    check(pair.exe(dict(op="audit", event=ref))["effect"] == expected)


def lost_link(folder, choices, strict):
    with linked(folder, choices, strict) as p:
        current = deliver(p, "early")
        late = deliver(p, "late")
        delayed = p.reg(offer("delayed"))
        stage = p.reg(dict(op="begin", old=1))
        check(stage["phase"] == ("waiting" if strict else "accepted"))
        p.reg(offer("frozen", 1), True)
        p.reg(offer("frozen", 2), True)
        # The pending control message has not been sent. The executor cannot see the request.
        check(p.exe(current)["status"] == "applied")
        audit(p, "early", [1, int(choices[0][0])])
        control = stage["dispatch"]
        first_ack = p.exe(control)
        p.exe(late, True)
        p.exe(delayed, True)
        # Lose the acknowledgement and re-fetch the next command from persistent state.
        check(p.reg(dict(op="resume")) == stage)
        check(p.exe(control) == first_ack)
        p.reg(dict(first_ack, new=3), True)
        p.reg(dict(first_ack, key="other"), True)
        if strict:
            check(p.exe(dict(op="inspect"))["phase"] == "stopped")
            p.exe(dict(node.control(control), op="enable", proof="premature"), True)
            p.reg(offer("new", 2), True)
        accepted = p.reg(first_ack)
        check(p.reg(first_ack) == accepted)
        if strict:
            check(accepted["phase"] == "accepted" and accepted["epoch"] == 2)
            p.exe(late, True)
            go = accepted["dispatch"]
            p.exe(dict(go, new=3), True)
            ack = p.exe(go)
            check(p.exe(go) == ack)
            check(p.reg(ack)["phase"] == "live")
            check(p.reg(ack)["phase"] == "live")
        p.live(2)
        check(p.exe(control) == first_ack)
        p.live(2)
        p.exe(late, True)
        check(p.exe(current)["status"] == "recorded")
        fresh = deliver(p, "new", 2)
        check(p.exe(fresh)["status"] == "applied")
        audit(p, "new", [2, int(choices[1][0])])
        audit(p, "late", None)
        p.complete(p.reg(dict(op="begin", old=2)))
        p.live(3)
        p.exe(control, True)
        p.reg(first_ack, True)
        if strict:
            p.exe(go, True)
        p.live(3)
        return dict(old_while_uninformed=True, after_announced_acceptance=not strict,
                    announcement_before_stop=not strict, stopped_rejects_prior=True,
                    delayed_install_rejected=True, new_offers_paused=True, historical_receipt=True,
                    duplicate_control_stable=True, rollback_refused=True, current_works=True,
                    premature_activation_refused=True if strict else None)


def points(folder, choices, index):
    with linked(folder, choices, True) as p:
        pending = deliver(p, "stale")
        pre = p.reg(offer("delayed"))
        msg, role = dict(op="begin", old=1), "registry"
        for _ in range(index):
            response = p.rpc(role, msg)
            if role == "registry":
                msg, role = response["dispatch"], "executor"
            else:
                msg, role = response, "registry"
        begin = clock()
        p.crash(role, msg, "after")
        stage = p.reg(dict(op="resume"))
        executor = p.exe(dict(op="inspect"))
        observed = [stage["phase"], executor["phase"]]
        check(observed == [["waiting","live"], ["waiting","stopped"], ["accepted","stopped"],
                           ["accepted","live"], ["live","live"]][index])
        extra = p.complete(stage)
        p.live(2)
        elapsed = ms(begin)
        p.exe(pending, True)
        p.exe(pre, True)
        audit(p, "stale", None)
        latest = deliver(p, "new", 2, 2)
        check(p.exe(latest)["status"] == "applied")
        audit(p, "new", [2, int(choices[1][2])])
        return dict(step=index+1, crashed=role, observed=observed, recovery_ms=elapsed, exchanges=extra,
                    old_denied=True, new_executed=True)


def effects(folder, choices):
    with linked(folder, choices, True) as p:
        first, second = deliver(p, "repeat"), deliver(p, "late")
        p.crash("executor", first, "before")
        audit(p, "repeat", None)
        p.crash("executor", first, "after")
        audit(p, "repeat", [1, int(choices[0][0])])
        p.crash("executor", second, "before")
        p.complete(p.reg(dict(op="begin", old=1)))
        p.exe(second, True)
        p.exe(dict(first, actor=1), True)
        check(p.exe(first)["status"] == "recorded")
        audit(p, "late", None)
        check(p.exe(dict(op="inspect"))["effects"] == 1)
        return dict(exits=3, effects=1, prior_receipt=True, wrong_actor_refused=True, stale_retry_refused=True)


def footprint():
    # Children here are sequentially replaced, with at most one live per role.
    return dict(parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
