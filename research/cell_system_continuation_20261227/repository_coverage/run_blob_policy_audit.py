#!/usr/bin/env python3
"""Read-only reproduction of a frozen repository's original blob-size checker."""
import argparse,hashlib,json,os,pathlib,subprocess,sys,time
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--repo",type=pathlib.Path,required=True);ap.add_argument("--base",required=True);ap.add_argument("--head",required=True);ap.add_argument("--out",type=pathlib.Path,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=False)
 def git(*args):return subprocess.check_output(["git","-C",str(a.repo),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
 sources={}
 for path,name in (("scripts/check_blob_size.py","check_blob_size.py"),(".github/blob-size-allowlist.txt","allowlist.txt"),(".github/workflows/blob-size-policy.yml","blob-size-policy.yml")):
  data=git("show",a.head+":"+path);(a.out/name).write_bytes(data)
  sources[path]={"git_blob":git("rev-parse",a.head+":"+path).decode().strip(),"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)}
 paths=[p for p in git("diff","--name-only","--diff-filter=AM","--no-renames","-z",a.base,a.head).decode().split("\0") if p]
 allow={line.split("#",1)[0].strip() for line in (a.out/"allowlist.txt").read_text().splitlines()};allow.discard("")
 oversized=[]
 for path in paths:
  oid=git("rev-parse",a.head+":"+path).decode().strip();size=int(git("cat-file","-s",oid))
  if size>512000:
   data=git("cat-file","blob",oid);oversized.append({"path":path,"size_bytes":size,"git_blob":oid,"sha256":hashlib.sha256(data).hexdigest(),"allowlisted":path in allow})
 env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"};env["GITHUB_STEP_SUMMARY"]=str((a.out/"STEP_SUMMARY.md").resolve());start=time.monotonic()
 run=subprocess.run([sys.executable,str((a.out/"check_blob_size.py").resolve()),"--base",a.base,"--head",a.head,"--max-bytes","512000","--allowlist",str((a.out/"allowlist.txt").resolve())],cwd=a.repo,capture_output=True,text=True,env=env)
 (a.out/"STDOUT.txt").write_text(run.stdout);(a.out/"STDERR.txt").write_text(run.stderr)
 result={"base":a.base,"head":a.head,"changed_paths":len(paths),"limit_bytes":512000,"oversized":oversized,"violations":sum(not r["allowlisted"] for r in oversized),"original_checker_exit_code":run.returncode,"elapsed_seconds":time.monotonic()-start,"checker_source":sources,"scope":"Original frozen checker; no policy, allowlist or Git-ref changes"}
 (a.out/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n");print(json.dumps(result));return run.returncode
if __name__=="__main__":raise SystemExit(main())
