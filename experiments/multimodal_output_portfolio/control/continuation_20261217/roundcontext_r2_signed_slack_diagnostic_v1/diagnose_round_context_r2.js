
"use strict";
(function () {
  // Pure data analysis. No model, VJP, Gram, solver, codec, filesystem or network calls.
  const HASH = (function(){
function bytes(text) { const out=[]; for (const ch of text) { const c=ch.codePointAt(0); if(c<128)out.push(c); else if(c<2048)out.push(192|(c>>>6),128|(c&63)); else if(c<65536)out.push(224|(c>>>12),128|((c>>>6)&63),128|(c&63)); else out.push(240|(c>>>18),128|((c>>>12)&63),128|((c>>>6)&63),128|(c&63)); } return out; }
const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
function sha256(text) { const msg=bytes(text),n=msg.length,bitlen=BigInt(n)*8n; msg.push(128); while(msg.length%64!==56)msg.push(0); for(let j=7;j>=0;j--)msg.push(Number((bitlen>>BigInt(8*j))&255n)); const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]; const rr=(x,n)=>(x>>>n)|(x<<(32-n)); for(let off=0;off<msg.length;off+=64){ const w=new Uint32Array(64); for(let i=0;i<16;i++)w[i]=((msg[off+4*i]<<24)|(msg[off+4*i+1]<<16)|(msg[off+4*i+2]<<8)|msg[off+4*i+3])>>>0; for(let i=16;i<64;i++){const a=w[i-15],b=w[i-2],s0=rr(a,7)^rr(a,18)^(a>>>3),s1=rr(b,17)^rr(b,19)^(b>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;} let [a,b,c,d,e,f,g,h]=H; for(let i=0;i<64;i++){const s1=rr(e,6)^rr(e,11)^rr(e,25),ch=(e&f)^(~e&g),t1=(h+s1+ch+K[i]+w[i])>>>0,s0=rr(a,2)^rr(a,13)^rr(a,22),maj=(a&b)^(a&c)^(b&c),t2=(s0+maj)>>>0;h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;} const tmp=[a,b,c,d,e,f,g,h];for(let i=0;i<8;i++)H[i]=(H[i]+tmp[i])>>>0;} return H.map(x=>x.toString(16).padStart(8,"0")).join("");}
return {bytes,sha256};
})();
  const LAWS = ["continuous_q", "fine64_q", "legacy_hamilton16"];
  const MODES = ["text", "image", "audio", "video"];
  const LABELS = ["lambda_1", "lambda_1_2", "lambda_1_4"];
  const LAMBDAS = [["1","1"],["1","2"],["1","4"]];
  const ENDPOINT_FILES = ["endpoint_lambda_1.json","endpoint_lambda_1_2.json","endpoint_lambda_1_4.json"];
  const ZERO = Object.freeze({n:0n,d:1n});
  const ONE = Object.freeze({n:1n,d:1n});

  function runRoundContextReservationDiagnosis(spec, files) {
    const started = Date.now();
    const work = {checks:0, rational_products:0, rational_additions:0, rational_comparisons:0,
      rational_parses:0, bigint_products:0, gcd_steps:0, maximum_integer_bits:0,
      input_bytes:0, completed_coordinates:0};
    const completed = [];
    let inputPins = [];
    const limits = {max_wall_ms:20000,max_checks:250000,max_rational_products:10000,
      max_rational_additions:100000,max_rational_comparisons:100000,
      max_bigint_products:1000000,max_gcd_steps:10000000,max_integer_bits:32768,
      max_input_bytes:1048576,max_input_file_bytes:262144,max_output_bytes:4194304};
    function clock() {
      if (Date.now()-started > limits.max_wall_ms) throw new Error("BUDGET: wall time");
      for (const [field, limit] of [["checks","max_checks"],["rational_products","max_rational_products"],
        ["rational_additions","max_rational_additions"],["rational_comparisons","max_rational_comparisons"],
        ["bigint_products","max_bigint_products"],["gcd_steps","max_gcd_steps"]]) {
        if(work[field]>limits[limit]) throw new Error("BUDGET: "+field);
      }
    }
    function requireTrue(ok, message) {
      work.checks += 1;
      if ((work.checks & 255)===0) clock();
      if(!ok) throw new Error("ADMISSION_OR_IDENTITY: "+message);
    }
    function magnitude(x) { return x<0n ? -x : x; }
    function bounded(x) {
      const n=magnitude(x), bits=n===0n?0:n.toString(2).length;
      work.maximum_integer_bits=Math.max(work.maximum_integer_bits,bits);
      if(bits>limits.max_integer_bits) throw new Error("BUDGET: integer bits");
      return x;
    }
    function product(x,y) { work.bigint_products+=1; return bounded(x*y); }
    function gcd(x,y) {
      x=magnitude(x);y=magnitude(y);
      while(y!==0n) { const t=x%y;x=y;y=t;work.gcd_steps+=1;if((work.gcd_steps&16383)===0)clock(); }
      return x;
    }
    function fraction(n,d) {
      bounded(n);bounded(d);
      requireTrue(d!==0n,"nonzero denominator");
      if(d<0n){n=-n;d=-d;}
      if(n===0n)return ZERO;
      const g=gcd(n,d);return {n:n/g,d:d/g};
    }
    function readPair(x,where) {
      work.rational_parses+=1;
      requireTrue(Array.isArray(x)&&x.length===2,"pair "+where);
      requireTrue(x.every(v=>typeof v==="string"&&v.length<=1024),"pair strings "+where);
      requireTrue(/^-?(0|[1-9][0-9]*)$/.test(x[0])&&/^[1-9][0-9]*$/.test(x[1]),"integer spelling "+where);
      const f=fraction(BigInt(x[0]),BigInt(x[1]));
      requireTrue(f.n.toString()===x[0]&&f.d.toString()===x[1],"canonical pair "+where);
      return f;
    }
    function pair(f){return [f.n.toString(),f.d.toString()];}
    function add(a,b) {
      work.rational_additions+=1;
      const g=gcd(a.d,b.d), ad=a.d/g,bd=b.d/g;
      return fraction(product(a.n,bd)+product(b.n,ad),product(ad,b.d));
    }
    function negate(a){return {n:-a.n,d:a.d};}
    function subtract(a,b){return add(a,negate(b));}
    function multiply(a,b) {
      work.rational_products+=1;
      const g1=gcd(a.n,b.d),g2=gcd(b.n,a.d);
      return fraction(product(a.n/g1,b.n/g2),product(a.d/g2,b.d/g1));
    }
    function divide(a,b) {requireTrue(b.n!==0n,"nonzero rational divisor");return multiply(a,fraction(b.d,b.n));}
    function compare(a,b) {
      work.rational_comparisons+=1;
      const x=product(a.n,b.d),y=product(b.n,a.d);return x<y?-1:x>y?1:0;
    }
    function equal(a,b){return a.n===b.n&&a.d===b.d;}
    function positive(a){return a.n>0n?a:ZERO;}
    function max(a,b){return compare(a,b)>=0?a:b;}
    function sum(xs){let s=ZERO;for(const x of xs)s=add(s,x);return s;}
    function maxList(xs){let s=ZERO;for(const x of xs)s=max(s,x);return s;}
    function pairEqualsStored(f,p,where){requireTrue(equal(f,readPair(p,where)),where);}
    function jsonSame(a,b){return JSON.stringify(a)===JSON.stringify(b);}
    function coordinate(index) {
      return {law:LAWS[Math.floor(index/32)],context:Math.floor((index%32)/4),modality:index%4};
    }
    function rowId(label,index){return label+"/"+LAWS[Math.floor(index/32)]+"/c"+Math.floor((index%32)/4)+"/m"+index%4;}
    function qualityTable(q,where) {
      requireTrue(q&&q.all_laws_available===true,where+" all laws available");
      requireTrue(q.target_is_original_kappa_not_max_with_baseline===true,where+" original kappa target");
      requireTrue(q.nonregression_is_reported_diagnostic_only===true,where+" nonregression diagnostic");
      requireTrue(q.nonregression_is_explicit_additional_PhaseI_requirement===false,where+" no added nonregression gate");
      requireTrue(Array.isArray(q.rows)&&q.rows.length===96,where+" 96 rows");
      const parsed=q.rows.map((r,i)=>{
        const c=coordinate(i);
        requireTrue(r.available===true&&r.law===c.law&&r.context===c.context&&r.modality===c.modality,where+" row order "+i);
        const quality=readPair(r.quality,where+".Q"+i),kappa=readPair(r.kappa,where+".kappa"+i),q0=readPair(r.q0,where+".q0"+i);
        for(const [label,v] of [["Q",quality],["kappa",kappa],["q0",q0]])
          requireTrue(compare(v,ZERO)>=0&&compare(v,ONE)<=0,where+" unit domain "+label+i);
        const margin=subtract(quality,kappa),deficit=positive(negate(margin)),nonreg=subtract(quality,q0);
        pairEqualsStored(margin,r.kappa_margin,where+" kappa margin "+i);
        pairEqualsStored(margin,r.target_margin,where+" target margin "+i);
        pairEqualsStored(kappa,r.target,where+" original target "+i);
        pairEqualsStored(deficit,r.deficit,where+" deficit "+i);
        pairEqualsStored(nonreg,r.baseline_nonregression_margin,where+" baseline margin "+i);
        requireTrue(r.original_kappa_pass===(margin.n>=0n),where+" original pass "+i);
        requireTrue(r.baseline_nonregression_pass===(nonreg.n>=0n),where+" diagnostic pass "+i);
        return {...c,quality,kappa,q0,margin,deficit,nonreg};
      });
      const H=maxList(parsed.map(r=>r.deficit)),S=sum(parsed.map(r=>r.deficit));
      pairEqualsStored(H,q.max_deficit,where+" H");pairEqualsStored(S,q.sum_deficit,where+" S");
      requireTrue(q.all96_original_kappa_pass===parsed.every(r=>r.margin.n>=0n),where+" all original");
      requireTrue(q.all96_target_pass===q.all96_original_kappa_pass,where+" target all");
      requireTrue(q.all96_baseline_nonregression_pass===parsed.every(r=>r.nonreg.n>=0n),where+" all nonreg");
      return {rows:parsed,H,S,original_passes:parsed.filter(r=>r.margin.n>=0n).length};
    }
    function countsValid(v,where) {
      requireTrue(Array.isArray(v)&&v.length===5&&v.every(n=>Number.isInteger(n)&&n>=1&&n<=16),where+" five positive quotas");
      requireTrue(v.reduce((a,b)=>a+b,0)===16,where+" total 16");
    }
    try {
      requireTrue(spec&&spec.schema==="roundcontext-r2-reservation-288-input-v1","input schema");
      requireTrue(spec.original_theta0==="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8","fixed origin");
      requireTrue(spec.anchor_checkpoint==="5f668da1e0acc038aedf7448e7403b1078d058147b1d63592de144a984a1df22","fixed analyzed anchor");
      requireTrue(jsonSame(spec.menu.labels,LABELS)&&jsonSame(spec.menu.lambdas,LAMBDAS)&&jsonSame(spec.menu.laws,LAWS),"fixed menus");
      requireTrue(spec.menu.coordinates===288&&spec.menu.groups===84&&spec.menu.common_posthoc_buffers===96,"fixed counts");
      requireTrue(jsonSame(spec.limits,limits),"fixed limits");
      requireTrue(spec.files.length===11&&Object.keys(files).length===11,"exact eleven input files");
      inputPins=spec.files;
      const data={};
      for(const p of inputPins) {
        const raw=files[p.file];
        requireTrue(typeof raw==="string","input text "+p.file);
        const bytes=HASH.bytes(raw).length;
        requireTrue(bytes===p.bytes&&bytes<=limits.max_input_file_bytes,"bytes "+p.file);
        requireTrue(HASH.sha256(raw)===p.sha256,"sha256 "+p.file);
        work.input_bytes+=bytes;requireTrue(work.input_bytes<=limits.max_input_bytes,"total input cap");
        data[p.file]=JSON.parse(raw);
      }
      const model=data["PARENT_EXACT_MODEL_CHECK.json"],anchor=data["CURRENT_ANCHOR_STATUS.json"];
      const decision=data["TRAIN_DECISION_FROZEN.json"],root=data["ROOT_PARENT_ACCEPTANCE.json"];
      const priorEndpoint=data["PARENT_SELECTED_ENDPOINT.json"],currentRoot=data["ROOT_R2_ACCEPTANCE.json"];
      requireTrue(currentRoot.schema==="ROOT-RoundContext-round2-complete-negative-reception.v1","R2 ROOT schema");
      requireTrue(currentRoot.status==="COMPLETE_COLD_AND_ROOT_ARITHMETIC_ALL_R2_CANDIDATES_REJECTED","R2 ROOT complete status");
      requireTrue(currentRoot.cold.all_three_complete===true&&currentRoot.cold.complete_archives===24&&currentRoot.cold.all_complete_archive_bytes_equal===true&&currentRoot.cold.full_assessment_endpoint_decision_bytes_equal===true&&currentRoot.cold.quality_positions===288,"R2 full cold provenance");
      requireTrue(currentRoot.root_arithmetic.normal===true&&currentRoot.root_arithmetic.quality_rows_checked===384&&currentRoot.root_arithmetic.all_r2_candidates_rejected===true,"R2 ROOT exact reception");
      requireTrue(currentRoot.retained_checkpoint===spec.anchor_checkpoint&&currentRoot.thetaF===null&&currentRoot.original_kappa_or_filter_changes===0&&currentRoot.history_UNKNOWN_reclassified===false,"R2 retained state and unchanged history");
      requireTrue(currentRoot.independent_raw_VJP_Gram_direction_reproof===false,"R2 reproof boundary");
      requireTrue(currentRoot.retained_previous_ROOT_acceptance===inputPins.find(p=>p.file==="ROOT_PARENT_ACCEPTANCE.json").git_blob,"prior/current ROOT receipts distinct");
      for(const [file,p] of [["PRODUCER_RESULT.json",currentRoot.producer.result],["PRODUCER_MANIFEST.json",currentRoot.producer.manifest]]){
        const own=inputPins.find(x=>x.file===file);
        requireTrue(own.bytes===p.bytes&&own.sha256===p.sha256&&own.git_blob===p.git_blob,"R2 ROOT producer pin "+file);
      }
      const producer=data["PRODUCER_RESULT.json"],producerManifest=data["PRODUCER_MANIFEST.json"];
      requireTrue(producer.schema==="neural-media-full-theta-phase1-joint-F64-round-context.v2","R2 producer schema");
      requireTrue(producer.fixed_menu_completed===true&&producer.publication_complete===true&&producer.proposal_completed===true,"R2 producer complete");
      requireTrue(producer.objective_arms_started===0&&producer.thetaF_label===null,"no objective arms or thetaF");
      requireTrue(producerManifest.fixed_menu_completed===true&&producerManifest.publication_complete===true,"R2 manifest complete");
      const manifestMap=new Map();
      for(const p of producerManifest.files){
        requireTrue(typeof p.name==="string"&&!manifestMap.has(p.name),"manifest unique path");
        requireTrue(Number.isInteger(p.bytes)&&p.bytes>=0&&/^[0-9a-f]{64}$/.test(p.sha256),"manifest entry identity");
        manifestMap.set(p.name,p);
      }
      const originNames={
        "PARENT_EXACT_MODEL_CHECK.json":"PARENT_EXACT_MODEL_CHECK.json",
        "CURRENT_ANCHOR_STATUS.json":"CURRENT_ANCHOR_STATUS.json",
        "endpoint_lambda_1.json":"endpoints/lambda_1.json",
        "endpoint_lambda_1_2.json":"endpoints/lambda_1_2.json",
        "endpoint_lambda_1_4.json":"endpoints/lambda_1_4.json",
        "TRAIN_DECISION_FROZEN.json":"TRAIN_DECISION_FROZEN.json",
        "PRODUCER_RESULT.json":"RESULT.json"};
      for(const [inputName,manifestName] of Object.entries(originNames)){
        const pin=inputPins.find(p=>p.file===inputName),orig=manifestMap.get(manifestName);
        requireTrue(Boolean(orig)&&orig.bytes===pin.bytes&&orig.sha256===pin.sha256,"manifest binding "+inputName);
      }
      requireTrue(producer.selected_restoration_label===decision.selected_restoration_label&&producer.restoration_status===decision.restoration_status,"R2 decision/result status");
      for(const p of currentRoot.root_received_full_endpoints){
        const file=Object.keys(originNames).find(name=>originNames[name]===p.name);
        const own=inputPins.find(x=>x.file===file);
        requireTrue(Boolean(own)&&p.full_received===true&&own.bytes===p.bytes&&own.sha256===p.sha256&&own.git_blob===p.git_blob,"R2 ROOT full row source "+p.name);
      }
      requireTrue(model.schema==="current-anchored-parent-exact-primal-recheck.v1","model schema");
      requireTrue(model.quality_changes_exact.length===96&&model.signed_deficits_exact.length===96,"model dimensions");
      requireTrue(model.neural_derivative_and_actual_feasibility_claimed===false,"represented model boundary");
      requireTrue(anchor.checkpoint.sha256===spec.anchor_checkpoint&&anchor.original_theta0.sha256===spec.original_theta0,"anchor identities");
      requireTrue(anchor.thetaF===null&&decision.thetaF_label===null,"partial input status");
      requireTrue(decision.schema==="actual-train-only-current-anchor-kappa-filter-decision.v1","decision schema");
      requireTrue(decision.filter_reference_checkpoint_sha256===spec.anchor_checkpoint&&decision.norm_reference_checkpoint_sha256===spec.original_theta0,"decision origin");
      requireTrue(root.schema==="ROOT-accepted-joint-F64-restoration-partial-anchor-v1","ROOT receipt schema");
      requireTrue(root.all_three_endpoints_accepted_as_actual_complete_data===true&&root.root_recomputed_all288_margins_H_S_filter_and_ranking===true,"previous round complete data acceptance");
      requireTrue(root.full_checkpoint_words_and_all24_media_trees_reexecuted_by_separate_cold_process===true,"current anchor prior cold provenance");
      requireTrue(root.ROOT_recomputed_neural_VJPs===false&&root.thetaF===null,"ROOT scope boundary");
      const anchorTable=qualityTable(anchor.actual_quality,"anchor");
      requireTrue(root.new_partial_anchor.checkpoint.sha256===spec.anchor_checkpoint&&priorEndpoint.checkpoint.sha256===spec.anchor_checkpoint,"current anchor is prior selected half");
      requireTrue(root.new_partial_anchor.original_theta0_sha256===spec.original_theta0,"prior root original center");
      const priorTable=qualityTable(priorEndpoint.quality,"prior accepted endpoint");
      for(let i=0;i<96;i++) {
        requireTrue(equal(anchorTable.rows[i].quality,priorTable.rows[i].quality)&&equal(anchorTable.rows[i].kappa,priorTable.rows[i].kappa)&&equal(anchorTable.rows[i].q0,priorTable.rows[i].q0),"new anchor exactly prior endpoint "+i);
      }
      pairEqualsStored(anchorTable.H,root.new_partial_anchor.root_quality_arithmetic.H,"ROOT prior accepted H");
      pairEqualsStored(anchorTable.S,root.new_partial_anchor.root_quality_arithmetic.S,"ROOT prior accepted S");
      requireTrue(anchorTable.original_passes===root.new_partial_anchor.root_quality_arithmetic.original_kappa_passes,"ROOT prior accepted count");
      pairEqualsStored(anchorTable.H,decision.anchor_residual[0],"decision anchor H");
      pairEqualsStored(anchorTable.S,decision.anchor_residual[1],"decision anchor S");
      const Achange=model.quality_changes_exact.map((p,i)=>readPair(p,"a"+i));
      const signedB=model.signed_deficits_exact.map((p,i)=>readPair(p,"b"+i));
      for(let i=0;i<96;i++)
        requireTrue(equal(signedB[i],subtract(anchorTable.rows[i].kappa,anchorTable.rows[i].quality)),"b matches full anchor "+i);
      pairEqualsStored(maxList(signedB.map(positive)),model.t0_exact_rhs,"model original t0");
      pairEqualsStored(maxList(signedB.map((b,i)=>positive(subtract(b,Achange[i])))),model.t_required_exact_rhs,"model full-step required slack");
      const eta=readPair(decision.filter_fraction,"filter fraction");
      requireTrue(equal(eta,fraction(1n,16n)),"fixed filter fraction");
      const Hbound=multiply(subtract(ONE,eta),anchorTable.H),Sbound=subtract(anchorTable.S,multiply(eta,anchorTable.H));
      pairEqualsStored(Hbound,decision.filter_H_bound,"decision H bound");pairEqualsStored(Sbound,decision.filter_S_bound,"decision S bound");
      requireTrue(decision.candidates.length===3,"three decision candidates");

      const candidateRecords=[],internalRows=[],baseCounts=new Map(),structureRecords=[];
      for(let j=0;j<3;j++) {
        const label=LABELS[j],lambda=readPair(LAMBDAS[j],"lambda"),endpoint=data[ENDPOINT_FILES[j]],decl=decision.candidates[j];
        requireTrue(decl.label===label&&endpoint.checkpoint.sha256===spec.menu.checkpoints[j]&&decl.checkpoint.sha256===endpoint.checkpoint.sha256,label+" checkpoint");
        const table=qualityTable(endpoint.quality,label);
        const hNonincrease=compare(table.H,anchorTable.H)<=0,hReduced=compare(table.H,Hbound)<=0,sReduced=compare(table.S,Sbound)<=0;
        const filter=hNonincrease&&(hReduced||sReduced);
        requireTrue(decl.filter_H_not_increased===hNonincrease&&decl.filter_H_fraction_reduction===hReduced&&decl.filter_S_absolute_reduction===sReduced&&decl.fixed_exact_filter_pass===filter,label+" exact filter");
        pairEqualsStored(table.H,decl.quality_residual[0],label+" decision H");pairEqualsStored(table.S,decl.quality_residual[1],label+" decision S");
        const st=endpoint.structure;
        requireTrue(Array.isArray(st.contexts)&&st.contexts.length===8,label+" contexts");
        requireTrue(jsonSame(st.before_root_context_classes,st.after_root_context_classes)===st.root_public_alias_membership_unchanged,label+" root partition");
        const wholeSame=jsonSame(st.before_root_context_classes,st.after_root_context_classes)&&jsonSame(st.before_global_child_members,st.after_global_child_members);
        requireTrue(wholeSame===st.whole_cohort_public_partition_unchanged,label+" global partition");
        const structuralContexts=[];
        let changedNodes=0;
        for(let c=0;c<8;c++){
          const item=st.contexts[c];requireTrue(item.context===c,label+" context index");
          const after=item.all9_actual_Hamilton16_counts;
          requireTrue(Array.isArray(after)&&after.length===9,label+" nine Hamilton nodes");
          after.forEach((v,n)=>countsValid(v,label+"/after/"+c+"/"+n));
          const before=after.map(v=>v.slice()),seen=new Set();
          requireTrue(Array.isArray(item.changed_Hamilton16_nodes),label+" changed list");
          for(const d of item.changed_Hamilton16_nodes){
            requireTrue(Number.isInteger(d.node)&&d.node>=0&&d.node<9&&!seen.has(d.node),label+" changed node unique");
            seen.add(d.node);countsValid(d.before,label+" before");countsValid(d.after,label+" reported after");
            requireTrue(jsonSame(d.after,after[d.node])&&!jsonSame(d.before,d.after),label+" actual count difference");
            before[d.node]=d.before.slice();
          }
          if(j===0)baseCounts.set(c,before);else requireTrue(jsonSame(baseCounts.get(c),before),label+" common parent Hamilton counts");
          requireTrue(jsonSame(before,priorEndpoint.structure.contexts[c].all9_actual_Hamilton16_counts),label+" before counts equal accepted parent endpoint");
          requireTrue(item.legacy_cell_unchanged===(seen.size===0),label+" context cell flag");
          const localPartition=jsonSame(item.before_public_groups,item.after_public_groups);
          requireTrue(item.partition_membership_unchanged===localPartition,label+" child partition flag");
          changedNodes+=seen.size;
          structuralContexts.push({context:c,context_id:item.video_id,changed_nodes:[...seen].sort((a,b)=>a-b),
            before_Hamilton16_counts:before,after_Hamilton16_counts:after,public_partition_same:localPartition});
        }
        requireTrue(st.legacy_cell_unchanged===(changedNodes===0),label+" global legacy flag");
        requireTrue(decl.algorithm_cell_status===st.algorithm_cell_status&&decl.algorithm_partition_status===st.algorithm_partition_status,label+" structure report mapping");
        structureRecords.push({label,checkpoint_sha256:endpoint.checkpoint.sha256,changed_Hamilton_nodes:changedNodes,
          total_Hamilton_nodes:72,algorithm_cell_status:st.algorithm_cell_status,algorithm_partition_status:st.algorithm_partition_status,
          global_membership_unchanged:wholeSame,counts_verified_from_saved_before_after_records:true,
          probability_or_media_reconstruction_performed:false,contexts:structuralContexts});

        const norm=readPair(endpoint.edit.actual_L2_squared,label+" original norm");
        requireTrue(compare(norm,fraction(1n,64n))<=0,label+" original radius");
        requireTrue(endpoint.edit.protected_parameter_blocks_byte_identical===true,label+" saved protected gate");
        const allHard=["actual_F32_edit_L2_pass","actual_domain_and_complete","all_actual_text_equalities","all_five_actions","protected_four_blocks_byte_identical"].every(k=>decl[k]===true);
        requireTrue(decl.eligible_actual_restoration_point===(allHard&&filter),label+" eligibility unchanged");
        candidateRecords.push({label,lambda:pair(lambda),checkpoint_sha256:endpoint.checkpoint.sha256,
          actual_original_kappa_passes:table.original_passes,H:pair(table.H),S:pair(table.S),original_norm_squared:pair(norm),
          original_filter_pass:filter,hard_gates_reported_by_complete_producer_records:allHard,
          all96_common_feasible:table.original_passes===96,algorithm_cell_status:st.algorithm_cell_status,
          algorithm_partition_status:st.algorithm_partition_status});
        for(let i=0;i<96;i++){
          const qbar=anchorTable.rows[i],qnew=table.rows[i],a=Achange[i],b=signedB[i],coord=coordinate(i);
          requireTrue(equal(qnew.kappa,qbar.kappa)&&equal(qnew.q0,qbar.q0),label+" unchanged floors/q0 "+i);
          const delta=subtract(qnew.quality,qbar.quality),lambdaA=multiply(lambda,a),predicted=subtract(lambdaA,b);
          const residual=subtract(delta,lambdaA),actual=subtract(qnew.quality,qbar.kappa),Eobs=positive(negate(residual));
          const fullPredicted=subtract(a,b),scalingLoss=subtract(a,lambdaA);
          const predictedDeficit=positive(negate(predicted)),actualDeficit=positive(negate(actual));
          const extraDeficit=positive(subtract(actualDeficit,predictedDeficit)),rescuedDeficit=positive(subtract(predictedDeficit,actualDeficit));
          requireTrue(equal(actualDeficit,subtract(add(predictedDeficit,extraDeficit),rescuedDeficit)),label+" deficit decomposition "+i);
          requireTrue(equal(add(predicted,residual),actual),label+" margin identity "+i);
          requireTrue(equal(subtract(fullPredicted,scalingLoss),predicted),label+" scaling identity "+i);
          const savedDiff=endpoint.comparison_to_current_anchor.laws[coord.law].quality[coord.context*4+coord.modality];
          requireTrue(savedDiff.context===coord.context&&savedDiff.modality===coord.modality,label+" comparison index "+i);
          pairEqualsStored(delta,savedDiff.difference,label+" comparison delta "+i);
          const category=actual.n>=0n
            ?(predicted.n>=0n?"ACTUAL_PASS_MODEL_PASS":"ACTUAL_PASS_DESPITE_MODEL_SHORTFALL")
            :(predicted.n>=0n?"ACTUAL_FAIL_MODEL_PASS":"ACTUAL_FAIL_MODEL_SHORTFALL");
          const row={id:rowId(label,i),label,index:i,...coord,mode_name:MODES[coord.modality],
            context_id:st.contexts[coord.context].video_id,lambda,qbar:qbar.quality,qnew:qnew.quality,kappa:qbar.kappa,q0:qbar.q0,
            a,b,lambdaA,delta,residual,actual,predicted,Eobs,fullPredicted,scalingLoss,predictedDeficit,actualDeficit,extraDeficit,rescuedDeficit,category,
            actual_failed:actual.n<0n,model_failed:predicted.n<0n,adverse_proxy_residual:residual.n<0n,
            scaling_creates_shortfall_from_full_model:fullPredicted.n>=0n&&predicted.n<0n,
            positive_restoring_increment_shrunk:lambda.n<lambda.d&&a.n>0n&&b.n>0n&&predicted.n<0n,
            model_full_step_already_short:fullPredicted.n<0n};
          internalRows.push(row);work.completed_coordinates+=1;completed.push(row.id);
        }
      }
      requireTrue(internalRows.length===288,"all coordinates retained");
      const eligible=candidateRecords.filter(c=>c.original_filter_pass&&c.hard_gates_reported_by_complete_producer_records);
      requireTrue(jsonSame(eligible.map(c=>c.label),decision.eligible_labels),"R2 eligible labels");
      eligible.sort((x,y)=>{
        for(const key of ["H","S","original_norm_squared"]){
          const ordering=compare(readPair(x[key],"ranking "+key),readPair(y[key],"ranking "+key));
          if(ordering!==0)return ordering;
        }
        return LABELS.indexOf(x.label)-LABELS.indexOf(y.label);
      });
      const selected=eligible.length?eligible[0].label:null;
      requireTrue(selected===decision.selected_restoration_label,"R2 exact selected label including null");
      requireTrue(selected===null&&decision.restoration_status==="NO_ACCEPTED_RESTORATION_DIRECTION","fixed R2 original negative outcome");
      requireTrue(spec.menu.focus.law==="legacy_hamilton16"&&spec.menu.focus.context===2&&spec.menu.focus.modality===3,"ROOT predeclared focus coordinate");
      requireTrue(currentRoot.root_arithmetic.candidates.length===3,"R2 ROOT three arithmetic records");
      for(let j=0;j<3;j++){
        const got=candidateRecords[j],given=currentRoot.root_arithmetic.candidates[j];
        requireTrue(given.label===got.label&&given.pass===got.actual_original_kappa_passes&&given.filter_pass===got.original_filter_pass,"R2 ROOT actual count/filter "+j);
        pairEqualsStored(readPair(got.H,"R2 H"),given.H,"R2 ROOT H");
        pairEqualsStored(readPair(got.S,"R2 S"),given.S,"R2 ROOT S");
        pairEqualsStored(readPair(got.original_norm_squared,"R2 norm"),given.total_original_radius_squared,"R2 ROOT norm receipt");
        requireTrue(given.changed_Hamilton16_nodes===structureRecords[j].changed_Hamilton_nodes,"R2 ROOT literal Hamilton changes "+j);
      }

      const empiricalBuffers=[];
      for(let i=0;i<96;i++){
        const samples=internalRows.filter(r=>r.index===i),Ebar=maxList(samples.map(r=>r.Eobs)),b=signedB[i];
        const rhsCandidates=samples.map(r=>divide(add(b,Ebar),r.lambda));
        let rhs=rhsCandidates[0];for(const r of rhsCandidates.slice(1))rhs=max(rhs,r);
        const positivePartRhs=multiply(fraction(4n,1n),add(positive(b),Ebar));
        requireTrue(compare(positivePartRhs,rhs)>=0,"positive-part proposal is conservative "+i);
        const expected=add(b,Ebar);
        requireTrue(equal(rhs,expected.n>=0n?multiply(fraction(4n,1n),expected):expected),"signed max over three lambdas "+i);
        empiricalBuffers.push({index:i,...coordinate(i),signed_b:pair(b),represented_full_increment:pair(Achange[i]),
          observed_common_E:pair(Ebar),maximizing_labels:samples.filter(r=>equal(r.Eobs,Ebar)).map(r=>r.label),
          signed_all_menu_rhs:pair(rhs),positive_part_all_menu_rhs:pair(positivePartRhs),
          extra_restriction_from_positive_part:pair(subtract(positivePartRhs,rhs)),
          original_direction_margin_against_empirical_rhs:pair(subtract(Achange[i],rhs)),
          future_uniform_bound_claimed:false});
        for(const row of samples)row.Ebar=Ebar;
      }
      const rows=internalRows.map(r=>{
        const pointProposal=subtract(r.predicted,r.Eobs),pointCoverage=add(r.residual,r.Eobs);
        const menuProposal=subtract(r.predicted,r.Ebar),menuCoverage=add(r.residual,r.Ebar);
        requireTrue(equal(add(pointProposal,pointCoverage),r.actual),"point reserve identity "+r.id);
        requireTrue(equal(add(menuProposal,menuCoverage),r.actual),"menu reserve identity "+r.id);
        requireTrue(pointCoverage.n>=0n&&menuCoverage.n>=0n,"posthoc coverage only "+r.id);
        requireTrue(!(pointProposal.n>=0n&&pointCoverage.n>=0n&&r.actual.n<0n),"sufficient-condition contradiction "+r.id);
        return {id:r.id,index:r.index,label:r.label,law:r.law,context:r.context,context_id:r.context_id,modality:r.modality,mode_name:r.mode_name,
          lambda:pair(r.lambda),kappa:pair(r.kappa),anchor_quality:pair(r.qbar),actual_quality:pair(r.qnew),original_theta0_quality:pair(r.q0),
          signed_b:pair(r.b),represented_full_increment_a:pair(r.a),lambda_a:pair(r.lambdaA),actual_delta_Q:pair(r.delta),
          full_step_predicted_margin:pair(r.fullPredicted),scaling_loss_from_full:pair(r.scalingLoss),
          predicted_margin:pair(r.predicted),residual_R:pair(r.residual),actual_margin:pair(r.actual),actual_deficit:pair(r.actualDeficit),
          predicted_deficit:pair(r.predictedDeficit),extra_actual_deficit_over_model:pair(r.extraDeficit),deficit_removed_by_favorable_residual:pair(r.rescuedDeficit),
          zero_reserve:{E:["0","1"],proposal_slack:pair(r.predicted),coverage_slack:pair(r.residual),coverage_not_assumed:true},
          observed_point_reserve:{E:pair(r.Eobs),proposal_slack:pair(pointProposal),coverage_slack:pair(pointCoverage),posthoc_only:true},
          observed_menu_reserve:{E:pair(r.Ebar),proposal_slack:pair(menuProposal),coverage_slack:pair(menuCoverage),posthoc_only:true},
          classification:r.category,actual_failed:r.actual_failed,model_failed:r.model_failed,adverse_proxy_residual:r.adverse_proxy_residual,
          scaling_creates_shortfall_from_full_model:r.scaling_creates_shortfall_from_full_model,
          positive_restoring_increment_shrunk:r.positive_restoring_increment_shrunk,model_full_step_already_short:r.model_full_step_already_short};
      });
      const groups=[];
      function group(label,kind,key,subset) {
        const totals={delta:sum(subset.map(r=>r.delta)),linear:sum(subset.map(r=>r.lambdaA)),residual:sum(subset.map(r=>r.residual)),
          actual_deficit:sum(subset.map(r=>positive(negate(r.actual)))),predicted_deficit:sum(subset.map(r=>positive(negate(r.predicted)))),
          adverse_residual:sum(subset.map(r=>r.Eobs)),scaling_loss:sum(subset.map(r=>r.scalingLoss)),
          added_deficit:sum(subset.map(r=>r.extraDeficit)),rescued_deficit:sum(subset.map(r=>r.rescuedDeficit))};
        requireTrue(equal(totals.delta,add(totals.linear,totals.residual)),"group delta identity");
        const worst=maxList(subset.map(r=>positive(negate(r.actual)))),maxError=maxList(subset.map(r=>r.Eobs));
        const categories={};for(const r of subset)categories[r.category]=(categories[r.category]||0)+1;
        groups.push({label,kind,key,coordinates:subset.length,counts:categories,actual_passes:subset.filter(r=>!r.actual_failed).length,
          actual_failures:subset.filter(r=>r.actual_failed).map(r=>r.id),predicted_pass_actual_failure:subset.filter(r=>r.actual_failed&&!r.model_failed).map(r=>r.id),
          predicted_short_actual_failure:subset.filter(r=>r.actual_failed&&r.model_failed).map(r=>r.id),
          scaled_from_full_pass_failure:subset.filter(r=>r.actual_failed&&r.scaling_creates_shortfall_from_full_model).map(r=>r.id),
          shrunk_positive_restoration_failure:subset.filter(r=>r.actual_failed&&r.positive_restoring_increment_shrunk).map(r=>r.id),
          residual_negative_coordinates:subset.filter(r=>r.residual.n<0n).map(r=>r.id),
          exact_sums:Object.fromEntries(Object.entries(totals).map(([k,v])=>[k,pair(v)])),
          largest_actual_deficit:pair(worst),largest_deficit_ties:subset.filter(r=>equal(positive(negate(r.actual)),worst)).map(r=>r.id),
          largest_observed_one_sided_error:pair(maxError),largest_error_ties:subset.filter(r=>equal(r.Eobs,maxError)).map(r=>r.id)});
      }
      for(const label of LABELS){
        const subset=internalRows.filter(r=>r.label===label);
        group(label,"all","all",subset);
        for(const law of LAWS)group(label,"law",law,subset.filter(r=>r.law===law));
        for(let m=0;m<4;m++)group(label,"modality",m,subset.filter(r=>r.modality===m));
        for(let c=0;c<8;c++)group(label,"context",c,subset.filter(r=>r.context===c));
        for(const law of LAWS)for(let m=0;m<4;m++)group(label,"law_modality",{law,modality:m},subset.filter(r=>r.law===law&&r.modality===m));
      }
      requireTrue(groups.length===84&&empiricalBuffers.length===96,"fixed output grouping");
      clock();
      const result={schema:"roundcontext-r2-reservation-288-exact-result-v1",normal:true,status:"COMPLETE_EXISTING_DATA_DIAGNOSIS",
        inputs:inputPins,original_theta0:spec.original_theta0,analyzed_anchor:spec.anchor_checkpoint,
        actual_endpoints_are_completed_RoundContext_R2:true,
        anchor:{H:pair(anchorTable.H),S:pair(anchorTable.S),original_kappa_passes:anchorTable.original_passes},
        original_selected_label:decision.selected_restoration_label,thetaF:null,
        candidates:candidateRecords,coordinates:rows,group_summaries:groups,observed_common_buffers:empiricalBuffers,structural_records:structureRecords,
        focus:{coordinate:spec.menu.focus,
          rows:rows.filter(r=>r.law==="legacy_hamilton16"&&r.context===2&&r.modality===3),
          prior_accepted_counts:priorEndpoint.structure.contexts[2].all9_actual_Hamilton16_counts,
          current_counts:structureRecords.map(s=>({label:s.label,...s.contexts[2]})),
          all_three_after_count_vectors_equal:structureRecords.every(s=>jsonSame(s.contexts[2].after_Hamilton16_counts,structureRecords[0].contexts[2].after_Hamilton16_counts)),
          causal_media_probability_split_claimed:false},
        interpretation:{a_is_saved_represented_Ac_not_recomputed_VJP_or_Gram:true,
          R_is_total_actual_minus_represented_proxy_not_unique_cause_attribution:true,
          E_zero_is_diagnostic_baseline_not_claimed_upper_bound:true,
          observed_E_is_posthoc_and_not_future_uniform_bound:true,
          positive_part_reservation_is_extra_proposal_restriction:true,
          partition_unchanged_does_not_mean_Hamilton_counts_unchanged:true,
          anchor_cold_provenance_inherited_from_fixed_prior_ROOT_receipt:true,
          current_quality_from_complete_pinned_producer_rows:true,
          current_cold_provenance_bound_to_separate_complete_ROOT_R2_receipt:true,
          current_cold_not_reexecuted_by_this_arithmetic_program:true,
          new_model_calls:0,new_VJP_calls:0,new_Gram_calls:0,new_solver_calls:0,new_codec_calls:0,new_H_calls:0,new_ref_updates:0},
        counts:work,limits,elapsed_wall_ms:Date.now()-started};
      const serialized=JSON.stringify(result,null,2)+"\n";
      requireTrue(HASH.bytes(serialized).length<=limits.max_output_bytes,"result byte cap");
      clock();result.elapsed_wall_ms=Date.now()-started;
      return result;
    } catch(error) {
      return {schema:"roundcontext-r2-reservation-288-exact-result-v1",normal:false,status:"INCOMPLETE_DATA_DIAGNOSIS",
        error:String(error&&error.stack||error),inputs:inputPins,counts:work,limits,completed_coordinate_ids:completed,
        elapsed_wall_ms:Date.now()-started,no_new_model_or_solver_execution:true};
    }
  }
  return runRoundContextReservationDiagnosis;
})()
