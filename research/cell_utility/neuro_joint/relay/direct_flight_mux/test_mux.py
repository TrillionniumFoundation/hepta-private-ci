from io import BytesIO
import socket
import unittest
from ..direct_flight_rank import rank
from .code import Code, PROFILES, END
from .channel import Coded
from .verify import stale, coverage


class Mux(unittest.TestCase):
    def test_prefixes(self):
        for n in (144, 576):
            for profile in PROFILES:
                code = Code.make(n, profile)
                counts = coverage(n, profile)
                self.assertEqual(sum(counts), code.period*256)
                self.assertEqual(counts[code.width-1], code.short)
                self.assertLessEqual(counts[0]*65536+counts[1]*256+counts[2], 256**3-256)
                self.assertRaises(ValueError, code.header, n+1, 0)
                self.assertRaises(ValueError, code.header, 1, 256)
                self.assertRaises(ValueError, code.tag, 1, BytesIO(END).read)
                # Check every unused complete word in the long-code interval.
                start = code.period*256+255*code.short
                for x in range(start, min((65535+1)*256, 256**(code.width+1))):
                    phase = (x-255*code.short) % code.period
                    self.assertRaises(ValueError, code.tag, phase+1,
                                      BytesIO(x.to_bytes(code.width+1, "big")).read)

    def test_payloads(self):
        for n in (144, 576):
            for mode in PROFILES:
                code = Code.make(n, mode)
                for k, maximum in enumerate(rank.TOTAL):
                    for x in {0, maximum-1}:
                        mask = rank.restore(k, x)
                        packet = code.encode(n, mask)
                        self.assertEqual(code.decode(n, packet), mask)
                        self.assertEqual(packet.endswith(rank.packet(n, mask)[3:]), True)
                        for offset in range(len(packet)):
                            self.assertRaises(ValueError, code.decode, n, packet[:offset])
                        self.assertRaises(ValueError, code.decode, n, packet+bytes(1))

    def test_offsets(self):
        for n in (144, 576):
            for mode in PROFILES:
                code = Code.make(n, mode)
                self.assertEqual(stale(n, mode)["rejected"], int(code.period == n))
                for i in range(1, n+1):
                    frame = code.encode(i, 15)
                    for j in range(1, n+1):
                        if (i-j) % code.period:
                            self.assertRaises(ValueError, code.decode, j, frame)
                        else:
                            self.assertEqual(code.decode(j, frame), 15)

    def test_interruption(self):
        for mode in PROFILES:
            code = Code.make(144, mode)
            for terminal in (END, END[:1], b"", code.encode(144, 1), b"FS02"):
                a, b = socket.socketpair()
                with a, b:
                    r = Coded(a, 0, 1, {}, mode, 144)
                    for k in range(1, 145):
                        r.path.accept(k)
                        r.path.propose(k)
                    b.sendall(terminal)
                    b.shutdown(socket.SHUT_WR)
                    if terminal == END:
                        r.finish()
                        self.assertEqual(r.path.confirmed, 144)
                    else:
                        self.assertRaises((ValueError, EOFError), r.finish)
                        self.assertEqual(r.path.confirmed, 143)
                        self.assertEqual(r.path.summary()[-2:], [1, 1])
