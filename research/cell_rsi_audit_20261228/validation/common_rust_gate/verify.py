"""Verify the published common Rust test receipts; do not run tests or load the CLI."""
from pathlib import Path, PurePosixPath
import gzip
import hashlib
import io
import json
import tarfile
import xml.etree.ElementTree as ET

PREFIX = "research/cell_rsi_audit_20261228/validation/common_rust_gate/"
HERE = Path(__file__).resolve().parent

def need(ok, message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def local(name):
    need(name.startswith(PREFIX), "outside package")
    rel = PurePosixPath(name[len(PREFIX):])
    need(not rel.is_absolute() and ".." not in rel.parts, "unsafe path")
    path = HERE.joinpath(*rel.parts)
    need(not path.is_symlink(), "symlink file")
    return path

def doc(name):
    return json.loads((HERE / name).read_bytes())

def main():
    manifest = doc("PUBLIC_FILES.json")
    paths = []
    for row in manifest["files"]:
        need(identity(local(row["path"]).read_bytes()) == {k:row[k] for k in ("bytes","sha256")}, "public file identity: "+row["path"])
        need(row["bytes"] <= 512000, "public blob ceiling")
        paths.append(row["path"])
    need(len(paths) == len(set(paths)), "duplicate public paths")
    advertised = set(paths) | {PREFIX+"PUBLIC_FILES.json"}
    need(advertised == set(manifest["publish_paths"]), "exact advertised publish paths")
    actual = {PREFIX+p.relative_to(HERE).as_posix() for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    need(actual == advertised, "unexpected or missing public package file")
    archive = doc("ARCHIVE.json")
    packed = b"".join(local(row["path"]).read_bytes() for row in archive["parts"])
    need(identity(packed) == archive["compressed_identity"], "compressed archive identity")
    body = gzip.decompress(packed)
    need(identity(body) == archive["tar_identity"], "tar identity")
    members = {}
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:") as tar:
        for member in tar:
            need(member.isfile() and member.name not in members, "nonregular or duplicate member")
            part=PurePosixPath(member.name)
            need(not part.is_absolute() and ".." not in part.parts, "unsafe member")
            members[member.name]=tar.extractfile(member).read()
    need(set(members)=={r["logical_path"] for r in archive["members"]}, "archive inventory")
    for row in archive["members"]:
        need(identity(members[row["logical_path"]]) == row["public"], "projected member identity")
    original = json.loads(members["attempts/011-common-rust-gate/RESULT.json"])
    recovered = json.loads(members["attempts/014-common-rust-receipt-recovery/RESULT.json"])
    current = json.loads(members["attempts/015-common-cli-and-capture-gate/RESULT.json"])
    need(original["passed"] is False and original["process"]["returncode"] == 0 and original["junit"]["fresh"] is False, "original collector failure retained")
    need(recovered["new_test_invocations"] == 0 and recovered["original_collector_returncode"] == 1 and recovered["standard_command_returncode"] == 0, "read-only receipt recovery scope")
    expected_packages={"codex-hepta-agentd":331,"codex-hepta-ndu":159,"codex-hepta-bellman-operator":65}
    counts={}
    x=ET.fromstring(members["attempts/014-common-rust-receipt-recovery/junit.xml"])
    cases=x.findall(".//testcase")
    need(len(cases)==555 and not x.findall(".//failure") and not x.findall(".//error"), "555 successful test cases")
    for suite in x.findall("testsuite"):
        package=suite.attrib["name"].split("::")[0]
        counts[package]=counts.get(package,0)+len(suite.findall("testcase"))
    need(counts==expected_packages and recovered["by_package"]==counts, "per-package counts")
    x3=ET.fromstring(members["attempts/015-common-cli-and-capture-gate/junit.xml"])
    need(len(x3.findall(".//testcase"))==3 and not x3.findall(".//failure") and not x3.findall(".//error"), "three current-CLI successes")
    need(current["passed"] is True and current["sources_and_isolated_cli_unchanged"] is True, "current CLI supplement")
    source=json.loads(members["attempts/011-common-rust-gate/SOURCE_FREEZE.json"])
    after=json.loads(members["attempts/011-common-rust-gate/SOURCE_UNCHANGED.json"])
    need(source["head"]=="e5015a496f2f9a67975d40cd446439ed45cc4730" and source["tree"]=="28f702573e913d65b9075daa180a4c0f6dc6ee8d", "frozen common source")
    need(source["configuration_inputs"]==after["configuration_inputs"] and after["unchanged"] is True, "unchanged gate configuration")
    need(hashlib.sha256(members["attempts/011-common-rust-gate/SOURCE_INDEX.txt"]).hexdigest()==source["source_index_sha256"], "exact source index")
    need(members["attempts/010-common-rust-local-recovery/source_index.stdout.txt"]==members["attempts/011-common-rust-gate/SOURCE_INDEX.txt"], "checkout and gate index agree")
    binding=json.loads(members["attempts/015-common-cli-and-capture-gate/CURRENT_CLI_BINDING.json"])
    need(binding["sha256"]==current["current_cli_sha256"]=="d6396519453ab3a75031d2c1435389d8cd68c7f4cae7a4b804ab853e697db949", "current CLI identity")
    need(binding["copy_matches_compiler_output"] is True and binding["cargo_cli_artifact"]["fresh"] is False, "actual newly built CLI")
    artifacts=[json.loads(line) for line in members["attempts/015-common-cli-and-capture-gate/cli_build.stdout.jsonl"].splitlines() if line.strip()]
    need(any(r.get("reason")=="compiler-artifact" and r.get("target",{}).get("name")=="codex_hepta_ndu" and r.get("fresh") is False for r in artifacts), "actual NDU dependency build")
    need(recovered["console_skipped"]==6 and recovered["junit_skipped"]==0, "skip scope")
    need(b"555 passed, 6 skipped" in members["attempts/011-common-rust-gate/just_test.stderr.txt"], "full nextest summary")
    summary=doc("GATES.json")
    need(summary["distinct_tests_executed"]==555 and summary["current_cli_rechecks"]==3 and summary["total_test_case_executions"]==558, "distinct versus repeated count")
    print(json.dumps({"passed":True,"public_files":len(advertised),"archive_members":len(members),"distinct_tests":555,"current_cli_rechecks":3,"original_collector_failure_preserved":True,"new_test_invocations":0},sort_keys=True))

if __name__=="__main__":
    main()
