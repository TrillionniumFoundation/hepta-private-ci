import hashlib,json,pathlib,tarfile
B=pathlib.Path("/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc")
result=json.loads((B/"gate-initial-v1/RESULT.json").read_text());assert result["exit_code"]==0 and result["all_planned_commands_executed"]
summaries=[]
for entry in result["results"]:
 p=B/"gate-initial-v1"/entry["gate"]/"combined.log";raw=p.read_bytes()
 assert hashlib.sha256(raw).hexdigest()==entry["log_sha256"]
 lines=raw.decode().splitlines()
 selected=[x for x in lines if "Starting " in x or "Summary [" in x or ("PASS [" in x and "fixed_anchor::" in x)]
 summaries.append({"gate":entry["gate"],"raw_sha256":entry["log_sha256"],"selected_original_lines":selected})
out=B/"TEST_SUMMARY_V1.json";assert not out.exists();out.write_text(json.dumps(summaries,indent=2)+"\n")
archive=pathlib.Path("/private/tmp/hepta-fixed-anchor-independent-review-d01ae8c518bc-v1.tar.gz")
assert hashlib.sha256(archive.read_bytes()).hexdigest()=="6c1d4341aca80950ac5eae9a004adc2193b33372b1a37150fe210a1151536335"
dest=B/"independent-static-review-v1";assert not dest.exists();dest.mkdir()
count=0
with tarfile.open(archive,"r:gz") as t:
 for member in t:
  parts=pathlib.PurePosixPath(member.name).parts
  assert parts and not member.name.startswith("/") and ".." not in parts
  target=dest.joinpath(*parts)
  if member.isdir():target.mkdir(parents=True,exist_ok=True);continue
  assert member.isfile(),member.name
  target.parent.mkdir(parents=True,exist_ok=True)
  with target.open("xb") as f:f.write(t.extractfile(member).read())
  count+=1
assert count==33,count
readmes=[p for p in dest.rglob("README.md")]
assert len(readmes)==1,readmes
rp=readmes[0];assert hashlib.sha256(rp.read_bytes()).hexdigest()=="4c5595b06116aaa105b8d64d037122368fb4bc948cbf60e2fd5ec46963c8d4d1"
print(json.dumps({"test_summaries":summaries,"review_files":count,"review_readme":str(rp)},indent=2))
