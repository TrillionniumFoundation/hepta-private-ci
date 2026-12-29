"""Actual Linux loader, failure and close-race qualification for managed v1."""
import _ctypes
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import ctypes
import gzip
import hashlib
import io
import json
from pathlib import Path
import platform
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from . import managed_session as api
from .driver import DomainError, NATIVE_SHA256, SCALE

ROOT = Path(__file__).resolve().parents[3]
IMAGE = ROOT/"research/cell_system_review_20261229/native_bready_integration/witness/candidate.so"
B, A = SCALE//4, 3*SCALE//4
COEFFICIENTS = (SCALE//2,SCALE//4,SCALE//8,SCALE//2,SCALE//4)
EXPECTED = (7*SCALE//16,5*SCALE//8)
OBSERVED = {}
DLCLOSE = _ctypes.dlclose


def mapped(path):
    return str(path) in Path("/proc/self/maps").read_text()


def image_path(session):
    return Path(session._directory.name)/"witness.so"


@unittest.skipUnless(platform.system()=="Linux" and
    platform.machine() in ("x86_64","AMD64") and Path("/proc/self/maps").exists(),
    "retained ELF and mapping checks require Linux x86-64")
class ManagedWitnessTests(unittest.TestCase):
    def test_pair_close_unloads_once_and_rejects_all_entry_points(self):
        session=api.ManagedNativeWitness(IMAGE);image=image_path(session)
        self.assertTrue(mapped(image))
        self.assertEqual(session.pair(B,A,COEFFICIENTS),EXPECTED)
        with patch.object(api._ctypes,"dlclose",wraps=DLCLOSE) as unload:
            session.close();session.close()
            self.assertEqual(unload.call_count,1)
        self.assertTrue(session.closed)
        self.assertFalse(mapped(image));self.assertFalse(image.parent.exists())
        for call in (lambda:session.step(B,A,*COEFFICIENTS[:3]),
                     lambda:session.pair(B,A,COEFFICIENTS),session.__enter__):
            with self.assertRaisesRegex(RuntimeError,"session closed"):call()
        OBSERVED["normal_close"]=dict(completed_real_native_calls=2,unload_calls=1,
            mapping_removed=True,closed_entry_points_rejected=3)

    def test_repeated_sessions_remove_each_mapping(self):
        images=[]
        with patch.object(api._ctypes,"dlclose",wraps=DLCLOSE) as unload:
            for unused in range(4):
                with api.ManagedNativeWitness(IMAGE) as session:
                    image=image_path(session);images.append(image)
                    self.assertTrue(mapped(image))
                    self.assertEqual(session.step(B,A,*COEFFICIENTS[:3]),EXPECTED[0])
                self.assertFalse(mapped(image));self.assertFalse(image.parent.exists())
            self.assertEqual(unload.call_count,4)
        OBSERVED["repeated_sessions"]=dict(completed_real_native_calls=4,
            unload_calls=4,all_four_mappings_removed=True)

    def test_constructor_load_failure_cleans_temporary_directory(self):
        factory=tempfile.TemporaryDirectory;directories=[]
        def directory(*args,**kwargs):
            value=factory(*args,**kwargs);directories.append(Path(value.name));return value
        with patch.object(api.retained.tempfile,"TemporaryDirectory",side_effect=directory), patch.object(
                api.retained.ctypes,"CDLL",side_effect=OSError("injected load failure")), patch.object(
                api._ctypes,"dlclose",wraps=DLCLOSE) as unload:
            with self.assertRaisesRegex(OSError,"injected load failure"):
                api.ManagedNativeWitness(IMAGE)
            self.assertEqual(unload.call_count,0)
        self.assertEqual(len(directories),1);self.assertFalse(directories[0].exists())
        OBSERVED["load_failure"]=dict(completed_real_native_calls=0,unload_calls=0,
            temporary_directory_removed=True)

    def test_constructor_symbol_failure_unloads_actual_image(self):
        loader=ctypes.CDLL;images=[]
        class MissingSymbol:
            def __init__(self,library):
                self.library=library;self._handle=library._handle
            def __getattr__(self,name):
                raise AttributeError("injected missing witness symbol")
        def load(path):
            library=loader(path);images.append(Path(path));self.assertTrue(mapped(path))
            return MissingSymbol(library)
        with patch.object(api.retained.ctypes,"CDLL",side_effect=load), patch.object(
                api._ctypes,"dlclose",wraps=DLCLOSE) as unload:
            with self.assertRaisesRegex(AttributeError,"injected missing witness symbol"):
                api.ManagedNativeWitness(IMAGE)
            self.assertEqual(unload.call_count,1)
        self.assertEqual(len(images),1)
        self.assertFalse(mapped(images[0]));self.assertFalse(images[0].parent.exists())
        OBSERVED["symbol_failure"]=dict(completed_real_native_calls=0,unload_calls=1,
            mapping_removed=True,temporary_directory_removed=True)

    def _fault(self,kind):
        session=api.ManagedNativeWitness(IMAGE);image=image_path(session)
        actual=session._function;completed=[]
        def failure(*args):
            if kind=="before":raise OSError("injected before native")
            result=actual(*args);completed.append(result)
            if kind=="after":raise OSError("injected after actual native")
            return result+1
        expected_error=RuntimeError if kind=="wrong" else OSError
        try:
            with patch.object(session,"_function",side_effect=failure), patch.object(
                    api._ctypes,"dlclose",wraps=DLCLOSE) as unload:
                with self.assertRaises(expected_error):
                    session.step(B,A,*COEFFICIENTS[:3])
                self.assertEqual(unload.call_count,1)
            self.assertTrue(session.closed);self.assertFalse(mapped(image))
            self.assertFalse(image.parent.exists())
            with self.assertRaisesRegex(RuntimeError,"session closed"):
                session.step(B,A,*COEFFICIENTS[:3])
        finally:session.close()
        self.assertEqual(len(completed),0 if kind=="before" else 1)
        OBSERVED["fault_"+kind]=dict(completed_real_native_calls=len(completed),
            wrapper_successful_return_counter=session.native_calls,
            unload_calls=1,mapping_removed=True,temporary_directory_removed=True)

    def test_exception_before_ffi_closes(self):self._fault("before")
    def test_exception_after_actual_native_closes(self):self._fault("after")
    def test_wrong_value_after_actual_native_closes(self):self._fault("wrong")

    def _concurrent(self,pair):
        session=api.ManagedNativeWitness(IMAGE);image=image_path(session)
        actual=session._function;completed=[]
        entered,release,close_started=threading.Event(),threading.Event(),threading.Event()
        def blocked(*args):
            result=actual(*args);completed.append(result)
            if len(completed)==1:
                entered.set()
                if not release.wait(10):raise TimeoutError("native test release missing")
            return result
        def close():
            close_started.set();session.close()
        call=(lambda:session.pair(B,A,COEFFICIENTS)) if pair else (
            lambda:session.step(B,A,*COEFFICIENTS[:3]))
        try:
            with patch.object(session,"_function",side_effect=blocked), patch.object(
                    api._ctypes,"dlclose",wraps=DLCLOSE) as unload:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    caller=pool.submit(call)
                    self.assertTrue(entered.wait(5))
                    closer=pool.submit(close)
                    self.assertTrue(close_started.wait(5))
                    try:
                        with self.assertRaises(TimeoutError):closer.result(timeout=.05)
                        self.assertEqual(unload.call_count,0);self.assertTrue(mapped(image))
                    finally:release.set()
                    self.assertEqual(caller.result(timeout=5),EXPECTED if pair else EXPECTED[0])
                    closer.result(timeout=5)
                    self.assertEqual(unload.call_count,1)
        finally:
            release.set();session.close()
        self.assertFalse(mapped(image));self.assertFalse(image.parent.exists())
        self.assertEqual(len(completed),2 if pair else 1)
        OBSERVED["concurrent_pair" if pair else "concurrent_step"]=dict(
            completed_real_native_calls=len(completed),unload_calls=1,
            mapping_retained_during_call=True,mapping_removed=True)

    def test_concurrent_close_waits_for_step(self):self._concurrent(False)
    def test_concurrent_close_waits_for_whole_pair(self):self._concurrent(True)

    def test_reentrant_close_is_deferred_until_whole_pair_finishes(self):
        session=api.ManagedNativeWitness(IMAGE);image=image_path(session)
        actual=session._function;completed=[]
        def reentered(*args):
            session.close();session.close()
            self.assertTrue(mapped(image));self.assertEqual(unload.call_count,0)
            result=actual(*args);completed.append(result);return result
        try:
            with patch.object(session,"_function",side_effect=reentered), patch.object(
                    api._ctypes,"dlclose",wraps=DLCLOSE) as unload:
                self.assertEqual(session.pair(B,A,COEFFICIENTS),EXPECTED)
                self.assertEqual(unload.call_count,1)
            self.assertTrue(session.closed);self.assertFalse(mapped(image))
            self.assertFalse(image.parent.exists())
        finally:session.close()
        self.assertEqual(len(completed),2)
        OBSERVED["reentrant_close"]=dict(completed_real_native_calls=2,
            unload_calls=1,both_calls_finished_before_unload=True,mapping_removed=True)

    def test_generator_coefficients_are_snapshotted_once(self):
        with api.ManagedNativeWitness(IMAGE) as session:
            coefficients=(value for value in COEFFICIENTS)
            self.assertEqual(session.pair(B,A,coefficients),EXPECTED)
            self.assertEqual(session.native_calls,2)
        OBSERVED["generator_coefficients"]=dict(completed_real_native_calls=2,
            iterable_consumed_once=True,returned_pair_matches_reference=True)

    def test_invalid_second_row_never_starts_first_call(self):
        with api.ManagedNativeWitness(IMAGE) as session:
            with patch.object(session,"_function",side_effect=AssertionError("FFI reached")) as ffi:
                with self.assertRaises(DomainError):
                    session.pair(B,A,(*COEFFICIENTS[:3],SCALE,1))
                ffi.assert_not_called()
            self.assertFalse(session.closed)
            self.assertEqual(session.step(B,A,*COEFFICIENTS[:3]),EXPECTED[0])
        OBSERVED["input_domain_rejection"]=dict(completed_real_native_calls=1,
            calls_for_invalid_pair=0,healthy_session_reusable=True)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    stream=io.StringIO();started=time.perf_counter_ns()
    result=unittest.TextTestRunner(verbosity=2,stream=stream).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ManagedWitnessTests))
    raw=stream.getvalue().encode()
    compressed=gzip.compress(raw,mtime=0)
    assert gzip.decompress(compressed)==raw
    (args.output/"unittest.log.gz").write_bytes(compressed)
    report=dict(schema="hepta.hcsn.affine-witness.managed-lifecycle-qualification.v1",
        status="passed" if result.wasSuccessful() else "failed",
        tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),
        skipped=len(result.skipped),observed=OBSERVED,
        completed_real_native_calls_in_completed_tests=sum(
            row["completed_real_native_calls"] for row in OBSERVED.values()),
        wall_ns=time.perf_counter_ns()-started,platform=platform.platform(),
        native_sha256=NATIVE_SHA256,retained_driver_sha256=api.RETAINED_DRIVER_SHA256,
        managed_driver_sha256=api.DRIVER_SHA256,managed_api_version=api.API_VERSION,
        test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        raw_log_bytes=len(raw),raw_log_sha256=hashlib.sha256(raw).hexdigest(),
        gzip_log_sha256=hashlib.sha256(compressed).hexdigest(),
        gzip_reproduces_original_log=True,new_hia_proof_execution=False,
        counted_in_original_colab_qualifications=False,production_owner_authority=False)
    (args.output/"RESULT.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:report[k] for k in ("status","tests_run","failures","errors",
        "skipped","completed_real_native_calls_in_completed_tests","wall_ns")}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
