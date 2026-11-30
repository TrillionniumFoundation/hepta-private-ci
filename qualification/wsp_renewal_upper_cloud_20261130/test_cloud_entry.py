"""Manufactured source-owned API controls; no original model or world is run."""
import gzip
import hashlib
import json
from pathlib import Path
import resource
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch
import cloud_entry as E

NAMES=("cloud_source","cloud_numeric","frame_groups","run_batch","data_contract","value_graph","own_context","exact_dag_certificate")


def raw(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def pin(value):return dict(bytes=len(value),sha256=hashlib.sha256(value).hexdigest())


class CloudEntryControls(unittest.TestCase):
    def setUp(self):
        self.saved_path=list(sys.path)
        self.saved_modules={name:sys.modules.pop(name,None) for name in NAMES}
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.source=self.root/"source";self.source.mkdir()
        self.inputs=self.root/"inputs";self.inputs.mkdir()
        self.output=self.root/"retained"
        self.source_codes={
            "data_contract.py":"import numpy as np\ndef head(base):return np.zeros((4,49),dtype=np.float64)\n",
            "value_graph.py":"WORK={'hidden_forward_calls':0,'readout_forward_calls':0,'own_graphs':0}\n",
            "own_context.py":"def load(pins):\n assert pins=={}\n return object()\n",
            "exact_dag_certificate.py":"# API fixture, no DP\n",
            "frame_groups.py":"""import json
from pathlib import Path
class J:
 @staticmethod
 def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
class Groups:
 def __init__(self,root,work,budget):
  self.root=Path(root);self.root.mkdir();self.work=work;self.budget=budget
  self.failed=False;self.finished=False;self.manifest={}
  (self.root/'CURRENT_WORLD.bin').write_bytes(b'')
 def _manifest(self):
  (self.root/'MANIFEST.json').write_bytes(J.canonical(self.manifest))
 def finish(self,record):
  self.manifest['record']=record;self._manifest();self.finished=True
  return {'worlds':512,'scope':'MANUFACTURED_API_ONLY'}
""",
            "cloud_numeric.py":"""import hashlib,json
def filepin(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def compile_reader(source,sha,out,work,budget):
 assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
 work['fixture_compiles']=1
 for suffix,data in (('.so',b'MANUFACTURED'),('.stdout',b''),('.stderr',b''),('.json',b'{}')):
  out.with_suffix(suffix).write_bytes(data)
 return {'binary':filepin(out),'scope':'MANUFACTURED_API_ONLY'}
def observe(reader,expected,work):
 assert filepin(reader)==expected
 def check():work['fixture_mode_reads']=work.get('fixture_mode_reads',0)+1
 check();return {'profile':'MANUFACTURED_API_ONLY'},check
def same(a,b):return a==b
""",
            "run_batch.py":"""def run_batch(root,seeds,part,fields,base,heads,pins,cap,ctx,vg,exact,dc,work,budget,*,retention_factory):
 assert len(seeds)==16384 and part['n']==512 and cap==20000
 assert set(heads)=={'KEEP','SEALED_DIRECT','SEALED_BP_RAW_DESCRIPTIVE'}
 g=retention_factory(root,work,budget);work['fixture_batch_dispatches']=1
 result={'complete_worlds':512,'complete_states':1536}
 result['retention']=g.finish(result)
 return result
""",
            "mxcsr_reader.c":"/* Manufactured source; no real compilation in these API controls. */\n",
            "cloud_source.py":(Path(E.__file__).parent/"cloud_source.py").read_text(),
            "cloud_entry.py":Path(E.__file__).read_text()}
        self.parent=gzip.compress(raw({"manufactured":True}),mtime=0);self.head=bytes(1568);self.seeds=bytes(16384)
        for name,data in (("parent.json.gz",self.parent),("direct_head.f64",self.head),("bp_head.f64",self.head),("seeds.bin",self.seeds)):
            (self.inputs/name).write_bytes(data)
        self.protocol=dict(status="FROZEN_FOR_ONE_STUDY",cohort={"sha256":"1"*64,"history_sha256":"2"*64},
            resource_admission={"sha256":"3"*64},files={},modules={},
            cases={"11":{"parent":pin(self.parent),"SEALED_DIRECT":pin(self.head),"SEALED_BP_RAW_DESCRIPTIVE":pin(self.head),
                "parent_head_sha256":pin(self.head)["sha256"]}},semantic={},schedule_fields=["schema"],original_world_state_cap=20000)
        self.job=dict(status="FROZEN_FOR_ONE_STUDY",schema="hepta-upper-cloud-job-v1",fit=11,domain="IID",
            cohort_sha256="1"*64,history_sha256="2"*64,resource_admission_sha256="3"*64,
            worlds_sha256="4"*64,entropy_table_sha256="5"*64,
            partition={"fit":11,"domain":"IID","n":512,"seed_table_bytes":16384,"seed_table_sha256":pin(self.seeds)["sha256"]})
        self.seal()

    def tearDown(self):
        sys.path[:]=self.saved_path
        for name in NAMES:
            sys.modules.pop(name,None)
            if self.saved_modules[name] is not None:sys.modules[name]=self.saved_modules[name]
        self.tmp.cleanup()

    def seal(self):
        for name,source in self.source_codes.items():
            data=source.encode();(self.source/name).write_bytes(data);self.protocol["files"][name]=pin(data)
            if name.endswith(".py") and name not in ("cloud_source.py","cloud_entry.py"):
                self.protocol["modules"][name[:-3]]=name
        value=raw(self.protocol);(self.source/"CLOUD_PROTOCOL.json").write_bytes(value)
        self.job["protocol_sha256"]=pin(value)["sha256"]

    def run_entry(self):
        origin=dict(pid=E.os.getpid(),monotonic=time.monotonic(),cpu_before_staging=E.cpu())
        limits={resource.RLIMIT_CPU:(480,485),resource.RLIMIT_AS:(2147483648,2147483648),resource.RLIMIT_FSIZE:(134217728,134217728)}
        with patch.object(E.resource,"getrlimit",lambda key:limits[key]):
            return E.main(self.job,self.inputs,origin,self.source,self.output)

    def test_complete_manufactured_source_input_numeric_and_retention_handoff(self):
        result=self.run_entry()
        self.assertTrue(result["body_completed"])
        self.assertFalse(result["statistical_qualification"])
        self.assertEqual(result["batch_work"]["fixture_batch_dispatches"],1)
        saved=json.loads((self.output/"MANIFEST.json").read_bytes())
        self.assertEqual(saved["cloud_setup"]["stage"],"ALL512_SCIENTIFIC_CALLS_COMPLETED")
        self.assertEqual(saved["cloud_setup"]["numeric_before"],saved["cloud_setup"]["numeric_after"])
        self.assertEqual(saved["record"]["cloud_setup"]["sha256"],pin(E.json.dumps(saved["cloud_setup"],sort_keys=True,separators=(",",":"),allow_nan=False).encode())["sha256"])
        self.assertEqual(result["original_work"],{"hidden_forward_calls":0,"readout_forward_calls":0,"own_graphs":0})

    def test_draft_and_foreign_module_refuse_before_numerical_or_input_work(self):
        self.protocol["status"]="DRAFT_NOT_EXECUTABLE";self.seal()
        with self.assertRaisesRegex(ValueError,"DRAFT"):self.run_entry()
        self.assertFalse(self.output.exists());self.assertNotIn("cloud_source",sys.modules)
        self.protocol["status"]="FROZEN_FOR_ONE_STUDY";self.seal()
        sys.modules["run_batch"]=types.ModuleType("run_batch")
        with self.assertRaisesRegex(ValueError,"foreign"):self.run_entry()
        self.assertFalse(self.output.exists())

    def test_source_and_private_byte_mismatch_stop_without_batch_dispatch(self):
        (self.source/"run_batch.py").write_text("# changed immutable source\n")
        with self.assertRaisesRegex(ValueError,"bytes differ"):self.run_entry()
        self.assertFalse(self.output.exists())
        sys.modules.pop("cloud_source",None);self.seal()
        (self.inputs/"direct_head.f64").write_bytes(b"x"+self.head[1:])
        with self.assertRaisesRegex(ValueError,"bytes differ"):self.run_entry()
        saved=json.loads((self.output/"MANIFEST.json").read_bytes())
        self.assertEqual(saved["cloud_setup"]["stage"],"FAILED_OR_UNKNOWN")
        self.assertEqual(saved["cloud_setup"]["batch_work_prefix"],{})
        self.assertTrue((self.output/"CURRENT_WORLD.bin").exists())

    def test_failed_batch_preserves_existing_prefix_and_does_not_replay(self):
        self.source_codes["run_batch.py"]=self.source_codes["run_batch.py"].replace(
            "result={'complete_worlds':512,'complete_states':1536}",
            "(g.root/'CURRENT_WORLD.bin').write_bytes(b'already-returned-prefix')\n raise RuntimeError('manufactured third-arm failure')")
        self.seal()
        with self.assertRaisesRegex(RuntimeError,"third-arm"):self.run_entry()
        saved=json.loads((self.output/"MANIFEST.json").read_bytes())
        self.assertEqual((self.output/"CURRENT_WORLD.bin").read_bytes(),b"already-returned-prefix")
        self.assertEqual(saved["cloud_setup"]["batch_work_prefix"],{"fixture_batch_dispatches":1})
        self.assertFalse(saved["cloud_setup"]["scientific_qualification"])


if __name__=="__main__":unittest.main()
