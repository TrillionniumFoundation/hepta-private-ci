"""Build a small Colab bootstrap with commit-pinned, hash-verified public inputs."""
import argparse
import hashlib
import json
from pathlib import Path


SOURCE_COMMIT = "9a088db4b69e9ffe791825c56b9395c5f6b4835f"
R1_COMMIT = "eb2b6f88976e225af4990f8b0408251a4d9d27e3"
BASE = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
QUALIFICATION = "/qualification/pft-single-input-20261213/"
SOURCES = {
    "field.py": "2ca99a736afc8e9900cc497ea91f5c11ad350181528b4783d969e12e78ca7933",
    "live.py": "9f8947092fa90b442d072d449e0a14bc32c48849a635e3f7c40c9e7027ed8a45",
    "token_field.py": "50d113139e974c46037430e800b678a42768fde162b8b8f0880e7f048eb3a82b",
    "token_live.py": "46f19096dd7ba454a11246817fa29501898f85eda9999383c590fdcba46640bf",
    "TOKEN_FIELD_PROTOCOL.md": "9f59562fce21d79a8a440173b5ede58566ff6eac8bf0c4c6ad091328e45c56d3",
}
INPUTS = {
    "fresh_training.npz": ("fresh_training.npz", 862163,
        "7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82"),
    "r1_results.json": ("results.json", 186583,
        "cf436a6768d6327909137b4fbe057e758f3499bb7c194cace1b6e3883c04efd9"),
    "r1_task.json": ("task.json", 17403,
        "a1104fd2fa118af1c457d97798077f72163ed327e5b8404ecab1f587da32c4a1"),
}
ARTIFACTS = ["token_results.json", "token_selection.json", "submitted_source.json",
             "token_artifacts_manifest.json", "token_artifacts.zip"]

