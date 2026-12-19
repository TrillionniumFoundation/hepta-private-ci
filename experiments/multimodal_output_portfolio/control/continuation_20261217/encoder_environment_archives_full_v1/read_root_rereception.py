import base64,binascii,hashlib,io,json,pathlib,zipfile
root=pathlib.Path("/tmp/hepta-ndu-root-20261218-recovered")
d=json.loads((root/"env_zip_complete_packet.json").read_text()); checks=[]; records=[]
def ck(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def git(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
for item,old in zip(d["archives"],d["old_archives"],strict=True):
    tag=item["version"]; blobs=[]; cursor=0; version=None; pages=[]
    for i,raw in enumerate(item["pages"]):
        p=json.loads(raw); b=base64.b64decode(p["data_base64"],validate=True)
        version=version or p["version"]
        ck(tag+" page offset "+str(i),p["offset"]==cursor and p["next_offset"]==cursor+len(b))
        ck(tag+" page version "+str(i),p["version"]==version and p["size"]==old["archive"]["bytes"])
        ck(tag+" page hash "+str(i),hashlib.sha256(b).hexdigest()==p["chunk_sha256"])
        pages.append({k:v for k,v in p.items() if k!="data_base64"})
        pages[-1]["original_response_git_blob"]=git(raw.encode())
        cursor=p["next_offset"]; blobs.append(b)
    b=b"".join(blobs); a=old["archive"]
    ck(tag+" size",len(b)==a["bytes"] and cursor==a["bytes"] and p["eof"])
    ck(tag+" full sha256",hashlib.sha256(b).hexdigest()==a["sha256"])
    ck(tag+" full git",git(b)==a["git_blob"])
    z=zipfile.ZipFile(io.BytesIO(b)); expected={m["name"]:m for m in old["members"]}
    ck(tag+" exact member list",len(z.namelist())==len(expected) and set(z.namelist())==set(expected))
    for info in z.infolist():
        m=expected[info.filename]; raw=z.read(info)
        ck(tag+" size "+info.filename,len(raw)==m["bytes"]==info.file_size)
        ck(tag+" sha256 "+info.filename,hashlib.sha256(raw).hexdigest()==m["sha256"])
        ck(tag+" git "+info.filename,git(raw)==m["git_blob"])
        ck(tag+" crc "+info.filename,binascii.crc32(raw)==info.CRC==m["crc32"])
    dest=root/(tag+"_environment_original.zip"); dest.write_bytes(b)
    records.append({"version":old["version"],"archive":a,"version_token":version,"pages":pages,"members_compared":len(expected),"restored_local_path":str(dest),"old_original_unchanged":True})
out={"schema":"hepta.environment-archives.root-rereception.v1","prior_report_git":d["old_report_git"],"check_count":len(checks),"checks":checks,"archives":records,"candidate_execution":False,"environment_preparation_rerun":False,"reason":"Primary runtime replacement lost only local scratch ZIPs; fixed-version read-only reception restores identical original bytes."}
(root/"environment_ROOT_RERECEPTION.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"passed":True,"checks":len(checks),"archives":len(records),"members":sum(r["members_compared"] for r in records)}))
