"""Generate inspectable argv only; deployment and scientific execution stay external."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REMOTE = Path("/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219")


def main():
    manifest = json.loads((HERE / "DEPLOYMENT_MANIFEST.json").read_text())
    expected = manifest["files"]
    archive = REMOTE / manifest["archive"]["name"]
    bundle = Path(manifest["remote_bundle"])
    outer_name = "full_parameter_inverse/forward_rounding_attribution/deployment/supervise_forward_rounding_attribution.py"
    outer = bundle / outer_name
    unpack = """import hashlib,io,json,os,stat,zipfile
from pathlib import Path,PurePosixPath
archive=Path(ARCHIVE_LITERAL)
destination=Path(DESTINATION_LITERAL)
expected=EXPECTED_LITERAL
def need(ok,message):
    if not ok: raise ValueError(message)
for path in (archive,destination):
    need(path.is_absolute() and not any(p.is_symlink() for p in (path,*path.parents)),'absolute non-symlink path required')
need(not destination.exists(),'fresh destination required; no retry')
need(archive.is_file() and archive.stat().st_size==ARCHIVE_SIZE_LITERAL,'archive size differs')
raw=archive.read_bytes()
need(hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA_LITERAL,'archive SHA differs')
contents={}
with zipfile.ZipFile(io.BytesIO(raw)) as package:
    need(len(package.namelist())==len(expected) and set(package.namelist())==set(expected),'exact archive members required')
    for name,record in expected.items():
        relative=PurePosixPath(name)
        need(not relative.is_absolute() and '..' not in relative.parts,'invalid member path')
        item=package.getinfo(name)
        need(not item.is_dir() and not stat.S_ISLNK(item.external_attr >> 16),'regular source member required')
        need(item.file_size==record['bytes'],'source member size differs')
        content=package.read(name)
        need(hashlib.sha256(content).hexdigest()==record['sha256'],'source member SHA differs')
        contents[name]=content
destination.mkdir(mode=0o700,exist_ok=False)
for name,content in sorted(contents.items()):
    target=destination/name
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as stream:
        stream.write(content);stream.flush();os.fsync(stream.fileno())
receipt={'schema':'pft.forward-rounding-attribution.source-unpack.v1','archive_sha256':ARCHIVE_SHA_LITERAL,'archive_members':len(contents),'source_manifest_sha256':FREEZE_LITERAL,'deployed':True,'scientific_experiment_executed':False,'automatic_retry':False}
with (destination/'DEPLOYMENT_RECEIPT.json').open('x') as stream:
    json.dump(receipt,stream,sort_keys=True);stream.write('\\n');stream.flush();os.fsync(stream.fileno())
print(json.dumps(receipt,sort_keys=True),flush=True)
"""
    replacements = {
        "ARCHIVE_LITERAL": repr(str(archive)), "DESTINATION_LITERAL": repr(str(bundle)),
        "EXPECTED_LITERAL": repr(expected), "ARCHIVE_SIZE_LITERAL": repr(manifest["archive"]["bytes"]),
        "ARCHIVE_SHA_LITERAL": repr(manifest["archive"]["sha256"]),
        "FREEZE_LITERAL": repr(manifest["source_freeze_sha256"])}
    for token, value in replacements.items():
        unpack = unpack.replace(token, value)
    bootstrap = """import hashlib,sys
from pathlib import Path
path=Path(OUTER_LITERAL)
if not path.is_absolute() or any(p.is_symlink() for p in (path,*path.parents)): raise ValueError('absolute non-symlink wrapper required')
raw=path.read_bytes()
if hashlib.sha256(raw).hexdigest()!=OUTER_SHA_LITERAL: raise ValueError('outer wrapper SHA differs before execution')
sys.argv=[str(path),'--source-manifest-sha256',FREEZE_LITERAL]
exec(compile(raw,str(path),'exec'),{'__name__':'__main__','__file__':str(path)})
"""
    for token, value in {
            "OUTER_LITERAL": repr(str(outer)), "OUTER_SHA_LITERAL": repr(expected[outer_name]["sha256"]),
            "FREEZE_LITERAL": repr(manifest["source_freeze_sha256"])}.items():
        bootstrap = bootstrap.replace(token, value)
    compile(unpack, "<registered-unpack>", "exec")
    compile(bootstrap, "<registered-outer-bootstrap>", "exec")
    template = {"schema": "pft.forward-rounding-attribution.argv-template.v1",
        "status": "prepared_locally_not_executed", "archive": manifest["archive"],
        "upload_target": str(archive), "upload_requires_absent_destination": True,
        "source_manifest_sha256": manifest["source_freeze_sha256"],
        "extract_argv": ["/usr/bin/python3.14", "-I", "-B", "-c", unpack],
        "launch_argv": ["/usr/bin/python3.14", "-I", "-B", "-X", "pycache_prefix=/dev/null", "-c", bootstrap],
        "extract_script_sha256": hashlib.sha256(unpack.encode()).hexdigest(),
        "launch_bootstrap_sha256": hashlib.sha256(bootstrap.encode()).hexdigest(),
        "separate_ordered_actions": ["upload exact ZIP", "verify and unpack once", "review admission and start once"],
        "automatic_retry": False, "remote_execution_performed_by_builder": False}
    path = HERE / "LAUNCH_ARGV_TEMPLATE.json"
    with path.open("x") as stream:
        json.dump(template, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "scientific_experiment_executed": False}, sort_keys=True))


if __name__ == "__main__":
    main()


