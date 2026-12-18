import base64, hashlib, io, json, pathlib, signal, stat, sys, urllib.parse, urllib.request, zipfile
ROOT = pathlib.Path("/dev/shm/hepta-ndu-repo-audit-publication/private_v2_actual_50367523849")
EXPECTED_SIZE = 880
EXPECTED_SHA = "fff07eda2dcb9f03980ceab149482be5cbe4c88045f5ad25affaf322b89be19d"
def fail_timeout(*_): raise TimeoutError("pure reception 40-second deadline")
signal.signal(signal.SIGALRM, fail_timeout)
signal.alarm(40)
request = json.load(sys.stdin)
url = request["download_url"]
parts = urllib.parse.urlsplit(url)
if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
    raise ValueError("normal HTTPS artifact URL required")
if not (parts.hostname.endswith(".oaiusercontent.com") or parts.hostname.endswith(".blob.core.windows.net") or parts.hostname.endswith(".amazonaws.com")):
    raise ValueError("unexpected artifact materialization host")
ROOT.mkdir(parents=True, exist_ok=False)
def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
with urllib.request.urlopen(url,timeout=20) as response:
    if response.status != 200: raise ValueError("artifact HTTP status")
    data = response.read(EXPECTED_SIZE+1)
if len(data) != EXPECTED_SIZE or hashlib.sha256(data).hexdigest()!=EXPECTED_SHA:
    raise ValueError("complete platform ZIP identity")
(ROOT/"original_artifact.zip").write_bytes(data)
with zipfile.ZipFile(io.BytesIO(data)) as archive:
    infos=archive.infolist()
    if len(infos)!=3 or len({x.filename for x in infos})!=3 or sum(x.file_size for x in infos)>16384:
        raise ValueError("exact three metadata originals")
    rows=[]
    for info in infos:
        p=pathlib.PurePosixPath(info.filename)
        if p.is_absolute() or any(x in ("", ".", "..") for x in p.parts) or info.is_dir():
            raise ValueError("safe original archive name")
        if stat.S_ISLNK(info.external_attr >> 16) or info.file_size > 8192:
            raise ValueError("regular bounded original")
        raw=archive.read(info)
        if len(raw)!=info.file_size: raise ValueError("member size")
        dest=ROOT/"originals"/p
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("xb") as stream: stream.write(raw)
        rows.append({"name":info.filename,"crc32":format(info.CRC,"08x"),**ident(raw)})
    if archive.testzip() is not None: raise ValueError("archive CRC")
    bodies={pathlib.PurePosixPath(x.filename).name:archive.read(x) for x in infos}
if set(bodies)!={"workflow_context.json","workflow_steps.json","workflow_metadata.sha256"}:
    raise ValueError("metadata namespace")
context=json.loads(bodies["workflow_context.json"])
steps=json.loads(bodies["workflow_steps.json"])
expected={"sha":"b8ed08e6391c7ab893523d3fba9639a4af8be088","run_id":"50367523849","run_attempt":"1","source_commit":"8c4bc467385f24206fce64d2c05f9e4b4758f16b","format_base":"2bc2d45fb1d138c76a51160e2e8d8b911242f66b"}
if context!=expected: raise ValueError("exact source/event context")
if set(steps)!={"engineering","source","python","tools","rust","gate"}: raise ValueError("steps namespace")
for name,value in steps.items():
    wanted="failure" if name=="engineering" else "skipped"
    if value!={"outputs":{},"outcome":wanted,"conclusion":wanted}: raise ValueError("step result")
checksum_rows=[]
for line in bodies["workflow_metadata.sha256"].decode().splitlines():
    digest,name=line.split(None,1)
    base=pathlib.PurePosixPath(name).name
    if base not in ("workflow_steps.json","workflow_context.json"):
        raise ValueError("checksum member identity")
    if hashlib.sha256(bodies[base]).hexdigest()!=digest: raise ValueError("original workflow checksum")
    checksum_rows.append({"declared_original_path":name,"sha256":digest,"verified":True})
if len(checksum_rows)!=2 or len({x["declared_original_path"] for x in checksum_rows})!=2:
    raise ValueError("checksum exact set")
report={"schema":"hepta.private-v2.actual-checkout-reception.v1","passed":True,"science_or_test_run":False,
        "run_id":50367523849,"job_id":155385454837,"artifact_id":17262113424,"zip":ident(data),
        "members":rows,"all_three_crc_passed":True,"total_uncompressed_bytes":sum(x["bytes"] for x in rows),
        "workflow_checksums":checksum_rows,"context":context,"steps":steps,
        "execution_receipt_absent":True,"JUnit_absent":True,"compiler_tests_fix_fmt_skipped":True}
raw=(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode()
(ROOT/"RECEPTION_VERIFICATION.json").write_bytes(raw)
signal.alarm(0)
print(json.dumps({"report":report,"zip_base64":base64.b64encode(data).decode(),
                  "member_base64":{name:base64.b64encode(raw).decode() for name,raw in bodies.items()}},ensure_ascii=False))
