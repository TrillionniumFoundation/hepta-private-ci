"""New bulk-image profile with one owned invocation; the original adapter is unchanged."""
import hashlib
import importlib
import inspect
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import types
from ..integer_mass_bellman_native_20261231 import layout as L
from . import admission as admission_checks

PIN = "4959d90065628ef211531e7272e74d4f980d11b3"
SOURCE_SHA = "9ab814164f9dd60b3ca60fd955a2dc97bde4657e8e28ec5547118bfac68e9444"
IMAGE = dict(bytes=150008, sha256="e3848ba6d5064a141ab3fbdfd90136dddf9dbc464695c168ae8cbf30bd2959f2")
INSTALLATION = dict(
    backend_sha256="5446ab62b956d27670654321afffeedb9d973990ec44dc1453ab16be7b40728c",
    catalog_sha256="e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9",
    worker_sha256="a3745b9c1d5814fe0b4511d46a3390560c9a42a7e7fb98d1fcdd8d510240a7cc")
ALLOWED = frozenset(("hia_describe", "hia_read", "hia_artifact", "hia_context",
    "hia_candidate", "hia_verify", "hia_emit", "hia_evaluate", "hia_adopt"))
FUNCTION = "integer_mass_bellman"
PROFILE = "hepta.integer-mass-bellman-bulk-frame.v1"
REQUEST_PREFIX = "integer-bellman-bulk-frame01"
SOURCE_FILE = (Path(__file__).resolve().parents[1]
               / "integer_mass_bellman_bulk_20261231/integer_mass_bellman_bulk_v1.hepta")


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
            primary.add_note("integer adapter cleanup also failed: "+repr(cleanup))


def save(path, value):
    write_bytes(path, canonical(value)+b"\n")


PIN_READ_LIMIT = 16384
PIN_TIMEOUT_SECONDS = 10
PIN_REAP_SECONDS = 2


def _bounded_git(hepta, arguments):
    """Bound each read-only git child; keep it in the original supervisor group."""
    def child_limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (PIN_READ_LIMIT,) * 2)

    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(["git", "-c", "core.fsmonitor=false", "-C", str(hepta),
            *arguments], stdout=stdout, stderr=stderr, preexec_fn=child_limit)
        try:
            code = process.wait(timeout=PIN_TIMEOUT_SECONDS)
        except BaseException as error:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            except BaseException as cleanup:
                error.add_note("git child kill also failed: " + repr(cleanup))
            try:
                process.wait(timeout=PIN_REAP_SECONDS)
            except BaseException as cleanup:
                error.add_note("git child reap unresolved: " + repr(cleanup))
            raise
        stdout.seek(0)
        stderr.seek(0)
        output, errors = stdout.read(PIN_READ_LIMIT + 1), stderr.read(PIN_READ_LIMIT + 1)
    if code != 0 or len(output) > PIN_READ_LIMIT or len(errors) > PIN_READ_LIMIT:
        raise RuntimeError("bounded git source check failed: code=" + str(code))
    if errors:
        raise RuntimeError("bounded git source check wrote stderr")
    return output.decode("utf-8")


def pin(hepta):
    actual = _bounded_git(hepta, ["rev-parse", "HEAD"]).strip()
    dirty = _bounded_git(hepta, ["status", "--porcelain", "--untracked-files=no"])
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
    alias = "_hcsn_integer_hia_tools_"+hashlib.sha256(str(hepta).encode()).hexdigest()[:16]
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

