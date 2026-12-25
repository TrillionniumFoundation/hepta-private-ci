"""One fixed Torch range, or the separately authorized final archive assembly."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

SOURCE=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/segmented_acquisition_review_v1")


def load_source(name,pin):
    path=SOURCE/(name+".py")
    with path.open("rb") as stream:
        raw=stream.read(65537)
    if len(raw)!=pin["bytes"] or len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:
        raise ValueError("fixed_bootstrap_source")
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return module,len(raw)


def bootstrap():
    if len(sys.argv)!=4 or not re.fullmatch("complete|r0[3-9]|r1[01]",sys.argv[1]) or not all(
            re.fullmatch("[0-9a-f]{64}",x) for x in sys.argv[2:]):
        raise ValueError("fixed_mode_and_source_auth_SHA")
    with (SOURCE/"SOURCE_MANIFEST.json").open("rb") as stream:
        raw=stream.read(65537)
    if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=sys.argv[2]:
        raise ValueError("source_manifest_SHA")
    manifest=json.loads(raw)
    common,n=load_source("resume_common",manifest["files"]["resume_common.py"])
    admission,m=load_source("resume_admission",manifest["files"]["resume_admission.py"])
    return common,admission,raw,len(raw)+n+m


c,a,MANIFEST_RAW,BOOT_BYTES=bootstrap()


def copy_fragment(path,start,count,target,combined):
    stream=None; primary=None
    try:
        stream,before=c.open_input(path)
        c.need(before.st_size==c.PARTIAL_PIN["bytes"],"same_partial_size")
        stream.seek(start)
        done=0
        while done<count:
            c.checkpoint()
            raw=c.read_checked(stream,min(1048576,count-done))
            c.need(raw,"complete_saved_fragment")
            done+=len(raw); combined.update(raw)
            target.write(raw); c.OBS["write_returned_bytes"]+=len(raw)
        after=c.os.fstat(stream.fileno())
        c.need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
               (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"stable_saved_fragment")
    except BaseException as exc:
        primary=exc
    primary=c.close_all((stream,),primary)
    if primary is not None:
        raise primary


def acquire_range(index,auth,plan,originals,result):
    a.prior_ranges(auth,[] if index==3 else [3],plan,sys.argv[2],originals)
    section=plan["torch"]["ranges"][index]
    partial=c.ROOT/"archives_v1"/plan["torch"]["filename"]
    carried=3735552 if index==3 else 0
    if carried:
        c.hash_file(partial,c.PARTIAL_PIN)
        originals.append((partial,c.PARTIAL_PIN))
    def body(stream):
        combined=hashlib.sha256()
        if carried:
            copy_fragment(partial,section["first"],carried,stream,combined)
        wanted=dict(bytes=section["bytes"]-carried,
                    sha256=None if carried else section["sha256"])
        c.fetch_into(plan["torch"]["url"],wanted,stream,
                     [section["first"]+carried,section["last"]],combined)
        c.need(combined.hexdigest()==section["sha256"],"complete_original_range_SHA")
        c.OBS["HTTP_events"][-1]["full_original_range_SHA_verified"]=True
    filename="torch-range"+format(index,"02d")+".bin"
    c.create_artifact(filename,body)
    c.hash_file(c.OUTPUT/filename,section)
    result.update(segment=section,carried_unverified_bytes_now_enclosed=carried,
                  fresh_body_bytes=section["bytes"]-carried,full_original_range_SHA_verified=True)

def retained_prefix(target,torch,combined):
    path=c.ROOT/"archives_v1"/torch["filename"]
    stream=None; primary=None; checks=[]
    try:
        stream,before=c.open_input(path)
        c.need(before.st_size==c.PARTIAL_PIN["bytes"],"closed_partial_size")
        total=hashlib.sha256(); read=0
        parts=[dict(bytes=torch["prefix"]["bytes"],sha256=torch["prefix"]["sha256"])]
        parts += [{k:s[k] for k in ("bytes","sha256")} for s in torch["ranges"][:3]]
        parts += [dict(bytes=3735552,sha256=None)]
        for i,part in enumerate(parts):
            digest=hashlib.sha256(); done=0
            while done<part["bytes"]:
                c.checkpoint()
                block=c.read_checked(stream,min(1048576,part["bytes"]-done))
                c.need(block,"complete_retained_input")
                done+=len(block); read+=len(block); total.update(block); digest.update(block)
                if i<4:
                    target.write(block); c.OBS["write_returned_bytes"]+=len(block); combined.update(block)
            if i<4:
                c.need(digest.hexdigest()==part["sha256"],"original_prefix_or_complete_range_SHA")
                checks.append(dict(**part,verified=True))
        c.need(not c.read_checked(stream,1) and read==c.PARTIAL_PIN["bytes"]
               and total.hexdigest()==c.PARTIAL_PIN["sha256"],"complete_preserved_partial_SHA")
        after=c.os.fstat(stream.fileno())
        c.need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
               (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"stable_retained_partial")
    except BaseException as exc:
        primary=exc
    primary=c.close_all((stream,),primary)
    if primary is not None:
        raise primary
    return checks


def assemble(auth,plan,lock,originals,result):
    ranges=a.prior_ranges(auth,list(range(3,12)),plan,sys.argv[2],originals)
    torch=plan["torch"]
    originals.append((c.ROOT/"archives_v1"/torch["filename"],c.PARTIAL_PIN))
    def body(stream):
        combined=hashlib.sha256()
        result["retained_complete_checks"]=retained_prefix(stream,torch,combined)
        for i in range(3,12):
            item=ranges[i]; path=Path(item["path"])
            c.hash_file(path,item,stream,combined)
            originals.append((path,{k:item[k] for k in ("bytes","sha256")}))
        c.need(combined.hexdigest()==torch["sha256"],"complete_original_Torch_wheel_SHA")
    c.create_artifact(torch["filename"],body)
    wheels=[{k:torch[k] for k in ("filename","bytes","sha256")}]
    for key in ("numpy","installer"):
        item=plan[key]; filename=Path(item["path"]).name
        c.create_artifact(filename,lambda stream,item=item:c.hash_file(Path(item["path"]),item,stream))
        originals.append((Path(item["path"]),item))
        wheels.append(dict(filename=filename,**{k:item[k] for k in ("bytes","sha256")}))
    for item in lock["wheels"]:
        parsed=c.urllib.parse.urlsplit(item["url"])
        c.need(parsed.scheme=="https" and parsed.netloc=="files.pythonhosted.org" and not parsed.query
               and not parsed.fragment and c.urllib.parse.unquote(parsed.path.rsplit("/",1)[-1])==item["filename"],
               "exact_fixed_dependency_URL")
        c.create_artifact(item["filename"],lambda stream,item=item:c.fetch_into(item["url"],item,stream))
        wheels.append({k:item[k] for k in ("filename","bytes","sha256")})
    c.need(len(wheels)==12 and c.OBS["HTTP_attempted"]==c.OBS["HTTP_completed"]==9,"all_nine_new_dependencies")
    result["archives"]={}
    for item in wheels:
        path=c.OUTPUT/item["filename"]
        result["archives"][item["filename"]]=dict(**c.hash_file(path,item),ZIP=c.zip_directory(path))
    usage=a.owned_usage()
    c.need(2*c.OBS["ZIP_declared_uncompressed_bytes"]+usage["bytes"]+(128<<20)<=4<<30,
           "installation_headroom_includes_preserved_failed_and_segment_files")
    result.update(range_receipts=ranges,owned_usage_before_result=usage,
                  installation_peak_bound_bytes=2*c.OBS["ZIP_declared_uncompressed_bytes"]+usage["bytes"]+(128<<20))

def main():
    mode=sys.argv[1]; index=None if mode=="complete" else int(mode[1:])
    c.configure(index)
    result=dict(schema="hepta.e96.segmented-runtime-pre-admission.v1",mode=mode,passed=False,
                first_error=None,cleanup_errors=[],models=0,AD=0,LP=0,installs=0,
                bootstrap_read_calls=3,bootstrap_returned_bytes=BOOT_BYTES)
    originals=[]; made=False
    try:
        c.need(__debug__ and sys.executable=="/usr/bin/python3.14" and sys.flags.isolated
               and sys.flags.no_site and sys.flags.dont_write_bytecode,"fixed_stdlib_flags")
        c.need(SOURCE.resolve(strict=True)==SOURCE and c.ROOT.resolve(strict=True)==c.ROOT
               and c.OUTPUT.parent.resolve(strict=False)==c.OUTPUT.parent,"canonical_fixed_roots")
        c.OUTPUT.parent.mkdir(parents=True,exist_ok=True)
        c.OUTPUT.mkdir(exist_ok=False); made=True
        auth,plan,lock=a.admit(mode,sys.argv[2],sys.argv[3],MANIFEST_RAW,originals,result)
        if index is None:
            assemble(auth,plan,lock,originals,result)
        else:
            acquire_range(index,auth,plan,originals,result)
        c.checkpoint()
        result["passed"]=True
    except BaseException as exc:
        c.failure(result,exc)
    if made:
        return c.finish(result,originals)
    print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
    return 1


if __name__=="__main__":
    raise SystemExit(main())
