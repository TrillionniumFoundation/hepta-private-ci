"""New bounded clock-memory owned adapter; independent finite qualification."""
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
import types

PIN = "4959d90065628ef211531e7272e74d4f980d11b3"
SOURCE_SHA = "c23d938dd58d0a33615dd317c2042b2ed72d772a96d92dcec83016ede300172f"
IMAGE = dict(bytes=42528, sha256="4859105242df067530b76122f91644ab6f4c01ed70fcee51dbfbfe202d69b1e3")
INSTALLATION = dict(
    backend_sha256="5446ab62b956d27670654321afffeedb9d973990ec44dc1453ab16be7b40728c",
    catalog_sha256="e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9",
    worker_sha256="a3745b9c1d5814fe0b4511d46a3390560c9a42a7e7fb98d1fcdd8d510240a7cc")
ALLOWED = frozenset(("hia_describe", "hia_read", "hia_artifact", "hia_context",
    "hia_candidate", "hia_verify", "hia_emit", "hia_evaluate", "hia_adopt"))
FUNCTION = "clock_memory_ingest"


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


def validate_closed(result):
    if (type(result) is not dict or result.get("closed") is not True or result.get("state") != "closed"
            or type(result.get("active")) is not list or result["active"]
            or type(result.get("blocked")) is not list or result["blocked"]
            or type(result.get("released")) is not list or result["released"] != ["kernel"]):
        raise RuntimeError("owned native lease did not close completely")

def validate_lease_receipt(receipt, acquired):
    if (type(receipt) is not dict or type(acquired) is not dict
            or receipt.get("artifact") != acquired.get("artifact")
            or type(receipt.get("generation")) is not str
            or receipt["generation"] != acquired.get("generation")):
        raise ValueError("owned receipt differs from the acquired artifact or generation")


def validate_receipt(receipt, payloads, config, query, before):
    """Validate all three actual returned buffers; normal rejects are atomic."""
    if type(receipt) is not dict or receipt.get("artifact", {}).get("sha256") != IMAGE["sha256"]:
        raise ValueError("owned receipt image differs")
    if receipt.get("status") != "returned" or receipt.get("termination_confirmed") is not True:
        raise ValueError("native termination is not confirmed")
    values = receipt.get("values")
    if type(values) is not list or len(values) != 1 or type(values[0]) is not int:
        raise ValueError("single exact integer status required")
    code = values[0]
    if code not in (0, 10, 13):
        raise ValueError("status outside the clock-memory ABI")
    buffers = receipt.get("buffers")
    if type(buffers) is not list or len(buffers) != 3 or type(payloads) is not list or len(payloads) != 3:
        raise ValueError("three native buffers required")
    for i, (item, data, kind) in enumerate(zip(buffers, payloads, ("readbuf", "readbuf", "mutbuf"))):
        if (type(data) is not bytes or type(item) is not dict or type(item.get("argument")) is not int
                or item["argument"] != i or item.get("kind") != kind
                or type(item.get("byte_length")) is not int or item["byte_length"] != len(data)
                or item.get("sha256") != identity(data)["sha256"]
                or item.get("artifact", {}).get("sha256") != identity(data)["sha256"]):
            raise ValueError("native buffer identity or role differs")
    if payloads[0] != config or payloads[1] != query or len(payloads[2]) != len(before):
        raise ValueError("readonly bytes or mutable extent changed")
    after = payloads[2]
    if code in (10, 13) and after != before:
        raise ValueError("normal rejection changed state")
    return code, after


def admission_summary(directory):
    measurement = json.loads((Path(directory)/"measurements.json").read_bytes())
    runs = []
    for role in ("baseline", "candidate"):
        run = measurement["native_runs"][role]["normal"]
        report = run["report"]
        if (run.get("started") is not True or run.get("termination_confirmed") is not True
                or type(run.get("returncode")) is not int or run["returncode"] != 0
                or report.get("complete") is not True or report.get("artifact_sha256") != IMAGE["sha256"]):
            raise RuntimeError("admission native run did not complete")
        expected = dict(completed_cases=3, planned_cases=3, warmup=0, repetitions=1, measured_calls=3)
        if any(type(report.get(k)) is not int or report[k] != v for k, v in expected.items()):
            raise RuntimeError("admission call budget differs")
        runs.append(dict(role=role, measured_calls=3, native_ns=report["total_native_ns"],
            wall_ns=run["wall_ns"]))
    return dict(measured_calls=6, runs=runs, measurements=identity((Path(directory)/"measurements.json").read_bytes()))


