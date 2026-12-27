import json,unittest
from .bridge import SIZES,emit,receive,verify
from .run import lock,HERE
from base64 import b64encode


class TestResults(unittest.TestCase):
    def test_remote(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(obj["source"],lock())
        rec = obj["timing"]
        self.assertEqual(rec["original"],sum(SIZES)*4)
        self.assertEqual(len(rec["send"]),2)
        self.assertEqual(len(rec["verify"]),2)
        self.assertEqual(sum(rec["phases_ms"]),rec["elapsed_ms"])
        self.assertEqual(rec["payload_bytes_per_second"],1000*rec["original"]//rec["elapsed_ms"])
        self.assertEqual(sum(t["kind"]=="start" for t in rec["calls"]),5)
        self.assertGreaterEqual(sum(t["kind"]=="read" for t in rec["calls"]),5)
        self.assertTrue(all(v["request_bytes"]>0 and v["observed_response_bytes"]>0 for v in rec["calls"]))
        receive_job = rec["receive"]
        self.assertNotIn("acks",receive_job)
        self.assertEqual(receive_job["frames"],12)
        self.assertEqual(receive_job["binary_in"],sum(s["binary"] for s in rec["send"]))
        self.assertEqual(receive_job["binary_out"],sum(s["binary"] for s in rec["verify"]))
        encoded = 0
        for slot,(s,v) in enumerate(zip(rec["send"],rec["verify"],strict=True)):
            self.assertNotIn("data",s)
            self.assertEqual(s["frames"],6)
            ack = receive(slot,emit(slot))
            self.assertEqual(v["confirmed"],verify(slot,ack))
            self.assertEqual(v["binary"],len(ack))
            encoded += 4*((s["binary"]+2)//3) + len(b64encode(ack))
        self.assertEqual(encoded,rec["encoded"])
