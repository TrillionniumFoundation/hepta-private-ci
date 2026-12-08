"""Prepare final metadata after review authorization; never run science.

This script is prepared but has not been invoked. It refuses different draft
bytes and copies every scientific/input member unchanged into a new tree.
"""
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile


HERE = Path(__file__).resolve().parent
DRAFT = HERE/"finite_catalog_qualification_draft_v1_bundle"
FINAL = HERE/"finite_catalog_qualification_v1_bundle"
ARCHIVE = HERE/"finite_catalog_qualification_v1.tar.gz"
DRAFT_PROTOCOL = "d27be4779bfbecfcea5ad9c2553c71315994b03d205c2d47e715b4c9cf5dc10b"
DRAFT_SOURCE = "3fb7b818c72b62711a8a1695d89dfaeb55221428694e2b0df3fb1f6ec8216e25"
DRAFT_PLAN = "21ab4db6b3cfe0d72183e29fd750c94ef0a6a5c9c0250225bf77884286795cf7"
DRAFT_ARCHIVE = "d18ab30f9fbb653d186cc2c3ca2b0bb4bac5ac34a797ac7d5afbebb02aa79df0"
PREFIX = "finite-catalog-qualification-v1/"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    with Path(path).open("x") as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False); stream.write("\n")


def contract(path,name):
    spec = importlib.util.spec_from_file_location(name,path)
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
    assert "torch" not in sys.modules
    return value


def main():
    c = contract(DRAFT/"source/finite_catalog_qualification_contract_v1.py","reviewed_catalog_draft")
    assert sha(DRAFT/"FINITE_CATALOG_PROTOCOL_V1.json") == DRAFT_PROTOCOL
    assert sha(DRAFT/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json") == DRAFT_SOURCE
    assert sha(DRAFT/"EXECUTION_PLAN.json") == DRAFT_PLAN
    assert sha(HERE/"finite_catalog_qualification_draft_v1.tar.gz") == DRAFT_ARCHIVE
    previous = json.loads((DRAFT/"FINITE_CATALOG_PROTOCOL_V1.json").read_bytes())
    assert previous["status"] == "draft_not_authorized_for_scientific_execution"
    c.verify_source(DRAFT/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json",previous)
    c.verify_inputs(DRAFT/"inputs",previous)
    original_files = c.inventory(DRAFT)
    expected = json.loads((HERE/"CATALOG_DRAFT_STATIC_ADMISSION.json").read_bytes())["files"]
    assert original_files == expected and len(original_files) == 19
    FINAL.mkdir(exist_ok=False)
    mutable = {"FINITE_CATALOG_PROTOCOL_V1.json","EXECUTION_PLAN.json","README.md"}
    for name in original_files:
        if name not in mutable:
            destination = FINAL/name; destination.parent.mkdir(parents=True,exist_ok=True)
            with destination.open("xb") as stream:
                stream.write((DRAFT/name).read_bytes())
            assert sha(destination) == original_files[name]["sha256"]
    protocol = {**previous,"status":"sealed_before_scientific_execution"}
    write(FINAL/"FINITE_CATALOG_PROTOCOL_V1.json",protocol)
    protocol_pin = sha(FINAL/"FINITE_CATALOG_PROTOCOL_V1.json")
    write(FINAL/"EXECUTION_PLAN.json",{"schema":c.PROFILE+".execution-plan", "protocol_sha256":protocol_pin,
        "source_manifest_sha256":DRAFT_SOURCE,"tasks":c.task_rows(protocol_pin)})
    readme = (DRAFT/"README.md").read_text().replace(
        "qualification: unexecuted draft","qualification: sealed, unexecuted science")
    readme = readme.replace("This draft cannot execute. A later science seal still needs", "This science seal needs")
    with (FINAL/"README.md").open("x") as stream:
        stream.write(readme)
    final = contract(FINAL/"source/finite_catalog_qualification_contract_v1.py","sealed_catalog_contract")
    final.read_protocol(FINAL/"FINITE_CATALOG_PROTOCOL_V1.json",protocol_pin)
    final.verify_source(FINAL/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json",protocol)
    final.verify_inputs(FINAL/"inputs",protocol)
    files = final.inventory(FINAL)
    changed = [name for name in files if files[name] != original_files[name]]
    assert set(files) == set(original_files) and set(changed) == mutable
    assert {key for key in protocol if protocol[key] != previous[key]} == {"status"}
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer,mode="wb",filename="",mtime=0) as compressor:
        with tarfile.open(fileobj=compressor,mode="w|",format=tarfile.USTAR_FORMAT) as archive:
            for name in files:
                data = (FINAL/name).read_bytes(); member = tarfile.TarInfo(PREFIX+name)
                member.size = len(data); member.mode = 0o644; member.mtime = 0
                archive.addfile(member,io.BytesIO(data))
    with ARCHIVE.open("xb") as stream:
        stream.write(buffer.getvalue())
    with tarfile.open(ARCHIVE,"r:gz") as archive:
        members = archive.getmembers()
        assert len(members) == len(files) and all(member.isfile() for member in members)
        assert {member.name for member in members} == {PREFIX+name for name in files}
        assert all(archive.extractfile(member).read() == (FINAL/member.name.removeprefix(PREFIX)).read_bytes() for member in members)
    assert "torch" not in sys.modules
    receipt = {"schema":c.PROFILE+".final-seal", "status":"sealed_not_dispatched",
        "original_draft_protocol_sha256":DRAFT_PROTOCOL,"original_draft_archive_sha256":DRAFT_ARCHIVE,
        "source_manifest_sha256":DRAFT_SOURCE,"protocol_sha256":protocol_pin,
        "execution_plan_sha256":sha(FINAL/"EXECUTION_PLAN.json"),"archive_sha256":sha(ARCHIVE),
        "archive_bytes":ARCHIVE.stat().st_size,"archive_regular_members":len(files),"files":files,
        "only_changed_archive_members":changed,"only_changed_protocol_field":"status",
        "all_eleven_scientific_modules_and_four_inputs_unchanged":True,"pure_stdlib_final_admission_passed":True,
        "provider_dispatch_authorized_by_this_script":False,"Torch_imports":0,"data_constructor_calls":0,
        "random_draws":0,"neural_calls":0,"provider_calls":0,"optimizer_updates":0}
    write(HERE/"CATALOG_FINAL_SCIENCE_SEAL.json",receipt)
    print(json.dumps({key:value for key,value in receipt.items() if key != "files"},indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