TEMPLATE = r'''import os,sys,json,hashlib,tempfile,subprocess,runpy,traceback,time,urllib.request,zipfile
from pathlib import Path
FILES = json.loads(__FILES__)
SOURCE_COMMIT = __SOURCE_COMMIT__
R1_COMMIT = __R1_COMMIT__
RANK_FILES = ["token_field_r%d.npz" % rank for rank in [0,16,64,128,183]]
MANDATORY = ["token_results.json", "token_selection.json", "submitted_source.json"]
def digest(data):
    return hashlib.sha256(data).hexdigest()
try:
    bootstrap_started = time.perf_counter()
    os.environ["USE_TF"] = "0"
    os.environ["USE_FLAX"] = "0"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    initial_cwd = Path.cwd()
    planned = MANDATORY + RANK_FILES + ["token_artifacts.zip", "token_artifacts_manifest.json"]
    if any(Path(name).exists() for name in planned):
        raise RuntimeError("Task output exists; refusing to mix cloud executions")
    root = Path(tempfile.mkdtemp(prefix="pft-token-source-"))
    downloads = []
    for name,item in FILES.items():
        if Path(name).name != name:
            raise RuntimeError("Invalid staged input name")
        begin = time.perf_counter()
        with urllib.request.urlopen(item["url"], timeout=90) as response:
            if response.status != 200:
                raise RuntimeError("Public input did not return HTTP 200: " + name)
            data = response.read(item["bytes"] + 1)
        if len(data) != item["bytes"] or digest(data) != item["sha256"]:
            raise RuntimeError("Public input identity mismatch: " + name)
        path = root / name
        path.write_bytes(data)
        path.chmod(0o444)
        downloads.append({"name":name,"bytes":len(data),"sha256":digest(data),
                          "url":item["url"],"seconds":time.perf_counter()-begin})
        print(json.dumps({"stage":"bootstrap_file_verified","file":name,
                          "bytes":len(data),"sha256":digest(data)}),flush=True)
    packages = ["transformers==4.57.3", "tokenizers==0.22.1", "safetensors>=0.4.3",
                "threadpoolctl>=3.2", "librosa>=0.10.2"]
    begin = time.perf_counter()
    install = subprocess.run([sys.executable,"-m","pip","install","--quiet",*packages],
                             text=True,capture_output=True,timeout=360)
    dependency_seconds = time.perf_counter()-begin
    if install.returncode:
        raise RuntimeError("Dependency install failed: " + install.stderr[-3000:])
    submitted = {"schema":"hepta.pft.token-bootstrap.submission.v1",
        "worker_source_sha256":digest(Path(__file__).read_bytes()),
        "source_commit":SOURCE_COMMIT,"r1_input_commit":R1_COMMIT,
        "files":{name:item["sha256"] for name,item in FILES.items()},
        "file_bytes":{name:item["bytes"] for name,item in FILES.items()},
        "downloads":downloads,"dependency_install_seconds":dependency_seconds,
        "bootstrap_seconds_before_science":time.perf_counter()-bootstrap_started,
        "fitting_input":"fresh_training.npz",
        "replay_metadata":["r1_results.json","r1_task.json"],
        "entrypoint":"token_live.py"}
    Path("submitted_source.json").write_text(json.dumps(submitted,indent=2)+"\n")
    sys.path.insert(0,str(root))
    runpy.run_path(str(root/"token_live.py"),run_name="__main__")
    if Path.cwd() != initial_cwd:
        raise RuntimeError("Worker changed provider artifact directory")
    for name,item in FILES.items():
        if digest((root/name).read_bytes()) != item["sha256"]:
            raise RuntimeError("Staged source or input changed: " + name)
    report = json.loads(Path("token_results.json").read_text())
    expected_fields = report["field_artifact_sha256"]
    if not set(expected_fields).issubset(RANK_FILES):
        raise RuntimeError("Unexpected field artifact name")
    for name in RANK_FILES:
        if Path(name).exists() != (name in expected_fields):
            raise RuntimeError("Field file and scientific artifact record differ: " + name)
    entries = []
    for name in MANDATORY + sorted(expected_fields):
        path = Path(name)
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("Nonregular scientific artifact: " + name)
        data = path.read_bytes()
        actual = digest(data)
        if name in expected_fields and actual != expected_fields[name]:
            raise RuntimeError("Scientific field artifact hash mismatch: " + name)
        entries.append({"path":name,"bytes":len(data),"sha256":actual})
    manifest = {"schema":"hepta.pft.token-artifact-bundle.v1","files":entries,
                "expected_rank_files":RANK_FILES,
                "not_produced_rank_files":sorted(set(RANK_FILES)-set(expected_fields)),
                "not_produced_reason_source":"token_results.json rejected candidate records",
                "scope":"Only explicitly owned scientific outputs are packaged"}
    Path("token_artifacts_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    with zipfile.ZipFile("token_artifacts.zip","x",compression=zipfile.ZIP_DEFLATED) as archive:
        for name in [item["path"] for item in entries] + ["token_artifacts_manifest.json"]:
            archive.writestr(name,Path(name).read_bytes())
    print(json.dumps({"stage":"bootstrap_artifacts_bound","files":len(entries),
                      "archive_bytes":Path("token_artifacts.zip").stat().st_size,
                      "archive_sha256":digest(Path("token_artifacts.zip").read_bytes())}),flush=True)
except Exception:
    Path("failure.json").write_text(json.dumps({"traceback":traceback.format_exc()},indent=2)+"\n")
    raise
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    files = {}
    for name, expected in SOURCES.items():
        data = (here/name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError("Committed source identity mismatch: " + name)
        if name.endswith(".py"):
            compile(data, name, "exec")
        files[name] = {"bytes":len(data), "sha256":expected, "role":"source",
                       "url":BASE+SOURCE_COMMIT+QUALIFICATION+name}
    for name, (original,size,expected) in INPUTS.items():
        files[name] = {"bytes":size,"sha256":expected,"role":"training" if name.endswith(".npz") else "replay_metadata",
                       "url":BASE+R1_COMMIT+QUALIFICATION+"evidence/r1/"+original}
    source = TEMPLATE.replace("__FILES__",repr(json.dumps(files,sort_keys=True))).replace(
        "__SOURCE_COMMIT__",repr(SOURCE_COMMIT)).replace("__R1_COMMIT__",repr(R1_COMMIT)).encode()
    compile(source, str(args.output), "exec")
    if len(source) > 262144:
        raise RuntimeError("Bootstrap exceeds the installed Colab source limit")
    manifest = {"schema":"hepta.pft.token-bootstrap.freeze.v1",
                "worker":args.output.name,"worker_bytes":len(source),
                "worker_sha256":hashlib.sha256(source).hexdigest(),
                "source_commit":SOURCE_COMMIT,"r1_input_commit":R1_COMMIT,"files":files,
                "declared_artifacts":ARTIFACTS,"optional_failure_artifact":"failure.json",
                "colab":{"source_max_bytes":262144,"source_fits":True,
                          "requested_timeout_seconds":600,"network":"provider_default",
                          "explicit_internet_flag":False,"private_input_manifest":False},
                "collection":"Three scientific JSON files plus full task-owned rank outputs in a hash-manifested ZIP; provider stdout/stderr collected separately"}
    args.output.write_bytes(source)
    destination = args.output.with_suffix(".manifest.json")
    destination.write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps({"worker":str(args.output),"manifest":str(destination),
                      "bytes":len(source),"sha256":manifest["worker_sha256"],
                      "colab_source_fits":True}))


if __name__ == "__main__":
    main()
