function verifyNduGateText(p) {
 const checks=[];const need=(x,s)=>{checks.push({label:s,passed:!!x});if(!x)throw Error(s);};
 const d=JSON.parse(p.ndu_gate_delta),r=JSON.parse(p.ndu_gate_run),b=JSON.parse(p.ndu_gate_binding),delivery=JSON.parse(p.ndu_gate_delivery);
 for(const kind of ["helper","workflow"]){
  const old=p["cache_old_"+kind];let s=old;
  for(const [i,e] of d[kind+"_replacements"].entries()){need(s.split(e.before).length-1===e.occurrences,kind+":forward occurrence:"+i);s=s.split(e.before).join(e.after);}
  need(s===p["ndu_gate_"+kind],kind+":complete forward bytes");
  for(const [i,e] of [...d[kind+"_replacements"]].reverse().entries()){need(s.split(e.after).length-1===e.occurrences,kind+":inverse occurrence:"+i);s=s.split(e.after).join(e.before);}
  need(s===old,kind+":complete inverse bytes");
 }
 function block(s,name){
  const lines=s.split("\n"),i=lines.findIndex(x=>new RegExp("^ *def "+name+"\\(").test(x));
  need(i>=0,"named plain-text definition:"+name);
  const indent=lines[i].match(/^ */)[0].length;let j=i+1;
  while(j<lines.length){const q=lines[j];if(q.trim()&&q.match(/^ */)[0].length<=indent)break;j++;}
  return lines.slice(i,j).join("\n").trimEnd();
 }
 for(const f of d.unchanged_functions)need(block(p.ndu_gate_helper,f.function)===block(p.cache_old_helper,f.function),"same full textual function:"+f.function);
 for(const k of ["source_commit","source_tree","base_commit"])need(r[k]===b[k]&&r[k]===delivery[k],"exact fixed source:"+k);
 need(r.source_commit==="f3b3d4af1a654c05d3f1f90d94bd9f602e016aed"&&r.base_commit==="497f712bc1a73819bac4778a173991b1163459ce","applied repair and real parent");
 need(r.pins.length===70&&new Set(r.pins.map(x=>x.path)).size===70,"all seventy unique fixed source tuples");
 need(r.pins.filter(x=>x.path.startsWith("codex-rs/hepta-ndu/src/")).length===54,"54 NDU source identities; not semantic reading");
 need(r.pins.reduce((s,x)=>s+x.bytes,0)===1045617,"exact declared input bytes");
 for(const row of r.pins){const match=b.pins.find(x=>x.path===row.path);need(!!match&&["path","git_blob","bytes","sha256"].every(k=>row[k]===match[k]),"same binding tuple:"+row.path);}
 const wanted={"codex-rs/hepta-ndu/src/evaluator.rs":"12cb16fb406350fc9a91024855d170af7dcd690e","codex-rs/hepta-ndu/src/evaluator_tests.rs":"192a5947d33ec4d3eb618aa3471a2a72120df3c9","codex-rs/hepta-ndu/src/owner.rs":"1796ecb3ab677f69d9e1cfaa2917b290fd24a7aa","codex-rs/hepta-ndu/src/owner_tests.rs":"8d676c8f96d9b90c271b0aa3a5fdf5742f32ce72","codex-rs/hepta-ndu/src/scoring.rs":"0d7be0b8a5731013cbe8bc0265889e652e35f2fd"};
 need(JSON.stringify(r.changed_rust)===JSON.stringify(Object.keys(wanted)),"exact five edited Rust paths");
 for(const [path,blob] of Object.entries(wanted))need(r.pins.find(x=>x.path===path).git_blob===blob,"actual applied Rust byte identity:"+path);
 need(JSON.stringify(r.packages)==='["codex-hepta-ndu"]',"whole actual NDU package");
 need(JSON.stringify(r.required_tests)===JSON.stringify(delivery.required_tests)&&r.required_tests.length===2,"two necessary tests in addition to whole package");
 for(const row of r.engineering_sources){const entry=delivery.entries.find(x=>x.path===row.path);need(!!entry&&["path","git_blob","bytes","sha256"].every(k=>row[k]===entry[k]),"actual engineering tuple:"+row.path);}
 return {schema:"hepta.ndu-scalarization.root-text-admission.v1",passed:true,check_count:checks.length,checks,
  reader_scope:"JSON identities, complete bidirectional text deltas and unchanged function bodies. No Python parser or candidate execution.",
  independent_crypto_recalculation:false,source_seventy_crypto_reads:"Author and independent peer; gate rechecks actual source before execution",candidate_AST_import_or_execution:false,Rust_build_test_fix_fmt:false,model_or_RNG:false};
}
const result = verifyNduGateText(packet);
