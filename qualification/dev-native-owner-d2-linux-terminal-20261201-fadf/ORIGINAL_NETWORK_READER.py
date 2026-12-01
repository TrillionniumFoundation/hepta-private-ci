"""Read one fixed D2 artifact; never execute any archived source or binary."""
import hashlib, io, json, os, stat, sys, tempfile, urllib.parse, urllib.request, zipfile
from pathlib import Path, PurePosixPath
def require(value, message):
    if not value:
        raise ValueError(message)
def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())
def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
def js(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
data = parse(sys.stdin.read())
require(data["artifact"] == 15528143086 and data["run"] == 46722255971
        and data["job"] == 142910541836 and data["bytes"] == 2726309
        and data["sha256"] == "4c9984060df601a78cb9d37682edb24013d288af7a64cc6c54192dedb3e18e9b",
        "fixed artifact")
root = Path(tempfile.mkdtemp(prefix="hepta-owner-d2-ubuntu-readback-fadf-")).resolve()
os.chmod(root, 0o700)
save(root/"reader.py", data["reader"].encode())
save(root/"INPUT_PUBLIC.json", js({key:value for key,value in data.items() if key not in ("url","reader")}))
try:
    require(urllib.parse.urlsplit(data["url"]).scheme == "https", "HTTPS only")
    with urllib.request.urlopen(data["url"], timeout=60) as response:
        require(urllib.parse.urlsplit(response.url).scheme == "https", "HTTPS redirect only")
        raw = response.read(data["bytes"]+1)
    require(len(raw) == data["bytes"] and hashlib.sha256(raw).hexdigest() == data["sha256"],
            "fixed ZIP bytes")
    save(root/"ORIGINAL.zip", raw)
    archive = zipfile.ZipFile(io.BytesIO(raw))
    infos = archive.infolist()
    require(len(infos) <= 4096 and sum(item.file_size for item in infos) <= 64*1024*1024,
            "bounded archive")
    names = set()
    files = {}
    for item in infos:
        path = PurePosixPath(item.filename)
        require(item.filename not in names and not path.is_absolute() and ".." not in path.parts
                and "\\" not in item.filename and not item.flag_bits & 1
                and not stat.S_ISLNK(item.external_attr >> 16), "unique ordinary archive path")
        names.add(item.filename)
        if item.is_dir():
            continue
        require(path.as_posix() == item.filename, "canonical archive path")
        files[item.filename] = archive.read(item)
    manifests = [name for name in files if name.endswith("/MANIFEST.json") or name == "MANIFEST.json"]
    require(len(manifests) == 1, "one exact producer manifest")
    manifest_name = manifests[0]
    prefix = manifest_name[:-len("MANIFEST.json")]
    inner = {name[len(prefix):]:value for name,value in files.items() if name.startswith(prefix)}
    manifest = parse(inner["MANIFEST.json"])
    require(set(manifest) == set(inner)-{"MANIFEST.json"}, "complete original manifest")
    for name, pin in manifest.items():
        require(type(pin["bytes"]) is int and pin["bytes"] == len(inner[name])
                and pin["sha256"] == hashlib.sha256(inner[name]).hexdigest(),
                "manifest byte identity: "+name)
    source = parse(inner["SOURCE.json"])
    require(source["commit"] == "674d37b241e814ec241f95dc234a355da1db7fe8"
            and source["tree"] == "336dcdab2de3afe60c0719dc1f17dd9c637ebaed"
            and source["product_source"] == "66f5a6f035308c2538fd99fe583629ce8c97aaba",
            "fixed original source fields")
    inventory = [dict(path=name, **identity(value)) for name,value in sorted(files.items())]
    save(root/"INVENTORY.json", js(inventory))
    evidence = {}
    for name, value in sorted(inner.items()):
        if name.startswith("SOURCE_BEFORE/"):
            continue
        if (name.startswith("logs/explicit-parent-")
                or "EXPLICIT_PARENT" in name
                or name in ("EXECUTION.json", "FAILURE.json", "TEMP_ROOT.json", "ORIGINAL_TEST_RESULT.json")
                or any(word in name.lower() for word in ("agentd", "owner", "stderr", "stdout"))):
            require(len(value) <= 2*1024*1024, "bounded diagnostic member")
            evidence[name] = dict(identity=identity(value), text=value.decode("utf-8"))
    save(root/"DIAGNOSTIC_MEMBERS.json", js(evidence))
    result = dict(status="fixed ZIP and complete manifest verified", artifact=data["artifact"],
                  run=data["run"], job=data["job"], original_zip=identity(raw), members=len(infos),
                  manifest_files=len(manifest), source_commit=source["commit"], source_tree=source["tree"],
                  product_source=source["product_source"], declared_source_files=len(source["files"]),
                  diagnostic_members=sorted(evidence), original_inner_files=sorted(inner),
                  git_source_byte_verification="PENDING separate fixed-Git comparison",
                  native_or_model_executions=0, archived_code_execution=False)
    save(root/"READBACK.json", js(result))
    print(json.dumps(dict(output=str(root), result=result,
                          diagnostic_identity=identity((root/"DIAGNOSTIC_MEMBERS.json").read_bytes()))), flush=True)
except BaseException as error:
    detail = dict(error_type=type(error).__name__, http_code=getattr(error,"code",None))
    if isinstance(error, (ValueError, KeyError)):
        detail["message"] = str(error)
    save(root/"FAILURE.json", js(detail))
    print(json.dumps(dict(output=str(root), failure=detail)), flush=True)
    raise SystemExit(1)
