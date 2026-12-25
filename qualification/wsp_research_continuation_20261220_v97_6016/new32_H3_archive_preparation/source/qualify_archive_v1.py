"""Eight bounded archive-interface cases; no model, network, or cloud job."""
import contextlib, hashlib, importlib.util, io, json, os, pathlib, resource, stat, sys, time, unittest, zipfile
HERE = pathlib.Path(__file__).resolve().parent
WRAPPER = HERE / "cloud_wrapper_H3.py"
PIN = (14724, "2238bbe4cc157c53d4380532e56fdf7a3670f4033b60c976ad69f0a8c5b9beaf")
KEY = "wsp601614-capital-known160-excluded32-e3-c82-20261220-h3"
NAMES = tuple("artifact_%02d.bin" % i for i in range(30))
MODULE = None
OUT = None
def sha(b): return hashlib.sha256(b).hexdigest()
def checked():
    b=WRAPPER.read_bytes(); assert (len(b),sha(b))==PIN; return b
def new_case(name):
    p=OUT/name; p.mkdir()
    rows=[]
    for i,n in enumerate(NAMES):
        raw=b"" if i==0 else (("fixed-%02d-"%i).encode()*(i+1))
        (p/n).write_bytes(raw)
        rows.append({"name":n,"bytes":len(raw),"sha256":sha(raw),"not_produced":False})
    return p,rows
def pack(p,rows,names=NAMES):
    return MODULE.pack_complete_originals(p,names,rows,time.monotonic())
class ArchiveCases(unittest.TestCase):
    def test_01_exact_30_originals_and_manifest(self):
        p,rows=new_case("positive");got=pack(p,rows);target=p/"00_COMPLETE_H3.zip"
        self.assertEqual(got["originals"],30);self.assertEqual(got["members"],31)
        self.assertEqual(got["sha256"],sha(target.read_bytes()))
        with zipfile.ZipFile(target) as z:
            self.assertEqual(z.namelist(),sorted(NAMES)+["COMPLETE_ARCHIVE_MANIFEST.json"])
            for row in rows:
                self.assertEqual(z.read(row["name"]),(p/row["name"]).read_bytes())
                info=z.getinfo(row["name"]);self.assertEqual(info.compress_type,zipfile.ZIP_STORED)
                self.assertEqual(info.date_time,(1980,1,1,0,0,0))
            manifest=json.loads(z.read("COMPLETE_ARCHIVE_MANIFEST.json"))
            self.assertEqual(manifest["originals"],rows)
            self.assertTrue(manifest["missing_markers_remain_not_produced"])
        self.assertFalse((p/".H3_COMPLETE.part").exists())
        self.assertEqual(target.stat().st_nlink,1)
        self.assertEqual(stat.S_IMODE(target.stat().st_mode),0o600)
    def test_02_missing_marker_stays_explicit(self):
        p,rows=new_case("marker");rows[0]["not_produced"]=True
        pack(p,rows)
        with zipfile.ZipFile(p/"00_COMPLETE_H3.zip") as z:
            m=json.loads(z.read("COMPLETE_ARCHIVE_MANIFEST.json"))
            self.assertTrue(m["originals"][0]["not_produced"])
            self.assertEqual(z.read(NAMES[0]),b"")
    def test_03_duplicate_identity_row_rejected(self):
        p,rows=new_case("duplicate")
        with self.assertRaises(RuntimeError):pack(p,rows+[rows[0]])
        self.assertFalse((p/"00_COMPLETE_H3.zip").exists())
    def test_04_wrong_original_hash_rejected(self):
        p,rows=new_case("hash");rows[1]["sha256"]="0"*64
        with self.assertRaises(RuntimeError):pack(p,rows)
        self.assertFalse((p/"00_COMPLETE_H3.zip").exists())
    def test_05_symlink_original_rejected(self):
        p,rows=new_case("symlink");q=p/NAMES[1];raw=q.read_bytes();q.unlink()
        other=p/"owned-test-target";other.write_bytes(raw);q.symlink_to(other.name)
        with self.assertRaises(OSError):pack(p,rows)
        self.assertFalse((p/"00_COMPLETE_H3.zip").exists())
    def test_06_no_clobber_completed_archive(self):
        p,rows=new_case("existing");target=p/"00_COMPLETE_H3.zip";target.write_bytes(b"retained fixture")
        with self.assertRaises(RuntimeError):pack(p,rows)
        self.assertEqual(target.read_bytes(),b"retained fixture")
    def test_07_per_original_admission_bound(self):
        p,rows=new_case("perfile");rows[0]["bytes"]=4*1024**2+1
        with self.assertRaises(RuntimeError):pack(p,rows)
        self.assertFalse((p/".H3_COMPLETE.part").exists())
    def test_08_archive_total_admission_bound(self):
        p,rows=new_case("total")
        for row in rows:row["bytes"]=(32*1024**2)//30
        with self.assertRaises(RuntimeError):pack(p,rows)
        self.assertFalse((p/".H3_COMPLETE.part").exists())
def main():
    global MODULE,OUT
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(4,5))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2))
    assert len(sys.argv)==2
    OUT=pathlib.Path(sys.argv[1]);OUT.mkdir(mode=0o700)
    assert not any(n in sys.modules for n in ("torch","transformers","numpy"))
    before=checked()
    spec=importlib.util.spec_from_file_location("h3_archive_wrapper_qualification",WRAPPER)
    MODULE=importlib.util.module_from_spec(spec);spec.loader.exec_module(MODULE)
    MODULE.CONFIG={"key":KEY}
    capture=io.StringIO()
    result=unittest.TextTestRunner(stream=capture,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ArchiveCases))
    assert checked()==before
    assert not any(n in sys.modules for n in ("torch","transformers","numpy"))
    text=capture.getvalue();assert len(text.encode())<=65536
    (OUT/"UNITTEST_OUTPUT.txt").write_text(text)
    summary={"schema":"H3-archive-finite-interface-qualification-v1","tests":result.testsRun,
      "failures":len(result.failures),"errors":len(result.errors),"successful":result.wasSuccessful(),
      "wrapper":{"bytes":PIN[0],"sha256":PIN[1]},"source_unchanged":True,
      "own_cpu_seconds":time.process_time()-cpu,"wall_seconds_before_summary_fsync":time.monotonic()-start,
      "model_editor_tokenizer_network_cloud_calls":0,"scope":"interface byte preservation only; not scientific quality"}
    raw=(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode()
    with (OUT/"RESULT.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(OUT,os.O_RDONLY);os.fsync(fd);os.close(fd)
    print(text);print(raw.decode(),end="")
    if not(result.testsRun==8 and result.wasSuccessful()):raise SystemExit(2)
if __name__=="__main__":main()
