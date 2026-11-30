"""Real durable files with manufactured deterministic entropy; no OS draws or graphs."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import cloud_assembly as A
from test_cloud_assembly import fixture
import upper_draw as D
import draw_capacity as C

FIELDS=["schema","deadline","initial_budget","target_tick","duration","drive","reliability",
        "read_price","read_delay","prior_distance","latency_price","repair_price","failure_probability"]


def inputs():
    history=D.U.canonical(sorted(hashlib.sha256(("old"+str(i)).encode()).hexdigest() for i in range(4276)))+b"\n"
    entropy=b"".join(hashlib.sha256(("seed"+str(i)).encode()).digest() for i in range(2048))
    identity=dict(controller_request_sha256="a"*64,protocol_sha256="b"*64,scientific_protocol_sha256="c"*64)
    return history,entropy,identity


class DrawControls(unittest.TestCase):
    def test_one_call_after_intent_all2048_and_four_actual_partitions(self):
        history,entropy,identity=inputs();acks=[];original=D.save;work={}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            def save(*a):
                result=original(*a);acks.append(a[0].name);return result
            def one_draw(n):
                self.assertEqual(n,65536);self.assertEqual(acks,["DRAW_INTENT.json"]);return entropy
            with patch.object(D,"save",side_effect=save),patch.object(D.os,"urandom",side_effect=one_draw) as random:
                result=D.seal(root,history,D.pin(history),"d"*64,FIELDS,identity,work)
            self.assertEqual(random.call_count,1);self.assertEqual(work["entropy_calls_completed"],1)
            self.assertEqual(work["public_samplers_completed"],2048);self.assertTrue(result["all_schedules_durably_sealed"])
            rows=json.loads((root/"WORLDS_FROZEN.json").read_bytes())["cases"]
            self.assertEqual(len(rows),2048);self.assertEqual(result["entropy"],D.pin(entropy))
            for i,part in enumerate(result["partitions"]):
                raw=(root/("PARTITION_"+str(i)+".json")).read_bytes()
                self.assertEqual(raw,D.U.canonical(rows[512*i:512*(i+1)])+b"\n")
                self.assertEqual(D.pin(raw),dict(bytes=part["schedule_rows_bytes"],sha256=part["schedule_rows_sha256"]))
            self.assertEqual(result["model_forwards"],0);self.assertEqual(acks[-1],"DRAW_SEAL.json")

    def test_collision_preserves_original_entropy_and_two_returned_rows(self):
        history,_,identity=inputs();work={}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with patch.object(D.os,"urandom",return_value=bytes(65536)) as random:
                with self.assertRaisesRegex(ValueError,"collision|rejected"):D.seal(root,history,D.pin(history),"d"*64,FIELDS,identity,work)
            self.assertEqual(random.call_count,1);self.assertFalse((root/"DRAW_SEAL.json").exists())
            self.assertEqual((root/"ENTROPY.bin").read_bytes(),bytes(65536))
            self.assertEqual(len(json.loads((root/"SCHEDULE_PREFIX.json").read_bytes())),2)

    def test_table_write_failure_keeps_complete_returned_schedule_prefix(self):
        history,entropy,identity=inputs();original=D.save;work={}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            def fail(path,*args):
                if path.name=="WORLDS_FROZEN.json":raise OSError("manufactured write failure")
                return original(path,*args)
            with patch.object(D,"save",side_effect=fail),patch.object(D.os,"urandom",return_value=entropy) as random:
                with self.assertRaisesRegex(OSError,"write failure"):D.seal(root,history,D.pin(history),"d"*64,FIELDS,identity,work)
            self.assertEqual(random.call_count,1);self.assertEqual(len(json.loads((root/"SCHEDULE_PREFIX.json").read_bytes())),2048)
            self.assertFalse((root/"DRAW_SEAL.json").exists());self.assertEqual(work["entropy_calls_completed"],1)

    def test_old_attempt_and_bad_history_never_call_entropy_or_modify_old_directory(self):
        history,_,identity=inputs()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/"DRAW_INTENT.json").write_bytes(b"original")
            with patch.object(D.os,"urandom",side_effect=AssertionError("new entropy")):
                with self.assertRaises(FileExistsError):D.seal(root,history,D.pin(history),"d"*64,FIELDS,identity,{})
                with self.assertRaises(ValueError):D.seal(root,b"[]",D.pin(b"[]"),"d"*64,FIELDS,identity,{})
            self.assertEqual({p.name:p.read_bytes() for p in root.iterdir()},{"DRAW_INTENT.json":b"original"})

    def test_complete_known_inputs_upper_bound_covers_actual_renderer(self):
        args=fixture();bootstrap=Path(A.__file__).with_name("cloud_bootstrap.py").read_bytes();work={}
        names=("protocol_raw","cohort_raw","history_raw","heads_raw","parents","bundle_raw")
        estimate=C.check(**{n:args[n] for n in names},location=args["bundle_location"],bootstrap=bootstrap,work=work)
        report,_=A.assemble(**args,work={})
        self.assertEqual(work["preentropy_prototypes_parsed"],4)
        for upper,actual in zip(estimate["cases"],report["jobs"]):
            self.assertGreaterEqual(upper["upper_code_bytes"],actual["code"]["bytes"])
            self.assertLessEqual(upper["upper_code_bytes"],262144)
