"""Build a public-only, single-child 60-second Kaggle environment probe."""
import ast
import hashlib
import json
from pathlib import Path

ORIGINAL_BOOTSTRAP_SHA = "5f3ea51d747af0af48cc89b3b5d920c4d4def1c0b4cb481e7929be12ed1ba5d8"
REQUEST_ID = "wsp-20261130-upper-public-network-4cbd-v1"

PREAMBLE = '''import base64,hashlib,json,os,resource,signal,stat,subprocess,time
from pathlib import Path
START=time.monotonic()
def save(path,data):
    with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
def canonical(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\\n").encode()
'''

BODY = '''
def main(child_source,child_sha,request_id,output=Path("/kaggle/working"),scratch=None):
    os.umask(0o077);output=Path(output)
    if not output.is_dir() or output.is_symlink() or any(output.iterdir()):raise ValueError("fresh output directory")
    if hashlib.sha256(child_source).hexdigest()!=child_sha:raise ValueError("whole public child source")
    scratch=Path(scratch or "/tmp")/("hepta-public-network-"+hashlib.sha256(request_id.encode()).hexdigest()[:24])
    scratch.mkdir(mode=0o700,exist_ok=False);save(scratch/"probe.py",child_source)
    argv=[os.path.abspath(__import__("sys").executable),"-B",str(scratch/"probe.py"),str(output)]
    observed=wait_owner(argv,output)
    closed=observed["owner_reaped"] or not observed["child_started"]
    usage=resource.getrusage(resource.RUSAGE_SELF)
    cpu=None if observed["waited_owner_cpu_seconds"] is None else usage.ru_utime+usage.ru_stime+observed["waited_owner_cpu_seconds"]
    child_result=None
    if closed and (output/"ENVIRONMENT_RESULT.json").exists():
        data=(output/"ENVIRONMENT_RESULT.json").read_bytes()
        if len(data)>65536:raise ValueError("bounded diagnostic result")
        child_result=json.loads(data)
    result=dict(schema="hepta-public-kaggle-environment-owner-v1",request_id=request_id,
        child_source_sha256=child_sha,**observed,child_result=child_result,
        cleanup_certain=bool(observed["owner_reaped"] and not observed["supervision_errors"]),
        cleanup_scope="Reviewed one-process stdlib child with zero subprocess/fork calls",
        complete_waited_cpu_seconds=cpu,wall_before_receipt=time.monotonic()-START,
        environment_complete=bool(observed["owner_exit_code"]==0 and not observed["supervision_errors"]
            and child_result and child_result["status"]=="ALL_FOUR_PLANNED_OBSERVATIONS_RECORDED"),
        scientific_qualification=False,private_inputs=0,model_calls=0,worlds=0,entropy=0,
        provider_terminal_required=True,cost_tail="Manifest, final console and interpreter exit remain a prefix")
    save(output/"ENVIRONMENT_OWNER.json",canonical(result))
    if not closed:
        print(json.dumps(dict(schema="hepta-public-kaggle-environment-ack-v1",request_id=request_id,
            cleanup_unknown=True,manifest_written=False,scientific_qualification=False)),flush=True)
        return result
    records=[];total=0
    for path in sorted(output.iterdir()):
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>1<<20:
            raise ValueError("bounded complete environment output")
        raw=path.read_bytes();total+=len(raw)
        records.append(dict(path=path.name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    if len(records)>16 or total>(2<<20)-65536:raise ValueError("bounded complete environment outputs including manifest reserve")
    manifest=canonical(dict(schema="hepta-artifact-manifest-v1",request_id=request_id,files=records))
    if len(manifest)>65536:raise ValueError("small execution manifest")
    save(output/"KAGGLE_MANIFEST.json",manifest)
    print(json.dumps(dict(schema="hepta-public-kaggle-environment-ack-v1",request_id=request_id,
        cleanup_unknown=not result["cleanup_certain"],manifest_written=True,
        manifest=dict(bytes=len(manifest),sha256=hashlib.sha256(manifest).hexdigest()),
        environment_complete=result["environment_complete"],complete_waited_cpu_seconds=cpu,
        wall_before_final_print=time.monotonic()-START,scientific_qualification=False)),flush=True)
    return result
'''


def assemble(child_source, original_bootstrap):
    if hashlib.sha256(original_bootstrap).hexdigest() != ORIGINAL_BOOTSTRAP_SHA:
        raise ValueError("original 7-control process helper identity")
    source = original_bootstrap.decode()
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "wait_owner")
    helper = ast.get_source_segment(source, node)
    if helper.count(">590") != 1:
        raise ValueError("one timeout literal amendment")
    helper = helper.replace(">590", ">50")
    prefix = PREAMBLE + helper + "\n" + BODY
    call = "\nif __name__=='__main__':\n    main(" + repr(child_source) + "," + repr(hashlib.sha256(child_source).hexdigest()) + "," + repr(REQUEST_ID) + ")\n"
    return (prefix + call).encode(), prefix
