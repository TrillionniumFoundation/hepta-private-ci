// Independent review of retained HIA execution evidence; no model or target execution.
return function verify(h, members, payload, parentMembers) {
  let checks=0, products=0;
  const need=(ok,label)=>{checks++; if(!ok)throw Error(label);};
  const canon=x=>Array.isArray(x)?x.map(canon):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
  const same=(a,b)=>JSON.stringify(canon(a))===JSON.stringify(canon(b));
  const raw=n=>{const m=members[n];need(!!m,"member "+n);return m.encoding==="base64"?h.unb64(m.content):h.utf8(m.content);};
  const obj=n=>h.losslessJSON(members[n].content);
  const pin=b=>({bytes:b.length,sha256:h.sha256(b)});
  const pinEq=(b,p,label)=>need(same(pin(b),{bytes:p.bytes,sha256:p.sha256}),label);
  for(const [n,m] of Object.entries(members))pinEq(raw(n),m,"whole member "+n);
  const policy=JSON.parse(payload["transport_v1/POLICY.json"]);
  const root=policy.root, phases=["materialize","prepare","native","reference"];
  const phaseReceipts=[];
  for(const phase of phases){
    const start=obj("H/"+phase+"/START.response.json"), status=obj("H/"+phase+"/STATUS.response.json");
    const request=obj("requests/"+phase+".json");
    need(!start.reused&&start.launch.ok&&start.job.id===status.job_id,"actual identity "+phase);
    for(const k of ["host","executable","args","cwd","idempotency_key"])need(same(start.job[k],request[k]),"request identity "+phase+" "+k);
    need(request.idempotency_key===policy.keys[phase]&&request.timeout_seconds===policy.H_seconds[phase]&&request.memory_max_bytes===policy.memory_max_bytes[phase]&&request.cpu_quota_percent===100&&request.nice===10,"bounded request "+phase);
    need(status.exit_code===0&&status.output_complete&&status.output_durable&&status.terminal_publication_confirmed&&!status.timed_out&&!status.cancelled&&!status.automatic_retry,"closed actual "+phase);
    const reads=Object.keys(members).filter(n=>n.startsWith("H/"+phase+"/READ_")).sort().map(obj);
    const cursors={stdout:0,stderr:0}, hex={stdout:"",stderr:""};
    for(const page of reads){
      need(page.job_id===status.job_id,"page identity");
      for(const stream of ["stdout","stderr"]){
        const r=page[stream], b=h.unhex(r.bytes_hex);
        need(r.offset===cursors[stream]&&r.next_offset===r.offset+b.length,"contiguous "+phase+" "+stream);
        hex[stream]+=r.bytes_hex;cursors[stream]=r.next_offset;
      }
    }
    const streams={};
    for(const stream of ["stdout","stderr"]){
      const b=h.unhex(hex[stream]), last=reads.at(-1)[stream], s=status.log_bytes[stream];
      need(last.eof&&cursors[stream]===last.size&&s.seen===s.stored&&s.stored===b.length,"complete stream "+phase);
      need(status.log_synced[stream]&&!status.log_truncated[stream]&&status.log_errors[stream]===null,"durable stream "+phase);
      need(h.unutf8(b)===members["H/"+phase+"/"+stream+".txt"].content,"original full stream "+phase);
      streams[stream]=pin(b);
    }
    need(streams.stderr.bytes===0,"empty stderr "+phase);
    phaseReceipts.push({phase,job_id:status.job_id,request_digest:start.job.request_digest,request_fingerprint:start.job.request_fingerprint,full:true,durable:true,dual_eof:true,...streams});
  }
  const mat=obj("original_outputs/transport_v1/MATERIALIZATION_RECEIPT.json");
  need(mat.complete&&mat.first_error===null&&mat.compile_returns===89&&mat.source_count===96&&mat.input_count===11&&mat.sources_imported===0&&mat.HIA_calls===0&&mat.target_calls===0,"materialization counts");
  need(mat.files_created.length===111&&mat.first_read.length===111&&mat.second_read.length===111,"full materialization");
  need(same(mat.runtime_before,mat.runtime_after)&&same(mat.selectors,policy.selectors),"materialization runtime");
  for(const [i,f] of mat.files_created.entries()){
    need(f.complete&&typeof payload[f.path]==="string","created original "+f.path);
    pinEq(h.utf8(payload[f.path]),f,"created pin "+f.path);
    const a=mat.first_read[i],b=mat.second_read[i];
    need(a.path===root+"/"+f.path&&same(a,b)&&same(f.metadata,a.metadata)&&a.bytes===f.bytes&&a.sha256===f.sha256,"materialization identity");
  }
  const sourcePins=new Map(mat.first_read.map(x=>[x.path,x]));
  for(const phase of phases.slice(1)){
    const dir="original_outputs/"+phase+"_v1/",r=obj(dir+"RESULT.json"),mf=obj(dir+"OUTPUT_MANIFEST.json");
    need(r.complete&&r.first_error===null&&r.phase===phase,"stage completion");
    need(r.source_before.length===96&&same(r.source_before,r.source_after),"source identity "+phase);
    for(const f of r.source_before)need(same(f,sourcePins.get(f.path)),"original source join");
    need(r.runtime_observed_before.length===98&&same(r.runtime_observed_before,r.runtime_observed_after)&&same(r.runtime_observed_before,mat.runtime_before),"runtime identity");
    need(same(r.selectors_before,policy.selectors)&&same(r.selectors_after,policy.selectors),"43 fixed selectors");
    need(r.fits===0&&r.encoder_forwards===0&&r.teacher_calls===0&&r.flow_calls===0,"no additional training");
    need(same(r.data_lineage_before,r.data_lineage_after)&&r.data_lineage_before.new_inputs.length===11&&r.data_lineage_before.fixed_parent_files.length===9,"same complete data lineage");
    for(const f of r.data_lineage_before.new_inputs)pinEq(h.utf8(payload["inputs_v1/"+f.path.split("/").at(-1)]),f,"new original input");
    for(const f of r.data_lineage_before.fixed_parent_files){
      const fixed=policy.parent.fixed_files.find(x=>x.path===f.path);
      need(!!fixed&&fixed.bytes===f.bytes&&fixed.sha256===f.sha256,"fixed parent whole pin");
      if(fixed.metadata)need(same(fixed.metadata,f.metadata),"retained parent metadata");
    }
    for(const f of mf.files){need(f.complete,"closed output");pinEq(raw(dir+f.name),f,"output manifest "+f.name);}
    for(const side of ["before","after"]){
      const files=r["loaded_"+side].files, reread=r["loaded_"+side+"_recheck"];
      need(files.length===reread.length,"whole loaded reread");
      for(const f of files){
        const got=reread.find(z=>z.path===f.path);
        need(!!got&&got.bytes===f.bytes&&got.sha256===f.sha256&&same(got.metadata,f.metadata),"loaded byte identity");
        const fixed=sourcePins.get(f.path)||mat.runtime_before.find(z=>z.path===f.path);
        if(fixed)need(fixed.bytes===f.bytes&&fixed.sha256===f.sha256&&same(fixed.metadata,f.metadata),"fixed loaded origin");
        else if(f.path===policy.parent.elf.path){const original=parentMembers["original_outputs/emit_v1/ACTOR.so"];pinEq(h.unb64(original.content),f,"exact retained loaded target");}
        else need(f.path.startsWith("/usr/lib/python3.14/")&&f.path===f.module_path,"explicit stdlib admission");
      }
    }
  }
  const prepare=obj("original_outputs/prepare_v1/RESULT.json");
  need(prepare.emission_calls===0&&prepare.compile_calls===0&&prepare.target_calls===0,"zero new emission/compiler/target in preparation");
  need(same(prepare.reused_elf,{path:policy.parent.elf.path,bytes:30152,sha256:"5f8e536ab3fdf602b8f7c141afe44461e6702140ffe6cba2c5799cb73d545124"}),"same actual original ELF");
  need(prepare.parent_emission_before.length===22&&same(prepare.parent_emission_before,prepare.parent_emission_after),"all original emission outputs retained");
  for(const f of prepare.parent_emission_before){
    const n="original_outputs/emit_v1/"+f.path.split("/").at(-1),m=parentMembers[n];
    need(!!m,"parent original output exists");const b=m.encoding==="base64"?h.unb64(m.content):h.utf8(m.content);
    pinEq(b,f,"parent original whole output");
  }
  const publicRows=JSON.parse(payload["inputs_v1/PUBLIC_240.json"]).rows;
  const model=JSON.parse(payload["inputs_v1/CRITIC_Q24.json"]);
  const parameters=raw("original_outputs/prepare_v1/ACTOR_PARAMETERS.bin");
  const packed=raw("original_outputs/prepare_v1/ACTOR_INPUT_ROWS.bin");
  need(parameters.length===3204*8&&packed.length===240*6432,"native buffer sizes");
  const word=(bytes,i,signed=true)=>{let n=0n;for(let j=7;j>=0;j--)n=n*256n+BigInt(bytes[i*8+j]);return signed&&n>=(1n<<63n)?n-(1n<<64n):n;};
  const expectedParameters=[];
  for(let a=0;a<4;a++)expectedParameters.push(...model.heads_q24[a][0],...model.heads_q24[a][1],...model.control[a].weights_q24,model.control[a].bias_q24);
  for(let i=0;i<3204;i++)need(word(parameters,i)===BigInt(expectedParameters[i]),"parameter word "+i);
  const Q=1n<<24n, rne=n=>{let sign=n<0n?-1n:1n,a=n<0n?-n:n,q=a/Q,r=a%Q;return sign*(q+(2n*r>Q||(2n*r===Q&&(q&1n))?1n:0n));};
  const dot=(weights,x)=>{let v=0n;for(let i=0;i<weights.length;i++){v+=BigInt(weights[i])*BigInt(x[i]);products++;}return v;};
  const records=members["original_outputs/native_v1/NATIVE_STDOUT.jsonl"].content.trimEnd().split("\n").map(s=>h.losslessJSON(s));
  need(records.length===483,"native full record count");
  const attempts=records.filter(x=>x.kind==="attempt"),returns=records.filter(x=>x.kind==="return"),summary=records.at(-1);
  need(attempts.length===240&&returns.length===240&&summary.complete&&summary.target_load_attempts===1&&summary.target_load_returns===1&&summary.native_attempts===240&&summary.native_returns===240&&summary.all_input_files_unchanged,"actual target accounting");
  const comparison=obj("original_outputs/reference_v1/COMPARISON_240.json");
  need(comparison.complete&&comparison.matched_rows===240&&comparison.rows.length===240&&comparison.original_reader_work.head_returns===1920&&comparison.reference_mask_selector_evaluations===240&&comparison.original_stateful_selector_calls===0,"original reference accounting");
  let minMargin=null,clips=0;
  for(let i=0;i<240;i++){
    const row=publicRows[i],bytes=packed.slice(i*6432,(i+1)*6432),actual=returns[i],attempt=attempts[i],ref=comparison.rows[i];
    need(row.index===i&&actual.index===i&&attempt.index===i&&ref.index===i,"ordered row");
    for(let j=0;j<800;j++)need(word(bytes,j)===BigInt(row.x_q24[j]),"input word");
    for(let j=0;j<4;j++)need(word(bytes,800+j,false)===BigInt(Number(row.legal[j])),"legal word");
    pinEq(bytes,actual.input,"return input");pinEq(bytes,attempt.input,"attempt input");pinEq(parameters,actual.parameters,"return parameters");
    need(actual.status_word==="0"&&actual.input_unchanged&&actual.parameters_unchanged&&actual.output_guards_unchanged,"actual ABI result");
    const out=h.unhex(actual.output_hex);need(out.length===40,"whole output extent");
    const scores=[],projections=[];
    for(let a=0;a<4;a++){
      const left=rne(dot(model.heads_q24[a][0],row.x_q24.slice(0,384)));
      const right=rne(dot(model.heads_q24[a][1],row.x_q24.slice(384,768)));
      const control=rne(dot(model.control[a].weights_q24,row.x_q24.slice(768))+BigInt(model.control[a].bias_q24)*Q);
      let value=left+right+control;
      if(value>Q/16n){value=Q/16n;clips++;}if(value< -Q/16n){value=-Q/16n;clips++;}
      const score=value*16384n;scores.push(score);projections.push([Number(left),Number(right)]);
      need(word(out,a)===score&&score===BigInt(row.expected_scores_q32[a])&&score===BigInt(ref.original_scores_q32[a])&&score===BigInt(ref.scores_q32[a]),"exact score");
    }
    need(same(projections,row.expected_projection_q24)&&same(projections,ref.original_projection_q24),"exact projections");
    const legal=scores.map((s,a)=>({s,a})).filter(x=>row.legal[x.a]);let max=legal[0].s;for(const x of legal)if(x.s>max)max=x.s;
    const top=legal.filter(x=>x.s===max),selected=top.length===1?top[0].a:3;
    need(word(out,4,false)===BigInt(selected)&&selected===row.target&&selected===ref.selected&&selected===ref.original_selected,"original masked selector");
    for(const x of legal)if(x.a!==selected){const margin=(scores[selected]-x.s)/16384n;if(minMargin===null||margin<minMargin)minMargin=margin;}
    pinEq(out,ref.output,"reference raw output");
  }
  need(minMargin===2074n&&clips===0,"updated fixed row margin");
  const oldParams=h.unb64(parentMembers["original_outputs/emit_v1/ACTOR_PARAMETERS.bin"].content);
  let changedParameterWords=0;for(let i=0;i<3204;i++)if(word(oldParams,i)!==word(parameters,i))changedParameterWords++;
  need(changedParameterWords===2491,"same accepted one-step candidate parameter changes");
  const oldInputs=h.unb64(parentMembers["original_outputs/emit_v1/ACTOR_INPUT_ROWS.bin"].content);
  need(same(pin(oldInputs),pin(packed)),"same actual packed inputs as original baseline");
  return {schema:"hepta.hia.updated-actor-root-independent-actual-review.v1",accepted:true,scope:"fixed policy-preserving updated 240 rows on the same borrowed-buffer HIA ELF and original Reader",checks,affine_products:products,phase_receipts:phaseReceipts,original_outputs:32,original_source_files:96,original_runtime_files:98,original_public_rows:240,parameter_words:3204,changed_parameter_words:changedParameterWords,new_emission_calls:0,new_compiler_calls:0,input_words:192000,mask_words:960,matched_scores:960,matched_slots:240,min_legal_margin_q24:String(minMargin),clips,actual_target_loads:1,actual_native_calls:240,actual_reference_heads:1920,additional_target_calls:0,additional_reader_calls:0,additional_training_steps:0,universal_backend_refinement:false,performance_advantage_claimed:false};
};
