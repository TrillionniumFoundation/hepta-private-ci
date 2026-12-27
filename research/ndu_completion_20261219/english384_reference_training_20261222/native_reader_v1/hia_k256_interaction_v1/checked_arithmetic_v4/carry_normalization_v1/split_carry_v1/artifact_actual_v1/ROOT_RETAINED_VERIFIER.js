function verify(c,h) {
  const checks=[],check=(name,ok)=>{checks.push({name,ok:!!ok});if(!ok)throw Error(name);};
  const same=h.same,parse=h.losslessJSON,bytes=s=>h.utf8(s).length;
  const canonical=v=>v&&typeof v==="object"?(Array.isArray(v)?v.map(canonical):Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])]))):v;
  const pin=s=>({bytes:bytes(s),sha256:h.sha256(s)});
  const equalPin=(x,s)=>x.bytes===bytes(s)&&x.sha256===h.sha256(s);
  const m=c.members,a=parse(m["originals/ARTIFACT_RESULT.json"].content),b=parse(m["originals/BOOTSTRAP_RESULT.json"].content);
  const mf=parse(m["originals/OUTPUT_MANIFEST.json"].content);
  check("complete immutable bundle",equalPin({bytes:2512929,sha256:"1f0c27cc1d87e359dab34dcae8ab7460697f37ddbc41e550477ee5935d81df28"},c.bundleText));
  check("369 distinct payloads",Object.keys(m).length===369);
  for(const [n,x] of Object.entries(m))check("payload:"+n,equalPin(x,x.content));
  const start=parse(m["H_START.json"].content),status=parse(m["H_STATUS.json"].content),read=parse(m["H_READ.json"].content);
  const request=parse(c.companion["ARTIFACT_REQUEST.json"].content).request;
  for(const k of ["host","executable","args","cwd","idempotency_key"])check("actual launch:"+k,same(start.job[k],request[k]));
  const job="1a2b89adc9d-49c7-5e1",digest="9de0045ad21a77644c83b629aff502de318f8c4cf2084e4b5e14cb5fffd43d0b";
  check("single actual H identity",start.job.id===job&&start.job.request_digest===digest&&status.job_id===job&&read.job_id===job&&start.reused===false&&start.launch.ok===true);
  check("H durable terminal success",status.exit_code===0&&status.state==="succeeded"&&status.output_complete&&status.output_durable&&status.terminal_publication_confirmed&&!status.timed_out&&!status.cancelled&&!status.automatic_retry);
  for(const n of ["stdout","stderr"]){const x=read[n],v=status.log_bytes[n];
    check("complete original stream:"+n,x.offset===0&&x.eof===true&&x.next_offset===x.size&&bytes(x.text)===x.size&&h.unutf8(h.unhex(x.bytes_hex))===x.text&&v.seen===x.size&&v.stored===x.size&&status.log_synced[n]===true&&status.log_errors[n]===null&&status.log_truncated[n]===false);
  }
  check("expected complete streams",read.stdout.size===502&&read.stderr.size===0);
  const stdout=parse(read.stdout.text);
  check("stdout success prefix",stdout.passed===true&&stdout.first_error===null&&same(stdout.late_errors,[]));
  for(const [k,n] of [["manifest","OUTPUT_MANIFEST.json"],["result","BOOTSTRAP_RESULT.json"]])check("stdout durable output:"+n,equalPin(stdout[k],m["originals/"+n].content)&&stdout[k].path.endsWith("/artifact_split_carry_run_v1/"+n));
  const originals=Object.keys(m).filter(n=>n.startsWith("originals/"));
  check("365 original outputs",originals.length===365&&originals.reduce((s,n)=>s+m[n].bytes,0)===1899034);
  check("manifest complete set",mf.files.length===364&&same(mf.files.map(x=>"originals/"+x.path).sort(),originals.filter(x=>!x.endsWith("/OUTPUT_MANIFEST.json")).sort()));
  for(const x of mf.files)check("manifest:"+x.path,equalPin(x,m["originals/"+x.path].content));
  check("successful exact subject",a.ok===true&&a.complete===true&&a.status==="smt_validated"&&a.function==="k256_j"&&same(a.subject,c.oldArtifact.validation.subject));
  for(const k of ["assumptions","unproved_obligations","limits","model_counts","image_binding","core_add_range_normalization"])check("unchanged original contract:"+k,same(a[k],c.oldArtifact.validation[k]));
  check("bootstrap scope",b.passed===true&&b.first_error===null&&same(b.late_errors,[])&&b.mode==="artifact"&&b.native_Z3_called===true&&b.compiler_or_emitter_called===false&&b.encoding_check_reperformed===false&&b.target_ELF_executed===false&&b.required_claims_waived===false);
  const freeze=parse(c.companion["SOURCE_FREEZE.json"].content);
  check("reviewed source freeze",equalPin({bytes:10142,sha256:"1e6f00ddd51686396b1bd9f3c0755e2154599ebe735caec90515e8f45c2f355f"},c.companion["SOURCE_FREEZE.json"].content));
  check("58 exact source names",freeze.files.length===58&&same(freeze.files.map(x=>x.path).sort(),Object.keys(b.source_before).sort()));
  for(const f of freeze.files){const actual=b.source_before[f.path];
    check("frozen and unchanged source:"+f.path,actual.bytes===f.bytes&&actual.sha256===f.sha256&&same(actual,b.source_after[f.path])&&same(actual,c.material.first[f.path])&&same(actual,c.material.second[f.path])&&same(actual,c.lemmaBootstrap.source_before[f.path])&&same(actual,c.lemmaBootstrap.source_after[f.path]));
  }
  for(const k of ["runtime","solver"]){
    check("original retained environment:"+k,same(b[k+"_before"],b[k+"_after"])&&same(b[k+"_before"],c.lemmaBootstrap[k+"_before"])&&same(b[k+"_before"],c.oldBootstrap[k+"_after"]));
  }
  check("same three original subjects before/after and prior artifact",same(b.originals_before,b.originals_after)&&same(b.originals_before,c.oldBootstrap.originals_after));
  check("lemma scope excludes actual subjects",same(c.lemmaBootstrap.originals_before,{})&&same(c.lemmaBootstrap.originals_after,{}));
  check("accepted original parent freeze",same(b.parent_freeze_before,b.parent_freeze_after)&&same(b.parent_freeze_before,c.lemmaBootstrap.parent_freeze_before)&&b.parent_freeze_before.bytes===freeze.parent_source_freeze.bytes&&b.parent_freeze_before.sha256===freeze.parent_source_freeze.sha256);
  check("three exact original subjects",Object.keys(b.originals_before).length===3&&b.originals_before["ORIGINAL_OBJECT.o"].sha256===a.subject.object_sha256&&b.originals_before["ORIGINAL_FINAL.elf"].sha256===a.subject.final_image_sha256);
  check("three runtime files",Object.keys(b.runtime_before).length===3);
  check("solver identities",same(a.solver,b.solver_before)&&same(a.checker.solver,a.solver)&&a.solver.version==="4.15.4");
  check("checker source set",Object.keys(a.source_identity).length===53&&same(a.source_identity,a.checker.source_identity));
  for(const [n,p] of Object.entries(a.source_identity))check("checker byte identity:"+n,b.source_before["hepta/"+n].sha256===p);
  const final=a.obligations[4],part=final.partition;
  check("all required top-level obligations",a.obligations.length===5&&final.complete===true&&final.completed_subqueries===177&&final.result==="unsat"&&final.expected==="unsat");
  check("174 unpruned terminal cells",part.core_terminal_paths===6&&part.machine_terminal_paths===29&&part.cross_product_cells===174&&part.cells_pruned===0&&part.structural_queries===3&&part.total_queries===177&&part.raw_abi_assumptions_unchanged===true);
  check("same partition limits",same(part,c.oldArtifact.validation.obligations[4].partition)&&same(part.limits,a.checker.final_partition_limits));
  const rows=[...a.obligations.slice(0,4),...final.subobligations],oldRows=[...c.oldArtifact.validation.obligations.slice(0,4),...c.oldArtifact.validation.obligations[4].subobligations];
  const names=["caller_contract_nonvacuous","machine_memory_access_bounds","sysv_stack_alignment_and_preservation","all_inputs_reach_a_terminal_model_outcome","partition_domain_coverage","partition_core_paths_disjoint","partition_machine_paths_disjoint"];
  for(let i=0;i<6;i++)for(let j=0;j<29;j++)names.push("terminal_pair_"+String(i).padStart(2,"0")+"_"+String(j).padStart(2,"0"));
  check("all 181 exact ordered queries",rows.length===181&&same(rows.map(x=>x.name),names));
  const norm=a.terminal_split_carry_normalization;
  check("no premise or first-query change",norm.rule==="unsigned-increment-split-cover.v1"&&norm.stage==="after-complete-terminal-model-construction"&&same(norm.assumptions_added,[])&&norm.first_four_formulas_changed===false&&norm.terminal_rows_removed===0);
  const recordKeys=Object.keys(norm.records);
  check("four normalization records",recordKeys.length===4);
  let recordBytes=0;
  for(const [p,r] of Object.entries(norm.records)){const raw=JSON.stringify(canonical(r));recordBytes+=bytes(raw);
    check("canonical normalization record:"+p,h.sha256(raw)===p&&r.rule===norm.rule&&same(r.assumptions_added,[])&&r.increment==="1"&&r.narrow_width===47&&r.carrier_width===64&&r.replacement_smt2==="true");
  }
  check("normalization record byte cap",recordBytes===3925&&norm.certificate_bytes===3925&&recordBytes<=1048576);
  const applications=Object.fromEntries(norm.applications.map(x=>[x.name,x]));
  check("74 distinct normalization applications",norm.applications.length===74&&Object.keys(applications).length===74);
  const oldByName=Object.fromEntries(oldRows.map(x=>[x.name,x]));
  let originalBytes=0,solvedBytes=0,queryBytes=0,diagnosticBytes=0,modified=0,rewrites=0,inherited=0,solverSeconds=0,previousTimeout=60000;
  for(let i=0;i<rows.length;i++){
    const r=rows[i],key="originals/queries/"+r.query_file,x=m[key],d=m[key+".result.json"],diag=parse(d.content),app=applications[r.name];
    check("query result and immutable sidecar:"+r.name,same(diag,r)&&r.query_sha256===x.sha256&&r.result===(i===0?"sat":"unsat")&&r.expected===r.result&&r.reason_unknown===null);
    check("shared decreasing deadline:"+r.name,Number.isInteger(r.solver_timeout_ms)&&r.solver_timeout_ms>0&&r.solver_timeout_ms<=previousTimeout&&r.solver_timeout_ms<=60000);
    previousTimeout=r.solver_timeout_ms;solverSeconds+=r.elapsed_seconds;queryBytes+=x.bytes;diagnosticBytes+=d.bytes;
    let original=x.content,solved=x.content;
    if(app){
      const lines=x.content.split("\n"),end=lines.indexOf("; original-query-end");
      check("full original formula envelope:"+r.name,lines[0]==="; hepta.source-equivalent-terminal-normalization.v1"&&lines[3]==="; original-query-begin"&&end>4&&lines.slice(4,end).every(s=>s.startsWith("; ")));
      original=lines.slice(4,end).map(s=>s.slice(2)).join("\n")+"\n";
      solved=lines.slice(end+1).join("\n");
      const op=pin(original),sp=pin(solved);
      check("original/solved exact pins:"+r.name,lines[1]==="; original-query-bytes: "+op.bytes&&lines[2]==="; original-query-sha256: "+op.sha256&&op.sha256===r.original_query_sha256&&op.sha256===app.original_query_sha256&&sp.sha256===r.solved_query_sha256&&sp.sha256===app.solved_query_sha256);
      check("bounded admitted rewrite:"+r.name,i>=4&&r.split_carry_rewrites===app.rewrite_count&&app.rewrite_count>0&&app.rule===norm.rule&&same(app.assumptions_added,[])&&app.terminal_rows_removed===0&&app.visited_ast_nodes<=32768&&app.record_sha256.every(p=>recordKeys.includes(p)));
      modified++;rewrites+=app.rewrite_count;
    }else{
      check("unmodified original formula:"+r.name,r.original_query_sha256===undefined&&r.solved_query_sha256===undefined&&r.split_carry_rewrites===undefined&&!x.content.startsWith("; hepta.source-equivalent-terminal-normalization.v1"));
    }
    check("complete solver bodies:"+r.name,original.endsWith("\n(check-sat)\n")&&solved.endsWith("\n(check-sat)\n"));
    originalBytes+=bytes(original);solvedBytes+=bytes(solved);
    if(oldByName[r.name]){const old=oldByName[r.name],oldText=c.oldMembers["queries/"+old.query_file].content;
      check("same original previous formula:"+r.name,original===oldText&&h.sha256(original)===old.query_sha256);
      inherited++;
    }
    if(i>=7)check("correct cell labels:"+r.name,r.core_path===Math.floor((i-7)/29)&&r.machine_path===(i-7)%29);
  }
  check("all 171 original queries preserved",oldRows.length===171&&inherited===171);
  check("all 74 changes and 80 rewrites",modified===74&&rewrites===80&&rows.length-modified===107);
  check("exact formula and sidecar totals",originalBytes===1001628&&solvedBytes===965822&&queryBytes===1489299&&diagnosticBytes===93345&&queryBytes<=67108864);
  check("complete original 60-second proof",a.elapsed_seconds<60&&a.elapsed_seconds>0&&b.elapsed_before_final_outputs<120&&Math.abs(solverSeconds-18.55884346179664)<1e-9);
  return {schema:"hepta.hia.split-carry-artifact-root-acceptance.v1",complete:true,job_id:job,request_digest:digest,checks:checks.length,check_rows:checks,queries:181,sat:1,unsat:180,unknown:0,original_outputs:365,original_output_bytes:1899034,inherited_original_queries:171,new_original_queries:10,modified_queries:74,unchanged_queries:107,rewrites:80,record_count:4,record_bytes:recordBytes,original_query_bytes:originalBytes,solved_query_bytes:solvedBytes,retained_query_bytes:queryBytes,sidecar_bytes:diagnosticBytes,validation_elapsed_seconds:a.elapsed_seconds,solver_seconds:solverSeconds,source_files:58,runtime_files:3,original_subjects:3,subject:a.subject,scope:a.property,assumptions:a.assumptions,unproved_obligations:a.unproved_obligations,target_ELF_executed:false,no_new_solver_call:true};
}
