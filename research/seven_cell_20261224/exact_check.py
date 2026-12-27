"""Prepare a copy, validate the Rust context, perform at most one call, replay without a port."""
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys

from exact_bridge import digest, ensure, reference, retained, sources, LIB

HISTORY = "6893624cf7093d41a7dc2cfb79bb1a2544926148b24cc1ed29f9aaa12df25e12"
BUILD = "a534684ac38997dfbfb89bd972344e885ca5586485833b55826690e47e5d6055"


def inventory(folder):
    return {p.relative_to(folder).as_posix():digest(p.read_bytes())
            for p in sorted(folder.rglob("*")) if p.is_file()}


def execute(mode,exe,source,history,archive,root):
    sources()
    ensure(digest(archive.read_bytes())==HISTORY,"history manifest")
    expected = json.loads(gzip.decompress(archive.read_bytes()))
    ensure(expected["cold_matches"] and inventory(history)==expected["files"],"cold owner files")
    sample = root/"owner"
    dest = root/"qualification"
    library = source/"libmem_exact_loss.so"
    ensure(digest(library.read_bytes())==LIB and digest((source/"BUILD_RESULT.json").read_bytes())==BUILD,
           "actual build")
    if mode=="prepare":
        root.mkdir()
        shutil.copytree(history,sample)
    ensure(inventory(sample)==expected["files"],"original copy")
    if mode=="compute":
        ensure(not (dest/"calls").exists() and not (dest/"output.bin").exists(),"no second call")
        with (root/"dispatch.once").open("xb") as f:
            f.write(digest(exe.read_bytes()).encode())
    if mode!="prepare":
        ensure((root/"dispatch.once").read_text()==digest(exe.read_bytes()),"same consumer")
    bridge = Path(__file__).resolve().with_name("exact_bridge.py")
    args = [sys.executable,bridge,library] if mode=="compute" else ["/unavailable"]*3
    result = subprocess.run([exe,mode,sample,dest,*args],check=True,timeout=60,stdout=subprocess.PIPE)
    obj = json.loads(result.stdout)
    ensure(obj["parent"]==expected["report"]["signed_parent"] and
           obj["uses"]==expected["report"]["uses"] and obj["sum"]==expected["report"]["target_sum_q24"]
           and obj["new_q24"]==expected["report"]["v1_bias_q24"],"historical parent or proposal")
    raw,oracle = reference(dest,obj["context"])
    ensure(digest(raw)==obj["input_sha256"],"Rust wire")
    ensure(inventory(history)==inventory(sample)==expected["files"],"immutable owner")
    for file,key in (("parent.bin","parent_head"),("candidate.bin","candidate_head")):
        ensure(digest((dest/file).read_bytes())==obj[key],"bound heads")
    if mode=="prepare":
        ensure(not (dest/"calls").exists() and obj["new_native_calls"]==0,"premature dispatch")
        return obj
    out,receipt = retained(dest,obj["context"])
    ensure(oracle==out==(dest/"output.bin").read_bytes(),"numerical reference")
    ensure(int.from_bytes(out[112:120],"little",signed=True)==obj["delta_q48"],"same difference")
    return dict(rust=obj,library_sha256=LIB,build_result_sha256=BUILD,owner_files=len(expected["files"]),
                output_sha256=digest(out),unchanged_owner=True,guarded_buffers=True,
                wall_ns_around_f0=receipt["wall_ns_around_f0"],cpu_ns_around_f0=receipt["process_cpu_ns_around_f0"],
                new_legacy_native_calls=0)


if __name__=="__main__":
    mode = sys.argv[1]
    ensure(mode in ("prepare","compute","replay"),"mode")
    result = execute(mode,*[Path(p).resolve() for p in sys.argv[2:]])
    print(json.dumps(result,indent=2,sort_keys=True))