def validate_receipt(receipt, payloads, config, query, before):
    """Validate retained actual response. Status 15 is not failure-atomic."""
    if type(receipt) is not dict or receipt.get("artifact", {}).get("sha256") != IMAGE["sha256"]:
        raise ValueError("owned receipt image differs")
    if receipt.get("status") != "returned" or receipt.get("termination_confirmed") is not True:
        raise ValueError("native termination is not confirmed")
    values = receipt.get("values")
    if type(values) is not list or len(values) != 1 or type(values[0]) is not int:
        raise ValueError("single exact integer status required")
    code = values[0]
    if code not in (0, 10, 11, 15):
        raise ValueError("status outside the integer ABI")
    buffers = receipt.get("buffers")
    if type(buffers) is not list or len(buffers) != 3 or len(payloads) != 3:
        raise ValueError("three native buffers required")
    for i, (item, data, kind) in enumerate(zip(buffers, payloads, ("readbuf", "readbuf", "mutbuf"))):
        if (type(item) is not dict or type(item.get("argument")) is not int or item["argument"] != i
                or item.get("kind") != kind or type(item.get("byte_length")) is not int
                or item["byte_length"] != len(data) or item.get("sha256") != identity(data)["sha256"]
                or item.get("artifact", {}).get("sha256") != identity(data)["sha256"]):
            raise ValueError("native buffer identity or role differs")
    if payloads[0] != config or payloads[1] != query or len(payloads[2]) != len(before):
        raise ValueError("readonly bytes or mutable extent changed")
    after = payloads[2]
    if code in (10, 11):
        if after != before:
            raise ValueError("admission rejection changed the output")
    elif code == 15:
        if len(after) != L.OUTPUT_BYTES or int.from_bytes(after[L.OUT_COMMIT:L.OUT_COMMIT+4], "little") != 0:
            raise ValueError("overflow return committed output")
    elif (len(after) != L.OUTPUT_BYTES
            or int.from_bytes(after[L.OUT_COMMIT:L.OUT_COMMIT+4], "little") != 1
            or int.from_bytes(after[L.OUT_OVERFLOW:L.OUT_OVERFLOW+4], "little") != 0):
        raise ValueError("successful output lacks complete commit")
    return code, after


def admission_summary(directory):
    measurement = json.loads((Path(directory)/"measurements.json").read_bytes())
    runs = []
    for role in ("baseline", "candidate"):
        run = measurement["native_runs"][role]["normal"]
        report = run["report"]
        if (run.get("started") is not True or run.get("termination_confirmed") is not True
                or type(run.get("returncode")) is not int or run["returncode"] != 0
                or report.get("complete") is not True):
            raise RuntimeError("admission native run did not complete")
        expected = dict(completed_cases=3, planned_cases=3, warmup=0, repetitions=1, measured_calls=3)
        if any(type(report.get(k)) is not int or report[k] != v for k, v in expected.items()):
            raise RuntimeError("admission call budget differs")
        runs.append(dict(role=role, measured_calls=3, native_ns=report["total_native_ns"],
            wall_ns=run["wall_ns"]))
    return dict(measured_calls=6, runs=runs, measurements=identity((Path(directory)/"measurements.json").read_bytes()))


