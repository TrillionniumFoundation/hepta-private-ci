function verifyFixedCoverageIncrement(input,I){
 "use strict";
 let checks=0;
 function need(ok,msg){checks++;if(!ok)throw new Error("COVERAGE_INCREMENT_REJECT:"+msg);}
 function same(a,b){return JSON.stringify(a)===JSON.stringify(b);}
 function pinBody(s,p,label){need(typeof s==="string",label+":whole_text");const q=I.pinText(s);need(q.bytes===p.bytes&&q.sha256===p.sha256&&q.git_blob===p.git_blob,label+":whole_pin");return q;}
 function pathOK(p){return typeof p==="string"&&p.length>0&&!p.includes("\0")&&!p.includes("\\")&&!p.startsWith("/")&&p.split("/").every(x=>x&&x!=="."&&x!=="..");}
 const PLAN={bytes:48740,sha256:"982ea92582526ece60f0bf26d091b738147df9febc7da402dcc49e88460658b8",git_blob:"ba486b4e1529967e16c39fae22922006f7d897cc"};
 pinBody(input.planText,PLAN,"plan");
 const p=JSON.parse(input.planText);
 need(p.schema==="hepta.R24.fixed-source-coverage-increment.v1","schema");
 need(p.repository==="TrillionniumFoundation/hepta-private-ci","repository");
 need(p.source_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&p.source_tree==="092e11e2f82905aa9703c3b098e97b69be7d5b0f","fixed_snapshot");
 need(p.denominator===15206,"fixed_denominator");
 pinBody(input.baseText,p.base,"base");
 pinBody(input.finalText,p.final,"final");
 const base=JSON.parse(input.baseText),final=JSON.parse(input.finalText);
 need(base.source_commit===p.source_commit&&final.source_commit===p.source_commit&&base.source_tree===p.source_tree&&final.source_tree===p.source_tree,"ledger_snapshot");
 need(base.denominator===15206&&final.denominator===15206&&base.denominator_origin===p.denominator_origin&&final.denominator_origin===p.denominator_origin,"denominator_origin_preserved");
 need(base.entries.length===3737&&base.reviewed_count===3737&&base.inferred_remaining_paths===11469,"base_counts");
 need(final.entries.length===3773&&final.reviewed_count===3773&&final.inferred_remaining_paths===11433,"final_counts");
 need(base.all_repository_audit_complete===false&&final.all_repository_audit_complete===false&&final.new_native_qualification_by_this_agent===0,"incomplete_no_new_native");
 need(same(final.entries.slice(0,3737),base.entries),"all_base_entries_unchanged");
 need(same(final.entries.slice(3737),p.append_entries)&&p.append_entries.length===36,"exact36_append");
 need(Array.isArray(p.new_sources)&&p.new_sources.length===36,"source_inventory");
 const allowedPatch=["reviewed_count","inferred_remaining_paths","additional_source_fix_proposals","inherited_status_metadata_scope","additional_source_semantic_batches"];
 need(same(Object.keys(p.metadata_patch),allowedPatch),"only_declared_metadata_patch");
 const merged=JSON.parse(input.baseText);
 merged.entries.push(...p.append_entries);
 for(const k of allowedPatch)merged[k]=p.metadata_patch[k];
 need(JSON.stringify(merged,null,2)+"\n"===input.finalText,"complete_final_byte_reconstruction");
 need(same(final.additional_source_fix_proposals.slice(0,base.additional_source_fix_proposals.length),base.additional_source_fix_proposals)&&final.additional_source_fix_proposals.length===base.additional_source_fix_proposals.length+1,"old_proposals_preserved_one_append");
 need(final.additional_source_fix_proposals.at(-1).id==="MCP-FILE-ARRAY-01"&&final.additional_source_fix_proposals.at(-1).native_qualified===false&&final.additional_source_fix_proposals.at(-1).applied===false,"source_only_proposal_status");
 const byPath=new Map();
 for(const row of final.entries){need(pathOK(row.path)&&/^[a-f0-9]{40}$/.test(row.git_blob),"ledger_path_blob");need(!byPath.has(row.path),"no_repeated_ledger_path:"+row.path);byPath.set(row.path,row);}
 function shaBytes(h){need(/^[a-f0-9]{40}$/.test(h),"tree_entry_sha");return Uint8Array.from(h.match(/../g),x=>parseInt(x,16));}
 function compareBytes(a,b){const n=Math.min(a.length,b.length);for(let i=0;i<n;i++)if(a[i]!==b[i])return a[i]-b[i];return a.length-b.length;}
 function treeHash(entries){
  const prepared=entries.map(e=>{
   need(["040000","100644","100755","120000","160000"].includes(e.mode),"git_mode");
   need(e.type===(e.mode==="040000"?"tree":e.mode==="160000"?"commit":"blob"),"git_mode_type");
   need(pathOK(e.name)&&!e.name.includes("/"),"git_basename");
   return{...e,sort:I.utf8(e.name+(e.type==="tree"?"/":""))};
  }).sort((a,b)=>compareBytes(a.sort,b.sort));
  const chunks=[];let n=0;let previous=null;
  for(const e of prepared){need(previous!==e.name,"tree_unique_name");previous=e.name;const a=I.utf8((e.mode==="040000"?"40000":e.mode)+" "+e.name+"\0"),h=shaBytes(e.sha);chunks.push(a,h);n+=a.length+h.length;}
  const head=I.utf8("tree "+n+"\0"),out=new Uint8Array(head.length+n);out.set(head);let at=head.length;for(const c of chunks){out.set(c,at);at+=c.length;}return I.sha1(out);
 }
 const trees={},treeProofs=[];
 for(const k of ["root","codex","core"]){
  pinBody(input.treeTexts[k],p.trees[k],"raw_tree_"+k);
  const t=JSON.parse(input.treeTexts[k]);need(t.sha===p.trees[k].tree_sha&&t.truncated===false&&Array.isArray(t.tree),"tree_envelope_"+k);
  const seen=new Set();for(const e of t.tree){need(pathOK(e.path)&&!seen.has(e.path),"tree_path_unique_"+k);seen.add(e.path);}
  if(k!=="core"){need(t.tree.every(e=>!e.path.includes("/")),"shallow_"+k);const h=treeHash(t.tree.map(e=>({...e,name:e.path})));need(h===t.sha,"full_shallow_git_object_"+k);treeProofs.push({directory:k,tree_sha:h,entries:t.tree.length});}
  trees[k]=t;
 }
 need(trees.root.sha===p.source_tree,"root_tree_matches_fixed_ledger");
 const codexLink=trees.root.tree.find(e=>e.path==="codex-rs"),coreLink=trees.codex.tree.find(e=>e.path==="core");
 need(codexLink?.type==="tree"&&codexLink.sha===trees.codex.sha&&coreLink?.type==="tree"&&coreLink.sha===trees.core.sha,"root_codex_core_membership");
 const declaredDirs=new Map([["",trees.core.sha]]),groups=new Map([["",[]]]),coreByPath=new Map();
 for(const e of trees.core.tree){coreByPath.set(e.path,e);if(e.type==="tree"){declaredDirs.set(e.path,e.sha);groups.set(e.path,[]);}}
 for(const e of trees.core.tree){const i=e.path.lastIndexOf("/"),parent=i<0?"":e.path.slice(0,i),name=e.path.slice(i+1);need(groups.has(parent),"recursive_parent_exists");groups.get(parent).push({...e,name});}
 for(const [dir,es] of [...groups].sort((a,b)=>b[0].split("/").length-a[0].split("/").length)){
  const h=treeHash(es);need(h===declaredDirs.get(dir),"full_recursive_git_object:"+dir);treeProofs.push({directory:"core"+(dir?"/"+dir:""),tree_sha:h,entries:es.length});
 }
 const coreBlobs=trees.core.tree.filter(e=>e.type==="blob").length;
 need(coreBlobs===704&&groups.size===49&&trees.core.tree.length===752,"complete_core_tree_counts");
 const batches=final.additional_source_semantic_batches;
 need(batches.length===7&&input.batches.length===7&&p.batch_map_source_keys.length===7,"seven_batches");
 need(Object.keys(input.sources).length===36,"exact_whole_source_body_count");
 const sourcePins=new Map(p.new_sources.map(s=>[s.path,s]));need(sourcePins.size===36,"source_pin_unique");
 let appended=[],newBytes=0,declaredTests=0,coreRunning=315;const batchResults=[],sourceResults=[];
 for(let i=0;i<7;i++){
  const b=batches[i],z=input.batches[i];
  pinBody(z.reviewText,b.review,"batch"+i+"_review");
  pinBody(z.mapText,b.input_map,"batch"+i+"_map");
  pinBody(z.rowsText,b.rows,"batch"+i+"_rows");
  const m=JSON.parse(z.mapText),rs=JSON.parse(z.rowsText),ms=m[p.batch_map_source_keys[i]];
  need(Array.isArray(rs)&&rs.length===b.new_paths&&Array.isArray(ms)&&ms.length===rs.length,"batch"+i+"_whole_source_rows");
  need((m.source_commit||m.fixed_commit)===p.source_commit,"batch"+i+"_snapshot");
  need((typeof m.prior_ledger==="string"?m.prior_ledger:m.prior_ledger.git_blob)===b.prior_ledger.git_blob,"batch"+i+"_historical_prior_reference");
  need(b.native_test_methods_executed===0&&b.whole_repository_audit_complete===false,"batch"+i+"_no_execution_or_complete_claim");
  const mm=new Map(ms.map(v=>[v.path,v]));need(mm.size===ms.length,"batch"+i+"_map_unique");
  let bytes=0;
  for(const r of rs){
   need(r.path.startsWith("codex-rs/core/")&&!base.entries.some(x=>x.path===r.path),"new_fixed_core_path:"+r.path);
   need(["whole_source_semantic_review","whole_production_source_and_tests_semantic_review"].includes(r.evidence_kind)&&typeof r.reason==="string"&&r.reason.length>15,"semantic_review_not_collection:"+r.path);
   need(r.review===b.review.git_blob&&r.input_map===b.input_map.git_blob&&r.native_executed_in_review!==true,"row_review_binding:"+r.path);
   const mp=mm.get(r.path),sp=sourcePins.get(r.path);
   need(mp&&sp&&mp.git_blob===r.git_blob&&mp.bytes===r.bytes&&sp.git_blob===r.git_blob&&sp.bytes===r.bytes&&mp.sha256===sp.sha256,"map_source_pin:"+r.path);
   const actual=pinBody(input.sources[r.path],sp,"whole_source:"+r.path);
   const member=coreByPath.get(r.path.slice("codex-rs/core/".length));
   need(member?.type==="blob"&&member.sha===r.git_blob&&member.mode===r.mode&&member.size===r.bytes,"fixed_tree_member:"+r.path);
   bytes+=actual.bytes;sourceResults.push({path:r.path,...actual,review:r.review,input_map:r.input_map});
  }
  need(bytes===b.new_source_bytes,"batch"+i+"_bytes");
  need(Number.isSafeInteger(b.declared_source_test_methods)&&b.declared_source_test_methods>=0,"batch"+i+"_test_declarations_only");
  coreRunning+=rs.length;need(b.core_reviewed===coreRunning&&b.core_total===704,"batch"+i+"_cumulative_core_count");
  appended.push(...rs);newBytes+=bytes;declaredTests+=b.declared_source_test_methods;
  batchResults.push({index:i,new_paths:rs.length,whole_source_bytes:bytes,declared_test_methods_read:b.declared_source_test_methods,native_test_methods_executed:0,review:b.review.git_blob,map:b.input_map.git_blob,rows:b.rows.git_blob});
 }
 need(same(appended,p.append_entries),"all_batch_rows_exact_order");
 need(newBytes===489360&&declaredTests===84&&coreRunning===351,"increment_totals");
 need(base.entries.filter(x=>x.path.startsWith("codex-rs/core/")).length===315&&final.entries.filter(x=>x.path.startsWith("codex-rs/core/")).length===351,"core_ledger_counts");
 need(p.expected.source_collection_alone_coverage_credit===0&&p.expected.external_HIA_fixed_repository_coverage_credit===0&&p.expected.reused_response_adapter_coverage_credit===0,"excluded_collection_and_reuse");
 return{
  schema:"hepta.R24.fixed-source-coverage-increment-result.v1",success:true,checks,
  source_commit:p.source_commit,source_tree:p.source_tree,base:p.base,final:p.final,plan:PLAN,
  counts:{inherited_semantic_paths:3737,new_semantic_paths:36,new_whole_source_bytes:newBytes,semantic_paths:3773,denominator:15206,pending_paths:11433,core_semantic_paths:351,core_files:704,declared_source_test_methods_read:declaredTests,new_native_test_methods_executed:0,whole_repository_audit_complete:false},
  complete_git_tree_objects_reconstructed:treeProofs.length,tree_proofs:treeProofs,batches:batchResults,sources:sourceResults,
  exclusions:{source_or_tree_collection_alone_credit:0,external_HIA_source_files:298,external_HIA_source_bytes:4543566,external_HIA_fixed_repository_credit:0,reused_response_adapter_credit:0},
  evidence_boundary:"Identity and exact accounting replay of previously authored whole-source semantic reports. This program does not automatically certify human reading, production correctness, native execution, scientific completion, current-main state, or an independent full-repository census. The unchanged base3737 remains inherited; the fixed15206 denominator and its original derivation are preserved."
 };
}
return verifyFixedCoverageIncrement;
