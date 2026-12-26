"""Run the exact published codec qualification with two relocated, digest-bound inputs."""
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

ARCHIVE = "c6916ac216f01c4f2f41a3a7b2a0866e8fc3b34ba4f64565dab4222c18aea234"
PROTOCOL = "b95540716aa0fb67ceb6e64848dca22575986ff64606fdddbd7a7e22b98d378a"


def verify(ok,msg):
    if not ok:
        raise ValueError(msg)


def pin(b):
    return dict(bytes=len(b),sha256=sha256(b).hexdigest())


def load_sources(source):
    protocol = (source/"QUALIFICATION_PROTOCOL.json").read_bytes()
    verify(pin(protocol)["sha256"]==PROTOCOL,"protocol")
    ref = json.loads(protocol)
    data = {k:(source/k).read_bytes() for k in ref["source_pins"]}
    verify({k:pin(v) for k,v in data.items()}==ref["source_pins"],"sources")
    return ref,data


def inputs(archive,ref):
    with archive.open("rb") as f:
        content = f.read(5479751)
    verify(pin(content)==dict(bytes=5479750,sha256=ARCHIVE),"archive")
    need = {x["identity"]["sha256"]:x["identity"] for x in ref["fixtures"].values()}
    found = {}
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        verify(z.namelist()==["MANIFEST.json","objects.tar.xz"],"container")
        manifest = json.loads(z.read("MANIFEST.json"))
        verify(len(manifest["files"])==1735 and len(manifest["objects"])==407,"membership")
        for h,entry in need.items():
            verify(manifest["objects"][h]==entry and any(f["sha256"]==h and f["bytes"]==entry["bytes"]
                   for f in manifest["files"].values()),"reference")
        with tarfile.open(mode="r|xz",fileobj=io.BytesIO(z.read("objects.tar.xz"))) as t:
            for member in t:
                if member.isfile() and member.size in {i["bytes"] for i in need.values()}:
                    data = t.extractfile(member).read(member.size+1)
                    key = sha256(data).hexdigest()
                    if key in need:
                        verify(key not in found and pin(data)==need[key],"checkpoint")
                        found[key] = data
    verify(found.keys()==need.keys(),"two inputs")
    return found


def relocate(ref,home,found):
    moved = json.loads(json.dumps(ref))
    for label,row in moved["fixtures"].items():
        row["path"] = label+".json.gz"
        (home/row["path"]).write_bytes(found[row["identity"]["sha256"]])
    raw = (json.dumps(moved,sort_keys=True,indent=2)+"\n").encode()
    (home/"params.json").write_bytes(raw)
    actual = json.loads(raw)
    for key,value in ref["fixtures"].items():
        actual["fixtures"][key]["path"] = value["path"]
    verify(actual==ref,"only paths may differ")
    return raw


def execute(source,archive):
    ref,code = load_sources(source)
    found = inputs(archive,ref)
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for name,payload in code.items():
            (home/name).write_bytes(payload)
        raw = relocate(ref,home,found)
        call = ("import runpy,sys;sys.path.insert(0,'.');"
                "runpy.run_path('qualify_registered.py',run_name='__main__')")
        begin = time.monotonic_ns()
        p = subprocess.run([sys.executable,"-IBS","-c",call,"--protocol","params.json",
                            "--output","result.json"],capture_output=True,cwd=home,timeout=25)
        elapsed = time.monotonic_ns()-begin
        for name,row in ref["source_pins"].items():
            verify(pin((home/name).read_bytes())==row,"source changed")
        verify((home/"params.json").read_bytes()==raw,"protocol changed")
        for name,row in ref["fixtures"].items():
            verify(pin((home/(name+".json.gz")).read_bytes())==row["identity"],"input changed")
        if p.returncode:
            sys.stdout.buffer.write(p.stdout)
            sys.stderr.buffer.write(p.stderr)
            raise SystemExit(p.returncode)
        b = (home/"result.json").read_bytes()
        record = json.loads(b)
        verify(not p.stderr and json.loads(p.stdout)["identity"]==pin(b),"receipt identity")
        verify(record["passed"] and record["case_count"]==len(record["cases"])==32
               and all(item["passed"] for item in record["cases"]),"cases")
        verify(record["protocol"]==pin(raw) and record["source_pins"]==ref["source_pins"],"binding")
        verify(all(not record[k] for k in ("new_Actor_calls","new_worlds","new_fits",
                                          "new_native_calls","quality_gain_claimed")),"scope")
        return dict(archive=ARCHIVE,source_protocol=PROTOCOL,relocated=pin(raw),result=pin(b),
                    child_stdout=pin(p.stdout),exit=p.returncode,wall_ns=elapsed,passed=True,
                    cases=[item["case"] for item in record["cases"]],
                    rejections=[item["case"] for item in record["cases"] if "expected_rejection" in item],
                    changed=[item["changed_words"] for item in record["cases"] if "changed_words" in item],
                    profiles=record["cases"][0]["profiles"],fixtures=ref_ids(ref),
                    cpu_seconds=record["cpu_seconds"],rss_KiB=record["max_RSS_KiB"],
                    kernel=False,training=False,adoption=False)


def ref_ids(ref):
    return {k:r["identity"] for k,r in ref["fixtures"].items()}


if __name__=="__main__":
    print(json.dumps(execute(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
