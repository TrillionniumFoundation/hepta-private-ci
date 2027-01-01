"""Bind already-collected successful environment evidence; never execute training."""
import hashlib,json,os
from pathlib import Path
import sys

TEMPLATE_PIN = {"bytes":140090,"sha256":"7a923c23998543dfc621bb166853884db556c4ad04ae0f0c8d0594b33f4de834"}
LAUNCHER_PIN = {"bytes":5641,"sha256":"62308bd05c3bdb76e6cae4ee057e0bc9163806d217f0d354e4262782656681cb"}
RESTORE_JOB = "1a2d36487e0-5600-282a"
NORMAL_KEY = "ndu-r399-context-ndu-one-update-retained-282018-v1"

def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def read(path, cap=2097152):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>cap:
        raise ValueError("bounded binding input")
    return path.read_bytes()

def unwrap(value):
    if type(value) is dict and "content" in value:
        if value.get("structuredContent") is not None:return value["structuredContent"]
        return json.loads(value["content"][0]["text"])
    return value

def write(path, raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    primary=None
    try:
        offset=0
        while offset<len(raw):
            n=os.write(fd,raw[offset:])
            if n<=0:raise OSError("binder nonprogress write")
            offset+=n
        os.fsync(fd)
    except BaseException as exc:primary=exc
    try:os.close(fd)
    except BaseException as exc:
        if primary is None:primary=exc
        else:print(json.dumps(dict(secondary_close=type(exc).__name__)),file=sys.stderr)
    if primary is not None:raise primary

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

root,actual,out=map(Path,sys.argv[1:4])
template=read(root/"TRANSPORT_TEMPLATE.json")
launcher=read(root/"LAUNCHER.py")
if pin(template)!=TEMPLATE_PIN or pin(launcher)!=LAUNCHER_PIN:raise ValueError("frozen owner/template changed")
status=unwrap(json.loads(read(actual/"H_STATUS.public.json")))
if (status.get("job_id")!=RESTORE_JOB or status.get("state")!="succeeded"
        or status.get("exit_code")!=0 or status.get("output_complete") is not True
        or status.get("output_durable") is not True or status.get("timed_out") is not False
        or status.get("cancelled") is not False
        or any(status.get("log_truncated",{}).values())):
    raise ValueError("complete actual environment H0 is required")
pages=json.loads(read(actual/"H_READS.public.json"))
joined={}
for direction in ("stdout","stderr"):
    offset=0;parts=[];ended=False
    for rawpage in pages:
        page=unwrap(rawpage)
        if page["job_id"]!=RESTORE_JOB:raise ValueError("read job identity")
        row=page[direction]
        if ended:
            if row["offset"]!=offset or row["next_offset"]!=offset or row["bytes_hex"]:raise ValueError("bytes after EOF")
            continue
        data=bytes.fromhex(row["bytes_hex"])
        if row["offset"]!=offset or row["next_offset"]!=offset+len(data) or data!=row["text"].encode():
            raise ValueError("lossless contiguous original stream")
        parts.append(data);offset=row["next_offset"];ended=row["eof"]
        if ended and row["size"]!=offset:raise ValueError("complete stream size")
    if not ended:raise ValueError("both EOFs are required")
    joined[direction]=b"".join(parts)
stdout=read(actual/"stdout.original.txt")
if joined["stdout"]!=stdout or joined["stderr"]!=read(actual/"stderr.original.txt"):
    raise ValueError("original stream join")
summary=json.loads(stdout)
result_raw=read(actual/"RESULT.original.json")
if pin(result_raw)!=summary.get("result_pin"):raise ValueError("actual full RESULT pin")
result=json.loads(result_raw)
summary_body={k:v for k,v in summary.items() if k!="result_pin"}
if result!=summary_body or result.get("passed") is not True or result.get("first_error") is not None or result.get("secondary_errors"):
    raise ValueError("successful original environment RESULT")
packet=json.loads(template)
if packet["environment_restore"]["result"] is not None or packet["environment_restore"]["job_id"]!=RESTORE_JOB:
    raise ValueError("unbound exact template")
if (result.get("interpreter")!=packet["interpreter"] or result.get("model_calls")!=0
        or result.get("tensor_loads")!=0 or result["import_validation"]["python"]!="3.12.3"
        or result["import_validation"]["torch"]!="2.9.1+cpu"):
    raise ValueError("actual CPU environment contract")
packet["environment_restore"]["result"]=pin(result_raw)
bound=encode(packet)
request=dict(host="rog",executable=packet["interpreter"],
    args=["-I","-B","-c",launcher.decode(),str(len(bound)),pin(bound)["sha256"]],
    cwd="/home/qian-qi",
    env=dict(PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",OMP_NUM_THREADS="1",
             MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES=""),
    stdin=bound.decode(),idempotency_key=NORMAL_KEY,timeout_seconds=600,
    cpu_quota_percent=100,memory_max_bytes=2147483648,nice=15)
out.mkdir(mode=0o700,exist_ok=False)
write(out/"REQUEST.packet.json",bound)
request_bytes=encode(request);write(out/"H_REQUEST.NORMAL.json",request_bytes)
receipt=dict(schema="hepta.r399.short-training-binding.v1",status="BOUND_NOT_EXECUTED",
    restore_job=RESTORE_JOB,template=TEMPLATE_PIN,launcher=LAUNCHER_PIN,
    environment_result=pin(result_raw),environment_stdout=pin(stdout),
    bound_packet=pin(bound),normal_request=pin(request_bytes),
    normal_key=NORMAL_KEY,model_calls=0,normal_H_dispatches=0)
write(out/"BINDING_RECEIPT.json",encode(receipt))
fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
primary=None
try:os.fsync(fd)
except BaseException as exc:primary=exc
try:os.close(fd)
except BaseException as exc:
    if primary is None:primary=exc
    else:print(json.dumps(dict(secondary_directory_close=type(exc).__name__)),file=sys.stderr)
if primary is not None:raise primary
print(json.dumps(receipt,sort_keys=True))
