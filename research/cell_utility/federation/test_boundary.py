from contextlib import closing
from pathlib import Path
import socket
import tempfile
import unittest

from prefix import encoded, root
from withdrawal.authority import Refused, Service
from .admission import BASE, MODEL_BYTES, admit, make_plan, package, release
from .blocks import digest, pack, stats
from .selection import overlap
from .transport import CAP, FRAME, PIN, Peer, Wire, registration, traffic
from .workers import verify_feedback


def echo(wire, manifest):
    header, body = wire.receive()
    wire.send(dict(pin=root(manifest), origin=header), body[::-1])


class BoundaryTests(unittest.TestCase):
    def test_socket_meter_round_trip_real_process(self):
        request = {"example": 1}
        reply = {"pin": PIN, "origin": request}
        with closing(Peer(echo)) as client:
            client.send(request, b"sample")
            self.assertEqual(client.receive(), (reply, b"elpmas"))
            costs = traffic(client.traffic)
        self.assertEqual(costs["bytes"], 2 * FRAME.size + 12 + len(encoded(request)) + len(encoded(reply)))

    def test_closed_or_malformed_stream(self):
        a, b = socket.socketpair()
        with a, b:
            w = Wire(a)
            b.sendall(FRAME.pack(1, CAP))
            with self.assertRaisesRegex(ValueError, "invalid length"):
                w.receive()
            b.sendall(FRAME.pack(2, 1) + b"{}")
            b.shutdown(socket.SHUT_WR)
            with self.assertRaisesRegex(EOFError, "disconnected"):
                w.receive()

    def test_unchanged_label_count_does_not_prove_same_selection(self):
        self.assertEqual(overlap(["x", "x", "y"], ["x", "y", "y"]),
                         dict(common=2, former_only=1, new_only=1))

    def test_same_block_wrong_parent_and_wrong_records(self):
        base = stats([("task", 0, (0,) * 64, 0)])
        block = stats([("account", 1, (0,) * 64, 2)])
        body = pack(block)
        parent = digest(pack(base))
        meta = dict(records="first", rows=1, block=digest(body))
        manifest = {"feedback": {parent: meta}}
        valid = dict(parent=parent, meta=meta)
        self.assertEqual(pack(verify_feedback(manifest, base, valid, body)), body)
        for response in (dict(valid, parent="other"), dict(valid, meta=dict(meta, records="other"))):
            with self.assertRaisesRegex(ValueError, "lineage"):
                verify_feedback(manifest, base, response, body)

    def test_reject_old_or_relabelled_bytes_and_release_after_update(self):
        manifest = registration()
        with self.assertRaisesRegex(Refused, "unregistered"):
            make_plan(dict(manifest, slots=[]))
        with tempfile.TemporaryDirectory() as tmp, closing(
                Service(Path(tmp) / "db", make_plan(manifest), initialize=True)) as service:
            old = service.view()
            service.commit(7, 2, old)
            current = service.update(old, "claude")
            with self.assertRaisesRegex(Refused, "stale"):
                release(service, old, 1)
            meta, body = package({BASE[0]: [[[0] * 65] * 8] * 3}, current, 2)
            self.assertEqual(len(body), MODEL_BYTES)
            for header, payload, reason in (
                (dict(meta, pin="different"), body, "wrong registration"),
                (dict(meta, view=vars(old)), body, "old view"),
                (dict(meta, names=["reconstructed"]), body, "wrong dependency"),
                (meta, body[:-1], "wrong bundle"),
                (meta, body, "wrong coefficients"),
            ):
                with self.assertRaisesRegex(Refused, reason):
                    admit(service, manifest, header, payload)
            self.assertEqual(service.db.execute("SELECT nonce FROM admissions").fetchall(), [(2,)])
