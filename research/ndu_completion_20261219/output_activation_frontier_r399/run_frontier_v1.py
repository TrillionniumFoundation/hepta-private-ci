"""One bounded analytic qualification and one complete validation quality menu."""
from io import BytesIO
from pathlib import Path
import os
import resource
import signal
import time
import zipfile
from build_mode_quality import build_mode_quality
from qualify_frontier import qualify
from run_group_actual_v1 import BETA, MIB, bounded_read, curves, failure, pin, raw_json, write


def run(config):
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (450, 480))
    resource.setrlimit(resource.RLIMIT_AS, (768*MIB, 768*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*MIB, 4*MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def timeout(_signal, _frame):
        raise TimeoutError("activation menu deadline")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(480)
    report = dict(schema="hepta.activation-menu.actual.v1", status="STARTED", config=config,
        qualification={}, inputs={}, quality={}, model_calls=0, test_calls=0,
        training_calls=0, actual_resource_prices_selected=False, first_error=None)
    entries, result, primary = {}, None, None
    try:
        report["qualification_result"] = qualify(report["qualification"])
        vectors, residuals = curves("validation", config, report["inputs"])
        result = build_mode_quality(*vectors, BETA, report["quality"])
        document = dict(schema="hepta.activation-menu.frozen-quality.v1",
            config=config, input=report["inputs"]["validation"], result=result,
            validation_endpoint_residual_bounds=residuals,
            selection_split="validation", test_reselection_allowed=False,
            costs_bound=False, prices_selected=False,
            cohort_status="previously examined development reconstruction cohort")
        body = raw_json(document)
        entries["MODE_QUALITY.json"] = write("MODE_QUALITY.json", body)
        report["mode_quality_pin"] = entries["MODE_QUALITY.json"]
        after = bounded_read(Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]) / "validation.json",
                             config["inputs"]["validation"])
        report.update(status="PASS", input_after=pin(after))
    except BaseException as error:
        primary = failure(error)
        report.update(status="FAILED", first_error=primary)
    report["elapsed_seconds"] = time.monotonic() - started
    summary = dict(schema="hepta.activation-menu.status.v1", status=report["status"],
        first_error=primary, elapsed_seconds=report["elapsed_seconds"], artifacts=entries,
        qualification=report.get("qualification_result"),
        actual_mode_count=len(result["rows"]) if result else 0,
        model_calls=0, test_calls=0, training_calls=0, actual_prices_selected=False)
    try:
        full = raw_json(report)
        if len(full) > 32*MIB:
            raise ValueError("complete journal size cap")
        archive = BytesIO()
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr("FULL_ACTUAL.json", full)
            z.writestr("SOURCE_CONFIG.json", raw_json(config))
        entries["FRONTIER_ACTUAL.zip"] = write("FRONTIER_ACTUAL.zip", archive.getvalue())
        summary["full_actual"] = pin(full)
    except BaseException as error:
        retained = failure(error)
        summary.update(status="FAILED", packaging_error=retained, first_error=primary or retained)
        primary = primary or retained
    try:
        write("FRONTIER_STATUS.json", raw_json(summary))
    except BaseException as error:
        retained = failure(error)
        summary.update(status="FAILED", status_retention_error=retained, first_error=primary or retained)
        print(raw_json(summary).decode(), flush=True)
        return 1
    print(raw_json(summary).decode(), flush=True)
    return int(primary is not None)
