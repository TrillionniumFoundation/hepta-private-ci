"""Freeze and compile the new clock-memory kernel; no numerical invocation."""
import argparse
import hashlib
import importlib
import inspect
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import types

PIN = "4959d90065628ef211531e7272e74d4f980d11b3"
SOURCE_SHA = "c23d938dd58d0a33615dd317c2042b2ed72d772a96d92dcec83016ede300172f"
MANIFEST_SHA = "60a0f135de5ad109f8b58f4c6c3d01fc63a7f696d1daf4d41efb0d131314baee"
INSTALLATION = dict(backend_sha256="5446ab62b956d27670654321afffeedb9d973990ec44dc1453ab16be7b40728c",
    catalog_sha256="e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9",
    worker_sha256="a3745b9c1d5814fe0b4511d46a3390560c9a42a7e7fb98d1fcdd8d510240a7cc")
FUNCTION = "clock_memory_ingest"
ALLOWED = frozenset(("hia_describe","hia_read","hia_artifact","hia_context",
    "hia_candidate","hia_verify","hia_emit"))
ADMISSION_NAMES = ("s2-c1-step00","s33-c8-step35","reject-entry-weight-two")

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def identity(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_bytes(path, data):
    """Durable non-overwrite publication; cleanup never masks a primary error."""
    path = Path(path)
    if type(data) is not bytes:
        raise TypeError("immutable bytes required")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="."+path.name+".pending-", dir=path.parent)
    primary = None
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        syncdir(path.parent)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.unlink(temporary)
            syncdir(path.parent)
        except BaseException as cleanup:
            if primary is None:
                raise
            primary.add_note("clock adapter cleanup also failed: "+repr(cleanup))


def save(path, value):
    write_bytes(path, canonical(value)+b"\n")


def pin(hepta):
    actual = subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(hepta), "status",
        "--porcelain", "--untracked-files=no"], text=True)
    if actual != PIN or dirty:
        raise ValueError("exact unchanged Hepta pin required")



def load_selected_modules(hepta):
    """Preserve the owning tools.hcsn namespace; use an isolated pinned client package."""
    hepta = Path(hepta).resolve(strict=True)
    pin(hepta)
    for name, module in tuple(sys.modules.items()):
        if name == "hepta" or name.startswith("hepta."):
            filename = getattr(module, "__file__", None)
            if filename and not Path(filename).resolve().is_relative_to(hepta/"hepta"):
                raise ValueError("another Hepta checkout is already loaded")
    sys.path.insert(0, str(hepta))
    service = importlib.import_module("hepta.hia_agent_service")
    if Path(inspect.getfile(service)).resolve() != hepta/"hepta/hia_agent_service.py":
        raise ValueError("selected HIA service path differs")
    alias = "_hcsn_clock_hia_tools_"+hashlib.sha256(str(hepta).encode()).hexdigest()[:16]
    if alias not in sys.modules:
        package = types.ModuleType(alias)
        package.__package__ = alias
        package.__path__ = [str(hepta/"tools")]
        sys.modules[alias] = package
    elif sys.modules[alias].__path__ != [str(hepta/"tools")]:
        raise ValueError("isolated client namespace differs")
    client = importlib.import_module(alias+".hia_agent_native_qualification")
    selected = Path(inspect.getfile(client)).resolve()
    if selected != hepta/"tools/hia_agent_native_qualification.py":
        raise ValueError("selected HIA client path differs")
    if identity(selected.read_bytes())["sha256"] != "6c3cc066fec04a9a70963c0c974c14a81af73a5dc3a21ae295cfd9dbaab05dbd":
        raise ValueError("selected pinned client source differs")
    return service, client



def read(path):
    return json.loads(Path(path).read_bytes())


