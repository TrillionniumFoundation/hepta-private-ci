"""Host preparation epoch 2; never import the official evaluator."""
import ast
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import pip
import pip._vendor.packaging as host_packaging
import resource
import shutil
import subprocess
import sys
import tarfile
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from pip._vendor.packaging.markers import default_environment
from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.specifiers import SpecifierSet
from pip._vendor.packaging.tags import sys_tags
from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename

ROOT = Path(__file__).resolve().parents[3]
PREFIX = ROOT / "qualification/official-testspec-generation-20261201-fadf"
PINS = json.loads((PREFIX / "preparation/EPOCH2.json").read_bytes())
WORK = Path(sys.argv[1]).resolve()
OUT = WORK / "evidence"
OUT.mkdir(parents=True, exist_ok=False)
downloaded = 0
budget_charged = 0
events = []
commands = []
package_attempts = {canonicalize_name(name): "NOT_REQUESTED" for name in PINS["versions"]}


class BudgetExhausted(RuntimeError):
    pass


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, raw):
    target = OUT / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as handle:
        handle.write(raw)


def save_json(name, value):
    save(name, (json.dumps(value, indent=2) + "\n").encode())


def command(name, argv, cwd=ROOT):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.time_ns()
    wall = time.monotonic_ns()
    save_json(name + ".intent.json", {"name": name, "argv": argv, "cwd": str(cwd),
                                    "started_unix_ns": started, "state": "COMMAND_INTENT"})
    with (OUT / (name + ".log")).open("xb") as log:
        result = subprocess.run(argv, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=False)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"name": name, "argv": argv, "cwd": str(cwd), "started_unix_ns": started,
               "wall_ns": time.monotonic_ns() - wall, "returncode": result.returncode,
               "child_user_cpu_ns": round((after.ru_utime - before.ru_utime) * 1e9),
               "child_system_cpu_ns": round((after.ru_stime - before.ru_stime) * 1e9),
               "log": identity((OUT / (name + ".log")).read_bytes())}
    commands.append(receipt)
    save_json(name + ".command.json", receipt)
    require(result.returncode == 0, "command failed: " + name)
    return (OUT / (name + ".log")).read_bytes()


