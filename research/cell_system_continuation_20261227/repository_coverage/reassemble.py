#!/usr/bin/env python3
"""Reassemble split machine-generated audit indexes with exact byte identities."""
import argparse,hashlib,json,pathlib,os
def digest(b):return hashlib.sha256(b).hexdigest()
def safe(root,name):
 p=pathlib.PurePosixPath(name)
 if p.is_absolute() or ".." in p.parts:raise ValueError("relative contained path required")
 return root.joinpath(*p.parts)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--root",type=pathlib.Path,default=pathlib.Path(__file__).resolve().parent);ap.add_argument("--output",type=pathlib.Path,required=True);a=ap.parse_args()
 manifest=json.loads((a.root/"ARCHIVE_PARTS.json").read_text());verified=[]
 for row in manifest["files"]:
  chunks=[]
  for index,part in enumerate(row["parts"]):
   if part["index"]!=index:raise ValueError("noncanonical part order")
   data=safe(a.root,part["path"]).read_bytes()
   if len(data)!=part["bytes"] or digest(data)!=part["sha256"]:raise ValueError("part identity mismatch")
   chunks.append(data)
  data=b"".join(chunks)
  if len(data)!=row["bytes"] or digest(data)!=row["sha256"]:raise ValueError("whole identity mismatch")
  oid=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
  if oid!=row["git_blob"]:raise ValueError("whole Git identity mismatch")
  dest=safe(a.output,row["path"]);dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():
   if dest.read_bytes()!=data:raise ValueError("existing destination differs")
  else:
   temp=dest.with_name(dest.name+".partial")
   with temp.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
   temp.replace(dest)
  verified.append({"path":row["path"],"bytes":len(data),"sha256":digest(data),"git_blob":oid})
 print(json.dumps({"reassembled":verified,"status":"all_exact"},sort_keys=True))
if __name__=="__main__":main()
