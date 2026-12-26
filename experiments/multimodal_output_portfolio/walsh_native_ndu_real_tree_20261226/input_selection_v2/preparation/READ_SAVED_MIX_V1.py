"""Bounded read-only extraction of exactly fwd_001/fwd_002 Walsh inputs."""
import ast
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import time
import traceback
import zipfile

ROOT=Path("/home/qian-qi/work/ndu-walsh-native-ndu-real-tree-29c21622-20261226-v1")
INPUT=ROOT/"first_qualification_q1/science/input_originals/walsh_words.npz"
OUTPUT=ROOT/"mix_readback_v1"
SIZE=5515964
SHA="7feb6da80fb6c8a013c3eba32c601518152fc941793e97860819b360b59c53e2"
EXPECTED={"gain":(8,49),"bias":(8,49),"mix":(8,)}
started=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def write(path, raw):
    if len(raw)>65536:
        raise ValueError("Small retained artifact cap")
    fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n is None or n<=0:raise OSError("No write progress")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    returned=path.read_bytes()
    if returned!=raw:raise OSError("Full saved readback")
    return {"path":str(path),"bytes":len(raw),"sha256":digest(raw)}

def save(path, value):
    return write(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())

def check_time():
    if time.monotonic()-started>15:
        raise TimeoutError("Fixed readback deadline")

OUTPUT.mkdir(exist_ok=False)
rows=[]
status=1
error=None
try:
    before=INPUT.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=SIZE:
        raise ValueError("Pinned immutable NPZ type/size")
    fd=os.open(str(INPUT),os.O_RDONLY|os.O_NOFOLLOW)
    try:
        fst=os.fstat(fd)
        if (fst.st_dev,fst.st_ino,fst.st_size)!=(before.st_dev,before.st_ino,before.st_size):
            raise ValueError("Read identity race")
        chunks=[]
        total=0
        while True:
            check_time()
            chunk=os.read(fd,min(65536,SIZE+1-total))
            if not chunk:break
            chunks.append(chunk);total+=len(chunk)
            if total>SIZE:raise ValueError("Input exceeds pinned size")
        raw=b"".join(chunks)
        aft=os.fstat(fd)
    finally:os.close(fd)
    if (fst.st_dev,fst.st_ino,fst.st_size,fst.st_mtime_ns,fst.st_ctime_ns)!=(aft.st_dev,aft.st_ino,aft.st_size,aft.st_mtime_ns,aft.st_ctime_ns):
        raise ValueError("Input changed during read")
    if len(raw)!=SIZE or digest(raw)!=SHA:
        raise ValueError("Entire original NPZ SHA")
    archive_record={"path":str(INPUT),"bytes":SIZE,"sha256":SHA,"members":1178}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.infolist()
        if len(info)!=1178 or len(set(i.filename for i in info))!=1178:
            raise ValueError("Original saved member set size")
        for number in (1,2):
            for key,shape in EXPECTED.items():
                check_time()
                name="fwd_%03d_input_%s.npy"%(number,key)
                member=z.getinfo(name)
                if (member.flag_bits&1 or member.file_size>4096 or member.is_dir()
                        or member.compress_type not in (0,8)):
                    raise ValueError("Bounded designated NPY member")
                payload=z.read(name)
                retained=write(OUTPUT/name,payload)
                if payload[:6]!=b"\x93NUMPY":
                    raise ValueError("NPY magic")
                version=tuple(payload[6:8])
                if version==(1,0):
                    n=struct.unpack("<H",payload[8:10])[0];start=10
                elif version==(2,0):
                    n=struct.unpack("<I",payload[8:12])[0];start=12
                else:raise ValueError("NPY version")
                if n>1024 or start+n>len(payload):raise ValueError("NPY header bound")
                header=ast.literal_eval(payload[start:start+n].decode("ascii"))
                if (type(header) is not dict or set(header)!={"descr","fortran_order","shape"}
                        or header["descr"]!="<f8" or header["fortran_order"] is not False
                        or header["shape"]!=shape):
                    raise ValueError("Exact original F64 shape/order")
                data=payload[start+n:]
                count=math.prod(shape)
                if len(data)!=8*count:raise ValueError("Exact numeric payload length")
                values=struct.unpack("<"+"d"*count,data)
                if not all(math.isfinite(v) for v in values):raise ValueError("Finite old words")
                row={"name":name,"shape":shape,"dtype":"<f8","npy":retained,
                     "data_bytes":len(data),"data_sha256":digest(data),
                     "minimum":min(values),"maximum":max(values)}
                if key=="mix":
                    row.update(values=values,
                       f64_big_endian_words=tuple(struct.pack(">d",v).hex() for v in values),
                       float_hex=tuple(v.hex() for v in values),
                       all_zero=all(v==0 for v in values),
                       strict_interior=all(0<v<1 for v in values))
                rows.append(row)
    by_name={r["name"]:r for r in rows}
    same={}
    for key in ("gain","bias"):
        left=by_name["fwd_001_input_"+key+".npy"]
        right=by_name["fwd_002_input_"+key+".npy"]
        same[key]={"npy_words_equal":left["npy"]["sha256"]==right["npy"]["sha256"],
                   "data_words_equal":left["data_sha256"]==right["data_sha256"]}
    if not all(r["npy_words_equal"] and r["data_words_equal"] for r in same.values()):
        raise ValueError("Expected unchanged gain/bias across cold and base")
    if not by_name["fwd_001_input_mix.npy"]["all_zero"]:
        raise ValueError("Original source cold first call not all zero")
    if not by_name["fwd_002_input_mix.npy"]["strict_interior"]:
        raise ValueError("Original source second base call not interior")
    status=0
except BaseException as exc:
    error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
result={"schema":"ndu.walsh-tree.original-mix-readback.v1",
        "status":"PASSED" if status==0 else "FAILED","error":error,
        "input":{"path":str(INPUT),"bytes":SIZE,"sha256":SHA},
        "designated_arrays_returned":rows,
        "gain_bias_original_base_identity":same if "same" in locals() else None,
        "new_initializer_model_native_or_target_calls":0,
        "scientific_reruns":0,"other_NPZ_members_decoded":0,
        "reader_sha256":digest(Path(__file__).read_bytes()),
        "wall_seconds":time.monotonic()-started,
        "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID")}
saved=save(OUTPUT/"RESULT.json",result)
print(json.dumps({"status":result["status"],"result":saved},sort_keys=True),flush=True)
sys.exit(status)
