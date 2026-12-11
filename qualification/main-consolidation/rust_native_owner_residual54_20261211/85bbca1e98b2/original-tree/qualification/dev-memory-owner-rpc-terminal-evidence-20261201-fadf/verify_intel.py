"""Recheck the saved fixed failed B Intel artifact without network or archive execution."""
import argparse, hashlib, io, json, os, re, stat, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

def require(value, message):
    if not value: raise ValueError(message)
def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())
def parse(raw):
    def pairs(rows):
        result={}
        for key,value in rows:
            require(key not in result,"duplicate JSON key")
            result[key]=value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
def save(path,raw):
    with path.open("xb") as stream: stream.write(raw)
def js(value):
    return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--archive",type=Path,required=True)
parser.add_argument("--git-source",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
data={"artifacts":[dict(id=15515603889,job=142811264027,bytes=1066399,
    sha256="99fef3f65ae6c35110c22b3319ffaa6570b697a3516fa5b5c39c95dcb95c9682")]}
meta=parse(args.git_source.read_bytes())
require(meta["source_commit"]=="b1785f328b5a99da77b50b1e8ffd09023b7959e2" and
        meta["source_tree"]=="466b10d3161a619d7152947c425486241b42472c" and
        meta["git_tree_entries"]==12732 and meta["truncated"] is False and
        len(meta["files"])==159,"fixed source metadata")
root=args.output.resolve()
root.mkdir(mode=0o700,parents=False,exist_ok=False)
save(root/"SOURCE_GIT_INPUT.json",js(meta))
save(root/"reader.py",Path(__file__).read_bytes())
fixed = [(15515603889,142811264027,1066399,"99fef3f65ae6c35110c22b3319ffaa6570b697a3516fa5b5c39c95dcb95c9682")]
require([tuple(row[key] for key in ("id","job","bytes","sha256")) for row in data["artifacts"]]==fixed,
        "exact failed artifacts differ")
results=[]
for row in data["artifacts"]:
    folder=root/str(row["id"])
    folder.mkdir(mode=0o700)
    try:
        raw=args.archive.read_bytes()
        require(len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"],"fixed ZIP bytes")
        save(folder/"ORIGINAL.zip",raw)
        archive=zipfile.ZipFile(io.BytesIO(raw))
        infos=archive.infolist()
        require(len(infos)<=512 and sum(item.file_size for item in infos)<=32*1024*1024,"archive bound")
        files={}
        for item in infos:
            name=item.filename
            path=PurePosixPath(name)
            require(name not in files and not item.is_dir() and not path.is_absolute() and
                    ".." not in path.parts and path.as_posix()==name and "\\" not in name and
                    not item.flag_bits&1 and not stat.S_ISLNK(item.external_attr>>16),"archive name")
            files[name]=archive.read(item)
        prefix="dev-memory-owner-rpc-native/"
        require(all(name.startswith(prefix) or name=="owner-tmp-controls.log" for name in files),"outer scope")
        inner={name[len(prefix):]:value for name,value in files.items() if name.startswith(prefix)}
        manifest=parse(inner["MANIFEST.json"])
        require(set(manifest)==set(inner)-{"MANIFEST.json"},"manifest denominator")
        for name,pin in manifest.items():
            require(type(pin["bytes"]) is int and len(inner[name])==pin["bytes"] and
                    hashlib.sha256(inner[name]).hexdigest()==pin["sha256"],"manifest identity "+name)
        source=parse(inner["SOURCE.json"])
        require(source["commit"]==meta["source_commit"] and source["tree"]==meta["source_tree"] and
                source["product_source"]=="334edfbecaeb394de846bf1a535a85ba4c63f0d4" and
                set(source["files"])==set(meta["files"]),"source header and denominator")
        retained={name[len("SOURCE_BEFORE/"):] for name in inner if name.startswith("SOURCE_BEFORE/")}
        require(retained==set(meta["files"]),"retained source denominator")
        compared=[]
        for name,pin in sorted(meta["files"].items()):
            actual=identity(inner["SOURCE_BEFORE/"+name])
            require(pin["mode"] in ["100644","100755"] and actual["git_blob"]==pin["git_blob"] and
                    actual["bytes"]==pin["bytes"] and actual["sha256"]==source["files"][name],"Git source identity "+name)
            compared.append(dict(path=name,mode=pin["mode"],**actual))
        selected={name:parse(inner[name]) for name in ["EXECUTION.json","TEMP_ROOT.json","CROSS_UID_BINARY_BINDING.json","NEXTEST_OWNER_BINDINGS.json"]}
        selected["SNAPSHOTS"]={name:parse(inner[name]) for name in ["INITIAL_FIXTURE_BINARIES.json","FIXTURE_BINARIES.json","AFTER_NATIVE_TESTS.json"]}
        require(selected["SNAPSHOTS"]["FIXTURE_BINARIES.json"]==selected["SNAPSHOTS"]["AFTER_NATIVE_TESTS.json"],"frozen binaries changed during failed native run")
        execution=selected["EXECUTION.json"]
        names=["preflight-format","fixture-binaries","cargo-metadata","complete-test-inventory","complete-original-agentd"]
        require([x["name"] for x in execution["commands"]]==names and
                [x["exit_code"] for x in execution["commands"]]==[0,0,0,0,100],"original failed boundary")
        require(execution["status"]=="incomplete" and execution["original_exception"] is not None,"failed execution status")
        require(not any(name in inner for name in ["QUALIFICATION.json","CROSS_UID_RESULT.json",
                "AFTER_CROSS_UID_PARENT.json","AFTER_SCOPED_FIX.json","AFTER_FINAL_FORMAT.json"]),"later gates unexpectedly ran")
        require(inner["FINAL_DIFF.patch"]==b"" and inner["INDEX_DIFF.patch"]==b"" and
                parse(inner["CHANGED_PATHS.json"])==[],"failed source unchanged")
        inventory=parse(inner["NEXTEST_INVENTORY.json"])
        cases={}
        for binary_id,suite in inventory["rust-suites"].items():
            require(suite["binary-id"]==binary_id and suite["package-name"]=="codex-hepta-agentd" and suite["status"]=="listed","complete suite")
            for name,case in suite["testcases"].items():
                require(type(case["ignored"]) is bool and case["kind"]=="test","inventory case")
                require(case["filter-match"]==(dict(status="mismatch",reason="ignored") if case["ignored"] else dict(status="matches")),"inventory filter")
                cases[(binary_id,name)]=case["ignored"]
        require(len(cases)==inventory["test-count"]==290 and sum(cases.values())==8,"original full denominator")
        active={k for k,v in cases.items() if not v}
        require(b"<!DOCTYPE" not in inner["ORIGINAL.junit.xml"],"XML declaration")
        observed={}
        for case in ET.fromstring(inner["ORIGINAL.junit.xml"]).iter("testcase"):
            key=(case.get("classname"),case.get("name"))
            require(key in active and key not in observed and case.find("skipped") is None,"active unique JUnit")
            require(not any("flaky" in c.tag.lower() or "rerun" in c.tag.lower() for c in case),"no retries")
            failure=case.find("failure");error=case.find("error")
            node=failure if failure is not None else error
            observed[key]=dict(status="failed" if node is not None else "passed",seconds=case.get("time"),
                               failure=None if node is None else dict(attributes=node.attrib,text=node.text))
        require(set(observed)==active,"all active cases represented")
        expected_failures={
            ("codex-hepta-agentd","dev_memory_owner::transition_tests::"+name) for name in [
                "dev_owner_ack_reply_loss_retains_exact_signed_ack_across_restart",
                "dev_owner_interrupted_pending_and_revoke_never_reopen_a_write",
                "dev_owner_rejects_wrong_nonce_lease_cut_role_and_operation_without_publication",
                "dev_owner_reopens_original_state_schema_without_rewriting_its_signature"]}
        expected_failures.update({
            ("codex-hepta-agentd::dev_memory_current_owner","dev_owner_cli_private_state_is_create_only_locked_and_secret_free"),
            ("codex-hepta-agentd::dev_memory_current_owner","dev_owner_cli_refuses_authority_drift_and_unresolved_publication"),
            ("codex-hepta-agentd::dev_memory_owner_rpc","dev_owner_rpc_operator_has_no_client_grant_and_cleans_endpoint")})
        require({k for k,v in observed.items() if v["status"]=="failed"}==expected_failures,"exact seven failures")
        text=re.sub(r"\x1b\[[0-9;]*m","",inner["logs/complete-original-agentd.log"].decode())
        require(re.findall(r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$",text)
                ==[("282","275 passed (3 slow), 7 failed, 8 skipped")],"original failure summary")
        selected["NATIVE_RESULT"]=dict(active=282,passed=275,failed=7,ignored=8,
            failures=[dict(binary_id=k[0],name=k[1],**observed[k]) for k in sorted(expected_failures)],
            rollback=observed[("codex-hepta-agentd::kernel_evidence_product","signed_recovery_frontier_rejects_valid_older_database_image")],
            explicit_parent_executed=False,fix_executed=False,final_format_executed=False)
        require(selected["NATIVE_RESULT"]["rollback"]["status"]=="passed","rollback case result")
        report=dict(status="failed native execution independently read back",
            artifact=row["id"],run=46694673041,job=row["job"],original_zip=identity(raw),
            manifest_files=len(manifest),archive_members=len(infos),source_commit=source["commit"],
            source_tree=source["tree"],source_files=compared,source_count=len(compared),
            selected=selected,file_names=sorted(inner),archive_code_execution=False,native_or_model_execution=False)
        report_raw=js(report);save(folder/"READBACK.json",report_raw)
        results.append(dict(artifact=row["id"],path=str(folder),original_zip=identity(raw),
            inspection=identity(report_raw),manifest_files=len(manifest),source_files=len(compared)))
    except BaseException as error:
        save(folder/"FAILURE.json",js(dict(type=type(error).__name__,message=str(error))))
        raise
print(json.dumps(dict(status="failed native execution independently read back",output=str(root),artifacts=results,archive_code_execution=False)))
