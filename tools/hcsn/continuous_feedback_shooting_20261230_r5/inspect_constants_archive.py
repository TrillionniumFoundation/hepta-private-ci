"""Inspect a fixed original shooting archive using only saved bytes/arithmetic."""
import argparse, hashlib, json, stat, time, uuid, zipfile
from fractions import Fraction as F
from pathlib import Path, PurePosixPath

EXPECTED_SHA = "78303e82b8f01e53994016c91d8f6c696df9f18e0d9ffc94eb6a2b682232a50d"
EXPECTED_BYTES = 3959276
def sha(data): return hashlib.sha256(data).hexdigest()
def blob(data): return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",required=True)
    parser.add_argument("--destination",required=True)
    args=parser.parse_args()
    start=time.perf_counter()
    archive=Path(args.archive)
    raw=archive.read_bytes()
    if len(raw)!=EXPECTED_BYTES or sha(raw)!=EXPECTED_SHA:
        raise ValueError("Original ZIP identity changed")
    out=Path(args.destination)
    if out.exists(): raise ValueError("Inspection destination already exists")
    out.mkdir(parents=True,exist_ok=False)
    files={}
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        if len(infos)>2000 or sum(i.file_size for i in infos)>512*1024*1024:
            raise ValueError("Archive extraction budget exceeded")
        names=set()
        for info in infos:
            name=info.filename
            p=PurePosixPath(name)
            mode=info.external_attr>>16
            if (name in names or p.is_absolute() or ".." in p.parts or "\\" in name
                    or stat.S_ISLNK(mode) or info.is_dir()):
                raise ValueError("Invalid or duplicate archive member")
            names.add(name)
            data=z.read(info)
            if len(data)!=info.file_size: raise ValueError("Entry size mismatch")
            dest=out.joinpath(*p.parts)
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
            files[name]={"bytes":len(data),"sha256":sha(data),"git_blob_sha1":blob(data)}
    def read(name): return json.loads((out/name).read_text())
    manifest=read("RAW_ARTIFACT_MANIFEST.json")
    manifest_ok=(set(manifest)==set(files)-{"RAW_ARTIFACT_MANIFEST.json"}
        and all(files[name]["bytes"]==row["bytes"] and files[name]["sha256"]==row["sha256"]
                for name,row in manifest.items()))
    if not manifest_ok: raise ValueError("Original manifest mismatch")
    summary=read("science/SUMMARY.json")
    receipt=read("science/FINAL_RECEIPT.json")
    raw_names={p.name for p in (out/"science").iterdir() if p.is_file()}
    receipt_ok=(set(receipt["files"])==raw_names-{"FINAL_RECEIPT.json"}
        and all(files["science/"+name]["bytes"]==row["bytes"]
                and files["science/"+name]["sha256"]==row["sha256"]
                for name,row in receipt["files"].items()))
    if not receipt_ok: raise ValueError("Scientific receipt mismatch")
    rows=[row for case in summary["cases"] for row in case["queries"]]
    keys=("numeric_value_error","numeric_derivative_error",
          "reference_value_error_upper","reference_derivative_error_upper")
    maxima={key:str(max(F(row[key]) for row in rows)) for key in keys}
    gates=[F(row["reference_value_error_upper"])<=F(row["numeric_value_error"])
            and F(row["reference_derivative_error_upper"])<=F(row["numeric_derivative_error"])
            for row in rows]
    numeric_ok=all(F(row[key])<=F(1,10**13) for row in rows for key in keys[:2])
    result={"schema":"hcsn.shooting.saved-archive-inspection.v1",
            "execution_id":str(uuid.uuid4()),"mode":"standard-library saved artifact arithmetic only",
            "new_science_calls":0,"new_financial_calls":0,"new_reference_calls":0,
            "archive":{"bytes":len(raw),"sha256":sha(raw),"git_blob_sha1":blob(raw)},
            "raw_manifest_matches":manifest_ok,"science_receipt_matches":receipt_ok,
            "files":files,"summary":summary,"final_receipt":receipt,
            "wrapper":read("WRAPPER_STATUS.json"),
            "resource_handshake":read("RESOURCE_HANDSHAKE.json"),
            "worker_terminal":read("WORKER_TERMINAL.json"),
            "saved_error_maxima":maxima,
            "twelve_saved_query_gates":len(gates)==12 and all(gates),
            "saved_numeric_bounds_le_1e_13":numeric_ok,
            "seconds":time.perf_counter()-start}
    output=out/"ARCHIVE_INSPECTION.json"
    output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    concise={k:v for k,v in result.items() if k not in ("summary","files","final_receipt")}
    concise["summary"]={k:v for k,v in summary.items() if k!="cases"}
    concise["files"]={name:row["bytes"] for name,row in files.items()}
    concise["inspection_file"]={"bytes":output.stat().st_size,"sha256":sha(output.read_bytes())}
    print(json.dumps(concise,allow_nan=False))
if __name__=="__main__": main()
