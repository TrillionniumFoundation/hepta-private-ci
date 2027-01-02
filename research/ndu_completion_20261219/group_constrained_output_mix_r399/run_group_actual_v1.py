"""One constrained output portfolio fit on frozen validation, then fixed test evaluation."""
from fractions import Fraction as F
from pathlib import Path
from io import BytesIO
import hashlib
import json
import os
import resource
import signal
import time
import traceback
import zipfile
from group_output_mixture import maximize_group_mixture, point, prepare

MIB = 1 << 20
BETA = F(3602879701896397, 1 << 55)
C = F.from_float(1.02)
ELL = F.from_float(.005)
GROUPS = ("image", "speech")
VECTORS = ("old_real", "new_real", "diversity")


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def exact(value):
    if type(value) is F:
        return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))
    raise TypeError(type(value).__name__)


def raw_json(value):
    return json.dumps(value, default=exact, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate key")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def fraction(value):
    if type(value) is not dict or set(value) != {"numerator_hex", "denominator_hex"}:
        raise ValueError("exact fraction wire")
    words = [value[k] for k in ("numerator_hex", "denominator_hex")]
    if any(type(w) is not str or not 1 <= len(w) <= 2052 for w in words):
        raise ValueError("bounded fraction hex")
    nums = [int(w, 16) for w in words]
    if [hex(n) for n in nums] != words or nums[1] <= 0:
        raise ValueError("canonical positive denominator")
    out = F(*nums)
    if [out.numerator, out.denominator] != nums:
        raise ValueError("reduced fraction")
    return out


def failure(exc):
    full = traceback.format_exc()
    return dict(type=type(exc).__name__, message=str(exc), traceback_tail=full[-8192:],
                traceback_complete=len(full) <= 8192, traceback_utf8=pin(full.encode("utf-8")),
                io_state=getattr(exc, "evidence_io", None))


def write(name, raw):
    state = dict(path=name, bytes_written=0, file_fsync=False, directory_fsync=False,
                 whole_readback=False, secondary_errors=[])
    fd, parent, primary = None, None, None
    try:
        if len(raw) > 3 * MIB or "/" in name:
            raise ValueError("bounded flat output")
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while state["bytes_written"] < len(raw):
            count = os.write(fd, raw[state["bytes_written"]:])
            if count <= 0:
                raise OSError("nonprogressing write")
            state["bytes_written"] += count
        os.fsync(fd)
        state["file_fsync"] = True
        parent = os.open(".", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(parent)
        state["directory_fsync"] = True
        if Path(name).read_bytes() != raw:
            raise ValueError("whole output readback")
        state["whole_readback"] = True
    except BaseException as exc:
        primary = exc
        state["first_error"] = dict(type=type(exc).__name__, message=str(exc))
    finally:
        for descriptor, scope in ((parent, "parent_close"), (fd, "file_close")):
            if descriptor is None:
                continue
            try:
                os.close(descriptor)
            except BaseException as exc:
                row = dict(scope=scope, type=type(exc).__name__, message=str(exc))
                state["secondary_errors"].append(row)
                if primary is None:
                    primary = exc
                    state["first_error"] = row
    if primary is not None:
        primary.evidence_io = state
        raise primary
    return pin(raw)


def bounded_read(path, expected):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4 * MIB:
        raise ValueError("bounded regular private input")
    raw = path.read_bytes()
    if pin(raw) != expected:
        raise ValueError("fixed private input identity")
    return raw


def curves(split, config, report):
    raw = bounded_read(Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]) / (split + ".json"),
                       config["inputs"][split])
    document = parse(raw)
    if (document["schema"] != "hepta.saved-output.curves.v1" or document["split"] != split
            or document["original_training_job"] != config["original_training_job"]
            or document["extraction_result"] != config["extraction_result"]
            or document["producer_run_identity"] != config["producer_run_identity"]
            or fraction(document["beta_hex"]) != BETA):
        raise ValueError("same producer and law binding")
    vectors = document["vectors"]
    if set(vectors) != set(VECTORS) or any(type(vectors[k]) is not list or len(vectors[k]) != 128 for k in VECTORS):
        raise ValueError("three fixed 128-atom vectors")
    report[split] = dict(input=pin(raw), extraction_result=document["extraction_result"])
    return tuple(tuple(fraction(x) for x in vectors[k]) for k in VECTORS), {
        k: fraction(document["residual_bounds"][k]) for k in
        ("old_terminal_residual_bound", "new_terminal_residual_bound")}


def evaluate(vectors, weights, journal):
    result = point(*vectors, BETA, weights, (F(1), F(1)), journal, constraint_mode="report_only")
    values = journal["values"]
    result["mean_mse"] = {name: -(sum(values[g*64:(g+1)*64], F(0))/64 + F(1,4)) / alpha
                          for g, (name, alpha) in enumerate(zip(GROUPS, (F(1), F(1,2))))}
    return result


