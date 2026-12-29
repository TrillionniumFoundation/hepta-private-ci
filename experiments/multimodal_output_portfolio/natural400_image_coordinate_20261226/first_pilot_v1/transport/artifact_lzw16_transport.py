"""Lossless LZW16 artifact transport; no numerical/model execution."""
import array,hashlib,json,os,stat,sys
from pathlib import Path
ROOT=Path("/home/qian-qi/work/ndu-natural400-image-coordinate-pilot-29c21622-20261226-v1")
SRC=ROOT/"first_pilot_v1/science/RESULT.json"
SIZE=10707813
SHA="9eb48efaef8607098ccc9f7ad3e5cdf3f99befda57f1583fba999f84db29ca99"
def record(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def write(p,b):
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    if p.read_bytes()!=b:raise OSError("Transport readback differs")
fd=os.open(SRC,os.O_RDONLY|os.O_NOFOLLOW)
with os.fdopen(fd,"rb") as f:
    before=os.fstat(f.fileno())
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=SIZE:
        raise ValueError("Pinned regular source")
    raw=f.read(SIZE+1);after=os.fstat(f.fileno())
if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
    raise ValueError("Source changed")
if record(raw)!={"bytes":SIZE,"sha256":SHA}:raise ValueError("Pinned source identity")
table={bytes([i]):i for i in range(256)};nxt=258;w=b"";codes=array.array("H",[256]);clears=1
for x in raw:
    one=bytes([x]);joined=w+one
    if joined in table:w=joined;continue
    codes.append(table[w])
    if nxt<65536:table[joined]=nxt;nxt+=1
    else:
        codes.append(256);clears+=1;table={bytes([i]):i for i in range(256)};nxt=258
    w=one
if w:codes.append(table[w])
codes.append(257)
if sys.byteorder!="little":codes.byteswap()
packed=codes.tobytes()
out=ROOT/"transport_image_result_v1";out.mkdir(mode=0o700)
write(out/"RESULT.lzw16",packed)
receipt={"schema":"lossless.lzw16.artifact-transport.v1","source":str(SRC),
 "original":record(raw),"packed":record(packed),"format":"little-endian u16; byte alphabet0..255; clear256; end257; next258; dictionary cap65536",
 "codes":len(codes),"clear_codes":clears,"source_modified":False,"model_calls":0,
 "numerical_reexecution":0,"script":record(Path(__file__).read_bytes())}
write(out/"RECEIPT.json",(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode())
print(json.dumps(receipt,sort_keys=True))