def frozen_inputs(prepared):
    manifest_bytes = (prepared/"MANIFEST.json").read_bytes()
    if identity(manifest_bytes)["sha256"] != MANIFEST_SHA:
        raise ValueError("original prepared manifest differs")
    declared = read(prepared/"FILES.json")
    actual = set()
    for path in prepared.rglob("*"):
        if path.is_symlink():
            raise ValueError("symlink in prepared bytes")
        if path.is_file():
            actual.add(str(path.relative_to(prepared)))
    if actual != set(declared)|{"FILES.json"}:
        raise ValueError("prepared file set differs")
    for name, expected in declared.items():
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts or identity((prepared/rel).read_bytes()) != expected:
            raise ValueError("prepared member differs: "+name)
    manifest = json.loads(manifest_bytes)
    if (manifest["prepared_calls"],manifest["positive_calls"],manifest["rejected_calls"]) != (153,91,62):
        raise ValueError("fixed input counts differ")
    if [row["number"] for row in manifest["calls"]] != list(range(1,154)):
        raise ValueError("fixed sequence differs")
    cases, selected = [], []
    by_name = {row["name"]:row for row in manifest["calls"]}
    if len(by_name) != 153:
        raise ValueError("duplicate prepared name")
    for name in ADMISSION_NAMES:
        row = by_name[name]
        values = []
        for role in ("config","input","before"):
            item = row["files"][role]
            payload = (prepared/item["path"]).read_bytes()
            if identity(payload) != {k:item[k] for k in ("bytes","sha256")}:
                raise ValueError("admission bytes differ")
            values.append(payload)
        cases.append(dict(function=FUNCTION,arguments=[dict(bytes_hex=x.hex()) for x in values],
            expected=dict(status="returned",values=[row["status"]])))
        selected.append(row)
    return declared,manifest,cases,selected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepared",type=Path,required=True)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--hepta",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    prepared,hepta = args.prepared.resolve(strict=True),args.hepta.resolve(strict=True)
    source = args.source.read_bytes()
    if identity(source)["sha256"] != SOURCE_SHA:
        raise ValueError("frozen HIA source differs")
    declared,manifest,cases,selected = frozen_inputs(prepared)
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    syncdir(out.parent)
    source_snapshot = out/"source_snapshot"
    source_snapshot.mkdir()
    write_bytes(source_snapshot/"compile_source.py",Path(__file__).read_bytes())
    write_bytes(source_snapshot/"clock_memory.hepta",source)
    save(out/"SELECTED_ADMISSION.json",selected)
    workload = dict(schema="hepta.hia.agent.workload.v2",
        foreign_buffer_exports=[dict(function=FUNCTION,max_buffer_bytes=8192)],
        cases=cases,warmup_iterations=0,repetitions=1)
    if len(canonical(workload)) > 65536:
        raise ValueError("small compile workload exceeded direct-artifact budget")
    save(out/"WORKLOAD.json",workload)
    intent = dict(schema="hepta.clock-memory-compile-preflight.v1",
        source=identity(source),compiler_source=identity(Path(__file__).read_bytes()),
        original_manifest_sha256=MANIFEST_SHA,prepared_members=len(declared),
        original_hia_pin=PIN,installation=INSTALLATION,admission_names=list(ADMISSION_NAMES),
        planned_numerical_native_calls=0,forbidden_methods=["hia_evaluate","hia_adopt","owned invoke"],
        python=platform.python_version(),machine=platform.machine(),started_unix_ns=time.time_ns())
    save(out/"INTENT.json",intent)
    methods = []
    service = journal = None
    started = time.monotonic_ns()
    try:
        pin(hepta)
        service_module,client_module = load_selected_modules(hepta)
        service = service_module.HIAAgentService(out/"state",artifact_roots=(str(out),))
        if service.identities != INSTALLATION:
            raise ValueError("HIA installation differs")
        journal = (out/"TOOL_CALLS.jsonl").open("xb")
        def observe(value):
            journal.write(canonical(value)+b"\n");journal.flush();os.fsync(journal.fileno())
        def guarded(method,arguments):
            if method not in ALLOWED:
                raise RuntimeError("numerical or undeclared method forbidden in compile preflight")
            methods.append(method)
            return service.call(method,arguments)
        client = client_module.ToolClient(guarded,validate=True,journal=observe)
        session = client_module.Session(client,prefix="clock-memory-compile01")
        session.freeze(workload,budget=dict(max_candidates=1,max_total_wall_ms=600000,max_native_wall_ms=5000))
        candidate = session.import_program(source.decode(),format="hia-asm.v1")
        save(out/"PARSED.json",candidate)
        checked = session.verify(candidate);save(out/"VERIFIED.json",checked)
        if not checked["checks"] or any(x["status"]!="proved" for x in checked["checks"]):
            raise RuntimeError("core verification not proved")
        emitted = session.emit(candidate,receipts=[checked["verification_receipt"]])
        save(out/"EMITTED.json",emitted)
        encoding = session.encoding(candidate,emitted);save(out/"ENCODING.json",encoding)
        if not encoding["checks"] or any(x["status"]!="proved" for x in encoding["checks"]):
            raise RuntimeError("encoding verification not proved")
        image = session.read(emitted["native_artifact"])
        write_bytes(out/"clock_memory.so",image)
        pin(hepta)
        frozen_inputs(prepared)
        result = dict(status="compiled-and-verified-no-numerical-execution",
            source=identity(source),image=identity(image),installation=service.identities,
            original_manifest_sha256=MANIFEST_SHA,compiler_source=intent["compiler_source"],
            workload=identity((out/"WORKLOAD.json").read_bytes()),admission_names=list(ADMISSION_NAMES),
            methods=methods,python=platform.python_version(),machine=platform.machine(),
            elapsed_ns=time.monotonic_ns()-started,native_calls=0,model_ingest_calls=0,
            natural_task_calls=0,production_model_adopted=False)
        service.close();service=None
        journal.close();journal=None
        save(out/"RESULT.json",result)
        print(json.dumps(result,sort_keys=True),flush=True)
    except BaseException as error:
        try:save(out/"FAILURE.json",dict(type=type(error).__name__,error=str(error),methods=methods,
            native_calls=0,model_ingest_calls=0,scope="compile only; no retry or numerical result inferred"))
        except BaseException as secondary:error.add_note("failure save also failed: "+repr(secondary))
        raise
    finally:
        error = sys.exception()
        for target in (service,journal):
            if target is not None:
                try:target.close()
                except BaseException as cleanup:
                    if error is None:raise
                    error.add_note("compile cleanup also failed: "+repr(cleanup))


if __name__=="__main__":
    main()
