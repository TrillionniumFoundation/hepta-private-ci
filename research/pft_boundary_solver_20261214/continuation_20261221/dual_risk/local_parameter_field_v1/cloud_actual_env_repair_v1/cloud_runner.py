"""Bounded Colab launcher with a frozen isolated pip zipapp environment repair."""
import os
import sys
sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "2"
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import subprocess
import time
import traceback
import urllib.request
import zipfile

FREEZE = {
    "repository": "TrillionniumFoundation/hepta-private-ci",
    "commit": "fb041a61b1796128090b1babcad745d95bdfdc00",
    "study_prefix": "research/pft_boundary_solver_20261214/continuation_20261221/dual_risk",
    "manifest_path": "local_parameter_field_v1/actual_v1/MANIFEST.json",
    "manifest_sha256": "a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba",
    "candidate_directory": "local_parameter_field_v1/cloud_fit_v1/run_v1",
    "model_id": "EleutherAI/pythia-14m",
    "model_revision": "cf967c0a9a04383db6f7b1108d86b2962634b4ac",
    "model_profile_path": "fresh64/RUNTIME_PROFILE.json",
    "model_profile_sha256": "6bc335e57e100ab6deafb70ac9414f6a8da227dddde320aea529877abb514a76",
    "corpus_repository": "karpathy/char-rnn",
    "corpus_blob": "7dcb3a2d4cc3b48b6283dd46870bfeb78f88aac9",
    "corpus_bytes": 1115394,
    "actual_max_seconds": 120
}
PIP_BOOTSTRAP = {
    "url": "https://bootstrap.pypa.io/pip/zipapp/pip-25.3.pyz",
    "sha256": "e6f15b8635aae29aa2aa3d5c0e5b19d8998f8012664ce091d79ef2ef0d6b25e9",
    "bytes": 1721080, "version": "25.3"
}
PREDECESSOR_WRAPPER_SHA256 = "f01264133c5c38e7d3b24bc987202190876c89907b995798852d2252d9851f83"
TOTAL_SECONDS = 600
WORK_SECONDS = 560
PINS = {"torch": "2.10.0+cpu", "transformers": "4.57.3", "tokenizers": "0.22.2",
        "numpy": "2.3.5", "scipy": "1.17.0"}
