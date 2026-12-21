"""Private-process entry: one verifier invocation and faithful bounded transport."""
import time
ENTRY_T0 = time.monotonic()
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import sys
import tarfile

SOURCE_SHA = "316551745c39e67b26f7768be728f615b51fc3ac2a9534d6da314eeff61c5b03"
SOURCE_BYTES = 53718
INPUT_SHA = "629ff3286653978afde5c2563eed328f0c758acd5aa16ec43eb1b939bf508b96"
INPUT_BYTES = 4550
REQUEST_ID = "ndu-actual-half-dag-adjoint-colab-v1"
FILE_CAP, DATA_CAP = 4 << 20, 8 << 20
NORMAL = {
    "ADMISSION.json", "FINITE_DIFFERENCES.json", "RESULT.json", "RUNTIME.json", "MANIFEST.json",
    *("CASE_" + law + "_" + profile + ".json"
      for law in ("continuous_q", "fine64_q", "legacy_hamilton16")
      for profile in ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")),
}
ALLOWED = NORMAL | {"FAILURE.json"}


def check():
    if time.process_time() > 35 or time.monotonic() - ENTRY_T0 > 50:
        raise TimeoutError("whole-entry 35CPU/50wall publication budget")


def signal_limit(signum, frame):
    raise TimeoutError("whole-entry bounded signal " + str(signum))


def arm():
    check()
    signal.signal(signal.SIGALRM, signal_limit)
    signal.signal(signal.SIGXCPU, signal_limit)
    signal.setitimer(signal.ITIMER_REAL, 50 - (time.monotonic() - ENTRY_T0))


def lower(kind, soft, hard):
    a, b = resource.getrlimit(kind)
    bh = hard if b == resource.RLIM_INFINITY else min(b, hard)
    sa = soft if a == resource.RLIM_INFINITY else min(a, soft)
    resource.setrlimit(kind, (min(sa, bh), bh))


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()}


def regular(path, cap):
    check()
    if path.is_symlink() or not path.is_file() or path.stat().st_size > cap:
        raise ValueError("nonregular or oversized fixed file: " + path.name)
    data = path.read_bytes()
    if len(data) > cap:
        raise ValueError("post-read fixed file cap")
    return data


class Capped:
    def __init__(self, raw):
        self.raw, self.count = raw, 0

    def write(self, data):
        check()
        if self.count + len(data) > FILE_CAP:
            raise ValueError("complete archive exceeds fixed 4MiB carrier cap; nothing is silently omitted")
        written = self.raw.write(data)
        if written != len(data):
            raise OSError("short archive write")
        self.count += written
        return written

    def flush(self):
        self.raw.flush()

    def tell(self):
        return self.count


