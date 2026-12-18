import base64,hashlib,json,pathlib
root=pathlib.Path("/tmp/hepta-ndu-root-20261218-recovered")
d=json.loads((root/"first12_failure_packet.json").read_text()); checks=[]; files={}
def ck(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def git(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
for f in d["files"]:
    b=f["content"].encode(); files[f["path"]]=b
    ck(f["path"]+" bytes",len(b)==f["bytes"])
    ck(f["path"]+" sha256",hashlib.sha256(b).hexdigest()==f["sha256"])
    ck(f["path"]+" git",git(b)==f["git_blob"])
for f in d["binary_files"]:
    name=pathlib.PurePosixPath(f["path"]).name
    key="readonly_transport/first12_binary_"+name.replace(".","_")+"_raw.json"
    r=json.loads(files[key]); b=base64.b64decode(r["data_base64"],validate=True);files[f["path"]]=b
    ck(name+" complete raw read",r["offset"]==0 and r["next_offset"]==f["bytes"] and r["eof"] and r["version"]==f["remote_read_version"])
    ck(name+" size",len(b)==f["bytes"]==r["size"])
    ck(name+" sha256",hashlib.sha256(b).hexdigest()==f["sha256"]==r["chunk_sha256"])
    ck(name+" git",git(b)==f["git_blob"])
media=json.loads(files["out_01/media.json"])
for name,identity in media.items():
    b=files["out_01/"+name]
    ck(name+" media identity",len(b)==identity["bytes"] and git(b)==identity["git"] and hashlib.sha256(b).hexdigest()==identity["sha256"])
rows=[json.loads(x) for x in files["out_01/forwards.jsonl"].splitlines()]
ck("one original forward row",len(rows)==1)
row=rows[0]; vectors=files["out_01/vectors.f32le"]
ck("original one text base",row["index"]==0 and row["modality"]=="text" and row["case"]=="base")
ck("one actual language tower",row["tower_calls"]=={"audio":0,"language":1,"vision":0})
ck("exact vector prefix",len(vectors)==row["vector_bytes"]==6144 and row["vector_offset"]==0 and hashlib.sha256(vectors).hexdigest()==row["vector_sha256"])
status=json.loads(files["readonly_transport/first12_status_002_raw.json"])
ck("normal failed2 complete",status["state"]=="failed" and status["exit_code"]==2 and status["output_complete"] and status["output_durable"] and not status["timed_out"])
for stream in ("stdout","stderr"):
    raw=files[stream+".original"];read=json.loads(files["readonly_transport/first12_read_001_raw.json"])[stream]
    ck(stream+" complete normal log",len(raw)==status["log_bytes"][stream]["stored"] and bytes.fromhex(read["bytes_hex"])==raw and read["eof"])
ck("explicit no numerical pass",json.loads(files["stdout.original"].splitlines()[-1])=={"exit_code":2,"forwards":1,"encoder_numerical_gate_passed":False})
ck("eleven original outputs97896",len([x for x in files if x.startswith("out_01/")])==11 and sum(len(v) for k,v in files.items() if k.startswith("out_01/"))==97896)
out={"schema":"hepta.first12.failure.root-reception.v1","check_count":len(checks),"checks":checks,"original_outputs":11,"original_output_bytes":97896,"candidate_execution":False,"media_decoding":False,"model_rerun":False,"original_zip_absent":True,"primary_traceback_not_recovered":True,"cpu_rss_unknown":True}
(root/"first12_failure_ROOT_RECEPTION.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"passed":True,"checks":len(checks),"originals":11,"actual_forward_rows":1,"numerical_gate_passed":False}))
