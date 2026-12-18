"""Full-byte metadata and exact textual delta inspection; no Rust execution."""
import difflib
import hashlib
import json
from pathlib import Path
P=Path("/tmp/hepta-ndu-root-20261218-recovered")
packet=json.loads((P/"main144_packet.json").read_bytes())
checks=[]
def need(v,label):
    if not v: raise AssertionError(label)
    checks.append(label)
def sha(b): return hashlib.sha256(b).hexdigest()
def git(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
need(packet["base"]=="430f7da79585611adc14e192c1c349aa822f37ee" and packet["head"]=="14454b96147fb56f24b9ac83fc61c0b08a2cc6d7","fixed compared refs")
meta=packet["compare"]
need(meta["ahead_by"]==11 and meta["behind_by"]==0 and not meta["too_large"],"complete comparison metadata eleven commits")
ledger=[]; bypath={}
for row in packet["files"]:
    raw=row["content"].encode()
    need(git(raw)==row["sha"],"full Git identity "+row["label"]+"/"+row["path"])
    ledger.append({"path":row["path"],"ref":row["ref"],"git_blob":git(raw),"sha256":sha(raw),"bytes":len(raw),"lines":len(row["content"].splitlines()),"whole_bytes_received":True,"full_file_semantically_read_this_increment":row["label"]=="after" and (row["path"].endswith("native_capture_driver_host.rs") or row["path"].endswith("final_use_process.rs"))})
    bypath.setdefault(row["path"],{})[row["label"]]=row["content"]
need(len(bypath)==4 and len(ledger)==8,"four complete before and after pairs")
diff=[]; counts=[]
for path,pair in bypath.items():
    lines=list(difflib.unified_diff(pair["before"].splitlines(True),pair["after"].splitlines(True),fromfile=packet["base"]+"/"+path,tofile=packet["head"]+"/"+path,n=12))
    added=sum(x.startswith("+") and not x.startswith("+++") for x in lines)
    deleted=sum(x.startswith("-") and not x.startswith("---") for x in lines)
    counts.append({"path":path,"additions":added,"deletions":deleted})
    diff.extend(lines)
need(sum(x["additions"] for x in counts)==31 and sum(x["deletions"] for x in counts)==16,"exact net change 31 added 16 removed")
prod=bypath["codex-rs/hepta-automation/src/authorized_effect.rs"]
test='#[cfg(test)]\n#[test]\nfn recovery_result_keeps_receipts_out_of_line() {\n    let size = std::mem::size_of::<AuthorizedEffectRecoveryResult>();\n    assert!(size <= 32, "recovery result occupied {size} bytes");\n}\n\n'
inverse=prod["after"].replace(test,"").replace("Observed(Box<TaskFlowStepReceipt>),","Observed(TaskFlowStepReceipt),").replace("AuthorizedEffectRecoveryResult::Observed(receipt) => Ok(*receipt)","AuthorizedEffectRecoveryResult::Observed(receipt) => Ok(receipt)").replace("AuthorizedEffectRecoveryResult::Observed(Box::new(step))","AuthorizedEffectRecoveryResult::Observed(step)")
need(inverse==prod["before"],"entire authorized_effect change only receipt boxing dereference and size fixture")
difftext="".join(diff)
(P/"main144_original_delta.patch").write_text(difftext)
(P/"main144_compare.original.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
report={"schema":"hepta.root.main-increment-byte-and-read-scope.v1","base":packet["base"],"head":packet["head"],"all_checks_passed":True,"checks":checks,"files":ledger,"changes":counts,"delta":{"bytes":len(difftext.encode()),"sha256":sha(difftext.encode()),"git_blob":git(difftext.encode())},"semantic_scope":{"complete_after_files":["codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs","codex-rs/hepta-infer-worker-host/tests/final_use_process.rs"],"after_ranges":{"codex-rs/hepta-agentd/src/automation_effect_host.rs":[[270,391]],"codex-rs/hepta-automation/src/authorized_effect.rs":[[541,571],[1100,1291]]},"complete_unified_diff_context_lines":12,"remaining_production_lines_semantically_read_this_increment":False,"truncated_rg_output_excluded_from_full_read_claim":True},"ndu_or_neural_or_learning_ledger_source_changed_in_net_delta":False,"candidate_execution":False,"main_mutated":False,"this_increment_tests_run":False,"scope":"This incremental audit extends the previous fixed-main inventory. All eight complete source bodies were hash checked; two new test-support bodies and specified production blocks plus complete exact diff were semantically read. This is not a claim of every repository line or all 11 intermediate commit states being semantically audited."}
(P/"main144_ROOT_RECEPTION.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"checks":len(checks),"files":len(ledger),"bytes":sum(x["bytes"] for x in ledger),"after_semantic_full_files":2,"changes":counts,"delta":report["delta"]},ensure_ascii=False,indent=2))
