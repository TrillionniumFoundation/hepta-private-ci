"""Build and scope the existing Linux runtime directory-fsync failure fixture."""
import hashlib
from pathlib import Path
import platform
import sys


PACKAGE = "codex-hepta-runtime"
SOURCE = "qualification/cell-split-combined-20261209/directory_fsync_fault.c"
SOURCE_SHA256 = "82c6e009585de1cb1a05434c3b3703068d3633117a50da0ca4d22c0398b85065"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_runtime_support(run, repo, owners, environment):
    if not any(owner["package"] == PACKAGE for owner in owners):
        return None
    output = run.output / "runtime-fsync"
    output.mkdir()
    source = repo / SOURCE
    library = output / "directory_fsync_fault.so"
    env = dict(environment)
    env.pop("LD_PRELOAD", None)

    def source_binding(_):
        if platform.system() != "Linux" or digest(source) != SOURCE_SHA256:
            raise ValueError("runtime fsync fixture requires Linux and the exact retained source")
        return {"path": SOURCE, "sha256": SOURCE_SHA256}

    selected = run.stage("runtime-fsync-source", check=source_binding)
    compiled = run.stage("runtime-fsync-build",
                         ["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                          "-o", library, source, "-ldl"], cwd=repo, env=env, depends=(selected,),
                         check=lambda _: {"library": str(library), "sha256": digest(library)})
    report = output / "probe.json"

    def probe_result(_):
        import json
        value = json.loads(report.read_text())
        if (value.get("status") != "passed" or value.get("skipped") != 0 or
                len(value.get("checks", [])) != 9 or
                not all(item.get("passed") is True for item in value["checks"])):
            raise ValueError("runtime fsync probe did not execute all nine checks")
        return {"report": str(report), "sha256": digest(report), "checks": 9}

    probed = run.stage("runtime-fsync-probe",
                       [sys.executable, repo / "hia/runtime_fsync_probe.py", "--report", report],
                       cwd=repo, env={**env, "LD_PRELOAD": str(library)}, depends=(compiled,),
                       check=probe_result)
    return {"library": str(library), "stage": probed}


def owner_environment(environment, package, support):
    """Never propagate an inherited interposer or leak the runtime fixture to another owner."""
    env = dict(environment)
    env.pop("LD_PRELOAD", None)
    if package == PACKAGE and support is not None and support["stage"]["status"] == "passed":
        library = Path(support["library"])
        if not library.is_absolute() or not library.is_file():
            raise ValueError("runtime test fixture must be an existing absolute path")
        env["LD_PRELOAD"] = str(library)
    return env


def owner_dependencies(dependencies, package, support):
    if package != PACKAGE:
        return dependencies
    stage = support["stage"] if support is not None else {
        "name": "runtime-fsync-probe", "status": "blocked"}
    return (*dependencies, stage)
