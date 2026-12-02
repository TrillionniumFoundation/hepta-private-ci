"""Check original request preservation and fresh image fields without any network."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
import test_canonical_recovery as f

spec=importlib.util.spec_from_file_location("original_image_adapter",Path(__file__).with_name("kaggle_create_only.previous.py"))
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
class Transport:
    def __init__(self):self.calls=[];self.ambiguous=False
    def account(self):return {"authenticated":True,"username":f.OWNER,"user_id":123456}
    def call(self,action,values,mutation=False):
        assert action=="submit" and mutation is True
        self.calls.append((action,dict(values),mutation))
        if self.ambiguous:raise f.RemoteError("TRANSPORT_ERROR","fixture timeout",ambiguous=True)
        return {"ref":f.OWNER+"/"+values["new_title"],"versionNumber":1,"kernelId":4444}
class ImageContract(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.source=self.root/"source.py";self.source.write_text("print('environment-only fixture')\n")
        self.transport=Transport();self.rid="wsp3faicl-envq1-20261202-v1"
    def submit(self,adapter,accelerator="NvidiaTeslaT4"):
        return adapter.submit(request_id=self.rid,source=self.source,timeout=300,accelerator=accelerator,internet=True)
    def candidate(self):return f.patched.CreateOnlyKaggleAdapter(self.transport,self.root/"ledger")
    def previous(self):return old.CreateOnlyKaggleAdapter(self.transport,self.root/"ledger")
    def test_new_gpu_latest_has_no_image(self):
        a=self.candidate();r=self.submit(a);v=self.transport.calls[0][1];record=a.ledger.load(self.rid)
        self.assertEqual(r["submission_state"],"ACCEPTED")
        self.assertEqual(v["docker_image_pinning_type"],"latest");self.assertNotIn("docker_image",v)
        self.assertEqual(v["machine_shape"],"NvidiaTeslaT4");self.assertTrue(v["enable_gpu"] and v["enable_internet"])
        self.assertEqual(record["intent"]["docker_image_pinning_type"],"latest");self.assertNotIn("docker_image",record["intent"])
        self.assertEqual(record["input_digest"],f.base.digest(record["intent"]))
    def test_existing_original_image_preserved(self):
        a=self.previous();self.submit(a);before=a.ledger.load(self.rid)
        r=self.submit(self.candidate());after=a.ledger.load(self.rid)
        self.assertEqual(len(self.transport.calls),1);self.assertTrue(r["reused"])
        self.assertEqual(before["intent"],after["intent"]);self.assertEqual(before["input_digest"],after["input_digest"])
        self.assertEqual(after["intent"]["docker_image_pinning_type"],"original")
        self.assertEqual(after["intent"]["docker_image"],old.GPU_IMAGE)
    def test_existing_unknown_never_replayed(self):
        self.transport.ambiguous=True;a=self.previous()
        with self.assertRaises(f.RemoteError):self.submit(a)
        before=a.ledger.load(self.rid);r=self.submit(self.candidate());after=a.ledger.load(self.rid)
        self.assertEqual(len(self.transport.calls),1);self.assertEqual(r["submission_state"],"UNKNOWN")
        self.assertEqual(before["intent"],after["intent"]);self.assertEqual(before["input_digest"],after["input_digest"])
    def test_new_cpu_fields_unchanged(self):
        self.submit(self.candidate(),"cpu");v=self.transport.calls[0][1]
        self.assertFalse(v["enable_gpu"]);self.assertNotIn("machine_shape",v)
        self.assertNotIn("docker_image",v);self.assertNotIn("docker_image_pinning_type",v)
    def test_new_tpu_fields_unchanged(self):
        self.submit(self.candidate(),"TpuV5E8");v=self.transport.calls[0][1]
        self.assertTrue(v["enable_tpu"]);self.assertFalse(v["enable_gpu"])
        self.assertEqual(v["machine_shape"],"TpuV5E8");self.assertNotIn("docker_image",v);self.assertNotIn("docker_image_pinning_type",v)
    def test_existing_key_source_conflict_still_rejected(self):
        self.submit(self.previous());self.source.write_text("print('different')\n")
        with self.assertRaises(f.AdapterError) as e:self.submit(self.candidate())
        self.assertEqual(e.exception.code,"IDEMPOTENCY_CONFLICT");self.assertEqual(len(self.transport.calls),1)
if __name__=="__main__":unittest.main(verbosity=2)