FIXED_LOGS = ("SETUP_STDOUT.txt", "SETUP_STDERR.txt", "ACTUAL_STDOUT.txt", "ACTUAL_STDERR.txt")
DOWNLOAD_HELPER = r'''import hashlib,json,pathlib,sys,urllib.request
c=json.loads(sys.argv[1])
request=urllib.request.Request(c['url'],headers={'User-Agent':'pft-frozen-local-field-v1'})
with urllib.request.urlopen(request,timeout=30) as response:
    body=response.read(c['limit']+1)
if len(body)>c['limit']: raise ValueError('download exceeds frozen byte bound')
observed=hashlib.sha256(body).hexdigest()
if c['sha256'] is not None and observed!=c['sha256']:
    raise ValueError('download identity differs')
with pathlib.Path(c['destination']).open('xb') as stream: stream.write(body)
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n", encoding="utf-8")


def relative(name):
    p = Path(name)
    if p.is_absolute() or not p.parts or ".." in p.parts:
        raise ValueError("contained relative path required")
    return p


def main():
    start = time.monotonic()
    deadline = start+WORK_SECONDS
    root = Path.cwd()
    work = root/"local_field_actual_work"
    work.mkdir(exist_ok=False)
    for name in FIXED_LOGS:
        (root/name).write_bytes(b"")
    (work/"WRAPPER_FAILURE.txt").write_bytes(b"")
    record = {"schema": "pft.local-field.colab-actual-wrapper.environment-repair.v1", "completed": False,
        "predecessor_wrapper_sha256": PREDECESSOR_WRAPPER_SHA256,
        "environment_bootstrap": PIP_BOOTSTRAP,
        "all_scientific_checks": False, "automatic_retries": 0, "fit_calls": 0,
        "actual_process_launches": 0, "third_blob_download_attempts": 0,
        "third_blob_decoded": False, "provider_wall_seconds": TOTAL_SECONDS,
        "work_deadline_seconds": WORK_SECONDS, "finalization_reserve_seconds": TOTAL_SECONDS-WORK_SECONDS,
        "phases": [], "downloads": [], "pins": PINS}

    def remaining():
        value = deadline-time.monotonic()
        if value <= 0:
            raise TimeoutError("frozen total work budget exhausted")
        return value

    def command(label, argv, cap, stdout_name="SETUP_STDOUT.txt", stderr_name="SETUP_STDERR.txt", check=True):
        began = time.monotonic()
        row = {"name": label, "timeout_seconds": min(float(cap), remaining())}
        record["phases"].append(row)
        with (root/stdout_name).open("ab") as out, (root/stderr_name).open("ab") as err:
            try:
                result = subprocess.run(argv, stdout=out, stderr=err, timeout=row["timeout_seconds"],
                                        cwd=work, env=os.environ.copy())
                row["returncode"] = result.returncode
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
                raise
            finally:
                row["wall_seconds"] = time.monotonic()-began
        if check and result.returncode != 0:
            raise RuntimeError(label+" failed; retained setup logs contain details")
        return result.returncode

    def download(url, destination, expected_sha256=None, limit=70 << 20):
        began = time.monotonic()
        destination.parent.mkdir(parents=True, exist_ok=True)
        specification = {"url": url, "destination": str(destination),
                         "sha256": expected_sha256, "limit": limit}
        command("download:"+str(destination.relative_to(work)),
            [sys.executable, "-I", "-B", "-c", DOWNLOAD_HELPER, json.dumps(specification)], 90)
        body = destination.read_bytes()
        observed = sha(body)
        if expected_sha256 is not None and observed != expected_sha256:
            raise ValueError("download identity differs: "+str(destination))
        record["downloads"].append({"url": url, "file": str(destination.relative_to(work)),
            "bytes": len(body), "sha256": observed, "wall_seconds": time.monotonic()-began})
        return body

    try:
        if not isinstance(FREEZE, dict):
            raise ValueError("source-only wrapper is not yet bound to the published actual manifest")
        required = {"repository", "commit", "study_prefix", "manifest_path", "manifest_sha256",
            "candidate_directory", "model_id", "model_revision", "model_profile_path",
            "model_profile_sha256", "corpus_repository", "corpus_blob", "corpus_bytes", "actual_max_seconds"}
        if set(FREEZE) != required or not re.fullmatch(r"[0-9a-f]{40}", FREEZE["commit"]):
            raise ValueError("frozen configuration is incomplete")
        if sys.version_info[:2] != (3, 13):
            raise ValueError("this isolated environment contract requires Python 3.13")
        for key in ("manifest_sha256", "model_profile_sha256"):
            if not re.fullmatch(r"[0-9a-f]{64}", FREEZE[key]):
                raise ValueError("invalid frozen digest")
        if not 1 <= FREEZE["actual_max_seconds"] <= 540:
            raise ValueError("bounded actual observation budget required")
        record["freeze"] = FREEZE
        record["launcher_python"] = platform.python_version()
        base = "https://raw.githubusercontent.com/"+FREEZE["repository"]+"/"+FREEZE["commit"]+"/"+FREEZE["study_prefix"].strip("/")+"/"
        study = work/"study"
        manifest_path = study/relative(FREEZE["manifest_path"])
        manifest = json.loads(download(base+FREEZE["manifest_path"], manifest_path, FREEZE["manifest_sha256"], 1 << 20))
        inventory = {}
        for group in ("source_sha256", "input_sha256"):
            for name, expected in manifest[group].items():
                if name in inventory and inventory[name] != expected:
                    raise ValueError("inconsistent manifest identity")
                inventory[name] = expected
        for name, expected in sorted(inventory.items()):
            p = study/relative(name)
            if p == manifest_path:
                if sha(p.read_bytes()) != expected:
                    raise ValueError("manifest self identity differs")
                continue
            download(base+name, p, expected)
        candidate = work/"candidate"
        for name, expected in sorted(manifest["candidate_sha256"].items()):
            download(base+FREEZE["candidate_directory"].rstrip("/")+"/"+name,
                     candidate/relative(name), expected)
        profile_path = study/relative(FREEZE["model_profile_path"])
        if sha(profile_path.read_bytes()) != FREEZE["model_profile_sha256"]:
            raise ValueError("model profile differs")
        profile = json.loads(profile_path.read_text())
        if len(profile["model_files"]) != 6:
            raise ValueError("expected six frozen model files")
        record["source_and_candidate_files_verified"] = True
        save(work/"ENVIRONMENT_PRECHECK.json", {
            "launcher_python": platform.python_version(),
            "launcher_has_venv": importlib.util.find_spec("venv") is not None,
            "launcher_has_ensurepip": importlib.util.find_spec("ensurepip") is not None,
            "launcher_has_pip": importlib.util.find_spec("pip") is not None,
            "uses_ensurepip": False,
            "bootstrap": PIP_BOOTSTRAP})
        environment = work/"venv"
        command("create_isolated_venv_without_pip",
            [sys.executable, "-I", "-B", "-m", "venv", "--without-pip", str(environment)], 20)
        python = str(environment/"bin/python")
        isolation_code = (
            "import json,pathlib,site,sys; expected=pathlib.Path(sys.argv[1]).resolve(); "
            "observed=pathlib.Path(sys.prefix).resolve(); "
            "assert observed==expected and sys.prefix!=sys.base_prefix; "
            "assert site.ENABLE_USER_SITE is False and sys.flags.isolated==1; "
            "cfg=(expected/'pyvenv.cfg').read_text(); "
            "assert 'include-system-site-packages = false' in cfg; "
            "json.dump({'prefix_is_requested':True,'base_prefix_distinct':True,"
            "'user_site_enabled':False,'system_site_packages':False},"
            "open(sys.argv[2],'x'),indent=2,sort_keys=True)")
        command("verify_environment_isolation", [python, "-I", "-B", "-c", isolation_code,
            str(environment), str(work/"ISOLATION_CHECK.json")], 10)
        pip_zipapp = work/"pip-25.3.pyz"
        bootstrap = download(PIP_BOOTSTRAP["url"], pip_zipapp,
            PIP_BOOTSTRAP["sha256"], PIP_BOOTSTRAP["bytes"])
        if len(bootstrap) != PIP_BOOTSTRAP["bytes"]:
            raise ValueError("frozen pip zipapp byte count differs")
        command("verify_bootstrap_version", [python, "-I", "-B", str(pip_zipapp), "--version"], 10)
        pip = [python, "-I", "-B", str(pip_zipapp), "--isolated", "install",
               "--disable-pip-version-check", "--no-input", "--retries", "0",
               "--no-cache-dir", "--only-binary=:all:"]
        command("install_cpu_torch", pip+["torch=="+PINS["torch"], "--index-url", "https://download.pytorch.org/whl/cpu"], 180)
        command("install_fixed_python_packages", pip+[name+"=="+version for name, version in PINS.items() if name != "torch"]+["--index-url", "https://pypi.org/simple"], 120)
        environment_code = ("import importlib,importlib.metadata as m,json,pathlib,platform,sys; "
            "wanted="+repr(PINS)+"; actual={k:m.version(k) for k in wanted}; "
            "assert actual==wanted,(actual,wanted); "
            "inside={k:pathlib.Path(importlib.import_module(k).__file__).resolve().is_relative_to("
            "pathlib.Path(sys.prefix).resolve()) for k in wanted}; "
            "assert all(inside.values()),inside; "
            "json.dump({'python':platform.python_version(),'packages':actual,"
            "'imports_inside_isolated_environment':inside},"
            "open("+repr(str(work/"ENVIRONMENT.json"))+",'x'),indent=2,sort_keys=True)")
        command("verify_installed_versions", [python, "-I", "-B", "-c", environment_code], 20)
        model = work/"model"
        model_base = "https://huggingface.co/"+FREEZE["model_id"]+"/resolve/"+FREEZE["model_revision"]+"/"
        for name, expected in sorted(profile["model_files"].items()):
            download(model_base+name, model/relative(name), expected)
        record["model_files_verified"] = True
        if remaining() < 80:
            raise TimeoutError("insufficient remaining budget before opening third-panel corpus")
        record["third_blob_download_attempts"] = 1
        corpus_url = "https://api.github.com/repos/"+FREEZE["corpus_repository"]+"/git/blobs/"+FREEZE["corpus_blob"]
        envelope = json.loads(download(corpus_url, work/"corpus_blob.json", limit=2 << 20))
        if envelope.get("sha") != FREEZE["corpus_blob"] or envelope.get("encoding") != "base64":
            raise ValueError("frozen corpus blob envelope differs")
        corpus = base64.b64decode("".join(envelope["content"].split()), validate=True)
        if len(corpus) != FREEZE["corpus_bytes"] or envelope.get("size") != len(corpus):
            raise ValueError("frozen corpus byte count differs")
        git_blob = hashlib.sha1(("blob "+str(len(corpus))+"\0").encode()+corpus).hexdigest()
        if git_blob != FREEZE["corpus_blob"]:
            raise ValueError("frozen corpus Git blob identity differs")
        corpus_path = work/"corpus.txt"
        corpus_path.write_bytes(corpus)
        record["third_blob_decoded"] = True
        record["corpus_sha256"] = sha(corpus)
        actual_seconds = min(FREEZE["actual_max_seconds"], int(remaining()-10))
        if actual_seconds < 1:
            raise TimeoutError("no actual observation budget remains")
        record["actual_seconds_requested"] = actual_seconds
        output = work/"actual_results"
        argv = [python, "-B", str(manifest_path.parent/"run.py"),
            "--manifest-sha256", FREEZE["manifest_sha256"], "--candidate-dir", str(candidate),
            "--model-path", str(model), "--corpus", str(corpus_path), "--output", str(output),
            "--max-seconds", str(actual_seconds)]
        record["actual_process_launches"] = 1
        record["actual_returncode"] = command("actual_model_observations", argv,
            actual_seconds+5, "ACTUAL_STDOUT.txt", "ACTUAL_STDERR.txt", check=False)
        completion_path = output/"COMPLETION.json"
        if completion_path.is_file():
            completion = json.loads(completion_path.read_text())
            record["completed"] = completion.get("completed") is True
            record["all_scientific_checks"] = completion.get("all_scientific_checks") is True
        if record["actual_returncode"] != 0:
            raise RuntimeError("actual process returned nonzero; all partial outputs are retained")
    except BaseException as error:
        record["error_type"] = type(error).__name__
        record["error"] = str(error)
        (work/"WRAPPER_FAILURE.txt").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        save(work/"DOWNLOAD_RECEIPT.json", record["downloads"])
        retained = [work/"WRAPPER_FAILURE.txt", work/"DOWNLOAD_RECEIPT.json"]
        for name in ("ENVIRONMENT_PRECHECK.json", "ISOLATION_CHECK.json", "ENVIRONMENT.json"):
            if (work/name).is_file():
                retained.append(work/name)
        if (work/"actual_results").is_dir():
            retained += sorted(p for p in (work/"actual_results").rglob("*") if p.is_file())
        retained += [root/name for name in FIXED_LOGS]
        inventory = [{"name": str(p.relative_to(work)) if p.is_relative_to(work) else p.name,
            "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in retained]
        save(work/"BUNDLE_FILES.json", inventory)
        with zipfile.ZipFile(root/"BUNDLE.zip", "x", compression=zipfile.ZIP_DEFLATED) as bundle:
            for p, row in zip(retained, inventory):
                bundle.write(p, row["name"])
            bundle.write(work/"BUNDLE_FILES.json", "BUNDLE_FILES.json")
        record["bundle"] = {"bytes": (root/"BUNDLE.zip").stat().st_size,
            "sha256": sha((root/"BUNDLE.zip").read_bytes())}
        record["logs"] = {name: {"bytes": (root/name).stat().st_size,
            "sha256": sha((root/name).read_bytes())} for name in FIXED_LOGS}
        record["wrapper_wall_seconds"] = time.monotonic()-start
        record["wrapper_exceeded_work_budget"] = record["wrapper_wall_seconds"] > WORK_SECONDS
        save(root/"TASK_RECEIPT.json", record)
        print(json.dumps({"completed": record["completed"],
            "all_scientific_checks": record["all_scientific_checks"],
            "error_type": record.get("error_type"), "bundle_sha256": record["bundle"]["sha256"]}))


if __name__ == "__main__":
    main()
