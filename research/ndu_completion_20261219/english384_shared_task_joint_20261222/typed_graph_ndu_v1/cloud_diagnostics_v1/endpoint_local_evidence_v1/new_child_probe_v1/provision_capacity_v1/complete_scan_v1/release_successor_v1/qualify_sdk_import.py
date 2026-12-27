import hashlib,json,os,resource,sys,types
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_CPU,(15,15))
ROOT=Path("/home/qian-qi/.hepta-colab-releases/history-capacity-control-282018-v1")
REGISTRY=Path("/home/qian-qi/.config/hepta-colab/release-map.json")
def require(ok,code):
    if not ok: raise RuntimeError(code)
def sha(raw): return hashlib.sha256(raw).hexdigest()
raw=sys.stdin.buffer.read(65537)
require(len(raw)<=65536 and sha(raw)=="50f7424a8f3109d62e054c18c4b7620a009faa4f4a155cbcfe66bc3a35ef1467","IMPORT_INPUT_MISMATCH")
p=json.loads(raw)
require(sha(p["dispatcher"].encode())==p["dispatcher_sha256"],"DISPATCHER_MISMATCH")
name="ndu_import_frozen_dispatcher"
d=types.ModuleType(name);d.__file__=str(ROOT/"release_dispatcher.py");sys.modules[name]=d
exec(compile(p["dispatcher"],d.__file__,"exec"),d.__dict__)
require(d._read_file(ROOT/"release_dispatcher.py")==p["dispatcher"].encode(),"INSTALLED_DISPATCHER_MISMATCH")
candidate_raw=d._read_file(ROOT/"RELEASE_MAP_CANDIDATE.json",private=True,limit=65536)
require(sha(candidate_raw)==p["candidate_registry_sha256"],"CANDIDATE_MISMATCH")
candidate=json.loads(candidate_raw,object_pairs_hook=d._unique_object)
_,_,_,control,_=d._routing_envelope(candidate)
d._verify_release(control)
require(sha(d._read_file(REGISTRY,private=True,limit=65536))==p["old_registry_sha256"],"ACTIVE_ROUTING_CHANGED")
sys.path.insert(0,str(ROOT))
import manage_colab
import provision_history_scan
require(Path(manage_colab.__file__)==ROOT/"manage_colab.py","MANAGER_ORIGIN_MISMATCH")
require(Path(provision_history_scan.__file__)==ROOT/"provision_history_scan.py","SCANNER_ORIGIN_MISMATCH")
require(manage_colab.scan_kernel_unknown_locked is provision_history_scan.scan_kernel_unknown_locked,
        "MANAGER_SCANNER_BINDING_MISMATCH")
origins=[]
for name,module in sorted(sys.modules.items()):
    filename=getattr(module,"__file__",None)
    if not filename: continue
    path=Path(filename)
    if path.parent!=ROOT: continue
    require(path.name in control["files"],"IMPORTED_CODE_NOT_IN_MANIFEST")
    actual=sha(d._read_file(path))
    require(actual==control["files"][path.name],"IMPORTED_SOURCE_MISMATCH")
    origins.append({"module":name,"source":path.name,"sha256":actual})
d._verify_release(control)
require(sha(d._read_file(REGISTRY,private=True,limit=65536))==p["old_registry_sha256"],"ACTIVE_ROUTING_CHANGED_AFTER_IMPORT")
print(json.dumps({"schema":"hepta.colab.history-capacity.sdk-import.result.v1",
    "status":"accepted","python_executable":sys.executable,"python_version":sys.version,
    "control_sha256":control["sha256"],"source_count":len(control["files"]),
    "normal_release_validation_before_after":True,"manager_scanner_binding_exact":True,
    "active_registry_changed":False,"provider_calls":0,"account_records_read":0,
    "account_records_written":0,"imported_origins":origins},
    sort_keys=True,separators=(",",":")),flush=True)
