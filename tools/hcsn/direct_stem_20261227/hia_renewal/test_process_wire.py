"""Finite framing controls; no process, reference Cell or native execution."""
import os
from pathlib import Path
import tempfile
import unittest

from .native_renewal import durable_json, exception_record
from . import process_wire as wire
from . import process_worker as worker


class ProcessWireTests(unittest.TestCase):
    def setUp(self):
        target = os.environ.get("HEPTA_PROCESS_WIRE_CASES")
        self.temporary = None
        if target:
            self.directory = Path(target)/self._testMethodName
            self.directory.mkdir(parents=True,exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.evidence = dict(native_FFI_calls=0,reference_Cell_evaluations=0,processes_spawned=0)

    def tearDown(self):
        durable_json(self.directory/"CASE.json",self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def test_split_frames_reassemble_without_changing_values(self):
        packets = [wire.envelope("ready","a"*32,0,k,request_sha256="b"*64) for k in (0,1)]
        raw = b"".join(wire.encoded(value) for value in packets)
        reader = wire.FrameReader()
        returned = []
        for start,end in ((0,3),(3,len(raw)-1),(len(raw)-1,len(raw))):
            returned.extend(reader.feed(raw[start:end]))
        reader.finish()
        self.assertEqual([item[0] for item in returned],packets)
        self.assertEqual(b"".join(item[1] for item in returned),raw)
        self.assertEqual(reader.frames,2)
        self.assertEqual(reader.total_bytes,len(raw))
        self.evidence.update(frames=reader.frames,bytes=reader.total_bytes)

    def test_duplicate_JSON_keys_are_not_canonical(self):
        raw = b'{"kind":"ready","kind":"result"}\n'
        with self.assertRaisesRegex(wire.WireError,"canonical_object") as caught:
            wire.decoded(raw)
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_oversized_unterminated_frame_is_bounded(self):
        reader = wire.FrameReader()
        with self.assertRaisesRegex(wire.WireError,"unterminated_frame_limit") as caught:
            reader.feed(b"x"*wire.MAX_FRAME_BYTES)
        self.evidence.update(expected_refusal=exception_record(caught.exception),
                             bytes_retained_in_reader=reader.total_bytes)

    def test_other_slot_and_boolean_clock_are_rejected(self):
        packet = wire.envelope("result","a"*32,0,0,result=[1,2])
        with self.assertRaisesRegex(wire.WireError,"envelope_identity"):
            wire.identity(packet,"result","a"*32,1,0,{"result"})
        packet["task"] = False
        with self.assertRaisesRegex(wire.WireError,"envelope_identity") as caught:
            wire.identity(packet,"result","a"*32,0,0,{"result"})
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_worker_payload_clock_and_boolean_guards_before_execution(self):
        q = 1 << 24
        location = dict(owner="c"*32,transition=0,worker=0,cell=0,
                        logical_version="d"*64,executed_version="e"*64)
        payload = dict(state=[q//4,3*q//4],coefficients=[q//2,0,q//4,q//2,q//4],location=location)
        state,coefficients,returned = worker.validate_payload(payload,0,0,"c"*32)
        self.assertEqual(state,tuple(payload["state"]))
        self.assertEqual(coefficients,tuple(payload["coefficients"]))
        self.assertEqual(returned,location)
        payload["state"][0] = True
        with self.assertRaisesRegex(wire.WireError,"word_domain") as caught:
            worker.validate_payload(payload,0,0,"c"*32)
        self.evidence["expected_refusal"] = exception_record(caught.exception)

    def test_partial_EOF_is_retained_and_rejected(self):
        reader = wire.FrameReader()
        self.assertEqual(reader.feed(b'{"kind":'),[])
        with self.assertRaisesRegex(wire.WireError,"partial_frame_at_EOF") as caught:
            reader.finish()
        self.assertEqual(bytes(reader.buffer),b'{"kind":')
        self.evidence.update(expected_refusal=exception_record(caught.exception),partial_bytes=reader.total_bytes)


if __name__=="__main__":
    unittest.main()
