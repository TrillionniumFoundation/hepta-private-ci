function verifyNetworkSourceBatch(input,I){
"use strict";let checks=0;
const need=(x,m)=>{checks++;if(!x)throw Error("network source batch: "+m);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const bind=(s,p)=>{need(typeof s==="string","whole input");const q=I.pinText(s);need(q.bytes===p.bytes&&q.sha256===p.sha256&&q.git_blob===p.git_blob,"complete identity "+p.git_blob);return q;};
need(I.pinText(input.map).git_blob==="ea5567a53ab4356bad195610b5a89b5064ab79cd","fixed input map");
const m=JSON.parse(input.map);bind(input.prior,m.prior_ledger);bind(input.report,m.review);
need(I.pinText(input.rows).git_blob==="ad3306b6193ffa2c56427f6c49d75397dec72dbf"&&I.pinText(input.after).git_blob==="3ec49f5b2f38a6db53d70d44601962bbda4d83fa","complete saved rows and ledger");
const prior=JSON.parse(input.prior),after=JSON.parse(input.after),rows=JSON.parse(input.rows);
const required=new Map();for(const p of [...m.sources,...Object.values(m.trees)]){need(!required.has(p.git_blob),"unique source/tree inputs");required.set(p.git_blob,p);}
need(same(Object.keys(input.blobs).sort(),[...required.keys()].sort()),"exact whole input map");
let allBytes=0;for(const [sha,p] of required){bind(input.blobs[sha],p);allBytes+=p.bytes;}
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

need(m.fixed_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&m.fixed_root_tree==="092e11e2f82905aa9703c3b098e97b69be7d5b0f","fixed snapshot");
for(const x of [prior,after])need(x.source_commit===m.fixed_commit&&x.source_tree===m.fixed_root_tree&&x.denominator===15206&&x.all_repository_audit_complete===false&&x.new_native_qualification_by_this_agent===0,"fixed coverage scope");
need(prior.entries.length===3843&&prior.reviewed_count===3843&&after.entries.length===3846&&after.reviewed_count===3846&&after.inferred_remaining_paths===11360,"counts");
need(rows.length===3&&m.sources.length===3&&same(after.entries,[...prior.entries,...rows]),"only3 precise append entries");
const mutable=["entries","reviewed_count","inferred_remaining_paths","additional_source_semantic_batches","open_findings","additional_source_fix_proposals"];
need(same(Object.keys(prior),Object.keys(after)),"original schema retained");
for(const k of Object.keys(prior))if(!mutable.includes(k))need(same(prior[k],after[k]),"all old metadata retained "+k);
for(const k of ["additional_source_semantic_batches","open_findings","additional_source_fix_proposals"])need(after[k].length===prior[k].length+1&&same(after[k].slice(0,-1),prior[k]),"append-only "+k);
const paths=new Set(prior.entries.map(x=>x.path));need(paths.size===3843,"prior unique paths");
let bytes=0,methods=0;const details=[];
for(let j=0;j<m.sources.length;j++){
 const s=m.sources[j],r=rows[j],t=leaf(s.path),body=input.blobs[s.git_blob];
 need(!paths.has(s.path),"new source not previously covered");paths.add(s.path);
 need(t.type==="blob"&&t.mode==="100644"&&t.sha===s.git_blob&&t.size===s.bytes,"complete actual fixed leaf");
 need(r.path===s.path&&r.git_blob===s.git_blob&&r.bytes===s.bytes&&r.mode===s.mode&&r.review===m.review.git_blob&&r.input_map===I.pinText(input.map).git_blob&&r.reason===s.reason&&r.native_executed_in_review===false,"exact row");
 const decl=[...body.matchAll(/#\[(?:tokio::)?test\]\s*(?:async\s+)?fn\s+(\w+)/g)].map(x=>x[1]);
 need(same(decl,s.declared_test_methods)&&s.whole_semantic_read===true&&s.native_executed===false,"source methods not runtime");
 bytes+=s.bytes;methods+=decl.length;details.push({path:s.path,git_blob:s.git_blob,bytes:s.bytes,source_test_methods:decl});
}
need(bytes===93645&&methods===26&&m.new_source_bytes===bytes&&m.declared_source_test_methods===methods,"new source scope");
const batch=after.additional_source_semantic_batches.at(-1),finding=after.open_findings.at(-1),fix=after.additional_source_fix_proposals.at(-1);
need(batch.prior_ledger.git_blob===m.prior_ledger.git_blob&&batch.review.git_blob===m.review.git_blob&&batch.input_map.git_blob===I.pinText(input.map).git_blob&&batch.rows.git_blob===I.pinText(input.rows).git_blob,"new batch complete binding");
need(batch.new_paths===3&&batch.new_source_bytes===bytes&&batch.declared_source_test_methods===methods&&batch.native_test_methods_executed===0&&batch.support_new_credit===0,"batch counts");
need(finding.id===m.repair.id&&fix.id===m.repair.id&&batch.source_fix_proposed===m.repair.id&&m.repair.id==="NETWORK-APPROVAL-REGISTRATION-DROP-01","one exact finding/repair");
need(finding.evidence===m.review.git_blob&&finding.independent_defect_peer==="5d6ac266cd6c0878c6fcf3ff742188d970ee445f"&&finding.native_incident_claimed===false,"source finding honest");
need(finding.source_patch===m.repair.exact_delta.git_blob&&finding.after_product===m.repair.product_after.git_blob&&finding.after_tests===m.repair.test_after.git_blob,"finding after pins");
need(same(fix.product_after,m.repair.product_after)&&same(fix.tests_after,m.repair.test_after)&&same(fix.exact_delta,m.repair.exact_delta)&&same(fix.source_replay,m.repair.source_replay)&&same(fix.native_plan,m.repair.native_plan),"entire repair bindings");
need(m.repair.native_qualified===false&&m.repair.applied===false&&fix.native_qualified===false&&fix.applied===false&&batch.source_fix_native_accepted===false,"no unobserved native/application");
const core=after.entries.filter(x=>x.path.startsWith("codex-rs/core/")).length,protocol=after.entries.filter(x=>x.path.startsWith("codex-rs/protocol/")).length;
need(core===398&&protocol===22&&batch.core_reviewed===core&&batch.protocol_reviewed===protocol&&batch.core_total===704&&batch.protocol_total===56,"actual package counts");
need(batch.whole_repository_audit_complete===false&&batch.production_NDU_policy_likelihood_or_encoder_sufficiency_proven===false,"no expanded science or whole-repo claim");
return{schema:"hepta.fixed-source-audit-network-3843-3846.result.v1",accepted:true,checks,map:I.pinText(input.map),prior:I.pinText(input.prior),after:I.pinText(input.after),report:I.pinText(input.report),rows:I.pinText(input.rows),fixed_commit:m.fixed_commit,fixed_tree:m.fixed_root_tree,coverage:{before:3843,added:3,after:3846,total:15206,remaining:11360,core_reviewed:core,core_total:704,protocol_reviewed:protocol,protocol_total:56},source_bytes:bytes,source_test_methods:methods,native_tests:0,complete_input_blob_count:required.size,complete_input_blob_bytes:allBytes,distinct_git_trees:treeObjects.size,tree_evidence:treeEvidence,source_details:details,source_fix:m.repair.id,source_fix_native_qualified:false,support_new_credit:0,manual_semantic_reading_not_derived_from_identity_checks:true,whole_repository_audit_complete:false,H_calls:0,model_runs:0,refs_changed:false};
}
return verifyNetworkSourceBatch;