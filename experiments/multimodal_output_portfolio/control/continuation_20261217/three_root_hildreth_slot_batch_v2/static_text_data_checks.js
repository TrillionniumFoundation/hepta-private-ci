// Pure text/JSON/hash accounting only; no Python AST, import or candidate execution.
function verifySlotBatchPackage(files, base, originals, H) {
  const rows = [];
  const check = (name, passed, detail = null) => {
    rows.push({name, passed: passed === true, detail});
    if (passed !== true) throw Error(name);
  };
  const pin = raw => H.identity(raw);
  const samePin = (raw, expected) => {
    const got = pin(raw);
    return ["bytes","sha256","git_blob"].every(k => got[k] === expected[k]);
  };
  function replay(name, source) {
    const d = JSON.parse(files[name]);
    let forward = base[source];
    check(name+" original identity", samePin(forward,d.from));
    for (const r of d.replacements) {
      check(name+" old unique", forward.split(r.old).length === 2);
      forward = forward.replace(r.old,r.new);
    }
    check(name+" exact forward", forward === files[source] && samePin(forward,d.to));
    let reverse = files[source];
    for (const r of d.replacements.slice().reverse()) {
      check(name+" new unique", reverse.split(r.new).length === 2);
      reverse = reverse.replace(r.new,r.old);
    }
    check(name+" exact reverse", reverse === base[source]);
  }
  replay("MODEL_EXACT_DELTA.json","sources/neural_media_model.py");
  replay("WORKER_EXACT_DELTA.json","sources/neural_media_worker.py");
  replay("PARENT_EXACT_DELTA.json","control/run_training_parent.py");
  replay("RUN_EXACT_DELTA.json","RUN_BOUND.json");
  for (const source of ["control/admit_training_inputs.py","control/frozen_phase.py",
       "sources/neural_media_codecs.py","sources/neural_media_tree.py",
       "sources/empirical_entropic_interval.py","OUTPUT_CAPS.json"]) {
    check(source+" unchanged", files[source] === base[source]);
  }
  const closure = JSON.parse(files["SOURCE_CLOSURE.json"]);
  const manifest = JSON.parse(files["sources/SOURCE_MANIFEST.json"]);
  check("nine source closure", closure.source_count === 9 && closure.sources.length === 9);
  for (const x of closure.sources) check(x.name+" closure", samePin(files[x.name],x));
  check("closure total",closure.total_source_bytes === closure.sources.reduce((a,x)=>a+x.bytes,0));
  for (const [name,x] of Object.entries(manifest.files)) check(name+" science manifest",samePin(files["sources/"+name],x));
  check("RUN closure",samePin(files["RUN_BOUND.json"],closure.run_plan));
  const run = JSON.parse(files["RUN_BOUND.json"]), oldRun = JSON.parse(base["RUN_BOUND.json"]);
  for (const k of Object.keys(run).filter(k=>!["schema","task_root"].includes(k))) {
    check("RUN preserved "+k,JSON.stringify(run[k]) === JSON.stringify(oldRun[k]));
  }
  const process = JSON.parse(files["PROCESS.json"]), oldProcess = JSON.parse(base["PROCESS.json"]);
  check("PROCESS plan and source pins",process.args[6] === "--plan-sha256"
    && process.args[7] === pin(files["RUN_BOUND.json"]).sha256
    && process.args[8] === "--source-sha256"
    && process.args[9] === pin(files["control/run_training_parent.py"]).sha256);
  check("PROCESS exact task paths",process.cwd===run.task_root
    && process.args[3]===run.task_root+"/control/run_training_parent.py"
    && process.args[5]===run.task_root+"/RUN_BOUND.json");
  for(const k of ["host","executable","timeout_seconds","memory_max_bytes","cpu_quota_percent","nice"])
    check("PROCESS preserved "+k,process[k]===oldProcess[k]);
  const md=JSON.parse(files["MATERIALIZER_EXACT_DELTA.json"]);
  check("materializer ten paths",base["materialize_eighteen_inputs.py"].split(md.old).length-1===10
    && files["materialize_eighteen_inputs.py"].split(md.new).length-1===10
    && base["materialize_eighteen_inputs.py"].split(md.old).join(md.new)===files["materialize_eighteen_inputs.py"]
    && files["materialize_eighteen_inputs.py"].split(md.new).join(md.old)===base["materialize_eighteen_inputs.py"]
    && samePin(base["materialize_eighteen_inputs.py"],md.from)
    && samePin(files["materialize_eighteen_inputs.py"],md.to));
  const input=JSON.parse(files["MATERIALIZER_INPUT.json"]), oldInput=JSON.parse(base["MATERIALIZER_INPUT.json"]);
  check("eighteen original inputs",input.files.length===18 && new Set(input.files.map(x=>x.path)).size===18);
  let newTask=0,existing=0,total=0;
  for(let i=0;i<input.files.length;i++){
    const x=input.files[i],old=oldInput.files[i];total+=x.bytes;
    if(x.path.startsWith(run.task_root+"/")){
      ++newTask;const raw=files[x.path.slice(run.task_root.length+1)];
      check("materialized raw "+x.path,H.base64(H.utf8(raw))===x.data_base64
        && pin(raw).bytes===x.bytes && pin(raw).sha256===x.sha256);
    }else{
      ++existing;check("external original unchanged "+i,JSON.stringify(x)===JSON.stringify(old));
    }
    check("materializer per file cap "+i,x.bytes>0 && x.bytes<=262144);
  }
  check("ten new plus eight existing",newTask===10 && existing===8 && total===333860 && total<=524288);
  check("bounded materializer input",pin(files["MATERIALIZER_INPUT.json"]).bytes===450175
    && pin(files["MATERIALIZER_INPUT.json"]).bytes<=1048576);
  const mp=JSON.parse(files["MATERIALIZER_PROCESS.json"]), oldMp=JSON.parse(base["MATERIALIZER_PROCESS.json"]);
  check("materializer exact inline body",JSON.stringify(mp.args.slice(0,5))===JSON.stringify(["-I","-S","-B","-u","-c"])
    && mp.args[5]===files["materialize_eighteen_inputs.py"]
    && mp.args[6]===pin(files["materialize_eighteen_inputs.py"]).sha256
    && mp.args[7]===pin(files["MATERIALIZER_INPUT.json"]).sha256
    && mp.stdin===files["MATERIALIZER_INPUT.json"]);
  for(const k of ["host","executable","timeout_seconds","memory_max_bytes","cpu_quota_percent","nice"])
    check("materializer resource "+k,mp[k]===oldMp[k]);
  const create=JSON.parse(files["MATERIALIZER_CREATE.json"]);
  check("normal CREATE four fields",JSON.stringify(Object.keys(create).sort())===
    JSON.stringify(["host","path","data_base64","expected_version"].sort())
    && create.host==="desktop" && create.expected_version==="absent"
    && create.data_base64===H.base64(H.utf8(files["materialize_eighteen_inputs.py"]))
    && !create.path.startsWith(run.task_root+"/"));
  const caps=JSON.parse(files["OUTPUT_CAPS.json"]),budget=JSON.parse(files["BUDGET.json"]);
  check("485 original output caps",caps.file_count===485 && caps.file_caps_total===100104332
    && budget.outputs.child_files===485 && budget.outputs.success_files===490
    && budget.outputs.cap_sum_plus_parent_reserve===100628620
    && budget.outputs.total_cap_bytes-budget.outputs.cap_sum_plus_parent_reserve===34676);
  const shape=JSON.parse(files["PROPOSAL_JSON_CAP_PROJECTION.json"]);
  check("proposal union and LF",H.utf8(JSON.stringify(shape.synthetic_union_shape)+"\n").length===29165
    && shape.compact_ascii_bytes===29165 && shape.headroom===3603
    && shape.cap_bytes===32768 && budget.proposal_json.synthetic_union_compact_bytes===29165);
  for(const n of ["sources/neural_media_model.py","sources/neural_media_worker.py","control/run_training_parent.py"])
    check(n+" individual source line bound",pin(files[n]).lines<800);
  const lengths=[10,14,13,9,24,21,13,11],waves=[];
  for(let packet=0;packet<8;packet++)for(const sigma of [0,-1,1])
    waves.push({packet,sigma,positions:Array.from({length:lengths[packet]+1},(_,p)=>p)});
  const sizes=waves.map(x=>x.positions.length),oldOrder=[],newOrder=[];
  for(let p=0;p<25;p++)for(let view=0;view<24;view++)if(p<=lengths[Math.floor(view/3)])oldOrder.push([p,view]);
  for(let view=0;view<24;view++)for(const p of waves[view].positions)newOrder.push([p,view]);
  check("369 groups and exact same set",oldOrder.length===369 && newOrder.length===369
    && JSON.stringify(oldOrder.slice().sort())===JSON.stringify(newOrder.slice().sort()));
  for(let p=0;p<25;p++)check("slot "+p+" local order",
    JSON.stringify(oldOrder.filter(x=>x[0]===p))===JSON.stringify(newOrder.filter(x=>x[0]===p)));
  let n=0,scans=0,words=0,largest=0,visits=Array(25).fill(0),prefixes=0,oneAhead=0;
  let prefixOK=true;
  for(let scored=0;scored<=1536;scored++){
    const w=Math.floor(scored/24),t=scored%24;
    prefixOK &&= n===369*w+sizes.slice(0,t).reduce((a,x)=>a+x,0);
    prefixOK &&= scans===179*n-scored && words===257*n;
    prefixOK &&= largest===Math.max(0,...sizes.slice(0,Math.min(scored,24)));
    for(let p=0;p<25;p++){
      const active=3*lengths.filter(l=>p<=l).length;
      const tail=waves.slice(0,t).filter(x=>x.positions.includes(p)).length;
      prefixOK &&= visits[p]===w*active+tail;
    }
    prefixes++;
    if(scored<1536){
      const wave=waves[scored%24],calls=scored+1,cw=Math.floor(calls/24),ct=calls%24;
      prefixOK &&= words+257*wave.positions.length===257*(369*cw+sizes.slice(0,ct).reduce((a,x)=>a+x,0));
      oneAhead++;n+=wave.positions.length;largest=Math.max(largest,wave.positions.length);
      for(const p of wave.positions){visits[p]++;scans+=(p===0?178:179);words+=257;}
    }
  }
  check("all scored wave prefixes and one unscored call",prefixOK && prefixes===1537 && oneAhead===1536);
  check("full work exact",n===23616 && scans===4225728 && words===6069312
    && waves.length===24 && Math.max(...sizes)===25);
  const index=JSON.parse(originals.index),manifestActual=JSON.parse(originals.manifest);
  const verify=JSON.parse(originals.verification),actualRows=[],totals={};
  const mapping={sweeps_completed:"proposal_solver_sweeps",groups_visited:"proposal_solver_groups",
    constraints_scanned:"proposal_solver_constraint_scans",dual_block_visits:"proposal_solver_blocks",
    dual_block_changes:"proposal_solver_block_changes",paired_block_solves:"proposal_solver_paired_blocks",
    single_block_solves:"proposal_solver_single_blocks",degenerate_pair_fallbacks:"proposal_solver_degenerate_pairs",
    box_projection_calls:"proposal_solver_box_projections",nnqp_candidates_compared:"proposal_solver_nnqp_candidates",
    reconstruction_groups_completed:"proposal_solver_reconstruction_groups",
    reconstruction_support_entries:"proposal_solver_reconstruction_support"};
  check("V1 sixteen immutable originals",index.proposals.length===16 && new Set(index.proposals.map(x=>x.path)).size===16);
  for(const item of index.proposals){
    const raw=originals.records[item.path],r=JSON.parse(raw).root_text_repair;
    check("V1 identity "+item.path,samePin(raw,item)
      && manifestActual.files[item.path].sha256===item.sha256
      && manifestActual.files[item.path].bytes===item.bytes);
    check("V1 exact local stop "+item.path,r.solver_stop==="solver_cpu_budget"
      && r.rejection==="solver_cpu_budget" && r.applied===false
      && r.dual_reconstruction_completed===false && r.reconstruction_groups_completed===0
      && r.reconstruction_support_entries===0 && r.after.length===0);
    for(const k of Object.keys(mapping))totals[k]=(totals[k]||0)+r[k];
    actualRows.push({path:item.path,identity:pin(raw),solver_stop:r.solver_stop,
      sweeps:r.sweeps_completed,groups:r.groups_visited,paired:r.paired_block_solves,
      single:r.single_block_solves,active:r.active_multipliers,reconstruction:0,after:0});
  }
  for(const [k,field] of Object.entries(mapping))check("V1 summary "+field,totals[k]===verify[field]);
  check("V1 outcomes",verify.proposal_repairs_applied===0 && verify.proposal_repairs_rejected===16
    && verify.rounds.length===16 && verify.rounds.every(x=>x.gate.strictly_accepted===true
      && x.content_gate.content_gate_passed===false)
    && verify.rounds.filter(x=>x.committed).length===4
    && verify.rounds.every(x=>x.committed===(x.arm==="joint_ungated")));
  return {schema:"hepta.slot-batch-v2.pure-data-checks.v1",candidate_execution:false,
    AST_or_import:false,H_calls:false,Git_ref_changes:false,checks:rows,
    passed:rows.every(x=>x.passed),prefixes_verified:prefixes,unscored_call_prefixes_verified:oneAhead,
    accounting:{waves:24,groups_per_sweep:369,groups:n,scans,score_words:words},
    V1_actual:{index:pin(originals.index),manifest:pin(originals.manifest),
      verification:pin(originals.verification),totals,proposals:actualRows,
      prior_execution_only:true,new_V2_result:null}};
}
