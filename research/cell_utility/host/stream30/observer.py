"""Trusted host side only. No model calls, executable actions, history import or tracing."""
from contextlib import contextmanager
from importlib.metadata import version

from prefix import root
from stream_owner import require
from ..adapter.live import VisibleRun
from ..adapter.projection import Exporter, field

SDK = "0.30.0"


class Projection30(Exporter):
    @classmethod
    def for_sdk(cls, channel, agent):
        with channel.guarded():
            require(version("openai-agents") == SDK and version("openai") == "3.76.1", "SDK pair")
            from agents import Agent, __version__
            require(__version__ == SDK and isinstance(agent, Agent), "installed SDK")
            require(not channel.endpoint.cues, "no text features")
            return cls(channel, agent)


def attach(endpoint, agent, source, group, *, grant, trial=0, teach=False, input_approved=False):
    """Return an observer and its first optional shadow hint. The supplied lease is single-purpose."""
    require(input_approved is True and type(teach) is bool, "explicit input and mode")
    channel = endpoint.start(source, group, trial, **({"learn": grant} if teach else {"shadow": grant}))
    with channel.guarded():
        observer = Batch(VisibleRun(Projection30.for_sdk(channel, agent)))
        initial = observer.live.begin(accepted=True)
        return observer, initial


class Batch:
    """Offsets count RunItemStreamEvent objects only. Keep this local to one authorized stream."""
    def __init__(self, live):
        self.live = live
        self.channel = live.sink.channel
        self.identity = self.channel.run
        self.count = self.retry_items = 0
        self.busy = False

    def stop(self):
        self.live.abort()

    @contextmanager
    def _guard(self):
        try:
            require(not self.busy, "nested packet")
            self.busy = True
            with self.channel.guarded():
                yield
        except BaseException:
            self.stop()
            raise
        finally:
            self.busy = False

    def deliver(self, identity, first, packet):
        """Each tuple contains (approved, zero-argument item supplier). No raw-delta lane."""
        with self._guard():
            require(type(identity) is str and identity == self.identity, "wrong stream")
            require(type(first) is int and 0 <= first <= self.count, "offset")
            require(type(packet) is tuple and 0 < len(packet) <= 16 and first+len(packet) <= 510,
                    "packet bounds")
            last = None
            for i, (approved, read) in enumerate(packet, first):
                require(approved is True, "host refused item")
                self.channel.check()
                if i < self.count:
                    with self.live._scope(True):
                        item = self.live._compact(read())
                        require(root(item["item"]["raw_item"]) == self.live.items[i],
                                "conflicting structural retry")
                    self.retry_items += 1
                else:
                    require(i == self.count, "stream gap")
                    last = self.live.push(read, accepted=True)
                    self.count += 1
                self.channel.check()
            # A replay never emits a hint twice. Older positions within a batch are already past.
            return last

    def finish(self, supplier, *, drained=False, terminal_approved=False, success=False,
               cancelled=True):
        """Explicitly attest host cancellation, complete consumption and successful terminal work."""
        try:
            with self._guard():
                require(drained is True and terminal_approved is True and cancelled is False
                        and success is True, "terminal not approved")
                run = supplier()
                self.channel.check()
                require(field(run, "checkpoint_reason") is None and field(run, "_cancel_mode") == "none",
                        "paused or cancelled")
                return self.live.finish(lambda: run, accepted=True, success=True)
        finally:
            self.stop()
