"""CPU600 transport; source payload is inserted exactly once by the assembler."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

BUNDLE = None  # ASSEMBLER_INSERTS_FROZEN_PAYLOAD


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write(path,raw):
    if len(raw)>4*1024**2:raise ValueError("bounded bootstrap file")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def main():
    start=time.monotonic();work=Path.cwd().absolute();os.umask(0o077)
    sys.dont_write_bytecode=True;os.environ["PYTHONDONTWRITEBYTECODE"]="1"
    receipt=dict(schema="hepta.image-law-cloud-bootstrap.v1",request_id=BUNDLE["request_id"],
        source_freeze_sha256=BUNDLE["freeze_sha256"],science_entry_called=False,
        child_process_launched_by_bootstrap=False,automatic_retry=False,success=False)
    code=1;repo=None
    try:
        write(work/"BOOTSTRAP_ONCE.marker",(BUNDLE["request_id"]+"\n"+BUNDLE["freeze_sha256"]+"\n").encode())
        raw=BUNDLE["freeze_text"].encode()
        if hashlib.sha256(raw).hexdigest()!=BUNDLE["freeze_sha256"]:
            raise ValueError("bound freeze bytes")
        freeze=json.loads(raw);repo=work/"frozen_image_science";repo.mkdir(mode=0o700,exist_ok=False)
        if set(BUNDLE["files"])!={row["path"] for row in freeze["files"]}:
            raise ValueError("complete transport namespace")
        seen=set()
        for row in freeze["files"]:
            rel=Path(row["path"])
            if rel.is_absolute() or ".." in rel.parts or str(rel) in seen:
                raise ValueError("canonical unique source")
            seen.add(str(rel));body=BUNDLE["files"][row["path"]].encode()
            if identity(body)!={k:row[k] for k in ("bytes","sha256")}:
                raise ValueError("transported source identity")
            dest=repo/rel;dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True);write(dest,body)
        write(repo/"SOURCE_FREEZE.json",raw)
        sys.path.insert(0,str(repo))
        import run_image_atoms
        if Path(run_image_atoms.__file__).resolve()!=repo/"run_image_atoms.py":
            raise ValueError("frozen scientific entry path")
        sys.argv=[str(repo/"run_image_atoms.py"),"--repo",str(repo),"--freeze-sha256",BUNDLE["freeze_sha256"],
            "--inputs",os.environ["HEPTA_PRIVATE_INPUT_ROOT"],"--output",str(work)]
        receipt["science_entry_called"]=True
        code=run_image_atoms.main()
        result=json.loads((work/"RESULT.json").read_bytes())
        if type(code) is not int or code not in (0,1) or result["success"]!=(code==0):
            raise ValueError("scientific result/exit status disagreement")
        receipt["success"]=code==0;receipt["scientific_result"]=identity((work/"RESULT.json").read_bytes())
    except BaseException as error:
        code=1;receipt.update(error_type=type(error).__name__,error_message=str(error)[:2048],
            traceback=traceback.format_exc()[-16384:],scientific_partial_work_unknown=receipt["science_entry_called"])
    finally:
        receipt["elapsed_seconds"]=time.monotonic()-start;receipt["exit_code"]=code
        write(work/"BOOTSTRAP_RECEIPT.json",(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
        print(json.dumps({k:receipt[k] for k in ("schema","request_id","science_entry_called","success","exit_code")},sort_keys=True),flush=True)
    return code


if __name__=="__main__":raise SystemExit(main())
