"""Build inspect/execute transport: plaintext source plus explicit fixed JSON data."""
import argparse
import ast
import base64
import hashlib
import json
import zlib
from pathlib import Path

DIRECTORY = "tools/hcsn/financial_shooting_consumer_20261230_r5"
REQUEST_ID = "hcsn-financial-shooting-reset-20261230-v1"
SCIENCE_COMMIT = "b2107d9117126121a1ab6eb560dbe74095ed8078"
MAX_PAYLOAD = 4*1024**2

PREFIX = '''"""Fixed FIELD transport. Only JSON data compressed; all code stays plaintext."""
import base64, hashlib, importlib.util, json, sys, time, zlib
from pathlib import Path
transport_started = time.perf_counter()
'''

SUFFIX = '''
root = Path.cwd().resolve()/("source-"+REQUEST_ID)
if root.is_symlink():
    raise RuntimeError("Redirected source root")
root.mkdir(parents=True, exist_ok=True)
transport_files = []

def materialize(relative, payload, expected_size, expected_hash, kind):
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise RuntimeError("Unsafe payload path")
    if len(payload) != expected_size or hashlib.sha256(payload).hexdigest() != expected_hash:
        raise RuntimeError("Payload identity mismatch")
    path = root/rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise RuntimeError("Redirected payload file")
    if path.exists():
        if not path.is_file() or path.read_bytes() != payload:
            raise RuntimeError("Refuse replacing different materialized bytes")
    else:
        with path.open("xb") as handle:
            handle.write(payload)
    if path.read_bytes() != payload:
        raise RuntimeError("Materialized file changed")
    transport_files.append({"path":relative,"kind":kind,"bytes":len(payload),"sha256":expected_hash})

for relative, content in FILES.items():
    materialize(relative, content.encode("utf-8"), SIZES[relative], HASHES[relative], "plaintext_source")
for relative, row in DATA.items():
    if relative not in ("inputs/FIELD.json", "inputs/FINANCIAL_RESULTS.json"):
        raise RuntimeError("Only the two declared JSON data objects may be compressed")
    compressed = base64.b64decode(row["base64"], validate=True)
    if (len(compressed) != row["compressed_bytes"]
            or hashlib.sha256(compressed).hexdigest() != row["compressed_sha256"]
            or not 0 < row["bytes"] <= 8*1024**2):
        raise RuntimeError("Compressed-data identity or expansion budget failed")
    decoder = zlib.decompressobj()
    raw = decoder.decompress(compressed, row["bytes"]+1)
    if (not decoder.eof or decoder.unconsumed_tail or decoder.unused_data
            or len(raw) != row["bytes"]):
        raise RuntimeError("Bounded complete JSON expansion failed")
    materialize(relative, raw, row["bytes"], row["sha256"], "fixed_JSON_data")
receipt = {"request_id":REQUEST_ID,"science_commit":SCIENCE_COMMIT,
           "manifest_sha256":MANIFEST_SHA256,"action":ACTION,"provider":PROVIDER,
           "plaintext_source_files":len(FILES),"compressed_JSON_objects":len(DATA),
           "files":transport_files,"zlib_runtime_version":zlib.ZLIB_RUNTIME_VERSION,
           "seconds_before_wrapper":time.perf_counter()-transport_started,
           "financial_oracle_calls":0,"shooting_calls":0}
receipt_path = root/("TRANSPORT_"+ACTION.upper()+".json")
if receipt_path.exists():
    raise RuntimeError("This transport action already has an identity; recover it without replay")
receipt_path.write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\\n")
manifest = root/DIRECTORY/"EXECUTION_MANIFEST.json"
runner = root/DIRECTORY/"run_isolated.py"
spec = importlib.util.spec_from_file_location("hcsn_financial_shooting_owned_runner",runner)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
sys.argv = [str(runner),"--root",str(root),"--manifest",str(manifest),
            "--manifest-sha256",MANIFEST_SHA256,"--provider-label",PROVIDER]
if ACTION == "execute":
    sys.argv += ["--execute","--work",str(Path.cwd().resolve()/("run-"+REQUEST_ID)),
                 "--archive",str(Path.cwd().resolve()/"FINANCIAL_SHOOTING_RESET_R5_V1.zip")]
elif ACTION != "inspect":
    raise RuntimeError("Unexpected action")
returncode = module.main()
if returncode != 0:
    raise RuntimeError("Owned qualification failed; preserve original files and archive")
'''


