function verifyCoverage3804to3833(input,I){
"use strict";let checks=0;
const need=(x,m)=>{checks++;if(!x)throw Error("coverage 3804..3833 join: "+m);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
need(I.pinText(input.manifest).git_blob==="0fdfded2f23e31bc5cadfdb920fd668cb6c91b51","frozen full join manifest");
const cfg=JSON.parse(input.manifest),keys=Object.keys(cfg.inputs);
need(keys.length===91&&same(Object.keys(input.blobs).sort(),keys.slice().sort()),"complete91 unique original objects");
let totalInputBytes=0;
for(const sha of keys){
 const s=input.blobs[sha],p=cfg.inputs[sha];need(typeof s==="string","complete string "+sha);
 const actual=I.pinText(s);need(actual.bytes===p.bytes&&actual.sha256===p.sha256&&actual.git_blob===sha,"whole normal Git object "+sha);
 totalInputBytes+=actual.bytes;need(actual.bytes<=2097152,"single source/input bound");
}
need(totalInputBytes<=16777216,"complete input byte bound");
const raw=sha=>{need(Object.hasOwn(input.blobs,sha),"declared whole source "+sha);return input.blobs[sha];};
const parsed=sha=>JSON.parse(raw(sha));
const prior=parsed(cfg.prior),final=parsed(cfg.final),batchMaps=cfg.ordered_batch_maps.map(parsed);
need(cfg.fixed_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&cfg.fixed_tree==="092e11e2f82905aa9703c3b098e97b69be7d5b0f","one fixed actual snapshot");
need(prior.reviewed_count===3804&&final.reviewed_count===3833&&cfg.ordered_batch_maps.length===8,"fixed eight-batch bounds");
const ex=cfg.derived_excerpt;need(raw(ex.parent).slice(ex.start,ex.end)===raw(ex.git_blob)&&ex.coverage_credit===0,"scoped support exact parent substring; zero whole-parent credit");
const treeObjects=new Map(),treeEvidence=new Map();
function treeDigest(rows,expected){
 const names=new Set();let bytes=0;const parts=[];
 function orderKey(e){return I.utf8(e.path+(e.type==="tree"?"/":""));}
 function cmp(a,b){const x=orderKey(a),y=orderKey(b),n=Math.min(x.length,y.length);for(let i=0;i<n;i++)if(x[i]!==y[i])return x[i]-y[i];return x.length-y.length;}
 const sorted=rows.slice().sort(cmp);
 for(const e of sorted){
  need(typeof e.path==="string"&&e.path.length>0&&!e.path.includes("/")&&!e.path.includes("\0")&&!names.has(e.path),"one ordinary immediate entry");
  names.add(e.path);need(["blob","tree","commit"].includes(e.type)&&/^[0-9a-f]{40}$/.test(e.sha)&&/^[0-7]{5,6}$/.test(e.mode),"tree entry identity");
  const prefix=I.utf8(parseInt(e.mode,8).toString(8)+" "+e.path+"\0"),object=new Uint8Array(20);
  for(let j=0;j<20;j++)object[j]=parseInt(e.sha.slice(2*j,2*j+2),16);
  parts.push(prefix,object);bytes+=prefix.length+20;
 }
 const head=I.utf8("tree "+bytes+"\0"),all=new Uint8Array(head.length+bytes);all.set(head);let p=head.length;for(const part of parts){all.set(part,p);p+=part.length;}
 const sha=I.sha1(all);need(sha===expected,"exact native Git tree object reconstructed");
 const canonical={sha,tree:sorted.map(e=>({path:e.path,mode:e.mode,type:e.type,sha:e.sha,...(e.type==="blob"?{size:e.size}:{})}))};
 if(treeObjects.has(sha))need(same(treeObjects.get(sha),canonical),"same reconstructed tree from independent complete witnesses");else treeObjects.set(sha,canonical);
 return sha;
}
for(const m of batchMaps)for(const p of Object.values(m.trees)){
 if(treeEvidence.has(p.git_blob))continue;const t=parsed(p.git_blob);
 need(t&&typeof t.sha==="string"&&Array.isArray(t.tree)&&t.truncated===false,"whole nontruncated Git tree API evidence");
 const recursive=t.tree.some(e=>e.path.includes("/")),dirs=new Map([["",{sha:t.sha,rows:[]}]]),paths=new Set();
 if(recursive)for(const e of t.tree)if(e.type==="tree"){need(!dirs.has(e.path),"unique recursive subtree");dirs.set(e.path,{sha:e.sha,rows:[]});}
 for(const e of t.tree){
  need(typeof e.path==="string"&&e.path.split("/").every(x=>x!==""&&x!=="."&&x!=="..")&&!paths.has(e.path),"unique safe witness path");paths.add(e.path);
  const k=e.path.lastIndexOf("/"),parent=k<0?"":e.path.slice(0,k),name=e.path.slice(k+1);
  need(dirs.has(parent),"recursive entry has explicit parent");dirs.get(parent).rows.push({...e,path:name});
 }
 const reconstructed=[];for(const [path,d] of dirs)reconstructed.push({path,sha:treeDigest(d.rows,d.sha)});
 treeEvidence.set(p.git_blob,{root:t.sha,recursive,reconstructed});
}
need(treeObjects.has(cfg.fixed_tree),"fixed actual root tree available");
function leaf(path){
 const names=path.split("/");need(names.every(s=>s!==""&&s!=="."&&s!==".."),"new path safe");
 let t=treeObjects.get(cfg.fixed_tree),row;
 for(let i=0;i<names.length;i++){row=t.tree.find(r=>r.path===names[i]);need(Boolean(row),"complete source tree path "+path);if(i+1<names.length){need(row.type==="tree"&&treeObjects.has(row.sha),"every source ancestor witnessed "+path);t=treeObjects.get(row.sha);}}
 return row;
}
let before=prior,beforeText=raw(cfg.prior),addedBytes=0,sourceMethods=0;
const details=[],joinedRows=[],seen=new Set(prior.entries.map(r=>r.path));
need(seen.size===prior.entries.length&&prior.entries.length===3804,"prior fixed coverage unique");
for(let i=0;i<8;i++){
 const mapSha=cfg.ordered_batch_maps[i],m=batchMaps[i],sources=m.sources||[m.new_source];
 const afterSha=i+1<8?batchMaps[i+1].prior_ledger.git_blob:cfg.final,afterText=raw(afterSha),after=JSON.parse(afterText);
 need(m.prior_ledger.git_blob===I.pinText(beforeText).git_blob&&m.fixed_commit===cfg.fixed_commit&&(!m.fixed_root_tree||m.fixed_root_tree===cfg.fixed_tree),"original batch prior/source snapshot");
 need(before.source_commit===cfg.fixed_commit&&after.source_commit===cfg.fixed_commit&&before.source_tree===cfg.fixed_tree&&after.source_tree===cfg.fixed_tree,"all nine ledgers same immutable tree");
 need(before.denominator===15206&&after.denominator===15206&&after.all_repository_audit_complete===false&&after.new_native_qualification_by_this_agent===0,"unchanged full denominator and no fabricated closure/native");
 const mutable=["reviewed_count","inferred_remaining_paths","entries","additional_source_semantic_batches"];
 need(same(Object.keys(before),Object.keys(after)),"same ledger top-level fields");
 for(const k of Object.keys(before))if(!mutable.includes(k))need(same(before[k],after[k]),"historical metadata preserved exactly "+k);
 need(after.additional_source_semantic_batches.length===before.additional_source_semantic_batches.length+1&&same(after.additional_source_semantic_batches.slice(0,-1),before.additional_source_semantic_batches),"one exact metadata append");
 const b=after.additional_source_semantic_batches.at(-1);
 need(b.input_map.git_blob===mapSha&&b.prior_ledger.git_blob===m.prior_ledger.git_blob&&b.review.git_blob===m.review.git_blob,"batch review/rows/map binding");
 const rows=parsed(b.rows.git_blob);need(Array.isArray(rows)&&rows.length===sources.length&&b.new_paths===rows.length,"whole explicitly declared new rows");
 need(same(after.entries,[...before.entries,...rows])&&after.reviewed_count===before.reviewed_count+rows.length&&after.entries.length===after.reviewed_count&&after.inferred_remaining_paths===15206-after.reviewed_count,"complete append-only ledger and exact denominator");
 const start=m.coverage_before===undefined?m.before:m.coverage_before,end=m.coverage_after===undefined?m.after:m.coverage_after;
 need(start===before.reviewed_count&&end===after.reviewed_count,"old declared source-batch range");
 const reviewText=raw(m.review.git_blob);need(reviewText.length>0,"complete semantic report retained");
 let nbytes=0;const current=[];
 for(let j=0;j<sources.length;j++){
  const s=sources[j],r=rows[j],body=raw(s.git_blob),entry=leaf(s.path);
  need(!seen.has(s.path),"no duplicate old or new path credit");seen.add(s.path);
  need(s.path===r.path&&s.git_blob===r.git_blob&&s.bytes===r.bytes&&s.mode===r.mode&&I.pinText(body).git_blob===s.git_blob,"whole reviewed source and coverage identity");
  need(entry.type==="blob"&&entry.sha===s.git_blob&&entry.mode===s.mode&&entry.size===s.bytes,"actual fixed-tree source leaf");
  need(r.review===m.review.git_blob&&r.input_map===mapSha&&r.native_executed_in_review===false&&typeof r.reason==="string"&&r.reason.length>0,"semantic evidence explicit and no native credit");
  if(s.reason!==undefined)need(r.reason===s.reason,"original source review reason preserved");
  nbytes+=s.bytes;current.push({path:s.path,bytes:s.bytes,git_blob:s.git_blob,mode:s.mode,review:r.review,input_map:r.input_map});joinedRows.push(r);
 }
 need(nbytes===b.new_source_bytes&&b.native_test_methods_executed===0&&b.whole_repository_audit_complete===false,"original source bytes/method scope");
 need(Number.isSafeInteger(b.declared_source_test_methods)&&b.declared_source_test_methods>=0,"source method count is only declared");
 const coreCount=after.entries.filter(r=>r.path.startsWith("codex-rs/core/")).length;
 if(Object.hasOwn(b,"core_reviewed"))need(b.core_reviewed===coreCount&&b.core_total===704,"actual declared core coverage count");
 for(const [name,total] of [["sandboxing",22],["protocol",56]])if(Object.hasOwn(b,name+"_reviewed"))need(b[name+"_reviewed"]===after.entries.filter(r=>r.path.startsWith("codex-rs/"+name+"/")).length&&b[name+"_total"]===total,"actual declared "+name+" coverage count");
 if(Object.hasOwn(b,"hooks_reviewed"))need(b.hooks_reviewed===after.entries.filter(r=>r.path.startsWith("codex-rs/hooks/")).length,"actual declared hooks count");
 addedBytes+=nbytes;sourceMethods+=b.declared_source_test_methods;
 details.push({index:i,before:before.reviewed_count,after:after.reviewed_count,map:mapSha,review:m.review.git_blob,rows:b.rows.git_blob,source_bytes:nbytes,declared_test_methods:b.declared_source_test_methods,new_sources:current,after_ledger:I.pinText(afterText)});
 before=after;beforeText=afterText;
}
need(beforeText===raw(cfg.final)&&same(before,final),"final whole original ledger unchanged");
need(joinedRows.length===29&&addedBytes===431792&&sourceMethods===116,"exact eight-batch aggregate");
need(seen.size===3833&&final.denominator===15206&&final.inferred_remaining_paths===11373,"final unique full denominator and remaining count");
const finalCore=final.entries.filter(r=>r.path.startsWith("codex-rs/core/")).length;
const finalHooks=final.entries.filter(r=>r.path.startsWith("codex-rs/hooks/")).length;
need(finalCore===386&&finalHooks===7,"final core and hooks counts");
need(final.additional_source_semantic_batches.at(-1).source_fix_native_accepted===false,"pending hook repair is not native qualification");
return {
 schema:"hepta.fixed-coverage-3804-3833.join-result.v1",
 accepted:true,checks,
 fixed_commit:cfg.fixed_commit,fixed_tree:cfg.fixed_tree,
 input_manifest:I.pinText(input.manifest),
 inputs:{complete_objects:keys.length,complete_bytes:totalInputBytes,full_identity_verified:true},
 tree_evidence:{raw_api_objects:treeEvidence.size,reconstructed_distinct_git_trees:treeObjects.size,objects:Array.from(treeEvidence,([evidence,detail])=>({evidence,...detail}))},
 prior_ledger:I.pinText(raw(cfg.prior)),final_ledger:I.pinText(raw(cfg.final)),
 coverage:{before:3804,existing_batches_joined:8,previously_reviewed_new_paths:29,after:3833,total:15206,remaining:11373,core_reviewed:finalCore,core_total:704,hooks_reviewed:finalHooks,source_bytes:addedBytes,declared_source_test_methods:sourceMethods,native_methods_executed_by_join:0,new_semantic_credit_from_join:0},
 batches:details,
 original_source_reports_replayed_as_identity_and_append_evidence:true,
 complete_source_contents_verified_but_not_rereviewed_by_this_join:true,
 original_method_counts_are_source_reading_attestations_not_native_results:true,
 scoped_support:{...ex,reconstructed_exact_parent_slice:true,new_credit:0},
 pending_repair:{name:"HOOK-STDIN-DEADLINE-01",native_qualified:false},
 whole_repository_audit_complete:false,
 no_model_or_encoder_training_claim:true,
 limitations:[
  "This is a full identity and append replay of eight existing source reviews, not a new semantic review of those source files.",
  "The 15206 denominator retains the original fixed-snapshot census provenance; this join does not rescan all repository leaves.",
  "Source test method counts do not assert that any of those methods ran.",
  "Existing source-level findings, scoped support limits, and pending native qualification remain as recorded in the immutable reports."
 ]
};
}
return verifyCoverage3804to3833;