def run(config):
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (450, 480))
    resource.setrlimit(resource.RLIMIT_AS, (768*MIB, 768*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*MIB, 4*MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def timeout(_signal, _frame):
        raise TimeoutError("bounded portfolio scientific deadline")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(480)
    report = dict(schema="hepta.group-output-mixture.actual.v1", status="STARTED", config=config,
        inputs={}, fit={}, validation={}, test={}, test_admission={}, first_error=None,
        model_calls=0, model_backwards=0, parameter_averaging=False, fees_included=False,
        rounded_output_execution=False, population_improvement_claimed=False,
        development_cohort_already_examined=True, test_reselection=False,
        selection_write_complete=False, selection_read_complete=False)
    entries, result, error = {}, None, None
    try:
        validation, validation_residuals = curves("validation", config, report["inputs"])
        selected = maximize_group_mixture(*validation, BETA, report["fit"], sweeps=8, tolerance=F(1,10**10))
        selected_document = dict(schema="hepta.group-output-mixture.frozen.v1",
            config=config, split="validation", weights=selected["weights"], limits=selected["limits"],
            objective=selected, beta=BETA, delta=F(1), test_reselection=False,
            H_linear=C, H_logcosh=ELL, comparison_unit="exact-real variance F on saved output words")
        selected_raw = raw_json(selected_document)
        selected_pin = write("GROUP_SELECTION.json", selected_raw)
        report.update(selection=selected_pin, selection_write_complete=True)
        frozen = parse(bounded_read(Path("GROUP_SELECTION.json"), selected_pin))
        weights = tuple(fraction(x) for x in frozen["weights"])
        if weights != selected["weights"] or frozen["test_reselection"] is not False:
            raise ValueError("persisted unchanged validation choice")
        report["selection_read_complete"] = True
        entries["GROUP_SELECTION.json"] = selected_raw
        # Only now decode test curves. There is no test fit or adjustment.
        test, test_residuals = curves("test", config, report["inputs"])
        prepare(*test, BETA, report["test_admission"])
        policies = (("old_old", (F(0),F(0))), ("new_new", (F(1),F(1))),
                    ("new_old", (F(1),F(0))), ("selected", weights))
        for split, vectors in (("validation", validation), ("test", test)):
            for name, fixed_weights in policies:
                row = dict(journal={})
                report[split][name] = row
                row["result"] = evaluate(vectors, fixed_weights, row["journal"])
        comparisons = {}
        for split in ("validation", "test"):
            chosen = report[split]["selected"]["result"]
            comparisons[split] = {}
            for baseline in ("old_old", "new_new", "new_old"):
                old = report[split][baseline]["result"]
                gain = chosen["lower"] - old["upper"]
                comparisons[split][baseline] = dict(F_gain_lower=gain,
                    U_gain_lower=gain/(C+ELL if gain >= 0 else C-ELL),
                    each_group_mean_mse_no_worse={k: chosen["mean_mse"][k] <= old["mean_mse"][k] for k in GROUPS})
        result = dict(weights=weights, limits=selected["limits"], validation_gap_upper=selected["gap_upper"],
            requested_gap_met=selected["requested_gap_met"], selection=selected_pin, comparisons=comparisons,
            mean_mse={split: report[split]["selected"]["result"]["mean_mse"] for split in ("validation","test")},
            endpoint_terminal_residual_bounds=dict(validation=validation_residuals,test=test_residuals))
        report.update(status="PASS", result=result)
    except BaseException as exc:
        error = failure(exc)
        report.update(status="FAILED", first_error=error)
    finally:
        signal.alarm(0)
        report["elapsed_seconds"] = time.monotonic()-started
    # Retention failure never converts a numerical prefix into successful execution.
    summary = dict(status=report["status"], first_error=error,
                   elapsed_seconds=report["elapsed_seconds"], model_calls=0,
                   selection=report.get("selection"), archive_complete=False)
    if result:
        summary.update(weights=[float(x) for x in result["weights"]],
            validation_gap_upper=float(result["validation_gap_upper"]),
            requested_gap_met=result["requested_gap_met"],
            test_F_gain_lower={k:float(v["F_gain_lower"]) for k,v in result["comparisons"]["test"].items()},
            mean_mse={s:{k:float(v) for k,v in d.items()} for s,d in result["mean_mse"].items()})
    try:
        entries["FULL_ACTUAL.json"] = raw_json(report)
        entries["SOURCE_CONFIG.json"] = raw_json(config)
        memory = BytesIO()
        with zipfile.ZipFile(memory, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
            for name, raw in entries.items():
                if len(raw) > 64*MIB:
                    raise ValueError("uncompressed journal byte cap")
                info = zipfile.ZipInfo(name, (1980,1,1,0,0,0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = (0o100600 << 16)
                archive.writestr(info, raw)
        summary.update(archive=write("GROUP_ACTUAL.zip", memory.getvalue()),
                       full_actual=pin(entries["FULL_ACTUAL.json"]), archive_complete=True)
    except BaseException as exc:
        retention = failure(exc)
        summary.update(status="FAILED", numerical_status=report["status"],
                       retention_error=retention, first_error=error or retention)
        error = error or retention
    try:
        write("GROUP_STATUS.json", raw_json(summary))
    except BaseException as exc:
        retained_error = failure(exc)
        summary.update(status="FAILED", status_retention_error=retained_error,
                       first_error=error or retained_error)
        print(json.dumps(summary, sort_keys=True), flush=True)
        return 1
    print(json.dumps(summary, sort_keys=True), flush=True)
    return 0 if error is None else 1
