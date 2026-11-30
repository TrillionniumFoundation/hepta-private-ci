"""Original owned adapter: exact-rank diagnosis without model code imports."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
CAP = 32 << 20


def read_pin(path, expected, size=None):
    if Path(path).is_symlink():
        raise ValueError("owned regular input")
    with Path(path).open("rb") as stream:
        raw = stream.read(CAP + 1)
    if len(raw) > CAP or hashlib.sha256(raw).hexdigest() != expected or (size is not None and len(raw) != size):
        raise ValueError("complete source/input identity")
    return raw


def write(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()+b"\n"
    if len(raw) > CAP:
        raise ValueError("bounded owned record")
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    descriptor = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def execute(config, origin, protocol_sha256):
    p = json.loads(read_pin(ROOT/"DRIVER_PROTOCOL.json", protocol_sha256))
    if p["status"] != "FROZEN_FOR_ONE_STUDY" or p["fits"] != [11, 23, 37, 53, 71]:
        raise ValueError("five-parent exact-rank study remains DRAFT")
    if type(config["job_index"]) is not int or config["job_index"] != 1 or config.get("previous") is not None:
        raise ValueError("one unique read-only diagnosis; no continuation")
    spec = p["research_dependencies"]["cell_authority"]
    path = ROOT.parent/spec["path"]; read_pin(path, spec["sha256"])
    if "cell_authority" in sys.modules:
        raise ValueError("fresh curated scientific process")
    imported = importlib.util.spec_from_file_location("cell_authority", path)
    authority = importlib.util.module_from_spec(imported)
    sys.modules["cell_authority"] = authority; imported.loader.exec_module(authority)
    authority.verify_origin(origin)
    out = Path(config["output"]); out.mkdir(mode=0o700, exist_ok=False)
    identity = [out.stat().st_dev, out.stat().st_ino]
    study = hashlib.sha256(b"hepta-fixed-b-cell-study-v1\0"+bytes.fromhex(protocol_sha256)).hexdigest()
    modules, results, work, sources = {}, {}, {}, {}
    completion, error, stage = "FAILED_OR_UNKNOWN", None, "SOURCE_AND_PROFILE"
    mode = lambda: None
    def budget():
        mode()
        if authority.process_cpu() > 120 or time.monotonic()-origin["monotonic"] > 150:
            raise TimeoutError("whole exact-rank diagnosis120CPU/150wall")
    def alarm(_signal, _frame):
        raise TimeoutError("original same-process150wall deadline")
    try:
        locations = authority.authenticate(ROOT, ROOT, p)
        modules = authority.import_verified(locations); budget()
        capsule, mode = authority.numeric_profile(modules, Path(config["data"])/"numeric/mxcsr.so", p["mxcsr_sha256"])
        sources["profile"] = modules["cell_profile"].verify(p["execution_profile"],
            Path(config["profile_receipt"]), capsule, authority.same_runtime)
        if resource.getrlimit(resource.RLIMIT_FSIZE) != (CAP, CAP) or sys.byteorder != "little":
            raise ValueError("original file/little-endian profile")
        resource.setrlimit(resource.RLIMIT_CPU, (125, 125))
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, max(.001, 150-(time.monotonic()-origin["monotonic"])))
        staging = config["staging_receipt"]
        raw = read_pin(staging["path"], staging["sha256"], staging["bytes"])
        record = json.loads(raw)
        if (record["origin"] != origin or record["work"]["member_writes"] != 178
                or record["work"]["object_reads"] != 6
                or record["work"]["member_bytes"] != p["transport"]["member_bytes"]
                or record["work"]["object_bytes"] != p["transport"]["total_bytes"]):
            raise ValueError("complete same-process178-member staging")
        with (out/"STAGING_RECEIPT.json").open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        modules["cell_io"].sync(out/"STAGING_RECEIPT.json")
        sources["staging_receipt"] = {k: staging[k] for k in ("bytes", "sha256")}
        sources["transport"] = authority.verify_input_objects(Path(config["objects"]), p["transport"])
        manifest = json.loads(read_pin(ROOT/"INPUT_MEMBERS.json", p["input_members_sha256"]))
        pins = {row["path"]: row for row in manifest["files"]}
        original_pin = pins["ORIGINAL_PROTOCOL.json"]
        if original_pin["sha256"] != p["original_protocol_sha256"]:
            raise ValueError("original protocol identity")
        original = json.loads(read_pin(Path(config["data"])/"ORIGINAL_PROTOCOL.json",
            original_pin["sha256"], original_pin["bytes"])); budget()
        for fit in p["fits"]:
            stage = "FIT_"+str(fit); pw = {}; work[str(fit)] = pw
            result = modules["rank_saved"].audit(original, fit, Path(config["data"])/"inputs",
                pins, modules["rank_witness"], pw, budget)
            private_pin = write(out/("FIT_"+str(fit)+".json"), result)
            results[str(fit)] = {k: result[k] for k in ("status", "scanned_rows",
                "modular_rank_lower_bound", "exact_dyadic_full_column_rank",
                "determinant_mod_prime", "original_hidden_sha256", "original_model_sha256")}
            results[str(fit)]["private_witness"] = private_pin
            work[str(fit)] = pw; budget()
        authority.authenticate(ROOT, ROOT, p)
        final, mode = authority.numeric_profile(modules, Path(config["data"])/"numeric/mxcsr.so", p["mxcsr_sha256"])
        if not authority.same_runtime(capsule, final):
            raise ValueError("same-process numerical capsule changed")
        budget(); completion = "NORMAL_COMPLETION"; stage = "ALL_FIVE_COMPLETED"
    except BaseException:
        error = traceback.format_exc()
    if [out.stat().st_dev, out.stat().st_ino] != identity:
        raise RuntimeError("owned output identity changed")
    ledger = dict(study_identity=study, job_index=1, parents=[],
        diagnostic_parents=[dict(fit=fit, status=results.get(str(fit), {}).get("status", "NOT_COMPLETED")) for fit in p["fits"]],
        no_child_phases=True, no_continuation=True)
    ledger_pin = write(out/"ATTEMPT_LEDGER.json", ledger)
    receipt = dict(schema="hepta-original-hidden-exact-rank-job-v1", study_identity=study,
        job_index=1, protocol_sha256=protocol_sha256, completion=completion, stage=stage,
        error=error, attempt_ledger_sha256=ledger_pin["sha256"], sources=sources, results=results, work=work,
        original_model_or_graph_code_imports=0, model_forwards=0, head_forwards=0,
        graph_builds=0, bellman_DPs=0, gradients=0, parameter_writes=0, new_worlds=0,
        production_promotions=0, scientific_scope=p["scientific_scope"],
        cost_before_packaging=dict(cpu=authority.process_cpu(), wall=time.monotonic()-origin["monotonic"]))
    receipt_pin = write(out/"JOB_RECEIPT.json", receipt)
    if "cell_archive" not in modules:
        raise RuntimeError("no authenticated packaging module after source failure")
    envelope = dict(output=str(out), output_identity=identity, completion=completion,
        receipt=receipt_pin, ledger=ledger_pin, study_identity=study, job_index=1)
    delivered = modules["cell_archive"].package(envelope, Path(config["artifacts"]), origin, authority.process_cpu)
    budget()
    delivered["diagnosis_budget"] = dict(cpu_seconds=120, wall_seconds=150,
        qualification_requires_original_owned_final_cost_within_these_bounds=True)
    return delivered