def build(root, manifest_sha256, action, provider):
    if (len(manifest_sha256) != 64
            or any(c not in "0123456789abcdef" for c in manifest_sha256)):
        raise ValueError("Frozen complete manifest SHA required")
    if action not in ("inspect", "execute") or not provider or "\n" in provider:
        raise ValueError("Declared action/provider required")
    root = Path(root).resolve()
    manifest_path = root/DIRECTORY/"EXECUTION_MANIFEST.json"
    manifest_bytes = manifest_path.read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != manifest_sha256:
        raise RuntimeError("Frozen manifest changed")
    manifest = json.loads(manifest_bytes)
    if (manifest["request_id"] != REQUEST_ID or manifest["science_commit"] != SCIENCE_COMMIT
            or manifest["numeric_dependencies"] != []):
        raise RuntimeError("Manifest identity mismatch")
    files, hashes, sizes, data, seen = {}, {}, {}, {}, set()
    for row in manifest["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or row["path"] in seen:
            raise RuntimeError("Unsafe or duplicate manifest path")
        seen.add(row["path"])
        path = root/relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise RuntimeError("Missing or redirected frozen file")
        raw = path.read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise RuntimeError("Frozen input bytes changed")
        if row["kind"] == "data":
            if row["path"] not in ("inputs/FIELD.json", "inputs/FINANCIAL_RESULTS.json"):
                raise RuntimeError("Compressed code or unregistered data forbidden")
            compressed = zlib.compress(raw, 9)
            data[row["path"]] = {"bytes":len(raw),"sha256":row["sha256"],
                "compressed_bytes":len(compressed),"compressed_sha256":hashlib.sha256(compressed).hexdigest(),
                "base64":base64.b64encode(compressed).decode("ascii")}
        elif row["kind"] == "source":
            files[row["path"]] = raw.decode("utf-8")
            hashes[row["path"]], sizes[row["path"]] = row["sha256"], len(raw)
        else:
            raise RuntimeError("Unknown file kind")
    if set(data) != {"inputs/FIELD.json", "inputs/FINANCIAL_RESULTS.json"}:
        raise RuntimeError("Exactly the two fixed JSON inputs required")
    key = DIRECTORY+"/EXECUTION_MANIFEST.json"
    files[key], hashes[key], sizes[key] = manifest_bytes.decode("utf-8"), manifest_sha256, len(manifest_bytes)
    text = PREFIX
    for name, value in (("REQUEST_ID",REQUEST_ID),("SCIENCE_COMMIT",SCIENCE_COMMIT),
                        ("DIRECTORY",DIRECTORY),("MANIFEST_SHA256",manifest_sha256),
                        ("ACTION",action),("PROVIDER",provider)):
        text += name+" = "+repr(value)+"\n"
    for name, value in (("FILES",files),("HASHES",hashes),("SIZES",sizes),("DATA",data)):
        text += name+" = "+json.dumps(value,ensure_ascii=False,separators=(",",":"))+"\n"
    text += SUFFIX
    if len(text.encode("utf-8")) > MAX_PAYLOAD:
        raise RuntimeError("Declared full transport ceiling exceeded; do not conceal code")
    ast.parse(text)
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[3])
    parser.add_argument("--manifest-sha256",required=True)
    parser.add_argument("--action",choices=("inspect","execute"),default="inspect")
    parser.add_argument("--provider",default="unspecified CPU")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    text = build(args.root,args.manifest_sha256,args.action,args.provider)
    raw = text.encode("utf-8")
    if args.output.exists() and args.output.read_bytes() != raw:
        raise RuntimeError("Refuse replacing a different transport")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_bytes(raw)
    print(json.dumps({"mode":"source/data transport build and AST only; zero science",
        "request_id":REQUEST_ID,"science_commit":SCIENCE_COMMIT,"payload_action":args.action,
        "provider":args.provider,"payload_bytes":len(raw),"payload_sha256":hashlib.sha256(raw).hexdigest(),
        "manifest_sha256":args.manifest_sha256,"zlib_runtime_version":zlib.ZLIB_RUNTIME_VERSION,
        "path":str(args.output)},allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
