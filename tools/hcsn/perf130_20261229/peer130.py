"""Replacement entry point in an isolated copy of the pinned REG96 scripts."""
import os
from pathlib import Path
import sys
from time import monotonic_ns
from contextlib import ExitStack

import reg72_peer as original
from reg72_contract import start
from sample_peer_profile import REQUIRED, Peer, TEST, scope, usage
from lineage_source import wire
from transport130 import RX, TX, prepare, require


class ChargedActor(Peer):
    def read(self):
        packet = super().read()
        if packet[0] == "batch":
            require(not hasattr(self, "transport"), "duplicate assignment")
            start(self.ix, packet)
            # Runs strictly after receipt and fsync of this batch. Keep the
            # sealed fd alive in the driver, never pass it on to child CLIs.
            self.transport = self.stack.enter_context(prepare(self.mode, self.program, usage))
        return packet

    def send(self, packet):
        if packet[0] == "B":
            require(hasattr(self, "transport") and not hasattr(self, "before_b"), "first B")
            # Bound the send side only. Never subtract an actor wall clock
            # from a controller one.
            self.before_b = [monotonic_ns() - self.start, usage()]
        super().send(packet)


def main(role, label, ix, program, mode, pin):
    require(role in ("actor", "scorer") and mode in ("R", "T") and ix in (6, 8), "arm")
    require(Path(label).name == label and label.isalnum(), "label")
    os.umask(0o077)
    limits = {k: (scope() / k).read_text().strip() for k in REQUIRED}
    require(limits == REQUIRED and os.sched_getaffinity(0) == {1}, "service caps")
    require(not any(k in os.environ for k in (TX, RX)), "unexpected transport")
    root = Path(label)
    if role == "actor":
        require(all(os.environ.get("HEPTA_PUBLISHED_TEST_" + flag) == "1"
                    for flag in ("PAIR", "BLANKS", "TICKS")), "signed test flags")
        permitted = {"HEPTA_PUBLISHED_TEST_" + k for k in ("PAIR", "BLANKS", "TICKS")}
        require(not any(k.startswith("HEPTA_PUBLISHED_TEST_") and k not in permitted
                        for k in os.environ), "inherited sample")
        require(Path(program).is_absolute() and Path(program).is_file(), "test program")
        peer = ChargedActor(root)
        peer.program, peer.ix, peer.mode = program, ix, mode
    else:
        require(program == "none" and not any(k.startswith("HEPTA_PUBLISHED_TEST_")
                                             for k in os.environ), "scorer isolation")
        peer = Peer(root)
        labels = original.demo(ix)
    # The pin is supplied by each peer's own installation, checked before
    # each launch. Store its digest next to the durable protocol rows.
    peer.send(["ready", role, ix, limits, usage()])
    if role == "actor":
        with ExitStack() as peer_stack:
            peer.stack = peer_stack
            original.act(peer, ix, [program, "--exact", TEST, "--nocapture"])
        details = dict(arm=mode, pin=pin, before_B=peer.before_b, template=peer.transport)
    else:
        original.evaluate(peer, ix, labels)
        details = dict(arm=mode, pin=pin)
    with (root / "charge.json").open("xb") as out:
        out.write(wire(details))
        out.flush()
        os.fsync(out.fileno())
    peer.send(["end", role, ix, usage()])
    peer.trace.close()


if __name__ == "__main__":
    from prepare130 import verify_installation
    role, label, ix, program, arm, expected = sys.argv[1:]
    verify_installation(role, program, expected)
    main(role, label, int(ix), program, arm, expected)
