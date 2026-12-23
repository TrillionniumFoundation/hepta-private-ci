"""Explicit offline deployment into a NEW task directory; never modifies V6."""
import argparse
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import zipfile

WHEEL_BYTES = 35676692
WHEEL_SHA = "72d1717fd3b5e6ec747327ce9bda32d5463f472c9dce9f54499e81fbd50245a1"
BASE_PYTHON_SHA = "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
WHEEL_NAME = "scipy-1.16.3-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"
RECORD = "scipy-1.16.3.dist-info/RECORD"


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def base_metadata(prefix):
    result = {}
    config = prefix/"pyvenv.cfg"
    if config.is_file():
        result["pyvenv.cfg"] = identity(config)
    for site in sorted(prefix.glob("lib/python*/site-packages")):
        for info in sorted(site.glob("*.dist-info")):
            for name in ("METADATA", "WHEEL", "RECORD"):
                path = info/name
                if path.is_file():
                    result[path.relative_to(prefix).as_posix()] = identity(path)
    if not result:
        raise ValueError("The declared existing base environment has no metadata")
    return result


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n",
                    encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", required=True)
    parser.add_argument("--base-python", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    wheel, executable = Path(args.wheel).absolute(), Path(args.base_python).absolute()
    output = Path(args.output).absolute()
    base_prefix = executable.parent.parent
    if output.resolve().is_relative_to(base_prefix.resolve()):
        raise ValueError("The overlay may not be installed inside the existing base environment")
    if wheel.name != WHEEL_NAME or identity(wheel) != dict(bytes=WHEEL_BYTES, sha256=WHEEL_SHA):
        raise ValueError("The admitted complete SciPy wheel identity differs")
    executable_before = identity(executable)
    if executable_before["sha256"] != BASE_PYTHON_SHA:
        raise ValueError("The previously evidenced base Python executable differs")
    metadata_before = base_metadata(base_prefix)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    receipt = dict(schema="hepta.ndu.torch-phase.scipy-overlay-deployment.v1",
                   passed=False, wheel=identity(wheel), wheel_name=wheel.name,
                   base_python=executable_before, scientific_imports_performed=False)
    try:
        site = output/"site-packages"
        site.mkdir()
        command = [str(executable), "-I", "-B", "-m", "pip", "--isolated", "install",
                   "--no-index", "--no-deps", "--no-cache-dir",
                   "--disable-pip-version-check", "--no-compile",
                   "--target", str(site), str(wheel)]
        environment = os.environ.copy()
        environment.pop("PYTHONPATH", None)
        environment.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
                           PIP_CONFIG_FILE=os.devnull)
        with (output/"installation_stdout.private.log").open("xb") as stdout:
            with (output/"installation_stderr.private.log").open("xb") as stderr:
                process = subprocess.run(command, env=environment, stdout=stdout, stderr=stderr,
                                         timeout=180, check=False)
        receipt["pip_exit_code"] = process.returncode
        if process.returncode:
            raise RuntimeError("Offline target installation failed; exact private logs retained")
        count, total = 0, 0
        with zipfile.ZipFile(wheel) as archive:
            if archive.testzip() is not None:
                raise ValueError("Admitted wheel CRC failed")
            for name, encoded, size in csv.reader(io.StringIO(archive.read(RECORD).decode())):
                if not encoded:
                    continue
                relative = Path(name)
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError("Unexpected wheel RECORD path")
                algorithm, wanted = encoded.split("=", 1)
                if algorithm != "sha256":
                    raise ValueError("Unexpected wheel RECORD digest algorithm")
                path = site/relative
                if path.is_symlink() or not path.is_file():
                    raise ValueError("Installed wheel file is absent or non-regular")
                raw = path.read_bytes()
                actual = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).rstrip(b"=").decode()
                if actual != wanted or len(raw) != int(size):
                    raise ValueError("Installed wheel file differs: "+name)
                count += 1
                total += len(raw)
        if count != 1417 or total != 118255605:
            raise ValueError("Installed SciPy RECORD coverage differs")
        installed = {}
        for path in sorted(site.rglob("*")):
            if path.is_symlink():
                raise ValueError("Unexpected installed symlink")
            if path.is_file():
                installed[path.relative_to(site).as_posix()] = identity(path)
        write_json(output/"INSTALLED_FILES.json", installed)
        metadata_after = base_metadata(base_prefix)
        executable_after = identity(executable)
        unchanged = (metadata_before == metadata_after and executable_before == executable_after)
        receipt.update(passed=unchanged, base_metadata_unchanged=unchanged,
                       verified_wheel_members=count, verified_wheel_bytes=total,
                       installed_manifest=identity(output/"INSTALLED_FILES.json"),
                       base_metadata=metadata_before,
                       scipy_abi_import_qualified=False,
                       activation="Explicit task-only PYTHONPATH for site-packages; no base replacement")
    except BaseException as error:
        receipt["error"] = dict(type=type(error).__name__,
            message=re.sub(r"(?<![A-Za-z0-9])/(?:[^\s'\"]+/)*([^\s'\"]+)",
                           r"<path>/\1", str(error)))
    finally:
        receipt["wall_seconds"] = time.perf_counter()-started
        receipt["private_logs"] = {
            name: identity(output/name) for name in
            ("installation_stdout.private.log", "installation_stderr.private.log")
            if (output/name).is_file()}
        write_json(output/"DEPLOYMENT_RECEIPT.json", receipt)
    print(json.dumps(dict(passed=receipt["passed"],
                          receipt=identity(output/"DEPLOYMENT_RECEIPT.json")),
                     sort_keys=True))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
