function appendTerminalWatchBatch(x,I) {
"use strict";let n=0;const need=(b,m)=>{n++;if(!b)throw Error("terminal semantic batch: "+m)},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b),pin=(s,p)=>{need(typeof s==="string","whole UTF8");const r=I.pinText(s);for(const k of ["git_blob","sha256","bytes"])if(p[k]!==undefined)need(r[k]===p[k],"pin "+k);return r;};
const m=JSON.parse(x.map),old=JSON.parse(x.prior),t=JSON.parse(x.tree);
const mapPin=pin(x.map,{git_blob:"a72c4d4b55d0420d49f8057ea0010d74ee03d78a"}),reportPin=pin(x.report,m.review);
pin(x.prior,m.prior_ledger);pin(x.tree,m.tree_record);
need(m.fixed_commit===old.source_commit&&m.fixed_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda","fixed snapshot");
need(t.sha===m.tree&&m.tree==="fed0257c34e50cbf9d1b66decadb654cbdcbcb11"&&t.truncated===false,"fixed complete tree");
need(old.reviewed_count===3785&&old.entries.length===3785&&old.denominator===15206,"prior counts");
need(m.prefix==="codex-rs/core/"&&m.new_sources.length===6&&m.support_existing.length===4,"review roles");
const prev=new Map(old.entries.map(r=>[r.path,r]));need(prev.size===3785,"prior paths unique");
need(Object.keys(x.sources).length===6&&Object.keys(x.support).length===4,"whole input set");
let bytes=0,tests=0;const rows=m.new_sources.map(r=>{
need(!prev.has(r.path)&&r.path.startsWith(m.prefix),"new path");
const a=t.tree.find(a=>a.path===r.path.slice(m.prefix.length));need(a&&a.type==="blob"&&a.sha===r.git_blob&&a.size===r.bytes&&a.mode===r.mode,"fixed member");
pin(x.sources[r.path],r);bytes+=r.bytes;tests+=(x.sources[r.path].match(/#\[(?:tokio::)?test\]/g)||[]).length;
need(r.whole_semantic_read===true&&r.native_executed===false,"source review declaration");
return{path:r.path,git_blob:r.git_blob,bytes:r.bytes,mode:r.mode,evidence_kind:"whole_source_semantic_review",review:reportPin.git_blob,input_map:mapPin.git_blob,reason:r.reason,native_executed_in_review:false};});
let supportBytes=0;for(const r of m.support_existing){pin(x.support[r.path],r);const a=prev.get(r.path);need(a&&a.git_blob===r.git_blob&&r.new_coverage_credit===0&&r.whole_read===true,"old support no duplicate credit");supportBytes+=r.bytes;}
need(bytes===77013&&tests===30&&m.new_tests_declared_read===30&&m.native_test_methods===0,"whole batch source counts");
need(supportBytes===32295,"support bytes");
const rowsText=JSON.stringify(rows,null,2)+"\n",rowsPin=I.pinText(rowsText),next=JSON.parse(x.prior);
next.entries.push(...rows);next.reviewed_count=3791;next.inferred_remaining_paths=11415;
next.additional_source_semantic_batches.push({scope:"Whole terminal event/environment/launch wiring; conditional pre-capture local broadcast loss boundary and distinct whole-artifact qualification.",prior_ledger:I.pinText(x.prior),review:reportPin,input_map:mapPin,rows:rowsPin,new_paths:6,new_source_bytes:77013,declared_source_test_methods:30,native_test_methods_executed:0,supporting_previously_reviewed_sources:4,support_source_bytes:32295,support_new_credit:0,core_reviewed:369,core_total:704,whole_repository_audit_complete:false});
next.open_findings.push({id:"UNIFIED-LOCAL-TRANSCRIPT-LAG-BOUNDARY",evidence:reportPin.git_blob,status:"Source trace now binds actual local mpsc producers to a capacity256 broadcast combiner before transcript capture; Lagged is skipped without original-byte accounting. Conditional loss boundary, no production incident or actual regression run. Remote sequence recovery and separate full H artifacts remain outside this local claim."});
need(eq(next.entries.slice(0,3785),old.entries)&&new Set(next.entries.map(r=>r.path)).size===3791,"exact inherited entries and unique append");
need(old.entries.filter(r=>r.path.startsWith(m.prefix)).length===363&&next.entries.filter(r=>r.path.startsWith(m.prefix)).length===369,"core join");
need(next.reviewed_count+next.inferred_remaining_paths===next.denominator&&!next.all_repository_audit_complete,"open denominator");
const ledgerText=JSON.stringify(next,null,2)+"\n";
return{summary:{schema:"hepta.terminal-watch-semantic-result.v1",pass:true,checks:n,map:mapPin,report:reportPin,prior:I.pinText(x.prior),tree:I.pinText(x.tree),source_pins:m.new_sources,support_pins:m.support_existing,rows:rowsPin,ledger:I.pinText(ledgerText),before:3785,after:3791,denominator:15206,remaining:11415,core_before:363,core_after:369,core_total:704,new_paths:6,new_source_bytes:bytes,source_tests_declared_read:tests,support_source_bytes:supportBytes,support_new_coverage:0,new_native_tests:0,new_model_runs:0,all_repository_audit_complete:false},rowsText,ledgerText};
}