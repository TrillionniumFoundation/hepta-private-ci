"""Instrument existing reception and delivery at the boundaries of the actual local calls."""
import gc
from time import perf_counter_ns as now, process_time_ns as cpu

from stream_owner import require
from ..envelope.channel import Client, Receiver


class Clocked(Client):
    def __init__(self, executor, path, owner, source, mode, arm):
        super().__init__(executor, Receiver(path, owner, source), arm)
        self.call("listen", mode)
        self.entries, self.applied, self.generated = [], [], []
        self.site = self.receiver.site
        self.watch()

    def watch(self):
        # The ordered executor never has two outstanding service tasks.
        read = self.site.policy.read
        confirm = self.site.confirm
        demand = self.site.demand

        def choice(*args):
            method = read(*args)
            self.entries[-1][2] = now()
            return method

        def accepted(*args):
            result = confirm(*args)
            self.applied.append(now())
            return result

        def observed(t, entry, key, version, values, requested):
            self.entries[-1][3] = requested
            pending = self.site.cache.get(key)
            if pending is not None:
                self.entries[-1][4] = pending.prepared
            return demand(t, entry, key, version, values, requested)

        self.site.policy.read = choice
        self.site.confirm = accepted
        self.site.demand = observed

    def release(self):
        # Restore original descriptors even for an interrupted application.
        del self.site.policy.read
        del self.site.confirm
        del self.site.demand

    def submit(self, op, *args):
        if op == "issue":
            self.entries.append([args[0].version, 0, 0, 0, 0])
        elif op == "propose":
            self.entries[-1][1] = now()
        return super().submit(op, *args)

    def dispatch(self, prefix=None):
        self.generated.append(self.held[1])
        return super().dispatch(prefix)

    def measure(self):
        return ordering(self.entries, self.generated, self.applied, self.elapsed)


def ordering(entries, generated, applied, elapsed):
    require(len(entries) == len(generated) == len(applied) == len(elapsed), "receipt count")
    gaps = chosen = stale = unreturned = late_apply = late_ack = 0
    wait = peak = slack = late_choice = ready = pending_at_entry = 0
    for i, (version, offered, decision, requested, prepared) in enumerate(entries):
        require(requested and generated[i] <= applied[i] <= generated[i]+elapsed[i], "clock order")
        if not i or entries[i-1][0] != version:
            continue
        gaps += 1
        prior, received = applied[i-1], generated[i-1]+elapsed[i-1]
        late_apply += int(prior > requested)
        late_ack += int(received > requested)
        if not decision:
            continue
        require(0 < offered <= decision and (not prepared or prepared >= decision), "forecast clock")
        chosen += 1
        stale += int(prior > decision)
        unreturned += int(received > decision)
        pending_at_entry += int(prior > offered)
        wait += decision-offered
        peak = max(peak, decision-offered)
        slack += requested-decision
        late_choice += int(decision > requested)
        ready += int(0 < prepared < requested)
    require(stale == 0, "new decision before prior evidence")
    return [gaps, chosen, stale, unreturned, late_apply, late_ack, wait, peak, slack,
            late_choice, ready, pending_at_entry, sum(b-a for a, b in zip(generated, applied, strict=True))]


class Cycles:
    def __init__(self, manual):
        self.manual = manual
        self.counts = [0]*7

    def tick(self, phase, details):
        if phase == "start":
            self.begin = now(), cpu()
            return
        duration, usage = now()-self.begin[0], cpu()-self.begin[1]
        self.counts[details["generation"]] += 1
        self.counts[3] += details["collected"]
        self.counts[4] += duration
        self.counts[5] += usage
        self.counts[6] = max(self.counts[6], duration)

    def __enter__(self):
        require(gc.isenabled(), "require default automatic collection")
        if self.manual:
            gc.disable()
        gc.callbacks.append(self.tick)
        return self

    def __exit__(self, *exc):
        try:
            if self.manual:
                gc.collect()
        finally:
            gc.callbacks.remove(self.tick)
            if self.manual:
                gc.enable()
