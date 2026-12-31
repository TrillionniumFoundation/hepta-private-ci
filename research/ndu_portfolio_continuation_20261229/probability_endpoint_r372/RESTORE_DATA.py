#!/usr/bin/env python3
"""Restore the original saved data bytes. No imports of candidate code or execution."""
from pathlib import Path,PurePosixPath
import hashlib,json,os,stat
ROOT=Path(__file__).resolve().parent
EXPECTED_BUNDLE={"bytes":247607,"sha256":"a382b71482a15418dc99204fe862301139344a57621b98a67ba77325f3fc2b30"}
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def main():
 raw=(ROOT/"ACTUAL_DATA_BUNDLE.json").read_bytes()
 if pin(raw)!=EXPECTED_BUNDLE:raise ValueError("data bundle identity")
 j=json.loads(raw)
 if j["schema"]!="hepta.ndu.original-utf8-actual-data-bundle.v1":raise ValueError("data bundle schema")
 names=set()
 for item in j["files"]:
  name=item["filename"];rel=PurePosixPath(name)
  if rel.is_absolute() or ".." in rel.parts or "\\" in name or name in names:raise ValueError("unique relative data member")
  names.add(name)
  if rel.suffix not in (".json",".bin"):raise ValueError("data file only")
  raw=item["content"].encode()
  if pin(raw)!={k:item[k] for k in ("bytes","sha256")}:raise ValueError("original data identity")
  target=ROOT.joinpath(*rel.parts)
  parent=ROOT
  for part in rel.parts[:-1]:
   parent=parent/part
   if parent.is_symlink():raise ValueError("symlink parent")
   parent.mkdir(exist_ok=True)
  if target.is_symlink():raise ValueError("symlink target")
  if target.exists():
   if not stat.S_ISREG(target.stat().st_mode) or target.read_bytes()!=raw:raise ValueError("existing file differs")
  else:
   with target.open("xb") as stream:
    if stream.write(raw)!=len(raw):raise OSError("short write")
    stream.flush();os.fsync(stream.fileno())
  if target.read_bytes()!=raw:raise OSError("data readback")
 print(json.dumps({"restored_original_files":len(names),"candidate_executions":0}))
if __name__=="__main__":main()
