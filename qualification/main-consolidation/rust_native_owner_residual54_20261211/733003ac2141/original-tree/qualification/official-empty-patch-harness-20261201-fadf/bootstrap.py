"""Read original artifacts and install the same 53 wheels without network resolution."""
import ensurepip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import zipfile

from fixed_inputs import REPOSITORY, ROOT, read_frozen
from host_commands import require, save_json
from original_artifacts import OriginalArtifacts

ORIGINAL = REPOSITORY/"qualification/official-testspec-generation-20261201-fadf"


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def manifest(archive, count):
    names = archive.namelist()
    expected = json.loads(archive.read("MANIFEST.json"))
    require(len(names)==len(set(names))==count+1 and len(expected)==count
            and set(names)==set(expected)|{"MANIFEST.json"},"entire original archive manifest")
    require(sum(item.file_size for item in archive.infolist())<=512*1024**2,"original expanded bound")
    for name,pin in expected.items():
        require(identity(archive.read(name))==pin,"original archive member: "+name)


def write(path, raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)


def _prepare(work, output, commands, deadline):
    baseline, frozen = read_frozen()
    require(sys.version_info[:3]==(3,12,8),"same fixed CPython version")
    work.mkdir(mode=0o700)
    (work/"wheels").mkdir()
    (work/"inputs").mkdir()
    for parent in [work,*work.parents]:
        require(not (parent/".env").exists(),"no ancestor dotenv input to original package imports")
    reader = OriginalArtifacts(output/"original-artifacts",deadline)
    originals = {}
    for name,pin in baseline["artifacts"].items():
        originals[name] = reader.read(name,pin)
    with zipfile.ZipFile(originals["evidence"]) as archive:
        manifest(archive,659)
        for name,pin in baseline["generated_members"].items():
            raw = archive.read("generation/row-1957/"+name)
            require(identity(raw)==pin,"same original selected TestSpec and script")
            write(work/"inputs"/name,raw)
        prepared_raw = archive.read("SOURCE/qualification/official-testspec-generation-20261201-fadf/evidence-epoch2/ORIGINAL.zip")
        require(prepared_raw==(ORIGINAL/"evidence-epoch2/ORIGINAL.zip").read_bytes()
                and identity(prepared_raw)==frozen["prepared_artifact"],"original preparation bytes bound to source tree")
    with zipfile.ZipFile(io.BytesIO(prepared_raw)) as prepared:
        manifest(prepared,238)
        write(work/"requirements.lock",prepared.read("requirements.lock"))
        source_raw = prepared.read("responses/official-source.zip")
        prettier_raw = prepared.read("responses/prettier.tgz")
    require(identity(source_raw)=={"bytes":frozen["official"]["archive_bytes"],
            "sha256":frozen["official"]["archive_sha256"]},"original complete official archive")
    with zipfile.ZipFile(io.BytesIO(source_raw)) as source:
        prefix = "SWE-Bench-Fork-"+frozen["official"]["commit"]+"/"
        actual = {item.filename for item in source.infolist() if not item.is_dir()}
        require(actual=={prefix+name for name in frozen["official"]["files"]},"all 97 official files")
        for name,pin in frozen["official"]["files"].items():
            raw = source.read(prefix+name)
            blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            require(len(raw)==pin["bytes"] and blob==pin["git_blob"],"original official Git source")
            write(work/"official-source"/name,raw)
    with zipfile.ZipFile(originals["wheels"]) as archive:
        require(len(archive.namelist())==len(set(archive.namelist()))==53
                and set(archive.namelist())=={pin["filename"] for pin in frozen["packages"].values()},"exact 53 wheel originals")
        for name,pin in sorted(frozen["packages"].items()):
            raw = archive.read(pin["filename"])
            require(identity(raw)=={key:pin[key] for key in ["bytes","sha256"]},"same actual wheel "+name)
            write(work/"wheels"/pin["filename"],raw)
    pip_pin = frozen["packages"]["pip"]
    bundled = Path(ensurepip.__file__).parent/"_bundled"/pip_pin["filename"]
    require(identity(bundled.read_bytes())=={key:pip_pin[key] for key in ["bytes","sha256"]},
            "actual bundled bootstrap equals original fixed pip")
    save_json(output/"BOOTSTRAP_PIP.json",{"path":str(bundled),**identity(bundled.read_bytes()),
              "ensurepip_module":identity(Path(ensurepip.__file__).read_bytes()),"python":sys.version})
    with tarfile.open(fileobj=io.BytesIO(prettier_raw),mode="r:gz") as archive:
        archive.extractall(work/"prettier",filter="data")
    commands.run("prettier-check",["node",str(work/"prettier/package/bin/prettier.cjs"),"--check",
        str(ROOT/"*.json"),str(ROOT/"*.md"),str(ROOT/"preparation/README.md"),
        str(REPOSITORY/".github/workflows/hepta-official-empty-patch-harness.yml")],work)
    original = ORIGINAL/"generation"
    controls = json.loads(commands.run("original-wheel-controls",[sys.executable,"-B",str(original/"wheel_payload_controls.py")],work))
    require(controls["status"]=="WHEEL_PAYLOAD_CONTROLS_PASS" and controls["controls_passed"]==12
            and controls["fixture_script_executions"]==0,"same 12 pure controls")
    commands.run("create-venv",[sys.executable,"-B","-m","venv",str(work/"venv")],work,timeout=120)
    python = str(work/"venv/bin/python")
    commands.run("install-fixed-wheels",[python,"-B","-m","pip","--isolated","install","--no-index",
        "--no-cache-dir","--no-compile","--only-binary=:all:","--require-hashes","--force-reinstall",
        "--find-links",str(work/"wheels"),"-r",str(work/"requirements.lock")],work,timeout=180)
    commands.run("verify-original-payloads",[python,"-B",str(original/"verify_dependencies.py"),str(work)],work,timeout=180)
    result = json.loads((work/"dependency-verification/RESULT.json").read_bytes())
    require(result["status"]=="FIXED_WHEEL_AND_INSTALLED_PAYLOADS_VERIFIED" and result["planned_packages"]==53
            and result["packages_verified"]==53 and result["payload_files_verified"]==6682
            and result["script_payloads_verified"]==4,"complete original installation verifier denominator")
    commands.run("pip-check",[python,"-B","-m","pip","--isolated","check"],work)
    save_json(output/"BOOTSTRAP_RESULT.json",{"status":"ORIGINAL_INPUTS_AND_INSTALLED_PAYLOADS_VERIFIED",
              "packages":53,"payloads":6682,"script_bodies":4,"pure_controls":12,
              "network":reader.records,"network_charged_bytes":reader.charged,
              "official_generator_calls":0,"task_calls":0,"selected_task_replacements":0})
    return python


def prepare(work, output, commands, deadline):
    outer_deadline = commands.deadline
    require(deadline<=outer_deadline,"bootstrap cannot extend the outer budget")
    commands.deadline = deadline
    try:
        return _prepare(work,output,commands,deadline)
    finally:
        commands.deadline = outer_deadline