def download(name, url, limit, *, status=200, pin=None, sri=None, retain=True):
    global downloaded, budget_charged
    record = {"name": name, "url": url, "attempt": 1, "started_unix_ns": time.time_ns(),
              "network_started": False, "remaining_budget_before": PINS["budget"]["downloads_bytes"] - budget_charged}
    events.append(record)
    wall = time.monotonic_ns()
    try:
        if limit + 1 > PINS["budget"]["downloads_bytes"] - budget_charged:
            raise BudgetExhausted("remaining body-byte budget cannot cover this bounded request")
        budget_charged += limit + 1
        record["network_started"] = True
        try:
            response = urllib.request.urlopen(url, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read(limit + 1)
            downloaded += len(raw)
            budget_charged -= limit + 1 - len(raw)
            final = urllib.parse.urlsplit(response.url)
            record.update(status=response.code, content_type=response.headers.get("Content-Type"),
                          final_url_without_query=urllib.parse.urlunsplit(final._replace(query="", fragment="")),
                          final_query_sha256=hashlib.sha256(final.query.encode()).hexdigest(),
                          **identity(raw))
        if retain:
            save("responses/" + name, raw)
        require(len(raw) <= limit and downloaded <= PINS["budget"]["downloads_bytes"], "download byte bound")
        require(record["status"] == status, "HTTP status: " + name)
        if pin:
            require(identity(raw) == {"bytes": pin["bytes"], "sha256": pin["sha256"]}, "body identity: " + name)
        if sri:
            algorithm, encoded = sri.split("-", 1)
            require(algorithm == "sha512" and hashlib.sha512(raw).digest() == base64.b64decode(encoded), "SRI: " + name)
        return raw, record
    except Exception as error:
        record.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        record["wall_ns"] = time.monotonic_ns() - wall
        record["budget_charged_after"] = budget_charged
        save_json("requests/" + name.replace("/", "_") + ".json", record)


def snapshot(label):
    head = command(label + "-head", ["git", "rev-parse", "HEAD"]).decode().strip()
    tree = command(label + "-tree", ["git", "rev-parse", "HEAD^{tree}"]).decode().strip()
    status = command(label + "-status", ["git", "status", "--porcelain"]).decode()
    names = command(label + "-files", ["git", "ls-files", "-z", str(PREFIX.relative_to(ROOT)),
                                    "qualification/frozen-task-patch-adapter-20261201-fadf",
                                    ".github/workflows/hepta-official-testspec-preparation.yml",
                                    "scripts/format.py", "scripts/just-shell.py", "justfile",
                                    "scripts/check_blob_size.py", ".github/blob-size-allowlist.txt"]).decode().split("\0")
    files = {name: identity((ROOT / name).read_bytes()) for name in names if name}
    value = {"head": head, "tree": tree, "status": status, "selected_files": files}
    save_json(label + ".json", value)
    if label == "SOURCE_BEFORE":
        for name in files:
            save("SOURCE/" + name, (ROOT / name).read_bytes())
    require(status == "", "source worktree is dirty")
    return value


def bind_preparation_source():
    fixed = PINS["source_preparation_commit"]
    command("fixed-source-ancestor", ["git", "merge-base", "--is-ancestor", fixed, "HEAD"])
    tree = command("fixed-source-tree", ["git", "rev-parse", fixed + "^{tree}"]).decode().strip()
    require(tree == PINS["source_preparation_tree"], "fixed preparation tree")
    names = {
        "qualification/frozen-task-patch-adapter-20261201-fadf":
            ["README.md", "READ_PINS.json", "task_schema.mjs", "read_task_schema.mjs", "schema_controls.mjs"],
        str(PREFIX.relative_to(ROOT)):
            ["PREPARATION.md", "prepare_tasks.mjs", "select_tasks.mjs", "selection_controls.mjs"],
    }
    bound = {}
    for directory, files in names.items():
        for name in files:
            path = directory + "/" + name
            raw = command(f"bound-source-{len(bound):02d}", ["git", "show", fixed + ":" + path])
            require((ROOT / path).read_bytes() == raw, "original A/E source bytes differ: " + path)
            bound[path] = identity(raw)
    save_json("BOUND_PREPARATION_SOURCE.json", {"commit": fixed, "tree": tree, "files": bound})


def record_parser():
    modules = {}
    for name, module in sorted(sys.modules.items()):
        if name == "pip" or name == "pip._vendor.packaging" or name.startswith("pip._vendor.packaging."):
            filename = getattr(module, "__file__", None)
            if filename:
                modules[name] = {"path": filename, **identity(Path(filename).read_bytes())}
    save_json("HOST_METADATA_PARSER.json", {"pip_version": pip.__version__,
              "packaging_version": getattr(host_packaging, "__version__", None), "modules": modules,
              "scope": "Actual host metadata parser; future locked Python wheels are not installed or validated"})


def dependencies():
    rank = {tag: index for index, tag in enumerate(sys_tags())}
    versions = {canonicalize_name(name): version for name, version in PINS["versions"].items()}
    packages = {}
    issues = []
    for name, version in sorted(versions.items()):
        try:
            package_attempts[name] = "REQUEST_STARTED"
            raw, _ = download("pypi-" + name + ".json", f"https://pypi.org/pypi/{name}/{version}/json",
                              PINS["budget"]["metadata_response_bytes"])
            data = json.loads(raw)
            require(data["info"]["version"] == version, "metadata version")
            require(SpecifierSet(data["info"]["requires_python"] or "").contains("3.12.8"), "Python compatibility")
            candidates = []
            for item in data["urls"]:
                if not item["filename"].endswith(".whl") or item.get("yanked"):
                    continue
                wheel_name, wheel_version, _, tags = parse_wheel_filename(item["filename"])
                require(canonicalize_name(wheel_name) == name and str(wheel_version) == version, "wheel name/version")
                matching = [rank[tag] for tag in tags if tag in rank]
                if matching:
                    candidates.append((min(matching), item["filename"], item))
            require(bool(candidates), "no compatible wheel")
            item = min(candidates, key=lambda entry: entry[:2])[2]
            packages[name] = {"version": version, "filename": item["filename"], "url": item["url"],
                              "bytes": item["size"], "sha256": item["digests"]["sha256"],
                              "requires_dist": data["info"]["requires_dist"] or []}
            package_attempts[name] = "RESOLVED_METADATA"
        except BudgetExhausted as error:
            package_attempts[name] = "REFUSED_BUDGET_BEFORE_NETWORK"
            issues.append({"package": name, "error_type": type(error).__name__, "error": str(error)})
            break
        except Exception as error:
            package_attempts[name] = "FAILED"
            issues.append({"package": name, "error_type": type(error).__name__, "error": str(error)})
    active = {name: {""} for name in versions}
    environment = default_environment()
    changed = True
    while changed:
        changed = False
        for name, item in packages.items():
            for text in item["requires_dist"]:
                req = Requirement(text)
                require(req.url is None, "unfrozen direct dependency URL")
                if req.marker and not any(req.marker.evaluate({**environment, "extra": extra}) for extra in active[name]):
                    continue
                child = canonicalize_name(req.name)
                if child in active:
                    old = len(active[child])
                    active[child].update(req.extras)
                    changed |= old != len(active[child])
    for name, item in packages.items():
        for text in item["requires_dist"]:
            req = Requirement(text)
            require(req.url is None, "unfrozen direct dependency URL")
            if req.marker and not any(req.marker.evaluate({**environment, "extra": extra}) for extra in active[name]):
                continue
            child = canonicalize_name(req.name)
            if child not in packages or not req.specifier.contains(versions[child]):
                issues.append({"package": name, "requirement": text, "candidate": versions.get(child)})
    save_json("DEPENDENCIES.json", {"packages": packages, "issues": issues,
                                   "active_extras": {name: sorted(extras) for name, extras in active.items()},
                                   "planned_wheel_bytes": sum(item["bytes"] for item in packages.values()),
                                   "actual_wheels_downloaded": 0, "marker_environment": environment,
                                   "planned_package_count": 53, "package_attempts": package_attempts})
    require(len(packages) == 53 and issues == [], "dependency closure incomplete")
    require(sum(item["bytes"] for item in packages.values()) <= 100_000_000, "future wheel budget")
    lock = [f"{name}{'[http]' if name == 'fsspec' else ''}=={item['version']} --hash=sha256:{item['sha256']}"
            for name, item in sorted(packages.items())]
    save("requirements.lock", ("\n".join(lock) + "\n").encode())


status = "FAILED"
try:
    require(sys.version_info[:3] == (3, 12, 8) and platform.machine() == "x86_64", "fixed Python/machine")
    require(shutil.disk_usage(WORK).free >= 2 * 1024**3, "hosted preparation free disk")
    before = snapshot("SOURCE_BEFORE")
    require(before["head"] == os.environ["SOURCE_SHA"], "actual checked-out source")
    bind_preparation_source()
    record_parser()
    retained = json.loads((PREFIX / "preparation/PREVIOUS_V8_FAILURE.json").read_bytes())
    container = (PREFIX / "preparation/PREVIOUS_V8_FAILURE.log.gz").read_bytes()
    require(identity(container) == {key: retained["container"][key] for key in ["bytes", "sha256"]}, "prior failure container")
    raw_log = gzip.decompress(container)
    require(identity(raw_log) == retained["raw"], "original V8 failure bytes")
    save_json("PRIOR_FAILURE_CONTAINER_READBACK.json", {"raw": identity(raw_log), "container": identity(container), "stdlib_gzip_verified": True})
    save_json("RUNTIME.json", {"python": sys.version, "python_executable": identity(Path(sys.executable).read_bytes()),
                              "node_executable": identity(Path(shutil.which("node")).read_bytes()),
                              "machine": platform.machine(), "raw_runtime_executables_archived": False})
    prettier, _ = download("prettier.tgz", PINS["prettier"]["url"], 5_000_000, sri=PINS["prettier"]["sri"])
    tools = WORK / "prettier"
    with tarfile.open(fileobj=io.BytesIO(prettier), mode="r:gz") as archive:
        archive.extractall(tools, filter="data")
    format_paths = [str(PREFIX / "preparation/EPOCH2.json"), str(PREFIX / "preparation/PROTOCOL.md"),
                    str(PREFIX / "preparation/PREVIOUS_V8_FAILURE.json"),
                    str(ROOT / ".github/workflows/hepta-official-testspec-preparation.yml")]
    command("prettier-check", ["node", str(tools / "package/bin/prettier.cjs"), "--check", *format_paths])
    official = PINS["official"]
    archive_bytes, _ = download("official-source.zip", official["archive_url"], 2_000_000,
                                pin={"bytes": official["archive_bytes"], "sha256": official["archive_sha256"]})
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        prefix = "SWE-Bench-Fork-" + official["commit"] + "/"
        members = [item for item in archive.infolist() if not item.is_dir()]
        require({item.filename for item in members} == {prefix + name for name in official["files"]}, "official source paths")
        require(len(members) == len(official["files"]) == 97, "official source denominator")
        for name, pin in official["files"].items():
            raw = archive.read(prefix + name)
            git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            require(len(raw) == pin["bytes"] and git_blob == pin["git_blob"], "official source: " + name)
            if name.endswith(".py"):
                ast.parse(raw)
    read_pins = json.loads((ROOT / "qualification/frozen-task-patch-adapter-20261201-fadf/READ_PINS.json").read_bytes())
    decoder, _ = download("hyparquet.tgz", "https://registry.npmjs.org/hyparquet/-/hyparquet-1.33.2.tgz", 1_000_000,
                           sri=read_pins["decoder_tarball_sri"])
    with tarfile.open(fileobj=io.BytesIO(decoder), mode="r:gz") as archive:
        archive.extractall(WORK / "decoder", filter="data")
    pin = read_pins["source"]
    url = f"https://huggingface.co/datasets/{pin['repository']}/resolve/{pin['revision']}/{pin['path']}"
    raw, _ = download("gym.parquet", url, pin["bytes"], pin=pin, retain=False)
    data_path = WORK / "gym.parquet"
    data_path.write_bytes(raw)
    command("new-input-read", ["node", str(PREFIX / "prepare_tasks.mjs"), str(data_path),
                              str(WORK / "decoder/package"), str(OUT / "NEW_SELECTED_TASKS.json")])
    selected = json.loads((OUT / "NEW_SELECTED_TASKS.json").read_bytes())
    require(selected["selected_count"] == 11 and selected["official_generator_calls"] == 0, "new preparation scope")
    require(selected["runtime"]["node"] == "v" + PINS["target"]["node"], "actual Node version")
    environment_present = any(field["name"] == "environment_setup_commit" for field in selected["input_schema"])
    require(not environment_present and "environment_setup_commit" not in selected["columns_decoded"],
            "actual fixed source has an absent environment column")
    panel = {"schema": "hepta.official-testspec-fixed-panel.v1",
             "preparation_source": PINS["source_preparation_commit"], "source": selected["source"],
             "selection_rule": selected["selection_rule"], "original_rows": selected["original_rows"],
             "original_schema_valid_rows": selected["original_schema_valid_rows"],
             "original_schema_invalid_rows": selected["original_schema_invalid_rows"],
             "environment_setup_commit_column_present": environment_present, "repositories": selected["repositories"]}
    panel_raw = (json.dumps(panel, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    save("REGENERATED_FIXED_PANEL.json", panel_raw)
    require(identity(panel_raw) == PINS["original_preparation"]["fixed_panel"], "deterministic panel identity")
    for index, pin in enumerate(PINS["resources"]):
        _, record = download(f"resource-{index:02d}.body", pin["url"], 65536, status=pin["status"], pin=pin)
        require(record["final_url_without_query"] == pin["url"] and record["content_type"] == pin["content_type"], "resource redirect/type")
    dependencies()
    require(not any(name == "swebench" or name.startswith("swebench.") for name in sys.modules), "official package was imported")
    command("repository-format", ["just", "fmt", "--base", PINS["source_preparation_commit"]], cwd=ROOT / "codex-rs")
    command("blob-policy", ["python", "scripts/check_blob_size.py", "--base", PINS["source_preparation_commit"],
                            "--head", "HEAD", "--allowlist", ".github/blob-size-allowlist.txt"])
    after = snapshot("SOURCE_AFTER")
    require(before == after, "source identity changed")
    status = "PREPARATION_COMPLETE_NOT_GENERATOR_QUALIFICATION"
except Exception:
    save("FAILURE.txt", traceback.format_exc().encode())
    print(traceback.format_exc())
finally:
    save_json("RESULT.json", {"epoch": "HOSTED_PREPARATION_2", "status": status, "downloaded_bytes": downloaded,
                             "body_budget_charged_bytes": budget_charged,
                             "request_count": len(events), "commands": commands, "wheel_downloads": 0,
                             "planned_dependency_packages": 53, "package_attempts": package_attempts,
                             "official_generator_calls": 0, "task_executions": 0, "model_executions": 0,
                             "docker_executions": 0, "admitted_tasks": 0, "original_local_evidence_available": False})
    files = {str(path.relative_to(OUT)): identity(path.read_bytes()) for path in sorted(OUT.rglob("*")) if path.is_file()}
    save_json("MANIFEST.json", files)
    print(json.dumps({"epoch": "HOSTED_PREPARATION_2", "status": status, "files": len(files)}))
sys.exit(0 if status == "PREPARATION_COMPLETE_NOT_GENERATOR_QUALIFICATION" else 1)
