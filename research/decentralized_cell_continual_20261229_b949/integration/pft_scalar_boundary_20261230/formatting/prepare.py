import hashlib,json,os,subprocess,time
from pathlib import Path

repo=Path("/home/qian-qi/hepta-decentralized-b949-20261229")
root=Path("/home/qian-qi/hepta-provider-format-20261230-r1")
root.mkdir()
records=[]
def call(name,args,cwd=repo,input_bytes=None,timeout=60):
    started=time.monotonic()
    p=subprocess.run(args,cwd=cwd,input=input_bytes,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    (root/(name+".stdout")).write_bytes(p.stdout)
    (root/(name+".stderr")).write_bytes(p.stderr)
    row={"name":name,"args":args,"cwd":str(cwd),"exit_code":p.returncode,"elapsed_seconds":time.monotonic()-started,
         "stdout_bytes":len(p.stdout),"stdout_sha256":hashlib.sha256(p.stdout).hexdigest(),
         "stderr_bytes":len(p.stderr),"stderr_sha256":hashlib.sha256(p.stderr).hexdigest()}
    records.append(row)
    (root/"PREPARE_COMMANDS.json").write_text(json.dumps(records,indent=2)+"\n")
    if p.returncode:raise RuntimeError(name+" failed")
    return p.stdout

jobs=[
    ("pft", "fix/pft-real-scalars-20261230-b949", "9c05c37663202dc693411978b51fa5c08a50afc3", "cfd765bee95f5beff7a4985ab5b9d11f890d0e39"),
    ("cache", "research/quadratic-new-object-preflight-20261230-b949", "06e933869d4a2e0323e6959dbc0013595f159525", "0d6c5a5d8b4740c2cd61d14d02f7ae1588e33521"),
]
common={"AGENTS.md":"faa57cc0db48123e1011f1eb47692cd3bbbcfc3a",
        "justfile":"a215a76cf407ace9715bca39c20497014e7dd4dc",
        "scripts/format.py":"4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb",
        "scripts/just-shell.py":"bb2db6ebc4312a301ee39d2793fde16289d046d8"}
result={"original_head_before":call("original-head-before",["git","rev-parse","HEAD"]).decode().strip(),"worktrees":[],"format_executed":False}
for label,branch,commit,base in jobs:
    call(label+"-fetch",["git","fetch","--no-tags","--depth=4","origin","refs/heads/"+branch])
    for role,revision in (("head",commit),("base",base)):
        observed=call(label+"-"+role,["git","rev-parse","--verify",revision+"^{commit}"]).decode().strip()
        if observed!=revision:raise ValueError("commit differs")
    changed=[p.decode() for p in call(label+"-changed",["git","diff","--name-only","--no-renames","-z",base,commit]).split(b"\0") if p]
    if not changed or any(not p.startswith(("research/","tools/parameter_field/")) for p in changed):
        raise ValueError("unexpected formatting scope")
    wt=root/(label+"-worktree")
    call(label+"-add",["git","worktree","add","--detach","--no-checkout",str(wt),commit])
    ancestors={"AGENTS.md"}
    for name in changed:
        for parent in Path(name).parents:
            ancestors.add((parent/"AGENTS.md").as_posix())
    agents={}
    for path in sorted(ancestors):
        p=subprocess.run(["git","cat-file","-e",commit+":"+path],cwd=repo,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if p.returncode==0:
            raw=subprocess.check_output(["git","show",commit+":"+path],cwd=repo)
            agents[path]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"content":raw.decode()}
    patterns=sorted(set(changed)|set(common)|set(agents)|{"codex-rs/Cargo.toml"})
    call(label+"-sparse-init",["git","sparse-checkout","init","--no-cone"],cwd=wt)
    call(label+"-sparse-set",["git","sparse-checkout","set","--no-cone","--stdin"],cwd=wt,
         input_bytes=("".join("/"+p+"\n" for p in patterns)).encode())
    call(label+"-checkout",["git","checkout","--detach",commit],cwd=wt)
    rows=[]
    for path in patterns:
        raw=(wt/path).read_bytes()
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        expected=subprocess.check_output(["git","rev-parse",commit+":"+path],cwd=wt,text=True).strip()
        if blob!=expected or (path in common and common[path]!=blob):raise ValueError("source blob differs: "+path)
        rows.append({"path":path,"bytes":len(raw),"git_blob":blob,"sha256":hashlib.sha256(raw).hexdigest()})
    if call(label+"-status",["git","status","--porcelain=v1","-z"],cwd=wt):raise ValueError("new worktree not clean")
    result["worktrees"].append({"label":label,"path":str(wt),"commit":commit,"base":base,"changed_paths":changed,
                               "materialized":rows,"agents":agents,
                               "format_command":["/home/qian-qi/.cargo/bin/just","fmt","--base",base]})
result["original_head_after"]=call("original-head-after",["git","rev-parse","HEAD"]).decode().strip()
if result["original_head_after"]!=result["original_head_before"]:raise ValueError("original head changed")
(root/"PREPARED.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({"root":str(root),"worktrees":[{"label":r["label"],"commit":r["commit"],"changed_paths":len(r["changed_paths"]),
 "materialized":len(r["materialized"]),"agents":[{"path":p,"bytes":v["bytes"],"sha256":v["sha256"]} for p,v in r["agents"].items()]} for r in result["worktrees"]],
 "original_head_unchanged":True,"format_executed":False}))
