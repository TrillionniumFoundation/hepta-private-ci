import hashlib,io,json,os,pathlib,platform,re,shutil,stat,subprocess,sys,time,traceback,urllib.request,urllib.parse,zipfile
start=time.monotonic();raw=sys.stdin.buffer.read(65537)
def need(v,s):
    if not v: raise ValueError(s)
def sha(b): return hashlib.sha256(b).hexdigest()
need(len(raw)<=65536 and sha(raw)==sys.argv[1],"bound input")
x=json.loads(raw);root=pathlib.Path(x["root"]);task=pathlib.Path(x["test_root"]);after=task/"after"
os.umask(0o077);root.mkdir(mode=0o700);(root/"tmp").mkdir(mode=0o700);(root/"INPUT.json").write_bytes(raw)
os.environ.update(TMPDIR=str(root/"tmp"),PYTHONDONTWRITEBYTECODE="1",PATH="/usr/local/bin:/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/bin:/bin",UV_OFFLINE="1")
for k in list(os.environ):
    if k.startswith("GIT_"): del os.environ[k]
os.environ.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null",GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0",GIT_OPTIONAL_LOCKS="0")
result={"schema":"b65-format-finalization-result.v1","test_body_reexecutions":0,"input_sha256":sha(raw),"product_gate_complete":False};code=1
def pin(p):
    b=p.read_bytes();return {"bytes":len(b),"sha256":sha(b)}
try:
    tr=(task/"RESULT.json").read_bytes();need(len(tr)==x["test_result"]["bytes"] and sha(tr)==x["test_result"]["sha256"],"actual original test result")
    t=json.loads(tr);need(t["old_control_expected_three_assertion_failures"] and t["candidate_tests"]=={"run":116,"failures":0,"errors":0,"skips":0} and t["error"]["message"]=="required just fmt" and t["source_after"]==t["source_before"],"only format gate remains")
    result["tested_files"]=t["tested_files"]
    result["before"]={f["path"]:pin(after/f["path"]) for f in x["files"]}
    need(result["before"]==t["tested_files"],"exact actual tested bytes")
    need(platform.machine()=="x86_64","bounded existing Linux x86_64 tool install")
    os.environ.pop("UV_OFFLINE",None)
    os.environ.update(UV_CACHE_DIR=str(root/"cache"),UV_PROJECT_ENVIRONMENT=str(root/"venv"),UV_PYTHON="/usr/bin/python3",UV_PYTHON_DOWNLOADS="never",UV_INDEX_URL="https://pypi.org/simple")
    version=x["uv_version"];need(version=="0.14.0","fixed official uv version")
    catalog_url="https://pypi.org/pypi/uv/"+version+"/json"
    catalog_raw=pathlib.Path(x["catalog"]["path"]).read_bytes()
    need(len(catalog_raw)==x["catalog"]["bytes"] and sha(catalog_raw)==x["catalog"]["sha256"],"whole previously received official catalog")
    (root/"UV_PYPI_CATALOG.json").write_bytes(catalog_raw)
    catalog=json.loads(catalog_raw);need(catalog["info"]["name"]=="uv" and catalog["info"]["version"]==version,"official exact package metadata")
    wheels=[w for w in catalog["urls"] if w["packagetype"]=="bdist_wheel" and w["filename"]==x["wheel"]["filename"] and w["filename"].endswith(".whl") and not w["yanked"]]
    need(len(wheels)==1,"one fixed compatible wheel")
    wheel=wheels[0];url=urllib.parse.urlparse(wheel["url"])
    need({"filename":wheel["filename"],"bytes":wheel["size"],"sha256":wheel["digests"]["sha256"],"url":wheel["url"]}==x["wheel"],"whole frozen official wheel tuple")
    need(url.scheme=="https" and url.netloc=="files.pythonhosted.org" and 0<wheel["size"]<=67108864 and re.fullmatch("[0-9a-f]{64}",wheel["digests"]["sha256"]),"bounded official wheel")
    with urllib.request.urlopen(wheel["url"],timeout=40) as response: data=response.read(wheel["size"]+1)
    need(len(data)==wheel["size"] and sha(data)==wheel["digests"]["sha256"],"whole exact wheel digest")
    (root/wheel["filename"]).write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members=[m for m in archive.infolist() if m.filename.rsplit("/",1)[-1]=="uv" and not m.is_dir()]
        need(len(members)==1 and 0<members[0].file_size<=134217728 and stat.S_IFMT(members[0].external_attr>>16) in (0,stat.S_IFREG),"one ordinary bounded uv binary")
        body=archive.read(members[0]);need(len(body)==members[0].file_size and body[:4]==bytes((127,69,76,70)),"complete platform binary")
    (root/"bin").mkdir();uv=str(root/"bin"/"uv")
    with open(uv,"xb") as f: f.write(body)
    pathlib.Path(uv).chmod(0o700)
    os.environ["PATH"]=str(root/"bin")+":"+os.environ["PATH"]
    result["uv_install"]={"version":version,"catalog_url":catalog_url,"catalog":pin(root/"UV_PYPI_CATALOG.json"),"wheel_filename":wheel["filename"],"wheel_url":wheel["url"],"wheel_bytes":len(data),"wheel_sha256":sha(data),"binary_member":members[0].filename,"private_root_only":True,"system_environment_modified":False}
    result["uv_path"]=uv
    resolved=pathlib.Path(uv).resolve();result["uv_binary"]=pin(resolved)
    v=subprocess.run([uv,"--version"],capture_output=True,text=True,timeout=5);need(v.returncode==0,"uv version");result["uv_version"]=v.stdout.strip()
    with (root/"fmt.stdout").open("xb") as so,(root/"fmt.stderr").open("xb") as se:
        p=subprocess.run(["/home/qian-qi/.cargo/bin/just","fmt"],cwd=after/"codex-rs",env=os.environ,stdout=so,stderr=se,timeout=100)
    result["format_exit_code"]=p.returncode
    result["logs"]={n:pin(root/n) for n in ("fmt.stdout","fmt.stderr")}
    need(p.returncode==0,"required just fmt")
    result["after"]={f["path"]:pin(after/f["path"]) for f in x["files"]}
    result["formatted_equal_tested"]=result["after"]==t["tested_files"]
    for f in x["files"]:
        dest=root/"formatted"/f["path"];dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((after/f["path"]).read_bytes())
    need(result["formatted_equal_tested"],"format changed tested bytes: require explicit delta review, do not rerun tests")
    result["product_gate_complete"]=True;code=0
except Exception as e: result["error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
finally:
    result["exit_code"]=code;result["wall_seconds"]=time.monotonic()-start
    b=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode();(root/"RESULT.json").write_bytes(b)
    print(json.dumps({"exit_code":code,"product_gate_complete":result["product_gate_complete"],"result":{"path":str(root/"RESULT.json"),"bytes":len(b),"sha256":sha(b)},"error":result.get("error",{}).get("message")}),flush=True)
raise SystemExit(code)
