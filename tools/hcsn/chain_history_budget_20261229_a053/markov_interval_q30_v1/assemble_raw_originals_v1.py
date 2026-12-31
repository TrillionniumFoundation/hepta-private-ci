"""Verify or assemble exact byte fragments; no candidate/reference imports."""
import argparse,hashlib,json,os,stat
from pathlib import Path
MANIFEST_SHA="4393a9d02ddc8d0c9931f6888edbadaa5fcf98925b55ceb0b4a8d55d5451b226"
ROOT=Path(__file__).resolve().parent
def read_regular(path,maximum):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  before=os.fstat(fd)
  if not stat.S_ISREG(before.st_mode)or before.st_size>maximum:raise ValueError("file type/size")
  with os.fdopen(fd,"rb",closefd=False)as f:data=f.read(maximum+1)
  after=os.fstat(fd)
  if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):raise ValueError("input changed")
  if len(data)!=before.st_size:raise ValueError("length")
  return data
 finally:os.close(fd)
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--output-dir",type=Path)
 args=ap.parse_args()
 raw=read_regular(ROOT/"RAW_PARTS_MANIFEST_V1.json",65536)
 if hashlib.sha256(raw).hexdigest()!=MANIFEST_SHA:raise ValueError("manifest SHA")
 m=json.loads(raw);streams=m["streams"]
 if len(streams)!=2 or m["part_bytes_max"]!=196608:raise ValueError("closed stream set")
 assembled={}
 for stream in streams:
  name=stream["name"]
  if name not in {"transitions","expanded_inputs"}or name in assembled:raise ValueError("stream name")
  chunks=[];offset=0
  if len(stream["parts"])>16:raise ValueError("part count")
  for i,item in enumerate(stream["parts"]):
   rel=f"raw-parts/{name}/{i:03d}.part"
   if item["path"]!=rel or item["index"]!=i or item["offset"]!=offset:raise ValueError("part ordering")
   data=read_regular(ROOT/rel,196608)
   if len(data)!=item["bytes"]or hashlib.sha256(data).hexdigest()!=item["sha256"]:raise ValueError("part identity")
   chunks.append(data);offset+=len(data)
  data=b"".join(chunks)
  if len(data)!=stream["bytes"]or hashlib.sha256(data).hexdigest()!=stream["sha256"]:raise ValueError("whole identity")
  filename=stream["output_name"]
  if filename not in {"TRANSITIONS.original.jsonl","EXPANDED_INPUTS_V1.jsonl"}:raise ValueError("output name")
  assembled[name]=(filename,data)
 if args.output_dir is not None:
  args.output_dir.mkdir(exist_ok=False)
  for filename,data in assembled.values():
   with (args.output_dir/filename).open("xb")as f:f.write(data);f.flush();os.fsync(f.fileno())
 print(json.dumps({"verified":True,"streams":[{"name":n,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}for n,(_,data)in assembled.items()],"output_dir":str(args.output_dir)if args.output_dir else None,"scientific_calls":0},sort_keys=True))
if __name__=="__main__":main()
