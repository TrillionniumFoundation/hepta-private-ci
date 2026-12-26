"""One small isolated package-install check; no scientific inputs or model calls."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pip-zipapp", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    out = Path(args.output).resolve()
    out.mkdir(exist_ok=False)
    began = time.monotonic()
    report = {"completed": False, "python": platform.python_version(),
              "cloud_execution": False, "model_calls": 0, "scientific_input_reads": 0,
              "attempts": 1, "phases": []}
    def run(name, argv):
        start = time.monotonic()
        result = subprocess.run(argv, capture_output=True, timeout=30)
        (out/(name+".stdout.private.txt")).write_bytes(result.stdout)
        (out/(name+".stderr.private.txt")).write_bytes(result.stderr)
        report["phases"].append({"name": name, "returncode": result.returncode,
            "wall_seconds": time.monotonic()-start,
            "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
            "stderr_sha256": hashlib.sha256(result.stderr).hexdigest()})
        if result.returncode:
            raise RuntimeError(name+" failed; private full logs preserved")
        return result.stdout
    try:
        zipapp = Path(args.pip_zipapp).resolve()
        assert hashlib.sha256(zipapp.read_bytes()).hexdigest() == "e6f15b8635aae29aa2aa3d5c0e5b19d8998f8012664ce091d79ef2ef0d6b25e9"
        environment = out/"venv"
        run("create_without_pip", [sys.executable, "-I", "-B", "-m", "venv",
            "--without-pip", str(environment)])
        python = str(environment/"bin/python")
        wheel = out/"pip-25.3-py3-none-any.whl"
        url = "https://files.pythonhosted.org/packages/44/3c/d717024885424591d5376220b5e836c2d5293ce2011523c9de23ff7bf068/pip-25.3-py3-none-any.whl"
        with urllib.request.urlopen(url, timeout=20) as response:
            body = response.read((2 << 20)+1)
        assert len(body) == 1778622
        assert hashlib.sha256(body).hexdigest() == "9655943313a94722b7774661c21049070f6bbb0a1516bf02f7c8d5d9201514cd"
        wheel.write_bytes(body)
        run("zipapp_install_local_wheel", [python, "-I", "-B", str(zipapp),
            "--isolated", "install", "--disable-pip-version-check", "--no-input",
            "--retries", "0", "--no-cache-dir", "--only-binary=:all:",
            "--no-index", "--no-deps", str(wheel)])
        code = ("import importlib.metadata as m,json,pathlib,site,sys,pip; "
            "expected=pathlib.Path(sys.argv[1]).resolve(); "
            "assert pathlib.Path(sys.prefix).resolve()==expected; "
            "assert sys.prefix!=sys.base_prefix and site.ENABLE_USER_SITE is False; "
            "assert sys.flags.isolated==1; "
            "assert 'include-system-site-packages = false' in (expected/'pyvenv.cfg').read_text(); "
            "assert pathlib.Path(pip.__file__).resolve().is_relative_to(expected); "
            "assert m.version('pip')=='25.3'; "
            "assert all(pathlib.Path(p).resolve().is_relative_to(expected) for p in sys.path if 'site-packages' in p); "
            "print(json.dumps({'isolated':True,'pip':'25.3','package_inside_environment':True}))")
        report["checks"] = json.loads(run("verify_isolation_and_import", [python,
            "-I", "-B", "-c", code, str(environment)]))
        report["completed"] = True
    except BaseException as error:
        report["error_type"] = type(error).__name__
        report["error"] = str(error)
        (out/"FAILURE.private.txt").write_text(traceback.format_exc())
    finally:
        report["wall_seconds"] = time.monotonic()-began
        (out/"RESULTS.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