class NativeIntegerBellmanBulkV1:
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
        self.acquired = None
        self.owner_binding = None
        self.owner_name = None
        self.close_plan = {}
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
            session = FileSession(self.client, prefix=REQUEST_PREFIX)
            workload = dict(schema="hepta.hia.agent.workload.v2", foreign_buffer_exports=[
                dict(function=FUNCTION, max_buffer_bytes=262144)],
                cases=cases, warmup_iterations=0, repetitions=1)
            save(self.workdir/"ADMISSION_WORKLOAD.json", workload)
            frozen = session.freeze(workload, budget=dict(max_candidates=1,
                max_total_wall_ms=600000, max_native_wall_ms=5000))
            save(self.workdir/"CONTEXT.json", frozen)
            context_bytes = session.read(frozen["manifest"])
            write_bytes(self.workdir/"CONTEXT_MANIFEST.json", context_bytes)
            context_document = json.loads(context_bytes)
            if context_document["workload"]["sha256"] != identity(client_module.json_bytes(workload))["sha256"]:
                raise RuntimeError("canonical admission workload differs from original context")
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
            write_bytes(self.workdir/"integer_mass_bellman_bulk_v1.so", image)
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
            strict_admission = admission_checks.validate_evaluation(
                evaluation,
                json.loads((self.workdir/"evaluation_receipt.json").read_bytes()),
                json.loads((self.workdir/"measurements.json").read_bytes()),
                json.loads((self.workdir/"full_cost_ledger.json").read_bytes()),
                session.context, context_document["workload"], candidate, build,
                receipts, workload, INSTALLATION, IMAGE)
            save(self.workdir/"STRICT_ADMISSION.json", strict_admission)
            admission = admission_summary(self.workdir)
            admission["strict_reference_and_snapshot_checks"] = strict_admission
            slot = "integer-mass-bellman-bulk-v1/isolated-frame01"
            adoption = self.client.result("hia_adopt", session.arguments(target_slot=slot,
                expected_current=dict(generation="0", epoch="0"), candidate_artifact=build["native_artifact"],
                evaluation_receipt=evaluation["evaluation_receipt"], verification_receipts=receipts))
            save(self.workdir/"KERNEL_SLOT_ADOPTION.json", adoption)
            self.owner_name = slot+"-owner"
            self.owner_binding = dict(source=identity(source), image=IMAGE,
                protocol_sha256=protocol_sha256, adoption=adoption["current"], profile=PROFILE)
            self.close_plan = {"kernel": dict(target_slot=slot,
                expected_generation=adoption["current"]["generation"],
                expected_artifact=adoption["active_artifact"])}
            save(self.workdir/"OWNER_BINDING.json", dict(owner=self.owner_name,
                binding=self.owner_binding, close_plan=self.close_plan))
            self.owner = self.service.owned_slot_leases(self.owner_name, self.owner_binding)
            acquired = self.owner.acquire("kernel", slot, expected_generation=adoption["current"]["generation"],
                expected_artifact=adoption["active_artifact"])
            self.acquired = acquired
            save(self.workdir/"ACQUIRED.json", acquired)
            pin(self.hepta)
            self.receipt = dict(schema="hepta.integer-mass-bellman-bulk-native-build.v1",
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
        if self.fenced or self.sequence >= 1:
            raise RuntimeError("adapter fenced or the one-call owned budget is exhausted")
        if any(type(x) is not bytes for x in (config, query, before)):
            raise TypeError("three immutable byte payloads required")
        if type(request_key) is not str or request_key != REQUEST_PREFIX+"/"+str(self.sequence+1):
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
            if (self.acquired is None or receipt.get("generation") != self.acquired["generation"]
                    or receipt.get("artifact") != self.acquired["artifact"]):
                raise RuntimeError("owned receipt differs from the original acquired generation/artifact")
            buffers = receipt.get("buffers")
            if type(buffers) is not list or len(buffers) != 3:
                raise RuntimeError("actual response does not identify three buffers")
            payloads = []
            for i, item in enumerate(buffers):
                data, metadata = self.service.store.get(item["artifact"], kind="invocation-buffer")
                save(directory/("returned_"+str(i)+"_METADATA.json"), metadata)
                expected = dict(lease=self.acquired["id"], generation=self.acquired["generation"],
                    artifact=self.acquired["artifact"], function=FUNCTION,
                    argument=i, termination_confirmed=True)
                if (type(metadata) is not dict
                        or any(metadata.get(key) != value for key, value in expected.items())):
                    raise RuntimeError("retained buffer metadata differs from the original invocation")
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
            if code == 15:
                self.fenced = True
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
        primary = None
        if self.owner is not None:
            owner, self.owner = self.owner, None
            try:
                result = owner.close(expected_acquisitions=self.close_plan)
                save(self.workdir/"OWNER_CLOSED.json", result)
                validate_closed(result)
                observation = type(owner).observe(self.service, self.owner_name, self.owner_binding)
                save(self.workdir/"OWNER_CLOSED_OBSERVATION.json", observation)
                if (observation.get("exists") is not True or observation.get("closed") is not True
                        or observation.get("state") != "closed" or observation.get("pending_invocations")):
                    raise RuntimeError("original owner observation does not confirm cleanup")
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

