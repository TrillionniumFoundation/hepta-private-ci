"use strict";
/* Independent saved-artifact audit. No candidate imports, model/FFI calls,
 * random draws, exponentials, logarithms, filesystem, or network operations.
 * Arguments are the complete pinned original UTF-8 JSON texts.
 */
function auditHiaV2(nativeText, checksText, rewardText, originalRewardText) {
  const N=JSON.parse(nativeText), C=JSON.parse(checksText), R=JSON.parse(rewardText);
  const O=JSON.parse(originalRewardText);
  const Q=1n<<52n, D=1n<<208n, G=1n<<160n;
  const I=3473414407891n, E=Q-I;
  const FN=5902958103587057n, FD=1n<<70n;
  const ids=[1059,205], labels=[0,2], modes=["keep_at","omit_at"];
  const checks={}, stats={old_leaf_rows:0,new_leaf_slots:0,new_positive_leaves:0,
    factor_products:0,mass_pair_checks:0,native_calls:0,science_native_calls:0};
  let phase="admission";
  function need(v,s) {
    checks[phase]=(checks[phase]||0)+1;
    if (!v) throw new Error(phase+":"+s);
  }
  function bi(v) { need(typeof v==="string","integer_text"); return v.startsWith("-")?-BigInt(v.slice(1)):BigInt(v); }
  function equal(a,b,s) { need(a===b,s); }
  function same(a,b,s) { need(JSON.stringify(a)===JSON.stringify(b),s); }
  function floor(n,d) { need(d>0n,"positive_denominator"); return n>=0n?n/d:-((-n+d-1n)/d); }
  function ceil(n,d) { return -floor(-n,d); }
  function gcd(a,b) { a=a<0n?-a:a; while(b){let t=a%b;a=b;b=t;} return a; }
  function frac(n,d) { need(d>0n,"fraction_denominator"); const k=gcd(n,d); return [n/k,d/k]; }
  function rec(a) { return {numerator:a[0].toString(),denominator:a[1].toString()}; }
  function approx(a) { return Number(a[0])/Number(a[1]); }
  function rr(row) {
    need(row && row.reduction_required===false,"original_ratio_shape");
    const n=bi(row.numerator_hex), d=bi(row.denominator_hex);
    need(d>0n,"original_ratio_denominator"); return [n,d];
  }
  function checkRatio(row,n,d,why) {const a=rr(row);equal(a[0],n,why+"_numerator");equal(a[1],d,why+"_denominator");}
  function interval(row) {
    equal(row.denominator_power,160,"grid160");
    const a=[bi(row.lo),bi(row.hi)];need(0n<a[0]&&a[0]<=a[1],"positive_interval");return a;
  }
  function checkInterval(row,a,why) {same(interval(row).map(String),a.map(String),why);}
  function route(k) {return k<10?"STOP":k<110?"T":k<210?"TI":k<220?"I":"IT";}
  function token(k) {return k<10?k:k<210?(k-10)%10:k<220?k-210:(k-220)%10;}
  const cost={STOP:6080,T:9568,TI:14496,I:11296,IT:14496};
  need(N.schema==="hepta.at-hia-native.binding.v1"&&C.schema==="hepta.at-hia-generator.checks.v1","schemas");
  need(N.completed&&N.first_error===null&&N.cleanup_errors.length===0,"native_success");
  need(C.audit_started&&C.audit_completed&&C.first_error===null,"audit_success");
  need(R.completed&&R.first_error===null&&O.passed&&O.completed&&O.first_error===null,"reward_success");
  phase="native_inventory";
  for (const k of ["calls_started","calls_returned","calls_verified"]) equal(N[k],618,k);
  equal(N.bindings,1098,"bindings");equal(N.calls.length,618,"call_array");
  equal(N.fallback_calls,0,"no_fallback");equal(N.native_traps_executed,0,"no_traps");
  equal(N.u64_argument_words_reserved,1236,"argument_words");equal(N.u64_result_words_returned,618,"result_words");
  equal(N.comparison_slots_reserved,9888,"comparison_slots");
  equal(C.audit_rows,1107,"study_rows");equal(C.audit_comparison_slots_reserved,26568,"audit_slots");
  const absent=new Set([2,3,4,13,14,15,24,25,26]);
  const bindingGlobals=Array.from({length:1107},(_,i)=>i).filter(i=>!absent.has(i));
  same(C.joined_bindings,bindingGlobals,"binding_global_indices");
  const nativeGlobals=[0,1,5,6,7,8,9,10,11,12,16,17,18,19,20,21,22,23];
  for(let group=0;group<4;group++) for(let local=10;local<160;local++) nativeGlobals.push(27+group*270+local);
  same(C.joined_native_calls,nativeGlobals,"native_global_indices");
  const bindingIndex=new Map(bindingGlobals.map((v,i)=>[v,i]));
  const qualificationCalls=[["keep_at",0,E+(I-1n)/2n],["omit_at",0,E+(I-1n)/2n]];
  for(let context=0;context<2;context++) for(const [j,t] of [[0,E-1n],[0,E],[5,0n],[5,Q-1n]])
    for(const mode of modes) qualificationCalls.push([mode,j,t]);
  let ffiNs=0, compareNs=0;
  const nativeHistogram={keep_at:{qualification:0,science:0,emit:0,continue_I:0},omit_at:{qualification:0,science:0,emit:0,continue_I:0}};
  for(let i=0;i<N.calls.length;i++){
    const a=N.calls[i], global=nativeGlobals[i];
    equal(a.index,i,"native_sequence");equal(a.binding_index,bindingIndex.get(global),"binding_sequence");
    need(modes.includes(a.mode)&&Number.isInteger(a.initial_token)&&a.initial_token>=0&&a.initial_token<10,"mode_initial_token");
    need(Number.isInteger(a.refined_token)&&a.refined_token>=0&&a.refined_token<10,"refined_token");
    need(Number.isSafeInteger(a.fourth_ticket),"safe_exact_ticket");
    const t=BigInt(a.fourth_ticket);need(t>=0n&&t<Q,"ticket_domain");
    const expected=t<(a.refined_token<5?E:Q)?0:2;
    equal(a.returned,expected,"independent_integer_selector");
    equal(a.expected,expected,"saved_reference_selector");need(a.verified&&a.error===null,"verified_return");
    need(Number.isSafeInteger(a.ffi_ns)&&a.ffi_ns>=0&&Number.isSafeInteger(a.comparison_ns)&&a.comparison_ns>=0,"timing_observation");
    ffiNs+=a.ffi_ns;compareNs+=a.comparison_ns;stats.native_calls++;
    const h=nativeHistogram[a.mode];h[global<27?"qualification":"science"]++;h[expected===0?"emit":"continue_I"]++;
    if(global<27){
      const expectedCase=qualificationCalls[i];
      equal(a.mode,expectedCase[0],"fixed_qualification_mode");
      equal(a.initial_token,0,"fixed_qualification_initial_token");
      equal(a.refined_token,expectedCase[1],"fixed_qualification_token");
      equal(t,expectedCase[2],"fixed_qualification_ticket");
    }
    if(global>=27){
      const group=Math.floor((global-27)/270), local=(global-27)%270;
      equal(a.mode,modes[group%2],"fixed_science_mode");
      const isT=local<110, offset=local-(isT?10:110), width=isT?10:5;
      equal(a.initial_token,Math.floor(offset/width),"fixed_leaf_initial_token");
      equal(a.refined_token,offset%width,"fixed_leaf_refined_token");
      equal(expected,isT?0:2,"fixed_positive_leaf_action");
      const expectedTicket=isT?((a.refined_token<5?E:Q)-1n)/2n:E+(I-1n)/2n;
      equal(t,expectedTicket,"original_positive_cell_midpoint");
      stats.science_native_calls++;
    }
  }
  equal(ffiNs,N.ffi_ns,"ffi_elapsed_sum");equal(compareNs,N.comparison_ns,"comparison_elapsed_sum");
  const qualExpected=[["j_bool","hia_at_token_u64_domain"],["ticket_bool","hia_at_ticket_u64_domain"],
    ["j_float","hia_at_token_u64_domain"],["ticket_float","hia_at_ticket_u64_domain"],
    ["j_negative","hia_at_token_u64_domain"],["j_ten","hia_at_token_u64_domain"],
    ["ticket_negative","hia_at_ticket_u64_domain"],["ticket_q52","hia_at_ticket_u64_domain"]];
  equal(C.testsRun,8,"eight_argument_cases");equal(C.passed_cases,8,"eight_passed");equal(C.failed_cases,0,"no_argument_failures");
  equal(C.qualification_native_calls,0,"no_argument_case_ffi");need(C.qualification_complete,"argument_cases_complete");
  same(C.qualification.map(x=>[x.name,x.returned_error]),qualExpected,"argument_case_errors");
  need(C.qualification.every(x=>x.passed===true),"argument_cases_passed");
  phase="native_image_identity";
  const elfSHA="4b4e6b21332945dc750349a3a2e37b2b98ffa46288c10f0c951aa17eeaf046f5";
  equal(N.elf.bytes,13720,"elf_bytes");equal(N.elf.sha256,elfSHA,"elf_sha");
  equal(N.source,"/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1/at_hia_binding_source_v2/libat_q52_control.so","renamed_fixed_ELF");
  equal(N.export,"at_q52_control","export");equal(N.abi,"SysV AMD64 (u64,u64)->u64","abi");
  same(N.host,{byteorder:"little",long_bytes:8,machine:"x86_64",pointer_bytes:8,system:"linux",u64_bytes:8},"host_abi");
  for(const k of ["open_attempted","open_returned","loads_started","loads_returned"]) equal(N[k],1,k);
  need(N.descriptor_closed&&N.symbol_bound,"descriptor_and_symbol");
  equal(N.read_calls,3,"read_calls");equal(N.read_reserved_bytes,3*13721,"pread_reserved");equal(N.read_returned_bytes,3*13720,"pread_returned");equal(N.hash_bytes,3*13720,"hash_bytes");
  same(N.reads.map(x=>x.phase),["before_load","after_load","at_close"],"image_read_phases");
  for(const a of N.reads){need(a.error===null,"image_read_error");equal(a.pin.bytes,13720,"image_read_size");equal(a.pin.sha256,elfSHA,"image_read_hash");}
  const stamps={};
  for(const key of ["st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"]){
    const tokens=Array.from(nativeText.matchAll(new RegExp('"'+key+'":\\s*(-?\\d+)','g')),m=>m[1]);
    equal(tokens.length,6,"six_exact_stat_tokens_"+key);need(tokens.every(x=>x===tokens[0]),"exact_stat_stability_"+key);stamps[key]=tokens[0];
  }
  equal(stamps.st_nlink,"1","single_link");equal(stamps.st_size,"13720","stat_size");
  for(const k of ["external_ticket_generation_cost","selector_physical_cost","loading_and_residency_physical_cost","ffi_physical_cost"]) equal(N[k],null,k);
  phase="source_score_and_new_law";
  const old=ids.map((_,i)=>{
    const groups=O.groups.filter(x=>x.name==="LAW_mean600_P"+i+".json");
    equal(groups.length,1,"one_old_mean_group");need(groups[0].status==="complete"&&groups[0].error===null,"old_group_complete");return groups[0].result;
  });
  const factor=interval(R.common_factor.exponential160);
  equal(bi(R.common_factor.argument_numerator_hex),-1440n*FN,"factor_argument_numerator");
  equal(bi(R.common_factor.argument_denominator_hex),FD,"factor_argument_denominator");
  need(factor[1]<G&&!R.common_factor.uses_host_exp,"saved_factor_lt_one");
  equal(R.common_factor.interval_source_blob,"e602cbbee55e7abc69d06f7057bfe49cd2abddd1","factor_source");
  equal(R.common_factor.account_source_blob,"1b926e1f14bbcb2d86b2a1bdf468bc0bcb640aaa","factor_account");
  equal(R.columns.length,4,"four_columns");
  same(R.columns.map(x=>[x.index,x.identity,x.policy]),[[0,1059,"keep_at"],[0,1059,"omit_at"],[1,205,"keep_at"],[1,205,"omit_at"]],"fixed_column_order");
  const contextSummaries=[];
  function foldSaved(row,isOld,prior) {
    equal(row.leaves.length,320,"full_leaf_slots");equal(bi(row.mass_denominator_hex),D,"mass_denominator");
    const pd=bi(row.pixel_denominator_hex), ad=bi(row.argument_denominator_hex);
    need(pd>0n&&ad===FD*pd,"reward_argument_denominator");
    const sums=[0n,0n,0n,0n,0n,0n], counts={STOP:0,T:0,TI:0,I:0,IT:0};
    for(let k=0;k<320;k++){
      const a=row.leaves[k], rt=route(k), n=bi(a.numerator_hex);
      equal(a.leaf_index,k,"leaf_order");need(n>=0n&&n<=D,"leaf_mass_domain");
      equal(a.score_evaluated,n>0n,"positive_score_support");
      if(isOld){stats.old_leaf_rows++;need(n>0n,"old_full_support");}
      else {
        stats.new_leaf_slots++;
        const priorN=bi(prior.leaves[k].numerator_hex);
        if(k>=10&&k<210){
          const base=10+(k-10)%100, j=(k-10)%10;
          const prefix=bi(prior.leaves[base].numerator_hex)+bi(prior.leaves[base+100].numerator_hex);
          const count=k<110?(j<5?E:Q):(j<5?I:0n);
          equal(n*Q,prefix*count,"independent_preserved_prefix_new_at_mass");stats.mass_pair_checks++;
        } else equal(n,priorN,"unmodified_non_T_mass");
      }
      if(n===0n){
        equal(a.observed_linear_mac,null,"zero_support_cost");equal(a.argument_numerator_hex,null,"zero_support_argument");equal(a.exponential160,null,"zero_support_exp");continue;
      }
      counts[rt]++;if(!isOld) stats.new_positive_leaves++;
      const p=bi(a.pixel_numerator_hex),q=bi(a.quality_numerator_hex),correct=token(k)===labels[row.index];
      need(0n<=p&&p<=pd,"pixel_domain");equal(q,correct?pd-p:0n,"quality_correct_times_one_minus_pixel");
      const cut=!isOld&&row.policy==="omit_at"&&(rt==="T"||rt==="TI")?288:0;
      equal(a.observed_linear_mac,cost[rt]-cut,"exact_route_cost");
      const arg=-5n*(FD*q-FN*BigInt(a.observed_linear_mac)*pd);
      equal(bi(a.argument_numerator_hex),arg,"exact_reward_argument");
      const e=interval(a.exponential160);
      if(isOld) equal(a.correct,correct,"old_token_correctness");
      else {
        const b=prior.leaves[k], oldExp=interval(b.exponential160);
        equal(a.original_linear_mac,cost[rt],"saved_original_cost");
        equal(a.pixel_numerator_hex,b.pixel_numerator_hex,"unchanged_pixel_integer");
        equal(a.quality_numerator_hex,b.quality_numerator_hex,"unchanged_quality_integer");
        equal(a.common_factor_applied,cut!==0,"factor_applies_only_removed_at");
        const expected=cut?[floor(oldExp[0]*factor[0],G),ceil(oldExp[1]*factor[1],G)]:oldExp;
        checkInterval(a.exponential160,expected,"reused_or_factored_saved_exp");
        if(cut) stats.factor_products++;
      }
      [1n,p,q,BigInt(a.observed_linear_mac),e[0],e[1]].forEach((v,j)=>sums[j]+=n*v);
    }
    equal(sums[0],D,"complete_probability_one");
    equal(Object.values(counts).reduce((a,b)=>a+b,0),isOld?320:270,"positive_leaf_count");
    equal(row.positive_leaves,isOld?320:270,"saved_positive_leaf_count");
    const den=D*pd;
    checkRatio(row.expectations.pixel,sums[1],den,"pixel_sum");
    checkRatio(row.expectations.quality,sums[2],den,"quality_sum");
    checkRatio(row.expectations.negative_quality,-sums[2],den,"negative_quality_sum");
    checkRatio(row.expectations.raw_linear_mac,sums[3],D,"raw_MAC_sum");
    checkRatio(row.expectations.normalized_linear_mac,sums[3],18000n*D,"normalized_MAC_sum");
    checkRatio(row.expectations.net_linear_reward,FD*sums[2]-FN*pd*sums[3],FD*den,"net_reward_sum");
    const mi=[floor(sums[4],D),ceil(sums[5],D)];
    checkInterval(row.reward_moment160,mi,"moment_outward_sum");
    need(row.probability_normalized&&row.known_linear_path_budget_pass&&row.known_linear_expected_budget_pass,"saved_linear_gates");
    equal(row.physical_budget_pass,null,"physical_gate_unknown");
    contextSummaries.push({policy:row.policy,index:row.index,identity:row.identity,positive_routes:counts,
      moment160:{lo:mi[0].toString(),hi:mi[1].toString()},expected_linear_MAC:rec(frac(sums[3],D))});
    return {moment:mi,expectations:row.expectations};
  }
  for(let i=0;i<2;i++){equal(old[i].index,i,"old_index");equal(old[i].identity,ids[i],"old_identity");equal(old[i].label,labels[i],"old_label");foldSaved(old[i],true,null);}
  for(const row of R.columns){
    const prior=old[row.index];equal(row.identity,ids[row.index],"candidate_identity");equal(row.label,labels[row.index],"candidate_label");
    for(const k of ["canonical_freeze_sha256","input_archive_sha256","public_sha256","target_sha256","label_sha256","index","identity"]) equal(row.binding[k],prior.binding[k],"source_binding_"+k);
    equal(row.original_law_sha256,prior.binding.law_sha256,"original_law_reference");
    equal(row.binding.law_sha256,"64400276ad92cb04a9e3232ce2589d65410abd2a1fbeb6f0b77a9d9039bdedce","actual_study_reference");
    equal(row.generation_source_freeze_sha256,"262c12813aa9549a46c94cc2b242a6afe86e8aa5bf8098038604e70a1ccc167c","generation_freeze");
    foldSaved(row,false,prior);
  }
  equal(stats.factor_products,300,"three_hundred_factor_products");equal(R.factor_products_reserved,300,"reserved_factor_products");equal(R.factor_products_returned,300,"returned_factor_products");
  equal(R.leaf_rows,1280,"saved_leaf_rows");equal(R.positive_rows,1080,"saved_positive_rows");
  for(const k of ["new_exp_calls_started","new_exp_calls_returned"])equal(R[k],1,k);
  equal(R.new_model_calls,0,"reward_no_model");equal(R.new_log_calls,0,"reward_no_log");
  same(R.arithmetic.attempted,R.arithmetic.returned,"reward_complete_attempts");
  same(R.arithmetic.attempted,{blocks:6,input_hash_bytes:0,integer_expression_units_reserved:1574912,
    pixel_terms:0,record_units:21280,reward_moment_exp_reserved:1,word_decodes:0},"complete_reward_reservations");
  const observedFactorWork={exp_interval_calls:1,exp_nonconstant_terms:48,exp_squarings:10,
    integer_divide_calls:49,interval_add_calls:49,interval_multiply_calls:58,ratio_calls:1};
  same(R.arithmetic.interval_observed,observedFactorWork,"recorded_single_factor_interval_work");
  same(R.arithmetic.last_exp_delta,observedFactorWork,"last_factor_matches_total");
  for(const k of ["new_CE_log_calls","new_host_exp_log_calls","new_model_forwards","new_reverse_calls"]) equal(R.arithmetic[k],0,k);
  equal(R.arithmetic.reward_moment_exp_started,1,"arithmetic_exp_started");equal(R.arithmetic.reward_moment_exp_returned,1,"arithmetic_exp_returned");
  need(R.arithmetic.completed&&R.arithmetic.first_error===null&&R.arithmetic.active===null,"reward_arithmetic_success");
  phase="same_mu_independent_vertices";
  const names=["moment","negative_quality","pixel","normalized_linear_mac","raw_linear_mac"];
  const comparisons=[];
  function cmp(a,b){return a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0;}
  function maxPair(rows){return rows.reduce((a,b)=>cmp(a,b)>=0?a:b);}
  function gain(lo,hi){return {lower:[hi[1]-hi[0],5n*hi[1]],upper:[lo[1]-lo[0],5n*lo[0]]};}
  for(const mode of modes){
    const rows=R.columns.filter(x=>x.policy===mode), saved=R.comparisons.filter(x=>x.mode===mode);
    equal(saved.length,1,"one_saved_comparison");need(saved[0].error===null,"comparison_error");
    const out=saved[0].result,work=saved[0].work;
    same(out.constraint_order,names,"metric_order");same(out.context_ids,ids,"compared_context_ids");
    equal(out.n,2,"two_contexts");same(out.epsilon,{denominator:512,numerator:1},"fixed_epsilon");
    const bm=old.map(x=>interval(x.reward_moment160)),nm=rows.map(x=>interval(x.reward_moment160));
    const diffs=rows.map((row,i)=>names.map((name,j)=>{
      if(j===0)return[nm[i][0]-bm[i][1],nm[i][1]-bm[i][0]];
      const a=rr(old[i].expectations[name]),b=rr(row.expectations[name]);
      const delta=b[0]*a[1]-a[0]*b[1],den=a[1]*b[1];
      return [floor(delta*G,den),ceil(delta*G,den)];
    }));
    const vertexRows=[];
    for(let v=0;v<2;v++){
      const w=v===0?[513n,511n]:[511n,513n],sv=out.vertices[v];
      const lower=names.map((_,j)=>w[0]*diffs[0][j][0]+w[1]*diffs[1][j][0]);
      const upper=names.map((_,j)=>w[0]*diffs[0][j][1]+w[1]*diffs[1][j][1]);
      equal(sv.identity,ids[v],"vertex_identity");
      same(sv.lower_numerators_hex.map(x=>bi(x).toString()),lower.map(String),"direct_vertex_lower");
      same(sv.upper_numerators_hex.map(x=>bi(x).toString()),upper.map(String),"direct_vertex_upper");
      const rlo=[w[0]*nm[0][0]+w[1]*nm[1][0],w[0]*bm[0][1]+w[1]*bm[1][1]];
      const rhi=[w[0]*nm[0][1]+w[1]*nm[1][1],w[0]*bm[0][0]+w[1]*bm[1][0]];
      checkRatio(sv.same_mu_moment_ratio_lower,...rlo,"direct_vertex_ratio_lower");
      checkRatio(sv.same_mu_moment_ratio_upper,...rhi,"direct_vertex_ratio_upper");
      vertexRows.push({lower,upper,rlo,rhi});
    }
    const support={};
    for(let j=0;j<5;j++){
      const lv=vertexRows[1].lower[j]>vertexRows[0].lower[j]?1:0;
      const uv=vertexRows[1].upper[j]>vertexRows[0].upper[j]?1:0;
      const lo=vertexRows[lv].lower[j],hi=vertexRows[uv].upper[j],s=out.supports[names[j]];
      checkRatio(s.lower,lo,1024n*G,"support_lower");checkRatio(s.upper,hi,1024n*G,"support_upper");
      equal(s.lower_vertex,ids[lv],"support_lower_vertex");equal(s.upper_vertex,ids[uv],"support_upper_vertex");
      equal(s.status,hi<=0n?"certified_nonpositive":lo>0n?"certified_positive":"unresolved","support_status");
      need(hi<0n,"all_five_strict_supports");
      const a=frac(lo,1024n*G),b=frac(hi,1024n*G);
      support[names[j]]={lower:rec(a),upper:rec(b),upper_approximation:approx(b),upper_vertex:ids[uv]};
    }
    equal(bi(out.vertex_denominator_hex),1024n*G,"vertex_denominator");
    const maxlo=maxPair(vertexRows.map(x=>x.rlo)),maxhi=maxPair(vertexRows.map(x=>x.rhi));
    checkRatio(out.same_mu_ratio_max_lower,...maxlo,"max_same_mu_ratio_lower");
    checkRatio(out.same_mu_ratio_max_upper,...maxhi,"max_same_mu_ratio_upper");
    const ulo=[nm[0][0]+nm[1][0],bm[0][1]+bm[1][1]],uhi=[nm[0][1]+nm[1][1],bm[0][0]+bm[1][0]];
    checkRatio(out.uniform_moment_ratio_lower,...ulo,"uniform_ratio_lower");
    checkRatio(out.uniform_moment_ratio_upper,...uhi,"uniform_ratio_upper");
    const wg=gain(maxlo,maxhi),ug=gain(ulo,uhi);
    for(const [name,values] of [["worst_same_mu_CE_gain_bounds",wg],["uniform_CE_gain_bounds",ug]]){
      checkRatio(out[name].lower,...values.lower,name+"_lower");
      checkRatio(out[name].upper,...values.upper,name+"_upper");equal(out[name].log_calls,0,"no_log_claim");
    }
    need(wg.lower[0]>0n&&maxhi[0]<maxhi[1],"strict_same_mu_gain");
    need(out.all_local_four_hard_upper_bounds_nonpositive,"four_gate_boolean");
    for(const k of ["full_P1078_certificate","full_C512_identity_admission","physical_budget_pass","old_gate_transfer"]) equal(out[k],null,k);
    need(work.completed&&work.first_error===null,"comparison_complete");
    for(const k of ["context_pairs_reserved","context_pairs_returned","vertices_reserved","vertices_returned"])equal(work[k],2,k);
    equal(work.integer_expression_units_reserved,28672,"compare_reservation");
    for(const k of ["reward_moment_exp_calls","new_model_calls","log_calls"])equal(work[k],0,k);
    comparisons.push({mode,supports:support,maximum_same_mu_moment_ratio:{lower:rec(frac(...maxlo)),upper:rec(frac(...maxhi))},
      worst_same_mu_CE_gain_bounds:{lower:rec(frac(...wg.lower)),upper:rec(frac(...wg.upper)),
        lower_approximation:approx(frac(...wg.lower)),upper_approximation:approx(frac(...wg.upper)),new_log_calls:0}});
  }
  phase="scope_and_costs";
  for(const k of ["physical_controller_cost","loading_and_residency_cost","decoder_cost","full_physical_feasibility","optimality_claim"])equal(R[k],null,k);
  const keepGroup=10*6080+100*9568+50*14496+10*11296+100*14496;
  const omitGroup=keepGroup-150*288;
  const qualification=12448+12160+2*(3*9568+14496+3*9280+14208)+2*(6080+11296+14496);
  equal(qualification,258848,"qualification_source_cost");
  equal(2*(keepGroup+omitGroup)+qualification,13392288,"expected_source_MAC_total");
  const total=Object.values(checks).reduce((a,b)=>a+b,0);
  return {schema:"hepta.peer.hia-v2.saved-native-reward-audit.v1",passed:true,assertions:total,checks_by_phase:checks,stats,
    native:{calls:618,bindings:1098,science_calls:600,qualification_calls:18,argument_rejections:8,
      joined_non_T_bindings:480,histogram:nativeHistogram,exact_file_metadata_tokens:stamps,
      recorded_ffi_ns:ffiNs,recorded_comparison_ns:compareNs,physical_prices_complete:false},
    reward:{baseline_rows:640,new_slots:1280,new_positive_rows:1080,common_factor_products:300,
      saved_new_exp_calls:1,audit_new_exp_calls:0,audit_new_log_calls:0,contexts:contextSummaries,comparisons},
    source_cost_reconstruction:{qualification_linear_MAC:qualification,keep_group_linear_MAC:keepGroup,
      omit_group_linear_MAC:omitGroup,total_expected_linear_MAC:2*(keepGroup+omitGroup)+qualification,
      independent_full_STUDY_actual_network_vector_read:false},
    limitations:["Only saved contexts 1059/205, both training-exposed; epsilon fixed at 1/512.",
      "Saved original exponential bounds and one new saved factor bound are inputs, not recomputed exponentials.",
      "Full STUDY image-word/model/runtime join is Root's independent separate scope; this audit reads its pinned reference, checks saved index lists and source linkage, not all STUDY bytes.",
      "Deterministic coverage tickets do not certify external conditional ticket uniformity.",
      "Native timing observations are not physical cost prices; loading, selector, FFI and decoder prices remain unknown."]};
}
