"""Transport only: run the exact frozen fit53 package once in a fresh owned job."""
from pathlib import Path, PurePosixPath
import datetime, gzip, hashlib, json, os, signal, subprocess, sys, tarfile, time

TASK = "wsp77-fit53-fresh64-cpu-20261217-v1"
BUNDLE_NAME = "fit53-inputs-v3.tar.gz"
BUNDLE_BYTES = 583366
BUNDLE_SHA256 = "e9a92e857f7f2f0d9913cf1ea56e806af4e14932787bc8174c415a34a82568a6"
MAX_DELIVERY_BYTES = 32 * 1024 * 1024

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write_new(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())

def main():
    os.umask(0o077)
    begun = time.monotonic()
    work = Path.cwd().resolve()
    bundle = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]) / BUNDLE_NAME
    if bundle.is_symlink() or bundle.stat().st_size != BUNDLE_BYTES or sha(bundle) != BUNDLE_SHA256:
        raise ValueError("frozen input bundle identity mismatch")
    extracted = work / "scientific_input"
    extracted.mkdir(mode=0o700, exist_ok=False)
    with tarfile.open(bundle, "r:gz") as archive:
        members = archive.getmembers()
        if len(members) != 31 or sum(row.size for row in members) > 8 * 1024 * 1024:
            raise ValueError("unexpected frozen archive closure")
        seen = set()
        for member in members:
            relative = PurePosixPath(member.name)
            if (not member.isfile() or relative.is_absolute() or len(relative.parts) < 2
                    or relative.parts[0] != "fit53_fresh64" or any(part in ("", ".", "..") for part in relative.parts)
                    or member.name in seen):
                raise ValueError("unsafe or duplicate frozen archive member")
            seen.add(member.name)
            path = extracted.joinpath(*relative.parts)
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            source = archive.extractfile(member)
            with path.open("xb") as target:
                copied = 0
                while True:
                    chunk = source.read(65536)
                    if not chunk:
                        break
                    copied += len(chunk)
                    if copied > member.size:
                        raise ValueError("archive member size changed")
                    target.write(chunk)
                if copied != member.size:
                    raise ValueError("archive member truncated")
                target.flush()
                os.fsync(target.fileno())
            source.close()
    scientific_root = extracted / "fit53_fresh64"
    if sha(scientific_root / "run_experiment.py") != "216eb7c6b3db086ac328823103dc96f594900d2919d7ddebf17168e80cb29964":
        raise ValueError("frozen scientific source mismatch")
    if sha(scientific_root / "cloud_run.py") != "e549da9c76bbb1570c5c85b8995c6874c8e98107e0e61890c2a42331c810016c":
        raise ValueError("frozen cloud wrapper mismatch")
    output = work / "scientific_output"
    command = [sys.executable, str(scientific_root / "cloud_run.py"), "--input-bundle", str(bundle),
               "--output", str(output), "--wall-seconds", "540"]
    env = os.environ.copy()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
        env[name] = "1"
    env["CUDA_VISIBLE_DEVICES"] = ""
    error = None
    code = None
    with (work / "cloud.stdout.log").open("xb") as out, (work / "cloud.stderr.log").open("xb") as err:
        child = subprocess.Popen(command, cwd=scientific_root, env=env, stdout=out, stderr=err,
                                 start_new_session=True)
        try:
            code = child.wait(timeout=565)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
            error = "TRANSPORT_CHILD_DEADLINE"
            code = child.returncode
    receipt = {
        "schema": "fit53-cloud-transport-v1", "request_id": TASK,
        "input_bundle": {"name": BUNDLE_NAME, "bytes": BUNDLE_BYTES, "sha256": BUNDLE_SHA256},
        "scientific_source_sha256": sha(scientific_root / "run_experiment.py"),
        "protocol_sha256": sha(scientific_root / "PROTOCOL_FROZEN.json"),
        "wrapper_sha256": sha(scientific_root / "cloud_run.py"),
        "source_input_manifest_sha256": sha(scientific_root / "INPUT_MANIFEST.json"),
        "provider_wall_seconds": 600, "wrapper_wall_seconds": 540, "scientific_wall_seconds": 510,
        "device_request": "CPU_STANDARD", "blas_threads": 1, "exit_code": code, "error": error,
        "elapsed_before_collection_seconds": time.monotonic() - begun,
        "completed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "scientific_code_modified": False, "rerun_or_redraw_attempted": False,
    }
    write_new(work / "transport-receipt.json", receipt)
    retained = [work / "transport-receipt.json", work / "cloud.stdout.log", work / "cloud.stderr.log"]
    if output.exists():
        retained.extend(path for path in sorted(output.rglob("*")) if path.is_file())
    delivery = work / "delivery.tar.gz"
    with delivery.open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w") as archive:
            for path in retained:
                if path.is_symlink():
                    raise ValueError("unexpected output symlink")
                info = archive.gettarinfo(str(path), arcname=str(path.relative_to(work)))
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                info.mtime = 0
                with path.open("rb") as source:
                    archive.addfile(info, source)
    if delivery.stat().st_size > MAX_DELIVERY_BYTES:
        raise ValueError("delivery exceeds 32 MiB; originals retained without truncation")
    print(json.dumps({"request_id": TASK, "scientific_exit_code": code,
                      "delivery_bytes": delivery.stat().st_size, "delivery_sha256": sha(delivery)}))
    raise SystemExit(0 if code == 0 and error is None else 2)

if __name__ == "__main__":
    main()
