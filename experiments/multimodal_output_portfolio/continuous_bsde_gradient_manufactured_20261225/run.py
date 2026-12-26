"""Unique qualification child. Full source admission precedes scientific imports."""
import argparse,hashlib,json,os,pathlib,platform,resource,sys,time,traceback
def sha(data):return hashlib.sha256(data).hexdigest()
def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    data=(json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    parser.add_argument("--expected-manifest",required=True)
    parser.add_argument("--published-commit",required=True)
    args=parser.parse_args()
    out=pathlib.Path(args.output);out.mkdir(parents=True,exist_ok=False)
    source=pathlib.Path(__file__).resolve().parent
    raw=(source/"SOURCE_MANIFEST.json").read_bytes()
    if sha(raw)!=args.expected_manifest:raise ValueError("manifest identity")
    manifest=json.loads(raw);members=manifest["members"]
    expected={x["path"] for x in members}
    actual={p.name for p in source.iterdir() if p.is_file() and p.name!="SOURCE_MANIFEST.json"}
    if actual!=expected:raise ValueError("source member set")
    for item in members:
        name=item["path"]
        if "/" in name or name in (".",".."):raise ValueError("source basename")
        p=source/name
        if p.is_symlink():raise ValueError("source symlink")
        data=p.read_bytes()
        if len(data)!=item["bytes"] or sha(data)!=item["sha256"]:raise ValueError("source member hash")
    if len(args.published_commit)!=40 or any(c not in "0123456789abcdef" for c in args.published_commit):
        raise ValueError("full published commit")
    executable=pathlib.Path(sys.executable).resolve()
    env={"python_executable":str(executable),"python_sha256":sha(executable.read_bytes()),
         "python_version":sys.version,"platform":platform.platform(),
         "cpu_limit":resource.getrlimit(resource.RLIMIT_CPU),
         "address_space_limit":resource.getrlimit(resource.RLIMIT_AS),
         "file_size_limit":resource.getrlimit(resource.RLIMIT_FSIZE),
         "single_worker":True,"numpy_used":False,
         "source_manifest_sha256":sha(raw),"published_commit":args.published_commit}
    save(out/"ADMISSION.json",{"status":"passed_before_scientific_imports","environment":env,
                              "members":members})
    from config import COOPERATIVE_SECONDS
    from ledger_store import Store,Ledger
    from qualification import run
    from qualification_raw_writes import verify_raw_writes
    store=Store(out/"data",COOPERATIVE_SECONDS)
    ledger=Ledger(store)
    start=time.monotonic()
    try:
        raw_write_checks=verify_raw_writes(store)
        result=run(store,ledger)
        result["pure_raw_write_qualification"]=raw_write_checks
        result["science_wall_seconds"]=time.monotonic()-start
        result["environment"]=env
        store.json("RESULT.json",result)
        print(json.dumps({"status":"passed","matrix_counts":result["matrix_counts"],
                          "work":ledger.snapshot(),"wall":result["science_wall_seconds"]},
                         sort_keys=True),flush=True)
        return 0
    except BaseException as exc:
        failure={"status":"failed","exception":type(exc).__name__,"message":str(exc),
                 "traceback":traceback.format_exc(),"work":ledger.snapshot(),
                 "science_wall_seconds":time.monotonic()-start,
                 "failure_reserve":"outside the bounded science Store; only exception/metadata"}
        try:save(out/"FAILURE.json",failure)
        except BaseException as save_error:
            print("Failure metadata retention also failed: "+repr(save_error),file=sys.stderr,flush=True)
        print(failure["traceback"],file=sys.stderr,flush=True)
        return 1
    finally:store.close()
if __name__=="__main__":
    raise SystemExit(main())
