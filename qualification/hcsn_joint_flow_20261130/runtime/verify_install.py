"""Rebuild twice, provision local dependency distributions, install and exercise the wheel offline."""
import argparse
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import venv
import zipfile

from pip._vendor.packaging.requirements import Requirement

from build import ROOT, build, sha256


def run(python, *args, cwd, capture=False):
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment.pop("PYTHONHOME", None)
    environment["PIP_NO_INDEX"] = "1"
    environment["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    return subprocess.run([str(python), "-I", *map(str, args)], check=True, cwd=cwd,
                          env=environment, text=True, capture_output=capture)


def provision_dependencies(site):
    """Expose precise installed dependency distributions in an isolated temporary venv."""
    todo = ["torch", "numpy", "scipy"]
    versions = {}
    while todo:
        dep = todo.pop()
        dist = metadata.distribution(dep)
        name = dist.metadata["Name"].lower()
        if name in versions:
            continue
        versions[name] = dist.version
        for path in {entry.parts[0] for entry in dist.files or []}:
            if path.startswith(".") or path == "__pycache__":
                continue
            source = Path(dist.locate_file(path))
            destination = site / path
            if source.exists() and not destination.exists():
                destination.symlink_to(source, target_is_directory=source.is_dir())
        for spec in dist.requires or []:
            req = Requirement(spec)
            if req.marker is None or req.marker.evaluate({"extra": ""}):
                todo.append(req.name)
    return versions


def verify(repo, output):
    with tempfile.TemporaryDirectory(prefix="hcsn-wheel-check-") as directory:
        work = Path(directory)
        wheel = build(work / "wheel_a", repo)
        again = build(work / "wheel_b", repo)
        wheel_hash = sha256(wheel.read_bytes())
        if wheel.read_bytes() != again.read_bytes() or wheel.read_bytes() != (ROOT/"dist"/wheel.name).read_bytes():
            raise ValueError("Rebuilt or distributed wheel differs")
        provenance = json.loads((ROOT / "upstream.json").read_text())
        with zipfile.ZipFile(repo / provenance["archive"]) as archive:
            for member in (*provenance["files"], "stage/hepta_spiking/__init__.py"):
                archive.extract(member, work / "native")
        reference = work / "native.pt"
        run(sys.executable, ROOT/"tests/reference.py", work/"native/stage", reference, cwd=work)
        fresh = work / "isolated"
        venv.EnvBuilder(with_pip=True, system_site_packages=False).create(fresh)
        py = fresh / "bin/python"
        site = Path(run(py, "-c", "import sysconfig; print(sysconfig.get_path('purelib'))",
                        cwd=work, capture=True).stdout.strip())
        deps = provision_dependencies(site)
        run(py, "-c", "import importlib.util; assert importlib.util.find_spec('hepta_continuous_spiking') is None",
            cwd=work)
        log = run(py, "-m", "pip", "install", "--no-index", wheel, cwd=work, capture=True).stdout
        check = run(py,"-m","pip","check",cwd=work,capture=True).stdout.strip()
        tested = work/"tested.json"
        run(py, ROOT/"tests/installed.py", reference, tested, cwd=work)
        result = json.loads(tested.read_text())
        result["install"] = {"source_checkout_on_module_search_path":False,
                             "system_site_packages":False, "python_isolated_flag":True,
                             "network_index":False, "preprovisioned_local_dependencies":deps,
                             "installed_wheel":wheel.name,"wheel_sha256":wheel_hash,
                             "pip_success": "Successfully installed hepta-continuous-spiking-0.1.0" in log,
                             "pip_check":check,"byte_identical_two_rebuilds":True}
        assert result["install"]["pip_success"]
        output.write_text(json.dumps(result,indent=2)+"\n")
        print(wheel.name, wheel_hash, check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo",type=Path,help="Upstream repository checkout for the independent oracle")
    parser.add_argument("--out",type=Path,default=ROOT/"verification.json")
    args = parser.parse_args()
    verify(args.repo.resolve(), args.out)
