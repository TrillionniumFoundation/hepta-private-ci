"""Public reader build and mode admission only; no checkpoint or scientific entropy."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import cloud_numeric as C

SOURCE=Path(__file__).with_name("mxcsr_reader.c")
SOURCE_SHA="c0a5157a42d749f8635da6ea48221f843fefdff83e577f821045cd016c2fd502"


class NumericControls(unittest.TestCase):
    def test_actual_public_build_read_only_observation_and_source_binary_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"reader.so";work={};record=C.compile_reader(SOURCE,SOURCE_SHA,out,work)
            self.assertEqual(record["leader_returncode"],0)
            self.assertEqual(record["source"]["sha256"],SOURCE_SHA)
            self.assertFalse(record["old_reader_reused"])
            affinity=os.sched_getaffinity(0)
            try:
                os.sched_setaffinity(0,{min(affinity)})
                with patch.dict(os.environ,{k:"1" for k in
                    ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}):
                    a,check=C.observe(out,record["binary"],work)
                    first=check();second=check()
                    self.assertEqual(first,second)
                    b,_=C.observe(out,record["binary"],work)
                    self.assertTrue(C.same(a,b));self.assertEqual(a["mxcsr_mode_bits"],0)
            finally:os.sched_setaffinity(0,affinity)
            self.assertEqual((work["numeric_compile_attempted"],work["numeric_compile_completed"]),(1,1))
            with self.assertRaisesRegex(ValueError,"no retry"):C.compile_reader(SOURCE,SOURCE_SHA,out,work)

    def test_source_mismatch_refuses_before_any_compilation(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(C.subprocess,"run",side_effect=AssertionError("must not run")):
            out=Path(tmp)/"reader.so";work={}
            with self.assertRaisesRegex(ValueError,"source changed"):C.compile_reader(SOURCE,"0"*64,out,work)
            self.assertFalse(out.exists());self.assertEqual(work,{})

    def test_actual_compile_error_retains_logs_usage_and_single_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"bad.c";source.write_text('#error "manufactured compilation failure"\n')
            out=Path(tmp)/"reader.so";work={}
            sha=hashlib.sha256(source.read_bytes()).hexdigest()
            with self.assertRaisesRegex(RuntimeError,"no retry"):C.compile_reader(source,sha,out,work)
            observed=json.loads(out.with_suffix(".json").read_bytes())
            self.assertNotEqual(observed["leader_returncode"],0)
            self.assertGreater(observed["stderr"]["bytes"],0)
            self.assertGreaterEqual(observed["waited_cpu_prefix_seconds"],0)
            self.assertEqual(work,{"numeric_compile_attempted":1})
            with self.assertRaisesRegex(ValueError,"no retry"):C.compile_reader(source,sha,out,work)

    def test_all_nonconforming_mode_bits_refuse_without_mutating_fpu(self):
        for value in (0x40,0x2000,0x4000,0x6000,0x8000,0xe040):
            with self.assertRaisesRegex(ValueError,"gradual"):C.modes(value)
        for value in (True,-1,1<<32):
            with self.assertRaisesRegex(ValueError,"unsigned"):C.modes(value)
        self.assertEqual(C.modes(0x1fa2)["mxcsr_mode_bits"],0)
        with patch.dict(os.environ,{"OPENBLAS_NUM_THREADS":"2"}):
            with self.assertRaisesRegex(ValueError,"single-thread"):C.observe("unread",{}, {})


if __name__=="__main__":unittest.main()
