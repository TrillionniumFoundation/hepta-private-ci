"""Protocol vectors shared with hepta-ndu/src/modality_portfolio_protocol_tests.rs."""

import os
import unittest

from mp1 import Trace, digest


def hashes(hex_bytes):
    return [s * 32 for s in hex_bytes.split()]


INITIAL = hashes("11 22 33 44")
IMAGE = hashes("11 22 55 44")
TEXT = hashes("66 22 55 44")
OUTPUTS = hashes("aa bb cc dd")
J0 = "e7b489d5c98820d86aca2c7b470ff1598ba06432e735df927bfe143d647793cd"
J1 = "ebdfe2754f11f7ec40f0c3dfcfa79843328f66f9fd755abdad276fa120ecb41f"
J2 = "d34cf00f98da2a7982b026ebdccd38450da5f2f16ea8d1913667f028a7c4ce44"
JO = "2ba9b9c3d83a8fdbdb43745e4f5e6ea324f7de59c44001257ee39f2499e774b0"


def start():
    return Trace(7, 2, "ab" * 32, INITIAL)


def reference():
    t = start()
    t.choose([-3, -2, -1.5, -1, -2.25])
    t.refined(IMAGE)
    t.choose([-3, -0.5, -2, -1, -1.5])
    t.refined(TEXT)
    t.choose([-0.4, 0, 0, 0, 0])
    t.emitted(OUTPUTS)
    return t


class MP1Tests(unittest.TestCase):
    def test_rust_vectors(self):
        t = reference()
        self.assertEqual((t.counts, t.remaining, t.version, t.joint), ((1, 0, 1, 0), 0, 3, J2))
        lines = [s.split("\t") for s in t.tsv().splitlines()]
        self.assertEqual([len(row) for row in lines], [22, 20, 9, 20, 9, 20, 13])
        self.assertEqual([lines[i][4] for i in (1, 3, 5, 6)], [J0, J1, J2, J2])
        names = " ".join(f"{name} {item}" for name, item in
                         zip(("text", "audio", "image", "video"), OUTPUTS))
        replay = "\n".join([
            f"MP1 OK INIT 7 0 347648 0 0 0 0 0 ready {J0}",
            f"MP1 OK CHOOSE 7 1 338944 1 0 0 1 0 await_refinement {J0} REFINE_image -1.00000000000000000e0",
            f"MP1 OK REFINED 7 1 338944 1 0 0 1 0 ready {J1}",
            f"MP1 OK CHOOSE 7 2 330240 2 1 0 1 0 await_refinement {J1} REFINE_text -5e-1",
            f"MP1 OK REFINED 7 2 330240 2 1 0 1 0 ready {J2}",
            f"MP1 OK CHOOSE 7 3 0 2 1 0 1 0 await_outputs {J2} EMIT -4.00000000000000022e-1",
            f"MP1 OK EMITTED 7 3 0 2 1 0 1 0 sealed {J2} {names} {JO}",
        ]).replace(" ", "\t")
        t.verify(replay)
        for bad in (replay.replace(JO, J0), replay.replace("338944", "338945"),
                    replay.replace("-5e-1", "5e-1"), replay + "\nextra"):
            with self.assertRaises(ValueError):
                t.verify(bad)

    def test_invalid_inputs(self):
        for bad in (0, -1, 2**64, True):
            with self.assertRaises(ValueError):
                Trace(bad, 0, digest(b"Q"), INITIAL)
        for bad in ("00" * 32, "AA" * 32, "a" * 63, "g" * 64):
            with self.assertRaises(ValueError):
                Trace(1, 0, bad, INITIAL)
        with self.assertRaises(ValueError):
            Trace(1, 8, digest(b"Q"), INITIAL)
        with self.assertRaises(ValueError):
            Trace(1, 0, digest(b"Q"), INITIAL[:3])
        t = start()
        for bad in ([0] * 4, [float("nan")] * 5, [float("inf")] * 5):
            with self.assertRaises(ValueError):
                t.choose(bad)
        self.assertEqual(t.version, 0)

    def test_pending_and_ineligible(self):
        t = start()
        for i in range(2):
            self.assertEqual(t.choose([0, 1, 1, 1, 1]), 1)
            with self.assertRaises(ValueError):
                t.choose([0] * 5)
            with self.assertRaises(ValueError):
                t.refined(IMAGE)
            with self.assertRaises(ValueError):
                t.emitted(OUTPUTS)
            with self.assertRaises(ValueError):
                t.tsv()
            t.refined([digest(bytes([i])), *INITIAL[1:]])
        with self.assertRaises(ValueError):
            t.choose([-1, 1, 0, 0, 0])
        self.assertEqual(t.choose([-1, 0, 0, 0, 0]), 0)
        with self.assertRaises(ValueError):
            t.refined(INITIAL)
        t.emitted(OUTPUTS)
        with self.assertRaises(ValueError):
            t.choose([0] * 5)

    def test_tie_and_reserve(self):
        t = start()
        self.assertEqual(t.choose([0, 1e-12, 0, 0, 0]), 0)
        t.emitted(OUTPUTS)
        self.assertEqual(t.remaining, 17408)
        t = start()
        self.assertEqual(t.choose([0, 0, 0, 0, 2e-12]), 4)

    @unittest.skipUnless(os.environ.get("MP1_BINARY"), "set MP1_BINARY to the built Rust owner")
    def test_compiled_mp1(self):
        reference().replay(os.environ["MP1_BINARY"])


if __name__ == "__main__":
    unittest.main()
