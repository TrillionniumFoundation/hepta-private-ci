"""Build inspect/execute transport: plaintext source plus explicit fixed JSON data."""
import argparse
import ast
import base64
import hashlib
import json
import zlib
from pathlib import Path

DIRECTORY = "tools/hcsn/rate_variability_20261231_r11"
REQUEST_ID = "hcsn-rate-variability-r11-20261231-v1"
SCIENCE_COMMIT = "e3dbd647dd360f94e43e20546a8a891bdef00724"
MAX_PAYLOAD = 4*1024**2

PREFIX = '''"""Fixed R11 transport; plaintext code, two fixed JSON objects, one 16-byte field."""
import base64, hashlib, importlib.util, json, os, resource, sys, time, zlib
from pathlib import Path
transport_started = time.perf_counter()
if sys.platform != "linux" or not hasattr(os,"sched_setaffinity") or sys.flags.optimize:
    raise RuntimeError("Registered Linux environment required")
MIB = 1024**2
def bootstrap_memory():
    values = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:","VmRSS:","VmPeak:")):
            key,rest = line.split(":",1)
            values[key+"_bytes"] = int(rest.split()[0])*1024
    return values
bootstrap_before = bootstrap_memory()
quantum = 64*MIB
PARENT_B = max(256*MIB,((bootstrap_before["VmSize_bytes"]+quantum-1)//quantum)*quantum+quantum)
if PARENT_B > 4096*MIB:
    raise RuntimeError("Bootstrap exceeds registered parent ceiling")
old_as = resource.getrlimit(resource.RLIMIT_AS)
old_cpu = resource.getrlimit(resource.RLIMIT_CPU)
if old_as[1] != resource.RLIM_INFINITY and old_as[1] < max(PARENT_B,768*MIB):
    raise RuntimeError("Inherited hard address ceiling cannot support worker")
usage = resource.getrusage(resource.RUSAGE_SELF)
CPU_BASE = int(usage.ru_utime+usage.ru_stime)+1
if old_cpu[1] != resource.RLIM_INFINITY and old_cpu[1] < max(CPU_BASE+65,210):
    raise RuntimeError("Inherited CPU hard ceiling cannot support worker")
resource.setrlimit(resource.RLIMIT_AS,(PARENT_B,old_as[1]))
resource.setrlimit(resource.RLIMIT_CPU,(CPU_BASE+60,old_cpu[1]))
resource.setrlimit(resource.RLIMIT_FSIZE,(64*MIB,64*MIB))
LOGICAL_CPU = min(os.sched_getaffinity(0))
for _ in range(3):
    for path in Path("/proc/self/task").iterdir():
        try:
            os.sched_setaffinity(int(path.name),{LOGICAL_CPU})
        except ProcessLookupError:
            pass
    bootstrap_masks = {}
    for path in Path("/proc/self/task").iterdir():
        try:
            bootstrap_masks[path.name] = sorted(os.sched_getaffinity(int(path.name)))
        except ProcessLookupError:
            pass
    if bootstrap_masks and all(x == [LOGICAL_CPU] for x in bootstrap_masks.values()):
        break
else:
    raise RuntimeError("Bootstrap threads are not on one CPU")
bootstrap_after = bootstrap_memory()
if bootstrap_after["VmSize_bytes"] > PARENT_B:
    raise RuntimeError("Actual bootstrap memory ceiling failed")
'''

