"""New envelope/API controls; original models, worlds and provider calls are all zero."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import assemble as A
ROOT=Path(__file__).resolve().parent

FIXTURE='''import json,os,resource
def run(config,out,budget,numeric_capsule):
    assert set(config)=={"capacity_archive","cohort_archive","source_root","protocol_sha256"}
    assert numeric_capsule["numpy_version"]=="2.1.3"
    assert numeric_capsule["round_to_nearest"] is True
    assert numeric_capsule["flush_to_zero"] is False
    assert resource.getrlimit(resource.RLIMIT_CPU)==(110,115)
    assert resource.getrlimit(resource.RLIMIT_FSIZE)==(32<<20,32<<20)
    budget()
    with (out/"FIXTURE_PREFIX.json").open("x")as f:
        json.dump({"manufactured_only":True,"private_model_calls":0,"limits":[110,115]},f);f.flush();os.fsync(f.fileno())
    FAILURE
    r={"status":"COMPLETE","old_cached_parity":False,"manufactured_only":True,"model_calls":0}
    with (out/"RESULT.json").open("x")as f:json.dump(r,f);f.flush();os.fsync(f.fileno())
    return r
'''
class Controls(unittest.TestCase):
    def fixture(self,root,fail=False):
        source=root/"envelope";science=root/"science";source.mkdir();science.mkdir()
        for name in ("bootstrap.py","owner.py","entry.py","numeric.py","owned_group.py","mxcsr_reader.c","assemble.py"):
            shutil.copyfile(ROOT/name,source/name)
        (science/"seen_run.py").write_text(FIXTURE.replace("FAILURE","raise RuntimeError('manufactured after prefix')"if fail else "pass"))
        scientific=dict(status="MANUFACTURED_CONTROL",source_files={"seen_run.py":A.pin((science/"seen_run.py").read_bytes())},
            original_archives={"capacity":A.pin(b"A"*326957),"cohort":A.pin(b"B"*528839)})
        (science/"SEEN_PROTOCOL.json").write_bytes(A.rawjson(scientific))
        profile=dict(status="MANUFACTURED_CONTROL",source_files={p.name:A.pin(p.read_bytes())for p in source.iterdir()},
            scientific_protocol=A.pin((science/"SEEN_PROTOCOL.json").read_bytes()),scientific_source_files=scientific["source_files"],
            original_archives=scientific["original_archives"])
        (source/"EXECUTION_PROFILE.json").write_bytes(A.rawjson(profile))
        code,receipt=A.build("manufactured-seen437-"+("fail"if fail else"success"),b"A"*326957,b"B"*528839,science,source,"MANUFACTURED_CONTROL")
        tree=ast.parse(code);serialized=ast.literal_eval(tree.body[-1].value.args[0].args[0])
        capsule=json.loads(serialized)
        return code,receipt,capsule
    def run_case(self,fail):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);code,receipt,capsule=self.fixture(root,fail)
            self.assertLessEqual(len(code),2<<20);self.assertEqual(receipt["new_entropy"],0)
            out=root/"outputs";out.mkdir();scratch=root/"scratch";scratch.mkdir()
            control=(ROOT/"bootstrap.py").read_text()+"\nrun(json.loads("+repr(json.dumps(capsule))+"),output="+repr(str(out))+",scratch="+repr(str(scratch))+")\n"
            driver=root/"control.py";driver.write_text(control)
            env=dict(os.environ)
            for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[k]="1"
            p=subprocess.run([sys.executable,"-B",str(driver)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=40)
            self.assertEqual(p.returncode,0,p.stderr.decode(errors="replace"))
            ack=json.loads(p.stdout.splitlines()[-1]);owner=json.loads((out/"owner/OWNER_RESULT.json").read_bytes())
            entry=json.loads((out/"science/ENTRY_RESULT.json").read_bytes());process=owner["process"]
            self.assertTrue(process["child_reaped"]);self.assertTrue(process["cleanup_certain"])
            self.assertTrue(process["scientific_cost_complete"]);self.assertFalse(ack["cleanup_unknown"])
            self.assertFalse(ack["scientific_qualified"]);self.assertTrue(ack["aggregate_cost_complete"])
            self.assertFalse(owner["owner_qualified"]);self.assertEqual(owner["mode"],"MANUFACTURED_CONTROL")
            self.assertEqual(entry["numeric_capsule"]["numpy_version"],"2.1.3")
            self.assertEqual(entry["numeric_work"]["numeric_compile_completed"],1)
            self.assertTrue((out/"science/output/FIXTURE_PREFIX.json").exists())
            if fail:
                self.assertFalse(owner["owner_complete"]);self.assertEqual(entry["status"],"FAILED")
                self.assertIn("manufactured after prefix",entry["error"])
            else:
                self.assertTrue(owner["owner_complete"]);self.assertTrue(entry["numeric_recheck_complete"])
                self.assertFalse(entry["old_cache_parity"])
                self.assertEqual(process["child_exit_code"],0)
            manifest=json.loads((out/"KAGGLE_MANIFEST.json").read_bytes())
            actual={p.relative_to(out).as_posix():p for p in out.rglob("*")if p.is_file()and p.name!="KAGGLE_MANIFEST.json"}
            self.assertEqual(set(actual),{r["path"]for r in manifest["files"]})
            for r in manifest["files"]:self.assertEqual(A.pin(actual[r["path"]].read_bytes()),{k:r[k]for k in ("bytes","sha256")})
            destination=ROOT/"CONTROL_OUTPUT"/("failure"if fail else"success")
            destination.parent.mkdir(exist_ok=True)
            shutil.copytree(out,destination)
            (destination.parent/("failure"if fail else"success")).with_suffix(".stdout").write_bytes(p.stdout)
            (destination.parent/("failure"if fail else"success")).with_suffix(".stderr").write_bytes(p.stderr)
            print(json.dumps(dict(control="seen437_new_envelope",manufactured=True,expected_failure=fail,
                whole_private_code_bytes=len(code),owner_waited_cpu=ack["waited_cpu_prefix_seconds"],
                output_count=ack["output_count"],original_models=0,original_worlds=0,provider_calls=0)),flush=True)
    def test_real_entry_numeric_group_and_complete_false_parity(self):self.run_case(False)
    def test_failed_scientific_prefix_and_reaped_complete_manifest(self):self.run_case(True)
    def test_inline_mutation_and_path_escape_rejected_before_owner(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);code,receipt,capsule=self.fixture(root)
            # Execute only the source template to call its actual admission function.
            namespace={"__name__":"manufactured_test"}
            exec(compile((ROOT/"bootstrap.py").read_bytes(),"bootstrap.py","exec"),namespace)
            out=root/"outputs";out.mkdir();scratch=root/"scratch";scratch.mkdir()
            capsule["files"]["input/capacity.zip"]["base64"]="QQ=="
            with self.assertRaises(ValueError):namespace["run"](capsule,out,scratch)
            self.assertFalse(list(scratch.iterdir()));self.assertFalse(list(out.iterdir()))
            with self.assertRaises(ValueError):namespace["capsule_name"]("science/../escape")
            self.assertLess(len(code),2<<20)
if __name__=="__main__":unittest.main()
