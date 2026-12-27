import unittest

from .state import Receiver, HEADER, MAP, PART, CATALOG, REV
from .writer import respond


Q = bytes(range(1, 7))
GOOD = (Q+b"\0")*4
BAD = (Q+b"\1")*4
SOURCE = BAD+GOOD


class TestReceiver(unittest.TestCase):
    def test_order_and_withdrawal(self):
        m = Receiver()
        m.open(1, 1)
        for s in range(3):
            directory, first, second = respond(s, SOURCE, m.poll("push", s))
            self.assertEqual(m.receive(s, first), "reject")
            self.assertEqual(m.receive(s, directory), "applied")
            self.assertEqual(m.receive(s, first), "applied")
            self.assertEqual(m.receive(s, second), "applied")
            self.assertEqual(m.receive(s, first), "repeat")
            self.assertEqual(m.receive(s, first[:7]+GOOD), "reject")
        self.assertIs(m.predict(Q), False)
        m.open(1, 3)
        self.assertEqual(m.receive(2, directory), "late")
        for s in range(3):
            data, = respond(s, SOURCE, m.poll("have", s))
            self.assertEqual(m.receive(s, data), "applied")
            self.assertEqual(m.cells[s*2:s*2+2], [None, GOOD])
            self.assertEqual(m.receive(s, data), "repeat")
            self.assertEqual(m.receive(s, data[:5]+CATALOG.pack(1, 1, 3)), "reject")
            if s != 2:
                self.assertIsNone(m.predict(Q))
        self.assertIs(m.predict(Q), True)
        m.open(1, 5)
        for s in range(3):
            data, body = respond(s, SOURCE, m.poll("have", s))
            self.assertEqual(m.receive(s, data), "applied")
            self.assertEqual(m.receive(s, body[:5]+REV.pack(1)+BAD), "reject")
            self.assertEqual(m.receive(s, body[:7]+bytes(28)), "reject")
            self.assertIsNone(m.predict(Q))
            self.assertEqual(m.receive(s, body), "applied")
        self.assertIs(m.predict(Q), False)

    def test_reboot_and_generation(self):
        m = Receiver()
        m.open(1, 1)
        m.open(1, 5)
        for s in range(3):
            for item in respond(s, SOURCE, m.poll("push", s)):
                self.assertEqual(m.receive(s, item), "applied")
        saved = m.checkpoint()
        self.assertEqual(len(saved), 19)
        m = Receiver(saved)
        self.assertEqual(m.receive(2, item), "reject")
        self.assertIsNone(m.predict(Q))
        with self.assertRaises(ValueError):
            m.open(1, 5)
        m.open(1, 6)
        old = HEADER.pack(MAP, 1, 6)+CATALOG.pack(2, 1, 2)
        self.assertEqual(m.receive(0, old), "reject")
        for s in range(3):
            data, = respond(s, SOURCE, m.poll("pull", s))
            self.assertEqual(m.receive(s, data), "applied")
            for i in range(2):
                frame, = respond(s, SOURCE, m.fetch(s, i))
                self.assertEqual(m.receive(s, frame), "applied")
        self.assertIs(m.predict(Q), False)
        m.open(2, 1)
        self.assertEqual(m.receive(2, data), "late")
        self.assertEqual(m.receive(2, frame), "late")
        self.assertIsNone(m.predict(Q))
        with self.assertRaises(ValueError):
            m.open(65536, 1)

    def test_without_fence(self):
        # A reset query number plus a lost generation makes a correctly formed
        # earlier reply indistinguishable from a legitimate new one.
        old, new = Receiver(), Receiver()
        old.open(1, 1)
        new.open(1, 1)
        for s in range(3):
            for packet in respond(s, SOURCE, old.poll("push", s)):
                self.assertEqual(old.receive(s, packet), "applied")
            for packet in respond(s, GOOD+GOOD, new.poll("push", s)):
                self.assertEqual(new.receive(s, packet), "applied")
        self.assertFalse(old.predict(Q))
        self.assertTrue(new.predict(Q))

    def test_per_slot_operation(self):
        m = Receiver()
        m.open(1, 1)
        decline = HEADER.pack(PART+1, 1, 1)+REV.pack(1)+BAD
        directory = HEADER.pack(MAP, 1, 1)+CATALOG.pack(1, 1, 3)
        self.assertEqual(m.receive(1, directory), "reject")
        self.assertEqual(m.receive(0, directory), "applied")
        self.assertEqual(m.receive(0, decline), "applied")
        self.assertEqual(m.receive(0, decline+b"x"), "reject")
        m.open(1, 2)
        next_dir = HEADER.pack(MAP, 1, 2)+CATALOG.pack(1, 2, 3)
        self.assertEqual(m.receive(0, next_dir), "applied")
        self.assertIsNone(m.cells[1])
        self.assertTrue(all(v == 0 for v in m.tally))


if __name__ == "__main__":
    unittest.main()
