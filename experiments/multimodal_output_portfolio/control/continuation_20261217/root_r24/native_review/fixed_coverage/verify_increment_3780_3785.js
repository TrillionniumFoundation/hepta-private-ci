function checkUnifiedHandlers(x,I){
let n=0;const need=(b,m)=>{n++;if(!b)throw Error("unified handler: "+m)},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b),p=(s,h)=>{need(typeof s==="string","whole text");const z=I.pinText(s);need(z.git_blob===h,"whole Git identity "+h);return z};
const pins={};
const expected={prior:"9d2eb677f297687baa30ffe4bc73ef37c9565988",tree:"1ff16cfc600ee70acc4824b332693021ddc20494",map:"ac137b5a573606c7eff76a04f9982050baf7230b",report:"b24db657af4239701653ceb135725e5b8aecd52c",fix:"e48e429f75ebbcbb3a1155f97f896d0b1245e7bc",delta:"302dbbbf7a992ae8f1490ba7f6f60a39fcacdab4",observation:"3643966c690c7ff066d71e292e1b5ef299edcddd",ref:"3e055bc5c7223338996f8aa6466798dbd764cc0b",mod:"3762b7f437b275bf558c5bcc47b994d928fd6b0f",after:"1a8a5f6bceca26c3dc9b9e1bbb6657773e91c7a7",testAfter:"6c46421c254cf68585b0f98902dd8133296551b0"};
for(const[k,h]of Object.entries(expected))pins[k]=p(x[k],h);
const old=JSON.parse(x.prior),tree=JSON.parse(x.tree),m=JSON.parse(x.map),d=JSON.parse(x.delta),obs=JSON.parse(x.observation),ref=JSON.parse(x.ref);
need(old.source_commit===m.fixed_commit&&old.source_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda","fixed commit");
need(tree.sha===m.fixed_core_tree&&tree.sha==="fed0257c34e50cbf9d1b66decadb654cbdcbcb11"&&tree.truncated===false,"fixed tree");
need(tree.tree.filter(r=>r.type==="blob").length===704,"704 core blobs");
need(old.entries.length===3780&&old.reviewed_count===3780&&old.denominator===15206&&old.inferred_remaining_paths===11426,"old count");
const seen=new Set(old.entries.map(r=>r.path));need(seen.size===3780,"old uniqueness");
need(m.sources.length===5&&Object.keys(x.sources).length===5,"whole five sources");
const reasons=["Whole selected-environment shell/login resolution, typed args and hook-origin bridge.","Whole command dispatch and explicit reservation leak; minimal source-only move proposed.","Whole actual process continuation and original-call post-hook mapping.","Fifteen real handler/helper unit methods wholly read; one real test extension, no execution.","Whole allocator/store, interaction ownership, pruning, denial, terminal output and cleanup."];
let bytes=0;const rows=m.sources.map((r,j)=>{
need(!seen.has(r.path)&&r.path.startsWith("codex-rs/core/"),"new core path");seen.add(r.path);
const t=tree.tree.find(a=>a.path===r.path.slice(14));
need(!!t&&t.type==="blob"&&t.sha===r.git_blob&&t.size===r.bytes&&t.mode===r.mode,"fixed path member");
const z=p(x.sources[r.path],r.git_blob);need(z.bytes===r.bytes&&z.sha256===r.sha256,"whole source pin");
need(r.whole_semantic_read===true&&r.native_executed===false,"read declaration only");bytes+=r.bytes;
return{path:r.path,git_blob:r.git_blob,bytes:r.bytes,mode:r.mode,evidence_kind:"whole_source_semantic_review",review:pins.report.git_blob,input_map:pins.map.git_blob,reason:reasons[j],native_executed_in_review:false};
});need(bytes===107588,"new bytes");
const b=x.sources[d.production.path],tb=x.sources[d.test.path],a="        let process_id = manager.allocate_process_id().await;\n",h="        .map_err(FunctionCallError::RespondToModel)?;\n        let command = resolved_command.command;",ha=h.replace("        let command =",a+"        let command =");
need(b.split(a).length===2&&b.split(h).length===2,"unique production edit");
need(b.replace(a,"").replace(h,ha)===x.after,"whole production forward");
need(x.after.replace(ha,h).replace("        let resolved_command = get_command(",a+"        let resolved_command = get_command(")===b,"whole production reverse");
need(tb.split(d.test.before_method).length===2&&x.testAfter.split(d.test.after_method).length===2,"unique test method");
need(tb.replace(d.test.before_method,d.test.after_method)===x.testAfter&&x.testAfter.replace(d.test.after_method,d.test.before_method)===tb,"whole test forward reverse");
need((tb.match(/#\[(?:tokio::)?test\]/g)||[]).length===15&&(x.testAfter.match(/#\[(?:tokio::)?test\]/g)||[]).length===15,"same 15 method declarations");
const manager=x.sources["codex-rs/core/src/unified_exec/process_manager.rs"],parent=x.sources["codex-rs/core/src/tools/handlers/unified_exec.rs"];
need(manager.includes("cfg!(test) || deterministic_process_ids_forced_for_tests()")&&manager.includes("store.reserved_process_ids.insert(process_id);")&&manager.includes("processes.reserved_process_ids.clear();"),"actual allocation and cleanup");
need(x.mod.includes("self.reserved_process_ids.remove(&process_id);")&&parent.includes("Some(true) if !allow_login_shell"),"actual removal and rejection");
need(d.test.after_method.includes("let manager = &session.services.unified_exec_manager;")&&d.test.after_method.includes("ExecCommandHandler::default().handle(invocation).await")&&d.test.after_method.includes("rejected shell resolution must not reserve a process id"),"actual test wiring");
need(obs.ref===ref.object.sha&&obs.ref==="8b7e735bfd83099a13fcdab8d4073e512aaf141f"&&obs.complete_source_rows.length===4,"main snapshot");
for(const r of obs.complete_source_rows){const z=p(x.sources[r.path],r.pin.git_blob);need(z.bytes===r.pin.bytes&&z.sha256===r.pin.sha256&&r.fixed_sha===z.git_blob&&r.main_ref===obs.ref&&r.full_bytes_equal_fixed===true,"whole fixed main");}
need(!obs.future_lease_claimed&&obs.native_runs===0&&obs.ref_mutations===0&&d.native_or_compile_performed===false,"no native/ref claim");
const rowsText=JSON.stringify(rows,null,2)+"\n",rowsPin=I.pinText(rowsText),next=JSON.parse(x.prior);
next.entries.push(...rows);next.reviewed_count=3785;next.inferred_remaining_paths=11421;
next.additional_source_semantic_batches.push({scope:"Whole unified handler/continuation/manager; synchronous reservation leak proposed for repair.",prior_ledger:pins.prior,review:pins.report,input_map:pins.map,rows:rowsPin,new_paths:5,new_source_bytes:107588,declared_source_test_methods:15,native_test_methods_executed:0,core_reviewed:363,core_total:704,whole_repository_audit_complete:false});
next.additional_source_fix_proposals.push({id:"EXEC-ID-RESERVATION-01",review:pins.fix,delta:pins.delta,current_source_observation:pins.observation,changes:[{path:d.production.path,before:d.production.before,after:pins.after},{path:d.test.path,before:d.test.before,after:pins.testAfter}],native_qualified:false,applied:false,scope:"Single allocation after successful resolution; real existing test extended; other cancellation windows outside scope."});
next.open_findings.push({id:"EXEC-ID-RESERVATION-01",evidence:pins.fix.git_blob,status:"Definite source reservation leak on get_command rejection; minimal source/test proposal, actual native qualification and publication pending ROOT."});
need(eq(next.entries.slice(0,3780),old.entries)&&new Set(next.entries.map(r=>r.path)).size===3785,"append-only prior entries");
need(old.entries.filter(r=>r.path.startsWith("codex-rs/core/")).length===358&&next.entries.filter(r=>r.path.startsWith("codex-rs/core/")).length===363,"core join");
need(next.reviewed_count+next.inferred_remaining_paths===next.denominator&&!next.all_repository_audit_complete,"open fixed denominator");
const ledgerText=JSON.stringify(next,null,2)+"\n";
return{summary:{schema:"hepta.unified-handler-source-check.v1",pass:true,checks:n,input_pins:pins,source_pins:m.sources,rows:rowsPin,ledger:I.pinText(ledgerText),before:3780,after:3785,denominator:15206,remaining:11421,new_paths:5,new_source_bytes:107588,core_before:358,core_after:363,core_total:704,declared_tests_read:15,native_tests:0,external_HIA_collection_credit:0,fix_native_pending:true,all_repository_audit_complete:false},rowsText,ledgerText};
}