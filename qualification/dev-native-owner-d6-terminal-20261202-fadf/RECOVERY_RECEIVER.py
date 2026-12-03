import datetime,hashlib,json,os,pathlib,sys,tempfile,urllib.parse,urllib.request
ARTIFACT=15556255549
RUN=46773983623
HEAD="56a97cb539a7d3d8ddc271b6de402f20210c7657"
SIZE=3333392
SHA="a3343dd8ad7119bb9d82afa8c5358f8d265c5dfc59fd783cb939795f7a4ac94a"
BLOB="558eecea1c41ad156199ad2083958b03d7e798bb"
request=json.loads(sys.stdin.read())
if (request.get("artifact_id"),request.get("run_id"),request.get("head"))!=(ARTIFACT,RUN,HEAD):
    raise SystemExit("fixed artifact metadata mismatch")
url=request["url"]
origin=urllib.parse.urlsplit(url)
if origin.scheme!="https" or not origin.hostname or not origin.hostname.endswith(".oaiusercontent.com"):
    raise SystemExit("unexpected artifact receiver host")
root=pathlib.Path(tempfile.mkdtemp(prefix="hepta-d6-byte-recovery-20261202-fadf-",dir="/Users/qianqi")).resolve()
try:
    with urllib.request.urlopen(url,timeout=60) as response:
        raw=response.read(SIZE+1)
    actual_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if len(raw)!=SIZE or hashlib.sha256(raw).hexdigest()!=SHA or actual_blob!=BLOB:
        raise ValueError("original artifact byte identity mismatch")
    target=root/"ORIGINAL.zip"
    fd=os.open(str(target),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if target.read_bytes()!=raw:
        raise ValueError("saved byte readback mismatch")
    record={"schema":"d6-original-byte-recovery-v1","operation":"copy_existing_verified_artifact_after_local_executor_loss","original_artifact_id":ARTIFACT,"original_run_id":RUN,"original_head":HEAD,"bytes":SIZE,"sha256":SHA,"git_blob":BLOB,"path":str(target),"root":str(root),"saved_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"native_executions":0,"archive_executions":0,"artifact_reader_reruns":0,"original_download_and_readback_results_preserved":True,"url_or_authorization_header_logged":False}
    receipt=root/"COPY_RECEIPT.json"
    fd=os.open(str(receipt),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as stream:
        json.dump(record,stream,indent=2);stream.write("\n");stream.flush();os.fsync(stream.fileno())
    print(json.dumps(record),flush=True)
except Exception as error:
    record={"schema":"d6-original-byte-recovery-failure-v1","root":str(root),"error_type":type(error).__name__,"http_status":getattr(error,"code",None),"native_executions":0,"archive_executions":0,"artifact_reader_reruns":0}
    print(json.dumps(record),flush=True)
    raise SystemExit(1)
