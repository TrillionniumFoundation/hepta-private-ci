"""Actual bounded file checkpoints on manufactured original-evaluator inputs."""
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import exact_dag_certificate as E
import value_graph as VG
import paired_world as P
from test_paired_world import fixture
import world_journal as J


def invoke(path,mode=None):
    graph,H,heads,pins=fixture();work={};prefix={}
    journal=J.Journal(path,0,graph["public"],work)
    journal.register("graph",graph);journal.checkpoint("GRAPH_COMPLETED",None)
    journal.register("features",np.zeros((3,85),dtype=np.float64));journal.checkpoint("FEATURES_COMPLETED",None)
    journal.register("hidden",H);journal.checkpoint("HIDDEN_COMPLETED",None)
    original=VG.evaluate;calls=[];fail_ack=[False];real_sync=os.fsync
    def evaluate(*args):
        calls.append(1)
        if len(calls)==3 and mode=="hard_exit":os._exit(23)
        if len(calls)==3 and mode=="third_policy":raise ArithmeticError("manufactured third policy")
        return original(*args)
    def sink(value):
        fail_ack[0]=(mode=="lost_ack" and value["checkpoint"]["stage"]=="HEAD_COMPLETED"
            and value["checkpoint"]["arm"]==P.ARMS[2])
        journal(value)
    def sync(fd):
        real_sync(fd)
        if fail_ack[0]:raise OSError("manufactured fsync acknowledgement lost")
    returned=error=None
    try:
        with patch.object(VG,"evaluate",evaluate),patch.object(J.os,"fsync",sync):
            returned=P.evaluate_world(graph,H,heads,pins,"IID",VG,E,work,prefix=prefix,sink=sink)
    except (ArithmeticError,OSError) as exc:error=exc
    finally:journal.close()
    return returned,error,work,prefix,journal


class JournalControls(unittest.TestCase):
    def setUp(self):
        self.before=dict(VG.WORK);VG.WORK.update({k:0 for k in VG.WORK})

    def tearDown(self):VG.WORK.clear();VG.WORK.update(self.before)

    def read(self,path):return J.recover(Path(path).read_bytes(),{})

    def prefix(self,path):
        record=self.read(path);self.assertEqual(record["tail"],"COMPLETE")
        return record["checkpoint"]["prefix"]

    def test_complete_full_arrays_and_construction_without_additional_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"CURRENT_WORLD.bin"
            returned,error,work,_,_=invoke(path);record=self.read(path);state=record["checkpoint"]
            self.assertIsNone(error);self.assertEqual(state["stage"],"WORLD_COMPLETED")
            self.assertEqual(state["construction"]["features"].shape,(3,85))
            result,arrays=returned
            self.assertEqual(state["prefix"]["result"],result)
            for arm,values in arrays.items():
                for key,array in values.items():
                    restored=state["prefix"]["raw"][arm][key]
                    self.assertEqual((restored.dtype,restored.shape,restored.tobytes()),(array.dtype,array.shape,array.tobytes()))
            self.assertEqual((work["head_calls_completed"],work["hard_policy_DPs_completed"],work["exact_certificates_completed"]),(3,3,2))
            self.assertEqual(VG.WORK["hidden_forward_calls"],0)
            self.assertEqual(work["journal_checkpoints_attempted"],work["journal_checkpoints_completed"])

    def test_failed_third_arm_and_partial_tail_keep_prior_complete_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"CURRENT_WORLD.bin"
            returned,error,work,_,_=invoke(path,"third_policy");state=self.prefix(path)
            self.assertIsInstance(error,ArithmeticError);self.assertIsNone(returned)
            self.assertEqual(set(state["reports"]),set(P.ARMS[:2]))
            self.assertEqual(set(state["raw"][P.ARMS[2]]),{"scores"})
            self.assertEqual(state["checkpoint"]["stage"],"WORLD_FAILED")
            self.assertEqual((work["head_calls_completed"],work["hard_policy_DPs_completed"]),(3,2))
            with path.open("ab") as stream:stream.write(J.HEADER.pack(b"B",100)+b"partial")
            recovered=self.read(path)
            self.assertEqual(recovered["tail"],"INCOMPLETE_FRAME")
            self.assertEqual(recovered["checkpoint"]["prefix"]["checkpoint"]["stage"],"WORLD_FAILED")

    def test_real_hard_exit_before_third_dp_preserves_two_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"CURRENT_WORLD.bin"
            child=subprocess.run([sys.executable,"-B",__file__,"--hard-exit",str(path)],capture_output=True,timeout=20)
            self.assertEqual((child.returncode,child.stdout,child.stderr),(23,b"",b""))
            state=self.prefix(path)
            self.assertEqual(state["checkpoint"]["stage"],"POLICY_STARTED")
            self.assertEqual(set(state["reports"]),set(P.ARMS[:2]))
            self.assertEqual(set(state["raw"][P.ARMS[2]]),{"scores"})
            self.assertEqual(state["work"]["hard_policy_DPs_completed"],2)

    def test_real_fsync_then_lost_ack_has_no_retry_or_failure_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"CURRENT_WORLD.bin"
            returned,error,work,prefix,journal=invoke(path,"lost_ack");state=self.prefix(path)
            self.assertIsNone(returned);self.assertIsInstance(error,OSError);self.assertTrue(journal.failed)
            self.assertEqual(state["checkpoint"]["stage"],"HEAD_COMPLETED")
            self.assertTrue(prefix["error"]["sink_acknowledgement_unknown"])
            self.assertEqual(work["journal_checkpoints_attempted"],work["journal_checkpoints_completed"]+1)
            self.assertEqual(work["hard_policy_DPs_completed"],2)

    def test_word_preservation_budget_and_file_limit_do_not_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"CURRENT_WORLD.bin";work={}
            j=J.Journal(path,0,dict(signed=-0.,tiny=float.fromhex("0x0.0000000000001p-1022")),work)
            words=np.array([-0.,np.inf,np.nan],dtype=np.float64)
            j.register("returned_invalid_words",words);j.checkpoint("INVALID_RETURN_PRESERVED",None)
            state=self.read(path)["checkpoint"]
            self.assertEqual(struct.pack("<d",state["construction"]["public"]["signed"]),struct.pack("<d",-0.))
            self.assertEqual(state["construction"]["returned_invalid_words"].tobytes(),words.tobytes())
            prior=path.read_bytes()
            with patch.object(J,"CAP",len(prior)+20):
                with self.assertRaisesRegex(ValueError,"exceeds32MiB"):j.register("too_large",np.zeros(1000))
            self.assertTrue(j.failed);self.assertEqual(path.read_bytes(),prior)
            with self.assertRaisesRegex(RuntimeError,"cannot resume"):j.checkpoint("RETRY",None)
            j.close()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"CURRENT_WORLD.bin";j=J.Journal(path,0,{},{});prior=path.read_bytes()
            j.budget=lambda:(_ for _ in ()).throw(TimeoutError("fixed budget"))
            with self.assertRaises(TimeoutError):j.checkpoint("NEXT",None)
            self.assertTrue(j.failed);self.assertEqual(path.read_bytes(),prior);j.close()


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--hard-exit":invoke(Path(sys.argv[2]),"hard_exit")
    else:unittest.main()
