async function(){
 const I=Function(load("standard_integrity_helper").content+";return {pinText};")(),get=n=>JSON.parse(load("B62_RECEIVED/"+n).content);
 const ids=get("SOURCE_IDENTITIES.json"),ledger=get("READ_LEDGER.actual.json"),plan=get("RANGE_PLAN.final.json"),notes=get("SEMANTIC_NOTES.json"),delta=get("COVERAGE_DELTA.json"),history=get("RECOVERY_HISTORY.json"),prior=load("B62_ROOT_PRIOR_FILES");
 let checks=0;const check=(ok,m)=>{checks++;if(!ok)throw Error(m);};
 for(const x of [ids,ledger,plan,notes,delta]){check(x.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e","commit");check(x.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2","tree");}
 check(ids.files.length===50&&notes.files.length===50&&delta.new_files===50,"fifty");check(prior.length===3043&&new Set(prior.map(x=>x.path)).size===3043,"prior");
 check(delta.formal_predecessor_receipt===load("B61_ROOT_ACCEPTANCE").git_blob,"accepted predecessor");
 const priorSet=new Set(prior.map(x=>x.path)),plans=new Map(plan.ranges.map(x=>[x.id,x])),reads=new Map(ledger.records.map(x=>[x.id,x]));
 check(reads.size===180&&plans.size===180,"range ids");
 const valid=ledger.records.filter(x=>x.display_complete===true&&x.complete_display_pending===false&&x.read_credit===1),rejected=ledger.records.filter(x=>!x.display_complete);
 check(valid.length===177&&rejected.length===3&&ledger.complete_display_pending===0,"credit totals");
 for(const r of rejected){check(r.read_credit===0&&r.complete_display_pending===false,"zero credit");const p=reads.get(history.complete_replacements[r.id]);check(!!p&&p.display_complete&&p.read_credit===1,"replacement");for(const k of ["path","source_git_blob","start_line","end_line","bytes","sha256","git_blob"])check(r[k]===p[k],"exact replacement");}
 const rows=[],accepted=[];let bytes=0,lines=0;
 for(const p of ids.files){
  const c0=checks,raw=load("B62_RAW_"+p.git_blob);check(raw?.normal_fullfetch===true,"raw");const pin=I.pinText(raw.content);for(const k of ["bytes","sha256","git_blob"])check(pin[k]===p[k],"raw pin "+k);
  const ls=raw.content.match(/[^\n]*\n|[^\n]+$/g)||[];check(ls.length===p.lines,"lines");check(!priorSet.has(p.path),"disjoint");
  const n=notes.files.find(x=>x.path===p.path);check(!!n,"note");for(const k of ["bytes","sha256","git_blob","lines"])check(n[k]===p[k],"note pin");
  check(n.full_semantic_read===true&&["summary","actual_consumer","limitations"].every(k=>typeof n[k]==="string"&&n[k].length>0),"semantic note");
  const rr=valid.filter(x=>x.path===p.path).sort((a,b)=>a.start_line-b.start_line);check(rr.length===n.read_ids.length&&rr.every(x=>n.read_ids.includes(x.id)),"read ids");
  let next=1;const ranges=[];for(const r of rr){check(r.start_line===next&&r.end_line>=r.start_line&&r.end_line<=ls.length,"continuity");next=r.end_line+1;const q=plans.get(r.id);check(!!q,"plan exists");for(const k of ["path","source_git_blob","start_line","end_line","bytes","sha256","git_blob"])check(r[k]===q[k],"plan");
   check(r.source_git_blob===p.git_blob,"source");const h=I.pinText(ls.slice(r.start_line-1,r.end_line).join(""));for(const k of ["bytes","sha256","git_blob"])check(h[k]===r[k],"range hash");
   ranges.push({id:r.id,start:r.start_line,end:r.end_line,bytes:r.bytes,sha256:r.sha256});}
  check(next===ls.length+1,"EOF");bytes+=p.bytes;lines+=p.lines;rows.push({...p,ranges,checks:checks-c0,root_byte_range_verified:true,semantic_reader:"delegated audit agent"});
  accepted.push({...n,semantic_read_complete:true,semantic_summary_zh:[n.summary,n.actual_consumer,n.limitations].join("\n"),read_ranges:rr.map(r=>[r.start_line,r.end_line]),root_byte_range_verified:true,scope:"ROOT_formally_accepted_B62_fixed9b849"});
 }
 check(bytes===708110&&lines===19224,"totals");check(new Set(accepted.map(x=>x.path)).size===50,"unique");
 const canon=prior.map(({path,git_blob,bytes})=>({path,git_blob,bytes})).sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0),cp=I.pinText(JSON.stringify(canon,null,2)+"\n"),expected=delta.reconstruct_prior.canonical_identity_projection;for(const k of ["bytes","sha256","git_blob"])check(cp[k]===expected[k],"prior projection");
 const verify=Function("return ("+load("ROOT_VERIFY_TREE_FN")+")")(),tree=await verify(ids.source_tree,ids.files.map(({path,git_blob,bytes})=>({path,git_blob,bytes})),"R12_tree_cache");check(tree.verified===50&&tree.failures.length===0,"fixed tree");
 const receipt={schema:"ROOT-fifty-original-source-range-reception-v1",batch:"B62",source_commit:ids.source_commit,source_tree:ids.source_tree,author_delivery:load("B62_DEL").git_blob,notes_blob:load("B62_RECEIVED/SEMANTIC_NOTES.json").git_blob,ledger_blob:load("B62_RECEIVED/READ_LEDGER.actual.json").git_blob,root_full_original_fetches:50,original_bytes:bytes,original_lines:lines,valid_ranges:177,rejected_ranges_zero_credit:3,replacement_ranges_in_valid_total:3,checks,rows,fixed_tree_verified:true,prior_union_verified:true,semantic_read_delegated:true,project_or_science_tests:0};
 store("B62_ROOT_RANGE_RECEIPT",{content:JSON.stringify(receipt,null,2)+"\n"});store("B62_ROOT_ACCEPTED_FILES",accepted);return{checks,paths:50,formal_candidate:3093,valid_ranges:177,rejected:3,bytes,lines};
}