"""One owner per temporary stream. Deadlines bound admission, not kernel execution."""
from time import perf_counter_ns
import os
from unittest.mock import patch

from ...durable import Refused
from .. import engine
from ..startup import start
from .custody import Owner, CTX

READY_NS, REPLY_NS, GRACE_NS = 2_500_000_000, 250_000_000, 150_000_000
ROLES = ("sender", "reader", "host")


class Deadline(Refused):
    pass


class Pause:
    def __init__(self):
        self.arrived = CTX.Event()
        self.stop = CTX.Event()
        self.noticed = CTX.Event()
        self.release = CTX.Event()

    def wait(self):
        self.arrived.set()
        self.stop.wait()
        self.noticed.set()
        self.release.wait()
        os._exit(97)


class Delayed:
    def __init__(self, inner, pause, target):
        self.inner, self.pause, self.target = inner, pause, target

    def send_bytes(self, data):
        self.target -= 1
        if not self.target:
            self.pause.wait()
        self.inner.send_bytes(data)


def work(descriptor, target, args, pause, phase):
    try:
        if pause is not None:
            if phase == "start":
                pause.wait()
            # For the toy input B,M,... : pause immediately after the chosen local commit.
            # Host's second request, sender's third reply (including START), reader's first reply.
            index, ordinal = {"host": (-2, 2), "sender": (2, 3), "reader": (2, 1)}[target.__name__]
            args = list(args)
            args[index] = Delayed(args[index], pause, ordinal)
        target(*args)
    finally:
        os.close(descriptor)


class Process:
    def __init__(self, group, target, args):
        self.group = group
        self.pause = group.pause if target.__name__ == group.role else None
        self.process = CTX.Process(target=work, args=(group.owner, target, args, self.pause, group.phase))
        self.closed = False

    def start(self):
        self.process.start()
        self.group.running.append(self)

    def is_alive(self):
        return not self.closed and self.process.is_alive()

    @property
    def exitcode(self):
        return self.process.exitcode

    def terminate(self):
        self.group.begin_stop()
        if self.pause and self.pause.arrived.is_set():
            # Controlled delayed cooperation. Do not treat a stop request as evidence of exit.
            self.pause.stop.set()
        elif self.is_alive():
            self.process.terminate()

    def join(self):
        until = self.group.until
        if not self.closed:
            self.process.join(None if until is None else max(0, until-perf_counter_ns())/1e9)

    def close(self):
        if not self.closed and not self.is_alive():
            self.process.close()
            self.closed = True


class Group:
    def __init__(self, root, role, phase):
        self.owner = Owner(root)
        self.role, self.phase = role, phase
        self.running, self.pipes = [], []
        self.pause = Pause() if role else None
        self.until = self.decision = None

    def Pipe(self, **kwargs):
        ends = CTX.Pipe(**kwargs)
        self.pipes.extend(ends)
        return ends

    def Process(self, target, args):
        return Process(self, target, args)

    def begin_stop(self):
        if self.until is None:
            self.decision = perf_counter_ns()
            self.until = self.decision+GRACE_NS

    def halt(self):
        self.begin_stop()
        for item in self.running:
            if item.is_alive():
                item.terminate()
        for pipe in self.pipes:
            pipe.close()
        for item in self.running:
            item.join()
            item.close()
        # Drop the controller's reference. Any remaining worker still owns the same lock.
        self.owner.close()

    def alive(self):
        return sum(worker.is_alive() for worker in self.running)

    def drain(self):
        if self.pause:
            self.pause.release.set()
        for item in self.running:
            if not item.closed:
                item.process.join(5)
                if item.is_alive():
                    item.process.kill()
                    item.process.join()
                item.close()
        self.owner.close()


class Limited:
    def __init__(self, pipe, deadline):
        self.pipe, self.deadline = pipe, deadline

    def recv_bytes(self):
        left = self.deadline-perf_counter_ns()
        if left <= 0 or not self.pipe.poll(left/1e9):
            raise Deadline("wait expired")
        data = self.pipe.recv_bytes()
        if perf_counter_ns() >= self.deadline:
            raise Deadline("late report")
        return data


class Attempt:
    def __init__(self, root, case, role=None, phase=None, budget=READY_NS):
        begin = perf_counter_ns()
        self.group = Group(root, role, phase)
        self.open, self.timeout = False, None
        self.begin, self.budget = begin, budget
        deadline = begin+budget
        original = start.ready

        def report(pipe, *args):
            return original(Limited(pipe, deadline), *args)

        try:
            with patch.object(engine, "CTX", self.group), patch.object(start, "ready", report):
                self.channel = start.Channel(root, case)
            if perf_counter_ns() >= deadline:
                raise Deadline("late readiness")
            self.open = True
        except Deadline:
            self.expired("start", begin, budget)
        except BaseException:
            self.group.halt()
            self.group.drain()
            raise

    def expired(self, phase, begin, budget):
        self.open = False
        self.group.halt()
        end = perf_counter_ns()
        self.timeout = dict(phase=phase, decision_ns=self.group.decision-begin,
                            cleanup_ns=end-self.group.decision, elapsed_ns=end-begin, alive=self.group.alive(),
                            late_ns=max(0, end-begin-budget-GRACE_NS))

    def step(self, index, op=None, budget=REPLY_NS):
        if not self.open:
            raise Refused("no admission")
        begin = perf_counter_ns()
        original = self.channel.rx
        try:
            self.channel.rx = Limited(original, begin+budget)
            result = self.channel.step(index, op)
            if result is None:
                raise Refused("worker ended without confirmation")
            return result
        except Deadline:
            self.expired("reply", begin, budget)
            return None
        finally:
            self.channel.rx = original

    def close(self):
        if not self.open:
            self.group.drain()
            return {}
        self.open = False
        try:
            return self.channel.close()
        finally:
            self.group.drain()
