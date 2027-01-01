"""Create a compressed, byte-pinned transport payload; no scientific calls."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

from resource_utils import require, sha
from run_isolated import PREFIX, RELATIVE, BUILD_FILES, verify


def build(args):
    began = time.monotonic()
    manifest, sources, build_sources = verify(args)
    root = Path(args.root).resolve()
    snapshots = {}
    for item in manifest["files"]:
        data = (root/item["path"]).read_bytes()
        require(hashlib.sha256(data).hexdigest() == item["sha256"], "Stable source snapshot")
        snapshots["source/"+item["path"]] = data
    manifest_name = Path(args.manifest).resolve().relative_to(root).as_posix()
    raw_manifest = Path(args.manifest).read_bytes()
    require(hashlib.sha256(raw_manifest).hexdigest() == args.manifest_sha256, "Stable source manifest")
    snapshots["source/"+manifest_name] = raw_manifest
    field = Path(args.field).read_bytes()
    require(hashlib.sha256(field).hexdigest() == manifest["field"]["sha256"], "Stable FIELD snapshot")
    snapshots["FIELD.json"] = field
    if args.stage == "native":
        for name in BUILD_FILES:
            data = (Path(args.build)/name).read_bytes()
            require(hashlib.sha256(data).hexdigest() == build_sources[name], "Stable build snapshot")
            snapshots["build/"+name] = data
    inventory = {name:dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
                 for name,data in snapshots.items()}
    total = sum(len(data) for data in snapshots.values())
    require(total <= 24*1024**2, "Fixed decoded transport bound")
    packed = io.BytesIO()
    with zipfile.ZipFile(packed,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,data in sorted(snapshots.items()):
            info = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100600 << 16
            archive.writestr(info,data)
    raw_zip = packed.getvalue()
    encoded = base64.b85encode(raw_zip).decode("ascii")
    artifact = "HIA_FEEDBACK_"+args.stage.upper()+".zip"
    configuration = dict(stage=args.stage,request_id=PREFIX+"-"+args.stage,
        manifest_name=manifest_name,manifest_sha256=args.manifest_sha256,
        build_manifest_sha256=args.build_manifest_sha256,provider_label=args.provider_label,
        archive_name=artifact,packed_sha256=hashlib.sha256(raw_zip).hexdigest(),
        inventory=inventory,decoded_total_bytes=total)
    bootstrap = '''# Frozen HCSN feedback transport. No network or dependency installation.
import base64,gc,hashlib,io,json,pathlib,runpy,sys,zipfile
CONFIG = json.loads(CONFIG_JSON)
PACKED = base64.b85decode(PAYLOAD_ASCII)
if hashlib.sha256(PACKED).hexdigest() != CONFIG["packed_sha256"]:
    raise RuntimeError("Packed transport identity")
BASE = pathlib.Path.cwd()/CONFIG["request_id"]
BASE.mkdir(exist_ok=False)
with zipfile.ZipFile(io.BytesIO(PACKED)) as archive:
    names = archive.namelist()
    if len(names) != len(set(names)) or set(names) != set(CONFIG["inventory"]):
        raise RuntimeError("Unique complete transport inventory")
    if sum(info.file_size for info in archive.infolist()) != CONFIG["decoded_total_bytes"]:
        raise RuntimeError("Decoded transport byte bound")
    for name in names:
        relative = pathlib.Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise RuntimeError("Unsafe transport path")
        data = archive.read(name)
        expected = CONFIG["inventory"][name]
        if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
            raise RuntimeError("Transport member identity")
        path = BASE/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
ROOT = BASE/"source"
WRAPPER = ROOT/"tools/hcsn/hia_feedback_field_20261230_r11/run_isolated.py"
sys.argv = [str(WRAPPER),"--execute","--stage",CONFIG["stage"],"--root",str(ROOT),
    "--manifest",str(ROOT/CONFIG["manifest_name"]),"--manifest-sha256",CONFIG["manifest_sha256"],
    "--field",str(BASE/"FIELD.json"),"--work",str(BASE/"run"),
    "--archive",str(pathlib.Path.cwd()/CONFIG["archive_name"]),
    "--provider-label",CONFIG["provider_label"]]
if CONFIG["stage"] == "native":
    sys.argv += ["--build",str(BASE/"build"),"--build-manifest-sha256",CONFIG["build_manifest_sha256"]]
sys.path.insert(0,str(WRAPPER.parent))
del PACKED, data, encoded_source
gc.collect()
runpy.run_path(str(WRAPPER),run_name="__main__")
'''
    # repr supplies a Python string literal, not a shell-escaped command.
    source = ("encoded_source = "+repr(encoded)+"\n"+
              bootstrap.replace("CONFIG_JSON",repr(json.dumps(configuration,separators=(",",":")))))
    source = source.replace("PAYLOAD_ASCII","encoded_source")
    require(time.monotonic()-began <= 60, "Fixed transport preparation wall budget")
    target = Path(args.output)
    with target.open("x",encoding="utf-8") as handle:
        handle.write(source)
    receipt = dict(scope="transport_only",scientific_calls=0,
                   payload_bytes=target.stat().st_size,payload_sha256=sha(target),
                   packed_bytes=len(raw_zip),decoded_bytes=total,
                   field_sha256=manifest["field"]["sha256"],source_commit=manifest["source_commit"],
                   stage=args.stage,expected_artifact=artifact,elapsed_seconds=time.monotonic()-began)
    Path(str(target)+".receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt))
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage",choices=("construct","native"),required=True)
    for name in ("root","manifest","manifest-sha256","field","output","provider-label"):
        parser.add_argument("--"+name,required=True)
    for name in ("build","build-manifest-sha256"):
        parser.add_argument("--"+name)
    build(parser.parse_args())
