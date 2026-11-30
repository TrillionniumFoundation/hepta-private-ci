"""One real CPython3.14 original-writer dependency control; no NumPy."""
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import time
import types
import zlib
import run

started=time.monotonic()
root=Path(__file__).resolve().parent
if platform.python_version()!="3.14.4" or not sys.dont_write_bytecode:
    raise ValueError("actual Python3.14.4 -B required for this interface control")
p=json.loads((root/"PROTOCOL.json").read_bytes())
for name,pin in p["source_files"].items():
    body=(root/name).read_bytes()
    if dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())!=pin:
        raise ValueError("complete current source closure")
if any(name in sys.modules for name in ("_compression","original_gzip312","numpy")):
    raise ValueError("unexpected control preload")
foreign=types.ModuleType("_compression")
sys.modules["_compression"]=foreign
rejected=False
try:
    try:
        run.load_original_writer(root,p["source_files"])
    except ValueError as error:
        if str(error)!="foreign preloaded original writer module":
            raise
        rejected=True
    if not rejected or sys.modules["_compression"] is not foreign or "original_gzip312" in sys.modules:
        raise AssertionError("reject foreign dependency before executing either original source")
finally:
    if sys.modules.get("_compression") is foreign:
        del sys.modules["_compression"]
writer=run.load_original_writer(root,p["source_files"])
payload=b"One public original gzip dependency interface control.\n"
packed=writer.compress(payload,mtime=0)
if writer.decompress(packed)!=payload or zlib.decompress(packed,wbits=31)!=payload:
    raise AssertionError("original mtime0 compression and complete payload roundtrip")
if writer._compression is not sys.modules["_compression"]:
    raise AssertionError("actual dependency used by actual original gzip module")
if "numpy" in sys.modules:
    raise AssertionError("unneeded numerical module imported")
receipt=dict(schema="hepta-original-gzip314-dependency-control-v1",status="PASS",
    python=platform.python_version(),python_executable_sha256=hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
    source_files=p["source_files"],negative_preload_refusal=rejected,
    imported_original_modules={name:dict(bytes=len((root/(name+".py")).read_bytes()),
        sha256=hashlib.sha256((root/(name+".py")).read_bytes()).hexdigest())
        for name in ("_compression","original_gzip312")},
    compress_calls=1,decompress_calls=2,original_numerical_controls_repeated=0,
    numpy_imports=0,model_calls=0,DP_calls=0,solver_calls=0,private_inputs=0,
    payload_sha256=hashlib.sha256(payload).hexdigest(),
    gzip_bytes=len(packed),gzip_sha256=hashlib.sha256(packed).hexdigest(),
    zlib_compile_version=zlib.ZLIB_VERSION,zlib_runtime_version=zlib.ZLIB_RUNTIME_VERSION,
    cost=dict(self_cpu_cumulative=resource.getrusage(resource.RUSAGE_SELF).ru_utime+
              resource.getrusage(resource.RUSAGE_SELF).ru_stime,wall_after_imports=time.monotonic()-started),
    scope="Real current 3.14.4 interface and original source only; not the ROG numeric capsule or original candidate recovery")
print("WRITER314_RECEIPT "+json.dumps(receipt,sort_keys=True))