def main():
    official = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT")
    attestation = os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION")
    if not official or not attestation:
        raise ValueError("official private input environment required")
    inputs = Path(official).resolve(strict=True)
    work = Path(attestation).resolve(strict=True).parent
    if (not inputs.is_dir() or Path(official).is_symlink() or work.is_symlink()
            or work.parent != inputs.parent or work.name != "work" or inputs.name != "inputs"):
        raise ValueError("official sibling inputs/work namespace")
    output = work / "actual_dag_adjoint_v1"
    archive_path, carrier_path = work / "DAG_REPORTS.tar.gz", work / "DAG_CARRIER.json"
    if archive_path.exists() or carrier_path.exists() or output.exists():
        raise FileExistsError("exclusive new data-task output namespace")
    lower(resource.RLIMIT_AS, 512 << 20, 512 << 20)
    lower(resource.RLIMIT_CPU, 36, 37)
    arm()
    source_exit, source_started, source_error = None, False, None
    archive_error, archive_complete, source_complete = None, False, False
    files = []
    try:
        source = regular(inputs / "verify_actual_dag.py", FILE_CAP)
        concrete = regular(inputs / "INPUT.json", 65536)
        if len(source) != SOURCE_BYTES or hashlib.sha256(source).hexdigest() != SOURCE_SHA:
            raise ValueError("complete frozen verifier source gate")
        if len(concrete) != INPUT_BYTES or hashlib.sha256(concrete).hexdigest() != INPUT_SHA:
            raise ValueError("complete frozen INPUT gate")
        sys.dont_write_bytecode = True
        sys.argv = [str(inputs / "verify_actual_dag.py"), "--input", str(inputs / "INPUT.json"),
                    "--input-sha256", INPUT_SHA]
        source_started = True
        try:
            runpy.run_path(sys.argv[0], run_name="__main__",
                           init_globals={"_NDU_ENTRY_CLOCKS": (ENTRY_T0, 0.0)})
            source_exit = 0
        except SystemExit as stop:
            source_exit = stop.code if type(stop.code) is int else (0 if stop.code is None else 1)
            if not 0 <= source_exit <= 255:
                source_error = {"type": "nonstandard_SystemExit", "message": str(stop.code)}
                source_exit = 1
        except Exception as error:
            source_exit = 1
            source_error = {"type": type(error).__name__, "message": str(error)}
    except Exception as error:
        source_error = {"type": type(error).__name__, "message": str(error)}

    try:
        arm()
        if output.exists() and (output.is_symlink() or not output.is_dir()
                                or output.parent.resolve() != work):
            raise ValueError("fixed source output directory only")
        actual = sorted(output.iterdir(), key=lambda p: p.name) if output.exists() else []
        if any(path.name not in ALLOWED or path.is_symlink() or not path.is_file() for path in actual):
            raise ValueError("unexpected source output namespace or symlink")
        if len(actual) > 15:
            raise ValueError("source prefix file-count cap")
        records = []
        total = 0
        for path in actual:
            body = regular(path, FILE_CAP)
            total += len(body)
            if total > DATA_CAP:
                raise ValueError("complete source-output aggregate cap")
            info = {"name": path.name, **pin(body)}
            files.append(info)
            records.append((path.name, body))
        if source_exit == 0:
            if set(path.name for path in actual) != NORMAL:
                raise ValueError("normal source must have every actual case and no FAILURE")
            payload = dict(records)
            manifest = json.loads(payload["MANIFEST.json"])
            result = json.loads(payload["RESULT.json"])
            declared = {x["name"]: x for x in manifest["files"]}
            if (manifest.get("normal") is not True or manifest.get("publication_complete") is not True
                    or result.get("normal") is not True or set(declared) != NORMAL - {"MANIFEST.json"}):
                raise ValueError("source normal publication claim does not close")
            for item in files:
                if item["name"] != "MANIFEST.json" and any(
                        declared[item["name"]][k] != item[k] for k in ("bytes", "sha256", "git_blob")):
                    raise ValueError("source original manifest/full-byte mismatch")
            source_complete = True
        with archive_path.open("xb") as raw:
            capped = Capped(raw)
            with gzip.GzipFile(filename="", fileobj=capped, mode="wb", mtime=0, compresslevel=6) as compressed:
                with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                    for name, body in records:
                        check()
                        info = tarfile.TarInfo("actual_dag_adjoint_v1/" + name)
                        info.size, info.mode, info.mtime = len(body), 0o600, 0
                        info.uid = info.gid = 0
                        info.uname = info.gname = ""
                        archive.addfile(info, io.BytesIO(body))
            raw.flush()
            os.fsync(raw.fileno())
        archive_complete = True
    except Exception as error:
        archive_error = {"type": type(error).__name__, "message": str(error)}
        if not archive_path.exists():
            with archive_path.open("xb") as stream:
                stream.write(b"")
    exit_code = source_exit if type(source_exit) is int and source_exit != 0 else (
        0 if source_complete and archive_complete and source_error is None else 1)
    check()
    archive_bytes = regular(archive_path, FILE_CAP)
    carrier = {
        "schema": "actual-half-DAG-fixed-private-carrier.v1", "request_id": REQUEST_ID,
        "normal": exit_code == 0, "source_started": source_started, "source_exit": source_exit,
        "source_exception": source_error, "source_original_publication_complete": source_complete,
        "source_files": files, "archive_complete": archive_complete, "archive_error": archive_error,
        "archive": pin(archive_bytes), "archive_name": archive_path.name,
        "missing_scientific_cases_synthesized": False,
        "nonzero_source_exit_preserved": source_exit in (None, 0) or exit_code == source_exit,
        "verifier_source_sha256": SOURCE_SHA, "input_sha256": INPUT_SHA,
        "whole_entry_cpu_seconds": time.process_time(), "whole_entry_wall_seconds": time.monotonic() - ENTRY_T0,
        "whole_process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "body_is_private_data_transport_not_new_scientific_evaluation": True,
        "wrapper_exit": exit_code,
    }
    encoded = (json.dumps(carrier, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")
    if len(encoded) > 65536:
        raise ValueError("carrier metadata 64KiB cap")
    with carrier_path.open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    check()
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"normal": exit_code == 0, "source_exit": source_exit,
                      "source_complete": source_complete, "archive_complete": archive_complete,
                      "wrapper_exit": exit_code, "fixed_artifacts": ["DAG_REPORTS.tar.gz", "DAG_CARRIER.json"]},
                     sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
