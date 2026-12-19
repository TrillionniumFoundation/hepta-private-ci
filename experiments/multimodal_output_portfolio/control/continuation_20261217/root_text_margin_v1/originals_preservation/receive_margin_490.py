import base64,hashlib,json,os
from pathlib import Path
root=Path("/tmp/hepta_ndu_722d298732ac")
parts=root/"margin_490_chunks"
out=root/"ndu_margin_originals_490.zip"
expected_size=12110766
expected_sha="adffd3ed75b4535d6e28ec2fd2cdd2fa0f1508fd25d2d04295b571d73007280e"
expected_version="2050:56909160:12110766:1797673706625629267:1797673707447602929"
expected_path="/home/qian-qi/HeptaRuntimeTasks/ndu-margin-originals-490-20261218-v1/output_01/originals.zip"
checks=[]
def check(name,ok):
    checks.append({"name":name,"passed":bool(ok)})
    if not ok: raise ValueError(name)
check("archive output absent",not out.exists())
with out.open("xb") as stream:
    for offset in range(0,expected_size,65536):
        raw=(parts/("chunk_%08d.json"%offset)).read_bytes()
        obj=json.loads(raw)
        data=base64.b64decode(obj["data_base64"],validate=True)
        length=min(65536,expected_size-offset)
        for name,ok in [
            ("offset",obj["offset"]==offset),
            ("path",obj["path"]==expected_path),
            ("version",obj["version"]==expected_version),
            ("file size",obj["size"]==expected_size),
            ("chunk length",len(data)==length),
            ("next offset",obj["next_offset"]==offset+length),
            ("eof",obj["eof"]==(offset+length==expected_size)),
            ("chunk sha256",hashlib.sha256(data).hexdigest()==obj["chunk_sha256"])]:
            check(str(offset)+" "+name,ok)
        stream.write(data)
    stream.flush()
    os.fsync(stream.fileno())
raw=out.read_bytes()
check("full size",len(raw)==expected_size)
sha=hashlib.sha256(raw).hexdigest()
check("full sha256",sha==expected_sha)
blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
check("expected git identity",blob=="0e57f1977e51e75a978d7e6193076e76dbda32ad")
result={"schema":"hepta.margin.490.root.chunk-reception.v1","archive":str(out),"bytes":len(raw),"sha256":sha,"git_blob":blob,"chunks":185,"checks":checks,"all_passed":all(c["passed"] for c in checks),"scope":"H chunk identities and exact whole archive; scientific contents not executed"}
(root/"MARGIN_490_CHUNK_RECEPTION.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps({k:result[k] for k in ("archive","bytes","sha256","git_blob","chunks","all_passed")}|{"check_count":len(checks)}))