SUFFIX = '''
root = Path.cwd().resolve()/("source-"+REQUEST_ID)
if root.is_symlink():
    raise RuntimeError("Redirected source root")
root.mkdir(parents=True,exist_ok=True)
bootstrap_path = root/("BOOTSTRAP_RESOURCES_"+ACTION.upper()+".json")
receipt_path = root/("TRANSPORT_"+ACTION.upper()+".json")
if bootstrap_path.exists() or receipt_path.exists():
    raise RuntimeError("This action already has an identity; recover without replay")
stat = Path("/proc/self/stat").read_text().rsplit(")",1)[1].split()
bootstrap_receipt = {"request_id":REQUEST_ID,"science_commit":SCIENCE_COMMIT,
    "manifest_sha256":MANIFEST_SHA256,"action":ACTION,"provider":PROVIDER,
    "parent_identity":{"pid":os.getpid(),"pgid":os.getpgrp(),"start_ticks":int(stat[19])},
    "memory_before":bootstrap_before,"memory_after":bootstrap_after,
    "parent_soft_limit_bytes":PARENT_B,"worker_limit_bytes":768*MIB,
    "combined_address_limit_bytes":PARENT_B+768*MIB,"thread_affinities":bootstrap_masks,
    "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
    "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
    "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
    "phase":"before data expansion or source materialization",
    "code_and_literal_parse_precedes_resource_application":True,
    "payload_byte_ceiling":4*MIB,"scientific_calls":0}
with bootstrap_path.open("x",encoding="utf-8") as handle:
    handle.write(json.dumps(bootstrap_receipt,indent=2,allow_nan=False)+"\\n")
    handle.flush()
    os.fsync(handle.fileno())
transport_files = []

def materialize(relative,payload,expected_size,expected_hash,kind):
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise RuntimeError("Unsafe payload path")
    if len(payload) != expected_size or hashlib.sha256(payload).hexdigest() != expected_hash:
        raise RuntimeError("Payload identity mismatch")
    path = root/rel
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise RuntimeError("Redirected payload file")
    if path.exists():
        if not path.is_file() or path.read_bytes() != payload:
            raise RuntimeError("Refuse replacing different materialized bytes")
    else:
        with path.open("xb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
    if path.read_bytes() != payload:
        raise RuntimeError("Materialized file changed")
    transport_files.append({"path":relative,"kind":kind,"bytes":len(payload),"sha256":expected_hash})

try:
    for relative,content in FILES.items():
        materialize(relative,content.encode("utf-8"),SIZES[relative],HASHES[relative],"plaintext_source")
    for relative,row in DATA.items():
        if relative not in ("inputs/FIELD.json","inputs/R8_RESULTS.json"):
            raise RuntimeError("Only two registered JSON objects may be compressed")
        compressed = base64.b64decode(row["base64"],validate=True)
        if (len(compressed) != row["compressed_bytes"]
                or hashlib.sha256(compressed).hexdigest() != row["compressed_sha256"]
                or not 0 < row["bytes"] <= 8*MIB):
            raise RuntimeError("Compressed-data identity or expansion budget failed")
        decoder = zlib.decompressobj()
        raw = decoder.decompress(compressed,row["bytes"]+1)
        if (not decoder.eof or decoder.unconsumed_tail or decoder.unused_data
                or len(raw) != row["bytes"]):
            raise RuntimeError("Bounded complete JSON expansion failed")
        materialize(relative,raw,row["bytes"],row["sha256"],"fixed_JSON_data")
    if set(BINARY) != {"inputs/PHYSICAL_CLOCK_F64.bin"}:
        raise RuntimeError("Only the registered 16-byte clock field is binary")
    for relative,row in BINARY.items():
        raw = bytes.fromhex(row["hex"])
        if row["bytes"] != 16:
            raise RuntimeError("Clock field size differs")
        materialize(relative,raw,16,row["sha256"],"fixed_binary_data")
except BaseException as error:
    failure = {"request_id":REQUEST_ID,"science_commit":SCIENCE_COMMIT,"action":ACTION,
        "manifest_sha256":MANIFEST_SHA256,"stage":"before wrapper",
        "failure":{"type":type(error).__name__,"message":str(error)},
        "materialized_files":transport_files,"scientific_calls":0}
    with (root/("TRANSPORT_FAILURE_"+ACTION.upper()+".json")).open("x",encoding="utf-8") as handle:
        handle.write(json.dumps(failure,indent=2,allow_nan=False)+"\\n")
    raise
receipt = {"request_id":REQUEST_ID,"science_commit":SCIENCE_COMMIT,
    "manifest_sha256":MANIFEST_SHA256,"action":ACTION,"provider":PROVIDER,
    "plaintext_source_files":len(FILES),"compressed_JSON_objects":len(DATA),
    "fixed_binary_objects":len(BINARY),"files":transport_files,
    "zlib_runtime_version":zlib.ZLIB_RUNTIME_VERSION,
    "seconds_before_wrapper":time.perf_counter()-transport_started,
    "parent_soft_limit_bytes":PARENT_B,"logical_cpu":LOGICAL_CPU,
    "financial_oracle_calls":0,"ODE_calls":0}
with receipt_path.open("x",encoding="utf-8") as handle:
    handle.write(json.dumps(receipt,indent=2,allow_nan=False)+"\\n")
    handle.flush()
    os.fsync(handle.fileno())
manifest = root/DIRECTORY/"EXECUTION_MANIFEST.json"
runner = root/DIRECTORY/"run_isolated.py"
spec = importlib.util.spec_from_file_location("hcsn_r11_owned_runner",runner)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
sys.argv = [str(runner),"--root",str(root),"--manifest",str(manifest),
    "--manifest-sha256",MANIFEST_SHA256,"--provider-label",PROVIDER,
    "--parent-limit",str(PARENT_B),"--cpu",str(LOGICAL_CPU)]
if ACTION == "execute":
    sys.argv += ["--execute","--work",str(Path.cwd().resolve()/("run-"+REQUEST_ID)),
                "--archive",str(Path.cwd().resolve()/"RATE_VARIABILITY_R11_V1.zip")]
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
    files,hashes,sizes,data,binary,seen = {},{},{},{},{},set()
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
            if row["path"] not in ("inputs/FIELD.json", "inputs/R8_RESULTS.json"):
                raise RuntimeError("Compressed code or unregistered data forbidden")
            compressed = zlib.compress(raw, 9)
            data[row["path"]] = {"bytes":len(raw),"sha256":row["sha256"],
                "compressed_bytes":len(compressed),"compressed_sha256":hashlib.sha256(compressed).hexdigest(),
                "base64":base64.b64encode(compressed).decode("ascii")}
        elif row["kind"] == "binary_data":
            if row["path"] != "inputs/PHYSICAL_CLOCK_F64.bin" or len(raw) != 16:
                raise RuntimeError("Unregistered binary data forbidden")
            binary[row["path"]] = {"bytes":16,"sha256":row["sha256"],"hex":raw.hex()}
        elif row["kind"] == "source":
            files[row["path"]] = raw.decode("utf-8")
            hashes[row["path"]], sizes[row["path"]] = row["sha256"], len(raw)
        else:
            raise RuntimeError("Unknown file kind")
    if set(data) != {"inputs/FIELD.json", "inputs/R8_RESULTS.json"}:
        raise RuntimeError("Exactly the two fixed JSON inputs required")
    if set(binary) != {"inputs/PHYSICAL_CLOCK_F64.bin"}:
        raise RuntimeError("Exactly one fixed binary field required")
    key = DIRECTORY+"/EXECUTION_MANIFEST.json"
    files[key], hashes[key], sizes[key] = manifest_bytes.decode("utf-8"), manifest_sha256, len(manifest_bytes)
    text = PREFIX
    for name, value in (("REQUEST_ID",REQUEST_ID),("SCIENCE_COMMIT",SCIENCE_COMMIT),
                        ("DIRECTORY",DIRECTORY),("MANIFEST_SHA256",manifest_sha256),
                        ("ACTION",action),("PROVIDER",provider)):
        text += name+" = "+repr(value)+"\n"
    for name, value in (("FILES",files),("HASHES",hashes),("SIZES",sizes),("DATA",data),("BINARY",binary)):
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
