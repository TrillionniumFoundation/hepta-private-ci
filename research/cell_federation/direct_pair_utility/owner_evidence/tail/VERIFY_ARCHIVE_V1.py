#!/usr/bin/env python3
"""Read-only byte verification of delivered evidence; execute no archived source."""
import argparse,gzip,hashlib,io,json,tarfile
from pathlib import Path
def digest_file(path):
 h=hashlib.sha256();size=0
 with path.open("rb") as f:
  while raw:=f.read(1024*1024):h.update(raw);size+=len(raw)
 return size,h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument("directory",type=Path);a=p.parse_args()
 index=json.loads((a.directory/"PORTABLE_INDEX_V1.json").read_bytes())
 core_path=a.directory/"INDEX.json"
 if digest_file(core_path)!=(index["archive_index"]["bytes"],index["archive_index"]["sha256"]):raise ValueError("archive index differs")
 core=json.loads(core_path.read_bytes())
 manifest_path=a.directory/index["compressed_manifest"]["relative"]
 if digest_file(manifest_path)!=(index["compressed_manifest"]["bytes"],index["compressed_manifest"]["sha256"]):raise ValueError("compressed manifest differs")
 raw=gzip.decompress(manifest_path.read_bytes())
 if (len(raw),hashlib.sha256(raw).hexdigest())!=(core["manifest"]["bytes"],core["manifest"]["sha256"]):raise ValueError("original manifest differs")
 rows=[json.loads(line) for line in raw.splitlines()]
 expected={row["member"]:row for row in rows}
 if len(expected)!=len(rows):raise ValueError("duplicate manifest member")
 # Verify all delivered chunks in order. The original archive may be retained
 # separately; this operation never writes or extracts an archived member.
 overall=hashlib.sha256();total=0
 for part in index["parts"]:
  path=a.directory/part["relative"]
  if digest_file(path)!=(part["bytes"],part["sha256"]):raise ValueError("archive part differs")
  with path.open("rb") as f:
   while data:=f.read(1024*1024):overall.update(data);total+=len(data)
 if (total,overall.hexdigest())!=(core["archive"]["bytes"],core["archive"]["sha256"]):raise ValueError("archive concatenation differs")
 archive=a.directory/"owner-tail.tar.gz"
 if not archive.exists():
  print(json.dumps({"all_parts_and_manifest_verified":True,"tar_member_readback":"not performed without original assembled archive","new_test_model_calls":0}));return
 if digest_file(archive)!=(core["archive"]["bytes"],core["archive"]["sha256"]):raise ValueError("assembled archive differs")
 seen=set()
 with tarfile.open(archive,"r|gz") as tar:
  for member in tar:
   if not member.isfile() or member.name in seen:raise ValueError("unexpected archive type or duplicate")
   seen.add(member.name);source=tar.extractfile(member);h=hashlib.sha256();size=0
   while data:=source.read(1024*1024):h.update(data);size+=len(data)
   row=core["special_metadata"] if member.name=="ARCHIVE_SPECIAL_METADATA.json" else expected[member.name]
   if (size,h.hexdigest())!=(row["bytes"],row["sha256"]):raise ValueError("archived original differs")
 if seen!=set(expected)|{"ARCHIVE_SPECIAL_METADATA.json"}:raise ValueError("archive member inventory differs")
 print(json.dumps({"all_parts_and_manifest_verified":True,"tar_members_verified":len(seen),"new_test_model_calls":0,"production_reward_authorized":False}))
if __name__=="__main__":main()
