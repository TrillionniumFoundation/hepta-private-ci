import hashlib,json,subprocess
from pathlib import Path
repo=Path("/workspace/scratch/81f07e346b54/actor_recovery")
commit="66bcfd6934935649ec124ea6735363c81863d0d4"
member="experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/new_public_content8_v1/generation_v1/ORIGINAL_GENERATION_RESULTS.zip"
target=Path("/workspace/scratch/81f07e346b54/runtime_public8_artifacts/ORIGINAL_GENERATION_RESULTS.zip")
partial=target.with_suffix(target.suffix+".partial")
resolved=subprocess.run(["git","rev-parse","--verify",commit+":"+member],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout.decode("ascii").strip()
assert resolved=="56b4c1bfa1e2d4594b0e7904c78ef8cb514188fc"
size=int(subprocess.run(["git","cat-file","-s",resolved],cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout)
assert size==17598687 and not target.exists() and not partial.exists()
with partial.open("xb") as output:
    run=subprocess.run(["git","show",commit+":"+member],cwd=repo,stdout=output,stderr=subprocess.PIPE,check=False)
assert run.returncode==0 and not run.stderr
raw=partial.read_bytes()
assert len(raw)==17598687
assert hashlib.sha256(raw).hexdigest()=="81e7ed4d802a1199674d2740d5e68a70babcc5b152183cb8d2abec124734b680"
git_sha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
assert git_sha==resolved
partial.rename(target)
report={"schema":"new8-original-git-object-local-retrieval-v1","complete":True,"source_repository":str(repo),"source_commit":commit,"source_path":member,"archive":str(target),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":git_sha,"read_only_git_fetch_and_show":True,"no_branch_or_credentials_change":True,"model_or_quality_execution":False,"array_interpretation":False}
text=json.dumps(report,indent=2,sort_keys=True)+"\n"
with target.with_name("GIT_ARCHIVE_RETRIEVAL.json").open("x") as f:f.write(text)
print(text,end="")
