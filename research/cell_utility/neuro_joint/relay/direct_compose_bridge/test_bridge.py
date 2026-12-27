import unittest
from .bridge import emit,receive,verify,process


class Test(unittest.TestCase):
    def test_round_trip(self):
        for i in (0,1):
            frames = emit(i)
            self.assertEqual(verify(i,receive(i,frames)),6)
            with self.assertRaises(ValueError):
                receive(1-i,frames)
            with self.assertRaises(ValueError):
                receive(i,frames+b"x")
            with self.assertRaises(ValueError):
                verify(i,receive(1-i,emit(1-i)))

    def test_bad_length(self):
        for i in (0,1):
            with self.assertRaises(ValueError):
                receive(i,emit(i)[:-1])

    def test_job(self):
        packets = [process(dict(action="send",slot=i))["data"] for i in (0,1)]
        reply = process(dict(action="receive",packets=packets))
        self.assertEqual(reply["frames"],12)
        for i,receipt in enumerate(reply["acks"]):
            self.assertEqual(process(dict(action="verify",slot=i,receipt=receipt))["confirmed"],6)
