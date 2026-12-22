function verifyFixedAdmissionBatch(input,I){
"use strict";let checks=0;
const need=(x,m)=>{checks++;if(!x)throw Error("admission source batch: "+m);};
const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
const bind=(s,p)=>{need(typeof s==="string","whole text");const q=I.pinText(s);need(q.bytes===p.bytes&&q.sha256===p.sha256&&q.git_blob===p.git_blob,"whole text identity "+p.git_blob);return q;};
need(I.pinText(input.map).git_blob==="fbc4ccfc499c78a0ad0072cc86a20e46b6bf3011","frozen complete source input map");
const m=JSON.parse(input.map);
need(m.fixed_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&m.fixed_root_tree==="092e11e2f82905aa9703c3b098e97b69be7d5b0f","immutable source snapshot");
bind(input.prior,m.prior_ledger);bind(input.report,m.review);
need(I.pinText(input.rows).git_blob==="1a27ab4dd27d62fb32f4dee885dacb8bd04572ed"&&I.pinText(input.after).git_blob==="738ed3354bee0a8699007c74f37871493d1abbeb","saved full rows and ledger");
const prior=JSON.parse(input.prior),after=JSON.parse(input.after),rows=JSON.parse(input.rows);
const required=new Map();
for(const p of [...m.sources,...m.support,...Object.values(m.trees)]){if(required.has(p.git_blob))need(same(required.get(p.git_blob),{bytes:p.bytes,sha256:p.sha256,git_blob:p.git_blob}),"duplicate pin consistent");else required.set(p.git_blob,{bytes:p.bytes,sha256:p.sha256,git_blob:p.git_blob});}
need(same(Object.keys(input.blobs).sort(),Array.from(required.keys()).sort()),"all source/support/tree inputs, no opaque extras");
let allBytes=0;
for(const [sha,p] of required){bind(input.blobs[sha],p);allBytes+=p.bytes;}
const treeObjects=new Map(),treeEvidence=[];
function digestTree(rows,expected){
 const cmp=(a,b)=>{const x=I.utf8(a.path+(a.type==="tree"?"/":"")),y=I.utf8(b.path+(b.type==="tree"?"/":""));for(let i=0;i<Math.min(x.length,y.length);i++)if(x[i]!==y[i])return x[i]-y[i];return x.length-y.length;};
 const sorted=rows.slice().sort(cmp),seen=new Set(),parts=[];let n=0;
 for(const e of sorted){need(typeof e.path==="string"&&e.path.length>0&&!e.path.includes("/")&&!e.path.includes("\0")&&!seen.has(e.path),"unique immediate tree path");seen.add(e.path);
  need(["tree","blob","commit"].includes(e.type)&&/^[0-9a-f]{40}$/.test(e.sha)&&/^[0-7]{5,6}$/.test(e.mode),"native tree fields");
  const a=I.utf8(parseInt(e.mode,8).toString(8)+" "+e.path+"\0"),b=new Uint8Array(20);for(let k=0;k<20;k++)b[k]=parseInt(e.sha.slice(k*2,k*2+2),16);
  parts.push(a,b);n+=a.length+b.length;
 }
 const h=I.utf8("tree "+n+"\0"),all=new Uint8Array(h.length+n);all.set(h);let k=h.length;for(const p of parts){all.set(p,k);k+=p.length;}
 const sha=I.sha1(all);need(sha===expected,"complete real Git tree reconstruction");
 const t={sha,tree:sorted.map(e=>({path:e.path,mode:e.mode,type:e.type,sha:e.sha,...(e.type==="blob"?{size:e.size}:{})}))};
 if(treeObjects.has(sha))need(same(treeObjects.get(sha),t),"independent tree witnesses agree");else treeObjects.set(sha,t);
 return sha;
}
for(const [name,p] of Object.entries(m.trees)){
 const t=JSON.parse(input.blobs[p.git_blob]);need(t.truncated===false&&Array.isArray(t.tree),"complete tree API result");
 const recursive=t.tree.some(e=>e.path.includes("/")),dirs=new Map([["",{sha:t.sha,rows:[]}]]),seen=new Set();
 if(recursive)for(const e of t.tree)if(e.type==="tree"){need(!dirs.has(e.path),"unique recursive directory");dirs.set(e.path,{sha:e.sha,rows:[]});}
 for(const e of t.tree){need(typeof e.path==="string"&&e.path.split("/").every(s=>s!==""&&s!=="."&&s!=="..")&&!seen.has(e.path),"unique complete witness path");seen.add(e.path);const at=e.path.lastIndexOf("/"),parent=at<0?"":e.path.slice(0,at);need(dirs.has(parent),"witness explicit parent");dirs.get(parent).rows.push({...e,path:e.path.slice(at+1)});}
 const objects=[];for(const [path,d] of dirs)objects.push({path,sha:digestTree(d.rows,d.sha)});
 treeEvidence.push({name,evidence:p.git_blob,root:t.sha,recursive,objects});
}
need(treeObjects.has(m.fixed_root_tree),"fixed root reconstructed");
function leaf(path){let t=treeObjects.get(m.fixed_root_tree),e;const parts=path.split("/");for(let i=0;i<parts.length;i++){e=t.tree.find(x=>x.path===parts[i]);need(Boolean(e),"source path in actual tree "+path);if(i+1<parts.length){need(e.type==="tree"&&treeObjects.has(e.sha),"source ancestor whole witness");t=treeObjects.get(e.sha);}}return e;}
need(prior.source_commit===m.fixed_commit&&after.source_commit===m.fixed_commit&&prior.source_tree===m.fixed_root_tree&&after.source_tree===m.fixed_root_tree,"both ledgers same snapshot");
need(prior.entries.length===3833&&prior.reviewed_count===3833&&after.entries.length===3843&&after.reviewed_count===3843,"actual ledger lengths");
need(prior.denominator===15206&&after.denominator===15206&&after.inferred_remaining_paths===11363,"fixed denominator and remaining");
const mutable=["entries","reviewed_count","inferred_remaining_paths","additional_source_semantic_batches"];
need(same(Object.keys(prior),Object.keys(after)),"old schema intact");
for(const k of Object.keys(prior))if(!mutable.includes(k))need(same(prior[k],after[k]),"old complete metadata unchanged "+k);
need(rows.length===10&&m.sources.length===10&&same(after.entries,[...prior.entries,...rows]),"ten exact append rows; all prior entries intact");
const seen=new Set(prior.entries.map(e=>e.path));need(seen.size===3833,"old paths unique");let bytes=0,methods=0;
const sourceDetails=[];
for(let i=0;i<m.sources.length;i++){
 const s=m.sources[i],r=rows[i],t=leaf(s.path),body=input.blobs[s.git_blob];
 need(!seen.has(s.path),"no duplicate semantic credit");seen.add(s.path);
 need(t.type==="blob"&&t.sha===s.git_blob&&t.size===s.bytes&&t.mode===s.mode,"actual fixed source leaf");
 need(r.path===s.path&&r.git_blob===s.git_blob&&r.bytes===s.bytes&&r.mode===s.mode&&r.reason===s.reason&&r.review===m.review.git_blob&&r.input_map===I.pinText(input.map).git_blob&&r.native_executed_in_review===false,"all saved source row fields");
 const declared=[...body.matchAll(/#\[(?:tokio::)?test\]\s*(?:async\s+)?fn\s+(\w+)/g)].map(x=>x[1]);
 need(same(declared,s.declared_test_methods)&&s.whole_semantic_read===true&&s.native_executed===false,"complete method names are source-only attestation");
 bytes+=s.bytes;methods+=declared.length;sourceDetails.push({path:s.path,git_blob:s.git_blob,bytes:s.bytes,source_test_methods:declared});
}
need(bytes===79259&&methods===17&&m.new_source_bytes===bytes&&m.declared_source_test_methods===methods,"whole source byte and declared method counts");
for(const s of m.support){const old=prior.entries.find(e=>e.path===s.path),t=leaf(s.path);need(old&&old.git_blob===s.git_blob&&t.sha===s.git_blob&&s.previously_credited===true&&s.new_credit===0,"support exact prior identity; no duplicate credit");}
need(after.additional_source_semantic_batches.length===prior.additional_source_semantic_batches.length+1&&same(after.additional_source_semantic_batches.slice(0,-1),prior.additional_source_semantic_batches),"only one appended semantic batch");
const b=after.additional_source_semantic_batches.at(-1);
need(b.prior_ledger.git_blob===m.prior_ledger.git_blob&&b.review.git_blob===m.review.git_blob&&b.input_map.git_blob===I.pinText(input.map).git_blob&&b.rows.git_blob===I.pinText(input.rows).git_blob,"complete report/map/rows binding");
need(b.new_paths===10&&b.new_source_bytes===bytes&&b.declared_source_test_methods===methods&&b.native_test_methods_executed===0&&b.support_new_credit===0,"batch scope exact");
const core=after.entries.filter(e=>e.path.startsWith("codex-rs/core/")).length,protocol=after.entries.filter(e=>e.path.startsWith("codex-rs/protocol/")).length;
need(core===395&&protocol===22&&b.core_reviewed===core&&b.protocol_reviewed===protocol&&b.core_total===704&&b.protocol_total===56,"actual package counts");
need(after.all_repository_audit_complete===false&&after.new_native_qualification_by_this_agent===0&&b.whole_repository_audit_complete===false&&b.source_fix_proposed===false&&b.production_NDU_policy_likelihood_or_encoder_sufficiency_proven===false,"no expanded native/integration/closure claim");
return {schema:"hepta.fixed-source-audit-admission-3833-3843.result.v1",accepted:true,checks,map:I.pinText(input.map),prior:I.pinText(input.prior),after:I.pinText(input.after),report:I.pinText(input.report),rows:I.pinText(input.rows),fixed_commit:m.fixed_commit,fixed_tree:m.fixed_root_tree,coverage:{before:3833,added:10,after:3843,total:15206,remaining:11363,core_reviewed:core,core_total:704,protocol_reviewed:protocol,protocol_total:56},source_bytes:bytes,source_test_methods:methods,native_tests:0,complete_input_blob_count:required.size,complete_input_blob_bytes:allBytes,distinct_git_trees:treeObjects.size,tree_evidence:treeEvidence,source_details:sourceDetails,support_new_credit:0,semantic_reading_is_manual_not_inferred_from_identity_checks:true,whole_repository_audit_complete:false,H_calls:0,model_runs:0,refs_changed:false};
}
return verifyFixedAdmissionBatch;
