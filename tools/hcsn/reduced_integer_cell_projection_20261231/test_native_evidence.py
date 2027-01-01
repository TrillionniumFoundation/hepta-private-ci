"""CPU-only persistence failure injection; no native calls."""
import errno,json,os,stat,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from . import qualify_native as q

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="hcsn-reduced-evidence-",dir="/tmp")
        self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def fixture(self):
        d=self.root/"calls";d.mkdir();stem=d/"main-projection-0001";key="reduced-typed/main/projection/1"
        a,b,c=b"readonly",b"before",b"output"
        intent=dict(phase="main",role="projection",sequence=1,request_key=key,
            readonly=q.identity(a),readonly_hex=a.hex(),before=q.identity(b),before_hex=b.hex())
        receipt=dict(status="returned",termination_confirmed=True,values=[0],
            artifact=dict(sha256=q.binding.full.PROJECTION_IMAGE["sha256"]),buffers=[
            dict(argument=0,kind="readbuf",sha256=q.sha(a),byte_length=len(a)),
            dict(argument=1,kind="mutbuf",sha256=q.sha(c),byte_length=len(c))])
        raw=dict(request_key=key,native_receipt=receipt,status=0,input=q.identity(a),before=q.identity(b),after=q.identity(c))
        ih=q.save(stem.with_suffix(".intent.json"),intent)
        done=dict(intent_sha256=ih,phase="main",role="projection",sequence=1,request_key=key,
            status=0,after=q.identity(c),after_hex=c.hex(),receipt=receipt,raw_call=raw)
        return stem,done
    def test_atomic_nonoverwrite(self):
        p=self.root/"r.json";events=[];fs=os.fsync;ln=os.link
        def sync(fd):
            events.append("file" if stat.S_ISREG(os.fstat(fd).st_mode) else "dir");return fs(fd)
        def link(a,b):
            self.assertIn("file",events);events.append("publish");return ln(a,b)
        with patch.object(q.os,"fsync",sync),patch.object(q.os,"link",link):h=q.save(p,dict(ok=True))
        self.assertEqual(h,q.sha(p.read_bytes()));self.assertIn("dir",events[events.index("publish")+1:])
        before=p.read_bytes()
        with self.assertRaises(FileExistsError):q.save(p,dict(change=True))
        self.assertEqual(before,p.read_bytes());self.assertFalse(list(self.root.glob(".*pending-*")))
    def test_serialization_failure(self):
        p=self.root/"r.json"
        with self.assertRaises(ValueError):q.save(p,dict(v=float("nan")))
        self.assertFalse(p.exists())
    def test_sync_failure(self):
        p=self.root/"r.json";fs=os.fsync
        def fail(fd):
            if stat.S_ISREG(os.fstat(fd).st_mode):raise OSError(errno.ENOSPC,"synthetic full disk")
            return fs(fd)
        with patch.object(q.os,"fsync",fail):
            with self.assertRaises(OSError):q.save(p,dict(ok=True))
        self.assertFalse(p.exists());self.assertFalse(list(self.root.glob(".*pending-*")))
    def test_link_failure(self):
        p=self.root/"r.json"
        with patch.object(q.os,"link",side_effect=OSError(errno.ENOSPC,"synthetic full disk")):
            with self.assertRaises(OSError):q.save(p,dict(ok=True))
        self.assertFalse(p.exists());self.assertFalse(list(self.root.glob(".*pending-*")))
    def test_cleanup_failure_preserves_primary_error(self):
        p=self.root/"r.json"
        with patch.object(q.os,"link",side_effect=OSError(errno.ENOSPC,"publication failed")),patch.object(q.os,"unlink",side_effect=OSError(errno.EACCES,"cleanup failed")):
            with self.assertRaises(OSError) as caught:q.save(p,dict(ok=True))
        self.assertEqual(caught.exception.errno,errno.ENOSPC)
        self.assertIn("cleanup",str(caught.exception.__notes__))
        self.assertFalse(p.exists())
    def test_missing_and_partial_completion(self):
        stem,d=self.fixture();p=stem.with_suffix(".done.json")
        with self.assertRaises(RuntimeError):q.completed_calls(self.root,"main")
        p.write_bytes(b'{"status":')
        with self.assertRaises(json.JSONDecodeError):q.completed_calls(self.root,"main")
        p.unlink();q.save(p,d);self.assertEqual(len(q.completed_calls(self.root,"main")),1)
    def test_bad_completion_bindings(self):
        stem,d=self.fixture();p=stem.with_suffix(".done.json")
        for field,value in (("intent_sha256","0"*64),("after_hex","00"),("status",12)):
            changed=json.loads(json.dumps(d));changed[field]=value;p.write_text(json.dumps(changed))
            with self.assertRaises(RuntimeError,msg=field):q.completed_calls(self.root,"main")
    def test_orphan_and_bad_sequence(self):
        stem,d=self.fixture();p=stem.with_suffix(".done.json");q.save(p,d)
        other=p.with_name("main-projection-0002.done.json");p.rename(other)
        with self.assertRaises(RuntimeError):q.completed_calls(self.root,"main")
        other.rename(p)
        stem.with_suffix(".intent.json").rename(stem.with_name("main-projection-0002").with_suffix(".intent.json"))
        with self.assertRaises(RuntimeError):q.completed_calls(self.root,"main")
    def test_boolean_status_and_nonboolean_termination_reject(self):
        stem,d=self.fixture();p=stem.with_suffix(".done.json")
        for change in ("raw_status","values","termination"):
            changed=json.loads(json.dumps(d))
            if change=="raw_status":changed["raw_call"]["status"]=False
            elif change=="values":
                changed["receipt"]["values"]=[False]
                changed["raw_call"]["native_receipt"]["values"]=[False]
            else:
                changed["receipt"]["termination_confirmed"]=1
                changed["raw_call"]["native_receipt"]["termination_confirmed"]=1
            p.write_text(json.dumps(changed))
            with self.assertRaises(RuntimeError,msg=change):q.completed_calls(self.root,"main")
    def test_sequence_image_and_buffer_kind_are_bound(self):
        stem,d=self.fixture();p=stem.with_suffix(".done.json")
        for change in ("sequence","image","kind"):
            changed=json.loads(json.dumps(d))
            if change=="sequence":changed["sequence"]=True
            else:
                for receipt in (changed["receipt"],changed["raw_call"]["native_receipt"]):
                    if change=="image":receipt["artifact"]["sha256"]="0"*64
                    else:receipt["buffers"][0]["kind"]="mutbuf"
            p.write_text(json.dumps(changed))
            with self.assertRaises(RuntimeError,msg=change):q.completed_calls(self.root,"main")

if __name__=="__main__":unittest.main()
