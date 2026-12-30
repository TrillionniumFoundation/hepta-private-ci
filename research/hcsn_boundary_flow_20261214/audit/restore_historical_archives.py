"""Restore and verify sealed historical arrays for finite cold inference only."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

COMMIT="9db378b9a7d1f6d317eca0ddc2afa2d6abed9aba"
PREFIX="qualification/hcsn_finite_multilayer_edit_20261128"
HERE=Path(__file__).resolve().parent

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def git(repo,*arguments):
    return subprocess.check_output(["git",*arguments],cwd=repo,timeout=120)

def restore(repo,name,destination):
    location=PREFIX+"/"+name
    manifest_raw=git(repo,"show",COMMIT+":"+location+"/manifest.json")
    manifest=json.loads(manifest_raw)
    parts=[];records=[]
    for filename,size,digest in manifest["parts"]:
        source=location+"/"+filename
        expected_blob=git(repo,"rev-parse",COMMIT+":"+source).decode().strip()
        raw=git(repo,"show",COMMIT+":"+source)
        actual_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        if len(raw)!=size or sha(raw)!=digest or actual_blob!=expected_blob:
            raise ValueError("source part identity mismatch: "+source)
        parts.append(raw)
        records.append({"source_path":source,"git_blob_sha1":actual_blob,
                        "bytes":len(raw),"sha256":sha(raw)})
        print(json.dumps({"archive":name,"part":filename,"verified_bytes":size}),flush=True)
    archive=b"".join(parts)
    if len(archive)!=manifest["archive_bytes"] or sha(archive)!=manifest["archive_sha256"]:
        raise ValueError("reconstructed archive identity mismatch")
    member_records=[]
    destination.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        if set(zipped.namelist())!=set(manifest["members"]):
            raise ValueError("archive manifest member mismatch")
        for member,(size,digest) in manifest["members"].items():
            relative=Path(member)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("unsafe archive path")
            raw=zipped.read(member)
            if len(raw)!=size or sha(raw)!=digest:
                raise ValueError("member identity mismatch: "+member)
            path=destination/relative
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists() and path.read_bytes()!=raw:
                raise FileExistsError("retain conflicting prior restoration")
            path.write_bytes(raw)
            member_records.append({"member":member,"bytes":len(raw),"sha256":sha(raw)})
    return {"name":name,"commit":COMMIT,"manifest_path":location+"/manifest.json",
            "manifest_sha256":sha(manifest_raw),"archive_sha256":sha(archive),
            "archive_bytes":len(archive),"destination":str(destination),
            "parts":records,"members":member_records}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",type=Path,default=HERE.parents[2])
    parser.add_argument("--restore",type=Path,required=True)
    parser.add_argument("--output",type=Path,default=HERE/"historical_archive_receipts.json")
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("a new receipt path is required")
    receipts=[restore(args.repo,name,args.restore/name) for name in ("primary_states","inputs")]
    result={"schema":"hepta-historical-sealed-archive-receipts-v1",
            "date":"2026-12-14","script_sha256":sha(Path(__file__).read_bytes()),
            "scope":"byte verification and local sealed archive restoration; no dataset fetch or training",
            "archives":receipts}
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"status":"verified","archives":len(receipts),
                      "archive_bytes":sum(r["archive_bytes"] for r in receipts),
                      "members":sum(len(r["members"]) for r in receipts)}))

if __name__=="__main__":
    main()