class NativeClockMemory:
    """One isolated build and owner; exactly one attempt for each declared key."""

    def __init__(self, hepta, workdir, source, cases, protocol_sha256):
        self.hepta = Path(hepta).resolve(strict=True)
        self.workdir = Path(workdir).resolve()
        self.workdir.mkdir(parents=True, exist_ok=False)
        syncdir(self.workdir.parent)
        self.service = self.owner = self.journal = None
        self.sequence = 0
        self.fenced = False
        self.methods = []
        self.protocol_sha256 = protocol_sha256
        primary = None
        save(self.workdir/"BUILD_INTENT.json", dict(source=identity(source), image=IMAGE,
            protocol_sha256=protocol_sha256, planned_admission_calls=6, max_build_attempts=1,
            production_model_adopted=False))
        try:
            pin(self.hepta)
            if identity(source)["sha256"] != SOURCE_SHA or len(cases) != 3:
                raise ValueError("frozen source or admission case count differs")
            if any(name == "hepta" or name.startswith("hepta.") for name in sys.modules):
                raise RuntimeError("fresh process without preloaded Hepta required")
            service_module, client_module = load_selected_modules(self.hepta)
            self.service = service_module.HIAAgentService(self.workdir/"state",
                artifact_roots=(str(self.workdir),))
            if self.service.identities != INSTALLATION:
                raise ValueError("installed HIA identity differs from compiler preflight")
            self.journal = (self.workdir/"TOOL_CALLS.jsonl").open("xb")

            def observe(value):
                self.journal.write(canonical(value)+b"\n")
                self.journal.flush()
                os.fsync(self.journal.fileno())

            def guarded(method, arguments):
                if method not in ALLOWED:
                    raise RuntimeError("undeclared service method")
                self.methods.append(method)
                if self.methods.count("hia_evaluate") > 1 or self.methods.count("hia_adopt") > 1:
                    raise RuntimeError("single admission/adoption budget exceeded")
                return self.service.call(method, arguments)

            workdir = self.workdir

            class FileSession(client_module.Session):
                def artifact(self, content):
                    text = content if isinstance(content, str) else client_module.json_bytes(content).decode()
                    data = text.encode()
                    if len(data) <= 65536:
                        return super().artifact(content)
                    if len(data) > 8388608:
                        raise ValueError("path artifact byte budget exceeded")
                    path = workdir/"imports"/(identity(data)["sha256"]+".utf8")
                    write_bytes(path, data)
                    return self.client.result("hia_artifact", self.arguments(context=False,
                        artifact_profile=self.profiles["artifact"], source=dict(kind="path",
                        path=str(path.resolve(strict=True)), expected_sha256=identity(data)["sha256"],
                        max_bytes=len(data))))["artifact"]

            self.client = client_module.ToolClient(guarded, validate=True, journal=observe)
            session = FileSession(self.client, prefix="clock-memory-native01")
            workload = dict(schema="hepta.hia.agent.workload.v2", foreign_buffer_exports=[
                dict(function=FUNCTION, max_buffer_bytes=8192)],
                cases=cases, warmup_iterations=0, repetitions=1)
            save(self.workdir/"ADMISSION_WORKLOAD.json", workload)
            session.freeze(workload, budget=dict(max_candidates=1,
                max_total_wall_ms=600000, max_native_wall_ms=5000))
            candidate = session.import_program(source.decode(), format="hia-asm.v1")
            save(self.workdir/"PARSED.json", candidate)
            checked = session.verify(candidate)
            save(self.workdir/"VERIFIED.json", checked)
            if not checked["checks"] or any(x["status"] != "proved" for x in checked["checks"]):
                raise RuntimeError("core admission not proved")
            build = session.emit(candidate, receipts=[checked["verification_receipt"]])
            save(self.workdir/"EMITTED.json", build)
            encoding = session.encoding(candidate, build)
            save(self.workdir/"ENCODING.json", encoding)
            if not encoding["checks"] or any(x["status"] != "proved" for x in encoding["checks"]):
                raise RuntimeError("encoding check not proved")
            image = session.read(build["native_artifact"])
            write_bytes(self.workdir/"clock_memory.so", image)
            if identity(image) != IMAGE:
                raise RuntimeError("actual image differs from frozen compiler artifact")
            receipts = [checked["verification_receipt"], encoding["verification_receipt"]]
            evaluation = session.evaluate(build, build, receipts=receipts)
            save(self.workdir/"EVALUATION.json", evaluation)
            for name in ("evaluation_receipt", "measurements", "full_cost_ledger"):
                write_bytes(self.workdir/(name+".json"), session.read(evaluation[name]))
            if (evaluation.get("outcome") != "unchanged" or evaluation.get("termination_confirmed") is not True
                    or evaluation.get("planned_workload_complete") is not True):
                raise RuntimeError("fixed build admission did not complete")
            admission = admission_summary(self.workdir)
            slot = "clock-memory/isolated-qualification01"
            adoption = self.client.result("hia_adopt", session.arguments(target_slot=slot,
                expected_current=dict(generation="0", epoch="0"), candidate_artifact=build["native_artifact"],
                evaluation_receipt=evaluation["evaluation_receipt"], verification_receipts=receipts))
            save(self.workdir/"KERNEL_SLOT_ADOPTION.json", adoption)
            self.owner = self.service.owned_slot_leases(slot+"-owner", dict(source=identity(source),
                image=IMAGE, protocol_sha256=protocol_sha256, adoption=adoption["current"]))
            acquired = self.owner.acquire("kernel", slot, expected_generation=adoption["current"]["generation"],
                expected_artifact=adoption["active_artifact"])
            save(self.workdir/"ACQUIRED.json", acquired)
            self.acquired = acquired
            pin(self.hepta)
            self.receipt = dict(schema="hepta.clock-memory-native-build.v1",
                source=identity(source), image=IMAGE, installation=self.service.identities,
                evaluation=evaluation, admission=admission, build=build, encoding=encoding,
                python=platform.python_version(), protocol_sha256=protocol_sha256,
                production_model_adopted=False, model_training_calls=0)
            save(self.workdir/"BUILD_DONE.json", self.receipt)
        except BaseException as error:
            primary = error
            self.fenced = True
            try:
                save(self.workdir/"BUILD_FAILURE.json", dict(type=type(error).__name__, error=str(error),
                    methods=self.methods, outcome="inspect retained receipts; do not replay unknown calls"))
            except BaseException as secondary:
                error.add_note("build failure save also failed: "+repr(secondary))
            try:
                self.close()
            except BaseException as cleanup:
                error.add_note("build cleanup also failed: "+repr(cleanup))
            raise

    def invoke(self, config, query, before, request_key):
        if self.fenced or self.sequence >= 153:
            raise RuntimeError("adapter fenced or the 153-call owned budget is exhausted")
        if any(type(x) is not bytes for x in (config, query, before)):
            raise TypeError("three immutable byte payloads required")
        if type(request_key) is not str or request_key != "clock-memory-native01/"+str(self.sequence+1):
            raise ValueError("exact next frozen request key required")
        self.sequence += 1
        directory = self.workdir/"calls"/format(self.sequence, "04d")
        try:
            directory.mkdir(parents=True, exist_ok=False)
            syncdir(directory.parent)
            for name, data in (("config", config), ("query", query), ("before", before)):
                write_bytes(directory/(name+".bin"), data)
            intent = dict(sequence=self.sequence, request_key=request_key,
                protocol_sha256=self.protocol_sha256, image=IMAGE,
                config=identity(config), query=identity(query), before=identity(before))
            save(directory/"INTENT.json", intent)
            receipt = self.owner.invoke("kernel", request_key, FUNCTION, [
                dict(bytes_hex=config.hex()), dict(bytes_hex=query.hex()), dict(bytes_hex=before.hex())])
            save(directory/"RECEIPT.json", receipt)
            validate_lease_receipt(receipt, self.acquired)
            buffers = receipt.get("buffers")
            if type(buffers) is not list or len(buffers) != 3:
                raise RuntimeError("actual response does not identify three buffers")
            payloads = []
            for i, item in enumerate(buffers):
                data = self.service.store.get(item["artifact"])[0]
                if type(data) is not bytes:
                    raise RuntimeError("artifact store did not return bytes")
                write_bytes(directory/("returned_"+str(i)+".bin"), data)
                payloads.append(data)
            code, after = validate_receipt(receipt, payloads, config, query, before)
            done = dict(sequence=self.sequence, request_key=request_key,
                protocol_sha256=self.protocol_sha256, status=code, after=identity(after),
                intent=identity((directory/"INTENT.json").read_bytes()),
                receipt=identity((directory/"RECEIPT.json").read_bytes()))
            save(directory/"DONE.json", done)
            return code, after, receipt
        except BaseException as error:
            self.fenced = True
            try:
                save(directory/"EXCEPTION.json", dict(type=type(error).__name__, error=str(error),
                    request_key=request_key, recovery="inspect original evidence; no automatic replay"))
            except BaseException as secondary:
                error.add_note("invocation failure save also failed: "+repr(secondary))
            raise

    def close(self):
        # Closing permanently fences new requests before any intent can be written.
        self.fenced = True
        primary = None
        if self.owner is not None:
            owner, self.owner = self.owner, None
            try:
                result = owner.close()
                save(self.workdir/"OWNER_CLOSED.json", result)
                validate_closed(result)
            except BaseException as error:
                primary = error
        for name in ("service", "journal"):
            target = getattr(self, name)
            if target is not None:
                setattr(self, name, None)
                try:
                    target.close()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        primary.add_note("additional adapter close failure: "+repr(error))
        if primary is not None:
            raise primary

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        try:
            self.close()
        except BaseException as cleanup:
            if error is None:
                raise
            error.add_note("adapter close also failed: "+repr(cleanup))

