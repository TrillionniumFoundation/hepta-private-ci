"""Read an archived run using only the standard library; never import scientific code."""
import argparse, hashlib, json, pathlib, stat, zipfile

def digest(b):
    return hashlib.sha256(b).hexdigest()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",required=True)
    parser.add_argument("--destination",required=True)
    args=parser.parse_args()
    source=pathlib.Path(args.archive)
    payload=source.read_bytes()
    expected="6885d5672f34f99cad0fa997674742313ffe9abb7bf6b59670fcd0c2ff556f42"
    if len(payload)!=3400510 or digest(payload)!=expected:
        raise RuntimeError("Collected archive differs from the terminal receipt")
    destination=pathlib.Path(args.destination)
    if destination.exists():
        raise RuntimeError("Inspection refuses overwriting an existing extraction")
    destination.mkdir(parents=True)
    files={}
    with zipfile.ZipFile(source) as archive:
        infos=archive.infolist()
        if len(infos)>2000 or sum(row.file_size for row in infos)>128*1024**2:
            raise RuntimeError("Archive outside declared inspection bounds")
        for row in infos:
            relative=pathlib.PurePosixPath(row.filename)
            if (relative.is_absolute() or ".." in relative.parts or row.is_dir()
                    or stat.S_ISLNK(row.external_attr>>16) or row.filename in files):
                raise RuntimeError("Unsafe or duplicate archived entry")
            data=archive.read(row)
            path=destination.joinpath(*relative.parts)
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
            files[row.filename]={"bytes":len(data),"sha256":digest(data),
                "git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
    manifest=json.loads((destination/"RAW_ARTIFACT_MANIFEST.json").read_text())
    if set(manifest)!=set(files)-{"RAW_ARTIFACT_MANIFEST.json"}:
        raise RuntimeError("Raw manifest coverage differs")
    for name,row in manifest.items():
        if any(files[name][key]!=row[key] for key in ("bytes","sha256")):
            raise RuntimeError("Raw artifact mismatch: "+name)
    read=lambda name:json.loads((destination/name).read_text())
    results=read("science/RESULTS.json")
    field=read("science/FIELD.json") if (destination/"science/FIELD.json").exists() else None
    wrapper=read("WRAPPER_STATUS.json")
    handshake=read("RESOURCE_HANDSHAKE.json") if (destination/"RESOURCE_HANDSHAKE.json").exists() else None
    terminal=read("WORKER_TERMINAL.json") if (destination/"WORKER_TERMINAL.json").exists() else None
    summary={
        "mode":"standard-library archive identity inspection; zero scientific calls",
        "archive":{"bytes":len(payload),"sha256":digest(payload),
            "git_blob":hashlib.sha1(b"blob "+str(len(payload)).encode()+b"\0"+payload).hexdigest()},
        "raw_manifest_matches":True,"files":files,
        "science":{"execution_id":results.get("execution_id"),
            "source_commit":results.get("source_commit"),"status":results.get("status"),
            "accepted":results.get("accepted"),"elapsed_seconds":results.get("elapsed_seconds"),
            "checks":results.get("checks"),"counts":results.get("counts"),
            "limits":results.get("limits"),"seconds_limit":results.get("seconds_limit"),
            "failure":results.get("failure"),"environment":results.get("environment")},
        "field":None if field is None else {
            "status":field.get("status"),"leaves":len(field.get("patches",[])),
            "attempts":len(field.get("attempts",[])),
            "failed_coarser_attempts":sum(x.get("status")!="accepted" for x in field.get("attempts",[])),
            "degree":field.get("degree"),"tolerance":field.get("tolerance"),
            "maximum_error":field.get("maximum_error"),
            "source_file":files["science/FIELD.json"]},
        "wrapper":wrapper,"resource_handshake":handshake,"worker_terminal":terminal,
    }
    text=json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    (destination/"ARCHIVE_INSPECTION.json").write_text(text,encoding="utf-8")
    print(text)

if __name__=="__main__":
    main()
