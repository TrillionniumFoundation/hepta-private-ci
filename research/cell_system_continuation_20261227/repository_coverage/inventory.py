#!/usr/bin/env python3
"""Read immutable Git snapshot bytes; inventory is not a semantic review."""
import argparse, ast, collections, gzip, hashlib, json, os, pathlib, re, subprocess, time

COMMITS = {
 "base": "26eb2d635916be55600fdd1c47cc4d07d24e2805",
 "reviewed_increment": "48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf",
 "latest_frozen": "bf0c17bac93e3cabe991dc5b399316f579554117",
}
GROUPS = {
 "seven_cells": re.compile(r"\bPERC\b|\bMEM\b|\bPRED\b|\bCTRL\b|\bVERIFY\b|\bACT\b|\bLEARN\b|seven.cell|七(?:类|种|谱系|职责|族)|干细胞|stem.cell", re.I),
 "ndu": re.compile(r"\bNDU\b|non.?degrad|不退化|不降级|retention", re.I),
 "learner": re.compile(r"\blearner\b|learning.plasticity|eligibility|plasticity|可塑性|three.factor", re.I),
 "rsi": re.compile(r"\bRSI\b|recursive.self|self.improv|自我改进|自我迭代|递归", re.I),
 "plans": re.compile(r"roadmap|milestone|愿景|远景|发展方向|总(?:体|体开发|体架构)计划|下一步|blocker", re.I),
}
def dumps(x): return json.dumps(x, ensure_ascii=False, sort_keys=True)
def save_json(p,x): p.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
def save_jsonl_gz(p, rows):
 with p.open("wb") as f:
  with gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as g:
   for x in rows:g.write((dumps(x)+"\n").encode())
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--repo",required=True);ap.add_argument("--output",required=True);ap.add_argument("--prior",required=True)
 a=ap.parse_args();repo=pathlib.Path(a.repo);out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True)
 env=os.environ.copy();env["GIT_NO_LAZY_FETCH"]="1";env["GIT_TERMINAL_PROMPT"]="0"
 def git(*args):return subprocess.check_output(["git","-C",str(repo),*args],env=env)
 started=time.monotonic();trees={};by_oid=collections.defaultdict(list);subtrees={}
 for label,commit in COMMITS.items():
  rows=[]
  for raw in git("ls-tree","-r","-z",commit).split(b"\0"):
   if not raw:continue
   meta,path=raw.split(b"\t",1);mode,kind,oid=meta.decode().split()
   row={"path":path.decode(),"mode":mode,"type":kind,"git_object":oid}
   rows.append(row)
   if kind=="blob":by_oid[oid].append((label,row["path"]))
  trees[label]=rows
  subtrees[label]={}
  for raw in git("ls-tree","-z",commit,"codex-rs","docs","research","tools").split(b"\0"):
   if raw:
    meta,path=raw.split(b"\t",1);subtrees[label][path.decode()]=meta.decode().split()[2]
  save_jsonl_gz(out/("tree_"+commit[:12]+".jsonl.gz"),rows)
 oid_path=out/"object_ids.txt";oid_path.write_text("".join(x+"\n" for x in sorted(by_oid)))
 meta={};candidates=[];errors=[]
 with oid_path.open("rb") as source:
  proc=subprocess.Popen(["git","-C",str(repo),"cat-file","--batch"],stdin=source,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
  for oid in sorted(by_oid):
   header=proc.stdout.readline().decode().strip().split()
   if len(header)!=3 or header[0]!=oid or header[1]!="blob":
    raise RuntimeError("Unexpected batch header for "+oid+": "+repr(header))
   size=int(header[2]);data=proc.stdout.read(size)
   if len(data)!=size or proc.stdout.read(1)!=b"\n":raise RuntimeError("Truncated object "+oid)
   actual=hashlib.sha1(b"blob "+str(size).encode()+b"\0"+data).hexdigest()
   if actual!=oid:raise RuntimeError("Object identity mismatch "+oid)
   row={"git_blob":oid,"bytes":size,"sha256":hashlib.sha256(data).hexdigest(),"git_blob_recomputed":True}
   try:txt=data.decode("utf-8");row.update(utf8=True,lines=len(txt.splitlines()))
   except UnicodeDecodeError:txt=None;row["utf8"]=False
   research_refs=[(lab,p) for lab,p in by_oid[oid] if p.startswith("research/")]
   if txt is not None and research_refs:
    suffs={pathlib.PurePosixPath(p).suffix.lower() for _,p in research_refs}
    if ".json" in suffs:
     try:
      parsed=json.loads(txt);row["json_parse"]="ok";row["json_type"]=type(parsed).__name__
     except Exception as e:row["json_parse"]="failed";row["json_error"]=type(e).__name__
    if ".py" in suffs:
     try:ast.parse(txt);row["python_ast"]="ok"
     except Exception as e:row["python_ast"]="failed";row["python_error"]=type(e).__name__
    groups={k:len(rx.findall(txt)) for k,rx in GROUPS.items()};groups={k:v for k,v in groups.items() if v}
    if groups:
     headings=[line[:200] for line in txt.splitlines() if re.match(r"^#{1,4}\s",line)][:35]
     for lab,p in research_refs:
      candidates.append({"snapshot":lab,"path":p,"git_blob":oid,"bytes":size,"groups":groups,"headings":headings,"screening_only":True})
   meta[oid]=row
  stderr=proc.stderr.read().decode(errors="replace")
  if proc.wait()!=0:raise RuntimeError(stderr)
 save_jsonl_gz(out/"object_bytes.jsonl.gz",[meta[k] for k in sorted(meta)])
 save_jsonl_gz(out/"candidate_index.jsonl.gz",candidates)
 prior=json.loads(pathlib.Path(a.prior).read_text());base={r["path"]:r for r in trees["base"]}
 recovered=[]
 for path in prior["previously_unavailable"]:
  r=base.get(path);found=r is not None and r["type"]=="blob" and r["git_object"] in meta
  recovered.append({"path":path,"recovered_full_bytes":found,**(meta[r["git_object"]] if found else {})})
 save_jsonl_gz(out/"prior_missing_recovered.jsonl.gz",recovered)
 diff=[]
 raw=git("diff","--name-status","--no-renames","-z",COMMITS["reviewed_increment"],COMMITS["latest_frozen"]).split(b"\0")
 for i in range(0,len(raw)-1,2):diff.append({"status":raw[i].decode(),"path":raw[i+1].decode()})
 save_json(out/"increment_48370c_to_bf0c17.json",diff)
 summary={"schema":"hepta.repository.byte-coverage.v1","scope":"immutable snapshots, byte verification and machine structure only; no semantic review implied",
 "commits":COMMITS,"subtree_objects":subtrees,"unique_blobs_read":len(meta),"unique_blob_bytes_read":sum(r["bytes"] for r in meta.values()),
 "all_git_blob_identities_recomputed":True,"snapshots":{},"prior_missing":{"count":len(recovered),"recovered":sum(r["recovered_full_bytes"] for r in recovered),"prior_manifest_sha256":prior["prior_source_sha256"]},
 "increment":{"files":len(diff),"by_root":dict(collections.Counter(r["path"].split("/")[0] for r in diff)),"codex_rs_changed":subtrees["reviewed_increment"].get("codex-rs")!=subtrees["latest_frozen"].get("codex-rs")},
 "machine_structure":{"json_ok":sum(r.get("json_parse")=="ok" for r in meta.values()),"json_failed":sum(r.get("json_parse")=="failed" for r in meta.values()),"python_ast_ok":sum(r.get("python_ast")=="ok" for r in meta.values()),"python_ast_failed":sum(r.get("python_ast")=="failed" for r in meta.values())},
 "elapsed_seconds":time.monotonic()-started}
 for label,rows in trees.items():
  research=[r for r in rows if r["path"].startswith("research/") and r["type"]=="blob"]
  summary["snapshots"][label]={"tree_entries":len(rows),"blobs":sum(r["type"]=="blob" for r in rows),"research_paths":len(research),"research_bytes":sum(meta[r["git_object"]]["bytes"] for r in research)}
 save_json(out/"BYTE_COVERAGE.json",summary)
 print(dumps(summary))
if __name__=="__main__":main()
