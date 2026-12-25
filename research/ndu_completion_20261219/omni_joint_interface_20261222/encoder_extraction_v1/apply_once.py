"""Exact-byte two-hunk materialization only; never import, AST-parse or execute model code."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import time

SOURCE=Path("/home/qian-qi/.cache/ndu-dream-initial-encoder-extraction-source-282018167c22-v1/source_v1")
BASE=Path("/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-google-namespace-v1/stage_v1/inputs/model_code/modeling_dream.py")
OUTPUT=Path("/home/qian-qi/.cache/ndu-dream-initial-encoder-extraction-result-282018167c22-v1/materialized_v1")
PYTHON=Path("/usr/bin/python3.14")
BASE_PIN=dict(bytes=49966,sha256="5c7d77b42d71f889b734997d1dc67a47291effd81eaaf6f3c883336939b6efde")
PATCH_PIN=dict(bytes=2966,sha256="1e2f6552593ed62e961b2753324ee89aaccc72c5af8edc531e148cb39fc4fa1f")
CANDIDATE_PIN=dict(bytes=50506,sha256="e22bf7e8926703b05169a8b55af3f744fe541cd2c0614c2229759beeb5c1f56c")
PYTHON_PIN=dict(bytes=7477160,sha256="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
FIELDS=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
START=time.monotonic()
IO=dict(read_attempts=0,read_bytes=0,write_bytes=0,events=[],cleanup_errors=[])


def need(ok,name):
    if not ok:raise ValueError(name)


def check():
    need(time.monotonic()-START<50,"source_materialization_50s_deadline")
    parent=OUTPUT if OUTPUT.exists() else SOURCE
    need(shutil.disk_usage(parent).free>=8<<20,"source_materialization_keep_8MiB")


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def close(stream,primary,stage):
    if stream is None:return
    try:stream.close()
    except BaseException as error:
        IO["cleanup_errors"].append(dict(stage=stage,type=type(error).__name__,message=str(error)))
        if primary is None:raise
        primary.add_note("source_close:"+repr(IO["cleanup_errors"][-1]))


def read(path,expected):
    check();IO["read_attempts"]+=1
    need(IO["read_attempts"]<=16 and path.is_absolute() and path.resolve(strict=True)==path,
         "canonical_source_read")
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==expected["bytes"]
         and IO["read_bytes"]+before.st_size+1<=16<<20,"reserved_whole_source_extent")
    stream=primary=None;event=dict(path=str(path),returned_bytes=0,complete=False)
    IO["events"].append(event)
    try:
        stream=path.open("rb",buffering=0)
        need(all(getattr(os.fstat(stream.fileno()),k)==getattr(before,k) for k in FIELDS),
             "source_same_open_descriptor")
        blocks=[]
        while True:
            check()
            block=stream.read(min(65536,before.st_size+1-event["returned_bytes"]))
            event["returned_bytes"]+=len(block);IO["read_bytes"]+=len(block)
            need(event["returned_bytes"]<=before.st_size and IO["read_bytes"]<=16<<20,
                 "actual_source_read_extent")
            if not block:break
            blocks.append(block)
        raw=b"".join(blocks);after=path.lstat();descriptor=os.fstat(stream.fileno())
        need(all(getattr(before,k)==getattr(after,k)==getattr(descriptor,k) for k in FIELDS)
             and pin(raw)==expected,"complete_original_source_identity")
        event.update(complete=True,identity=expected)
        return raw
    except BaseException as error:
        primary=error;event["failure"]=dict(type=type(error).__name__,message=str(error));raise
    finally:close(stream,primary,"read:"+str(path))


def apply_exact(base,patch):
    need(base.endswith(b"\n") and patch.endswith(b"\n") and b"\r" not in base+patch,
         "fixed_LF_complete_source")
    old=base.splitlines(keepends=True);lines=patch.splitlines(keepends=True)
    need(lines[:2]==[b"--- a/modeling_dream.py\n",b"+++ b/modeling_dream.py\n"],"one_exact_patch_target")
    out=[];cursor=0;index=2;hunks=0;changed=0
    while index<len(lines):
        match=re.fullmatch(rb"@@ -([0-9]+),([0-9]+) \+([0-9]+),([0-9]+) @@\n",lines[index])
        need(match is not None,"canonical_unified_hunk");index+=1
        start,count,new_start,new_count=map(int,match.groups())
        need(1<=start<=len(old)+1 and start-1>=cursor,"ordered_nonoverlapping_old_hunk")
        out.extend(old[cursor:start-1]);cursor=start-1
        need(len(out)==new_start-1,"exact_new_hunk_position")
        removed=added=0
        while index<len(lines) and not lines[index].startswith(b"@@ "):
            line=lines[index];index+=1;mark,body=line[:1],line[1:]
            need(mark in (b" ",b"-",b"+") and body.endswith(b"\n"),"complete_patch_operation")
            if mark!=b"+":
                need(cursor<len(old) and old[cursor]==body,"exact_context_no_fuzz")
                cursor+=1;removed+=1
            if mark!=b"-":out.append(body);added+=1
            changed+=int(mark!=b" ")
        need((removed,added)==(count,new_count),"exact_hunk_extents")
        hunks+=1
    out.extend(old[cursor:])
    need(hunks==2 and changed==45,"frozen_two_hunks_45_changed_lines")
    return b"".join(out)


def write(path,raw):
    check()
    need(path.parent==OUTPUT and not path.exists() and not path.is_symlink()
         and IO["write_bytes"]+len(raw)<=128<<10,"create_only_bounded_candidate")
    stream=primary=None
    try:
        stream=path.open("xb",buffering=0)
        view=memoryview(raw)
        while view:
            count=stream.write(view)
            if type(count) is int and count>0:IO["write_bytes"]+=count
            need(type(count) is int and 0<count<=len(view) and IO["write_bytes"]<=128<<10,
                 "actual_candidate_write_return")
            view=view[count:]
        os.fsync(stream.fileno())
    except BaseException as error:primary=error;raise
    finally:close(stream,primary,"write:"+str(path))
    return pin(raw)


def sync_directory(path):
    descriptor=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    primary=None
    try:os.fsync(descriptor)
    except BaseException as error:primary=error;raise
    finally:
        try:os.close(descriptor)
        except BaseException as error:
            IO["cleanup_errors"].append(dict(stage="directory_close",type=type(error).__name__,message=str(error)))
            if primary is None:raise
            primary.add_note(str(IO["cleanup_errors"][-1]))

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def main():
    need(sys.argv==[str(SOURCE/"apply_once.py")] and __debug__ and sys.flags.optimize==0
         and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
         and Path(__file__).resolve()==SOURCE/"apply_once.py" and Path(sys.executable).resolve()==PYTHON
         and tuple(sys.version_info[:3])==(3,14,4),"fixed_byte_materializer_invocation")
    read(PYTHON,PYTHON_PIN)
    base=read(BASE,BASE_PIN);patch=read(SOURCE/"INITIAL_ENCODER_SOURCE_ONLY.patch",PATCH_PIN)
    candidate=apply_exact(base,patch)
    need(pin(candidate)==CANDIDATE_PIN and candidate.count(b"def encode_generation_initial_v1(")==1
         and candidate.count(b"inputs_embeds = self.encode_generation_initial_v1(input_ids, audios, audio_indices)")==1,
         "whole_candidate_and_unique_extracted_method")
    need(not OUTPUT.parent.exists() and not OUTPUT.parent.is_symlink()
         and OUTPUT.parent.parent.resolve(strict=True)==OUTPUT.parent.parent
         and shutil.disk_usage(OUTPUT.parent.parent).free>=16<<20,"fresh_owned_materialization_root")
    OUTPUT.parent.mkdir(mode=0o700);OUTPUT.mkdir(mode=0o700)
    candidate_pin=write(OUTPUT/"modeling_dream.py",candidate)
    need(read(OUTPUT/"modeling_dream.py",candidate_pin)==candidate,"complete_candidate_readback")
    need(read(BASE,BASE_PIN)==base and read(SOURCE/"INITIAL_ENCODER_SOURCE_ONLY.patch",PATCH_PIN)==patch,
         "original_source_and_patch_unchanged")
    read(PYTHON,PYTHON_PIN)
    result=dict(schema="hepta.dream.initial-encoder-byte-materialization.v1",passed=True,
        base=dict(path=str(BASE),**BASE_PIN),patch=PATCH_PIN,candidate=candidate_pin,
        changed_lines=45,hunks=2,AST_parses=0,model_imports=0,model_calls=0,
        original_generate_no_grad_and_sampler_preserved_by_exact_patch=True,
        execution_equivalence_claimed=False,source_IO_before_final_artifacts=json.loads(encode(IO)),
        wall_before_final_artifacts_seconds=time.monotonic()-START,
        final_success_requires_actual_H0=True)
    rp=write(OUTPUT/"RESULT.json",encode(result))
    mp=write(OUTPUT/"MANIFEST.json",encode(dict(schema="hepta.dream.source-materialization.outputs.v1",
        files={"modeling_dream.py":candidate_pin,"RESULT.json":rp})))
    need(read(OUTPUT/"RESULT.json",rp)==encode(result),"result_complete_readback")
    read(OUTPUT/"MANIFEST.json",mp)
    sync_directory(OUTPUT);sync_directory(OUTPUT.parent)
    need({p.name for p in OUTPUT.iterdir()}=={"modeling_dream.py","RESULT.json","MANIFEST.json"}
         and not IO["cleanup_errors"],"complete_materialization_inventory")
    check()
    print(json.dumps(dict(passed=True,output=str(OUTPUT),candidate=candidate_pin,model_calls=0,
        AST_parses=0,read_bytes=IO["read_bytes"],write_bytes=IO["write_bytes"]),sort_keys=True),flush=True)
    check()
    return 0


if __name__=="__main__":
    raise SystemExit(main())
