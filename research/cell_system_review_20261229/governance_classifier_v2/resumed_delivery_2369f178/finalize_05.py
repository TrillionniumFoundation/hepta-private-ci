import hashlib,json,os,pathlib,subprocess,sys,time
p=json.loads(sys.stdin.readline())
root=pathlib.Path("/var/tmp/hepta-gov02-v2-82bfb0d6061d-2369f178");repo=root/"repo"
(root/"finalize_05.py").write_text(p["runner"],encoding="utf-8")
env=os.environ.copy();env["PYTHONDONTWRITEBYTECODE"]="1";env["TMPDIR"]=str(root/"tmp")
def h(b):return hashlib.sha256(b).hexdigest()
def sources():
    rows=[]
    for x in p["sources"]:
        b=(repo/x["path"]).read_bytes();assert h(b)==x["sha256"]
        rows.append({"path":x["path"],"bytes":len(b),"lines":len(b.splitlines()),"sha256":h(b),"git_blob_sha":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()})
    return rows
before=sources()
t=time.monotonic()
q=subprocess.run([sys.executable,"scripts/hepta-docs.py","self-test"],cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
(root/"05_self_test.stdout").write_bytes(q.stdout);(root/"05_self_test.stderr").write_bytes(q.stderr)
elapsed=time.monotonic()-t
n=subprocess.run(["git","diff","--numstat"],cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
(root/"05_numstat.stdout").write_bytes(n.stdout);(root/"05_numstat.stderr").write_bytes(n.stderr)
after=sources();assert before==after
rows=[]
for name in p["artifacts"]+["05_self_test.stdout","05_self_test.stderr","05_numstat.stdout","05_numstat.stderr","finalize_05.py"]:
    data=(root/name).read_bytes()
    rows.append({"path":name,"bytes":len(data),"sha256":h(data),"git_blob_sha":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()})
rec={"schema":"hepta.gov02-final-source-freeze.v1","base_commit":"b46b15eb8009597e4dda0f06fd6603537869bed5","sources":after,"source_identity_unchanged":True,"self_test":{"argv":[sys.executable,"scripts/hepta-docs.py","self-test"],"exit_code":q.returncode,"seconds":elapsed,"stdout_sha256":h(q.stdout),"stderr_sha256":h(q.stderr)},"numstat":n.stdout.decode(),"artifacts":rows}
(root/"FINAL_FREEZE_05.json").write_text(json.dumps(rec,indent=2,sort_keys=True)+"\n")
print(json.dumps(rec),flush=True)
sys.exit(q.returncode)
