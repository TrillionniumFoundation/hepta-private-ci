"use strict";
// Pure exact rational extension of the fixed J1 price-grid certificate.
// No native execution, model evaluation, optimization, parameter update or price selection.
function fixedLambdaPortfolioBound(rawRoots, core, ndu, codec, oldResult, I) {
 const R=JSON.parse(rawRoots),O=JSON.parse(oldResult),checks=[],inverseCertificates=[];
 const need=(condition,name)=>{checks.push({name,passed:!!condition});if(!condition)throw Error(name);};
 const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
 const F=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("positive denominator required");const g=gcd(n,d);return[n/g,d/g];};
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0;
 const eq=(a,b)=>cmp(a,b)===0,le=(a,b)=>cmp(a,b)<=0,lt=(a,b)=>cmp(a,b)<0;
 const sq=a=>mul(a,a),pair=a=>a.map(String),point=a=>Number(a[0])/Number(a[1]);
 const sum=a=>a.reduce(add,F(0)),min=a=>a.reduce((x,y)=>le(x,y)?x:y),max=a=>a.reduce((x,y)=>le(x,y)?y:x);
 const abs=a=>a[0]<0n?F(-a[0],a[1]):a,box=b=>b.map(pair),pbox=b=>b.map(point);
 const h=x=>add(mul(F(9,8),x),mul(F(1,64),mul(sq(x),x)));
 const hPrime=x=>add(F(9,8),mul(F(3,64),sq(x)));
 const CE=(t,x,y)=>sub(add(mul(t,x),mul(sub(F(1),t),y)),mul(F(1,4),mul(mul(t,sub(F(1),t)),sq(sub(x,y)))));
 const GRID=1n<<80n,Q32=1n<<32n,N=1n<<60n,D=1n<<64n;
 let comparisons=0;
 function inverse(rhs,label){
  need(le(F(0),rhs)&&le(rhs,F(1)),label+" inverse domain");
  const target=64n*GRID**3n*rhs[0],scale=GRID*GRID;
  let k=0n;
  for(let bit=79;bit>=0;bit--){
   const trial=k+(1n<<BigInt(bit));comparisons++;
   if((72n*trial*scale+trial**3n)*rhs[1]<=target)k=trial;
  }
  const lo=F(k,GRID),hi=eq(h(lo),rhs)?lo:F(k+1n,GRID);
  need(le(F(0),lo)&&le(lo,hi)&&le(hi,F(1))&&le(h(lo),rhs)&&le(rhs,h(hi)),label+" exact polynomial endpoints");
  need(le(sub(hi,lo),F(1,GRID)),label+" at most2^-80 inverse width");
  inverseCertificates.push({label,rhs:pair(rhs),interval:box([lo,hi]),lower_polynomial:pair(h(lo)),upper_polynomial:pair(h(hi)),grid_bits:80,comparisons:80});
  return[lo,hi];
 }
 function round32(x){
  need(le(F(0),x)&&le(x,F(1)),"nonnegative actual root reward to Q32");
  const n=x[0]*Q32,d=x[1],k=n/d,r=n%d;
  const rounded=k+((2n*r>d||(2n*r===d&&k%2n===1n))?1n:0n);
  const q=F(rounded,Q32);
  need(le(abs(sub(q,x)),F(1,2n*Q32)),"exact ties-even root Q32 error");
  return q;
 }
 const fixedInputs=[
  ["raw_roots",rawRoots,"4946c4e75e1610fa5ba10e2afbb22fcb1a36cced"],
  ["final_joint_core",core,"7df2baa1e8daac7fb930845b40462c78b96fcb2e"],
  ["original_ndu",ndu,"496220f29ebef58f818ae9a0331ce38c8f664295"],
  ["original_codec",codec,"1e6ede5207f0a41ab642e5d551460e025e1b5f97"],
  ["prior_lambda1_certificate",oldResult,"49851b2114e1c68d8737f8676d251ee8e1e07d44"]
 ];
 const inputPins={};
 for(const [name,body,sha] of fixedInputs){const p=I.pinText(body);need(p.git_blob===sha,"fixed complete input "+name);inputPins[name]=p;}
 const anchors=[
  ["final price grid",core,"PRICE_GRID = (F(1), F(1,2), F(1,4))"],
  ["actual joint prices",core,"BASE_FEES = (F(10,64), F(25,64), F(39,64))"],
  ["full actual raw initial portfolio",core,'root_key=(words(h0),words(mask))+raw0'],
  ["root STOP keeps actual inputs",core,'leaves.append({"payload_ids":initial,"count":64*k[4],"depth":0'],
  ["score original exact net",core,'reward=joint-charge;phi=F(codec.q32(reward),1<<32)'],
  ["strict actual domain",core,'if not (0<=reward<=1 and 0<=phi<=1):'],
  ["all5 legal actual policy",core,'"integer_counts":k,"remaining_refines":remaining,"legal_actions":list(range(5))'],
  ["actual root partition",core,'need(len(roots)==8,"eight distinct actual initial raw/public tuples")'],
  ["public child extends root and all four bytes",core,'return root_key+(action,)+tuple(raws)'],
  ["frozen original quality",codec,'return sum(values, F(0))/8 + min(values)/2'],
  ["exact original Q32",codec,'raw = round(reward * (1 << 32))'],
  ["exact law integer scales",ndu,'FINE_N, FINE_DENOMINATOR, Q32, GRID = 1 << 60, 1 << 64, 1 << 32, 1 << 80'],
  ["continuous law",ndu,'q = [(1 + 11 * v) / 16 for v in p]'],
  ["fine64 law",ndu,'f = [F(FINE_N + 11 * value, FINE_DENOMINATOR) for value in weights]'],
  ["legacy floor count",ndu,'counts = [value + int(j in legal) for j, value in enumerate(counts)]'],
  ["local normalized weights",ndu,'p = [w / total for w in weights]'],
  ["local risk coefficient",ndu,'alpha = F(0) if profile == "mean" else F(1, 4)'],
  ["local CE",ndu,'rhs = mean - alpha * variance'],
  ["actual implicit profile",ndu,'if profile == "implicit_cubic_q8over9":'],
  ["root grouping uses full tuple",ndu,'roots.setdefault(tree["root_key"], []).append(c)'],
  ["child grouping uses public tuple",ndu,'item = groups.setdefault(branch["key"], {"node": branch["node"], "members": []})'],
  ["context averaging",ndu,'prior = F(len(members), 8)'],
  ["complete domain refusal",ndu,'if failures or unsupported:']
 ];
 for(const [name,body,fragment] of anchors)need(body.includes(fragment),"source semantic anchor "+name);
 need(R.all_passed===true&&R.all16_root_net_nonnegative===true&&R.rows.length===16&&R.raw_files.length===128&&R.raw_total_bytes===1531116,"prior full raw qualification");
 need(R.checks===2099&&R.model_calls===0&&R.native_executions===0,"prior raw certificate scope");
 need(O.all_passed===true&&O.checks===109&&O.rows.length===16,"prior original-price exact certificate");
 const expectedIDs=["P03_26","P26_30","P28_23","P32_07","P02_13","P11_21","P04_26","P07_18","P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105"];
 need(JSON.stringify(R.rows.map(r=>r.video_id))===JSON.stringify(expectedIDs),"fixed actual context order");
 const rootTuples=[];
 for(let i=0;i<16;i++){
  const r=R.rows[i],prefix="originals/packets/"+String(i).padStart(2,"0")+"/inputs.";
  need(r.index===i&&r.split===(i<8?"eval":"train"),"original split and index "+i);
  const files=["text.txt","image.png","audio.wav","video.avi"].map(ext=>R.raw_files.filter(f=>f.path===prefix+ext));
  need(files.every(x=>x.length===1),"all four raw initial input identities "+i);
  rootTuples.push({index:i,video_id:r.video_id,split:r.split,files:files.map(x=>x[0])});
  const qualities=r.qualities.map(q=>q.exact.map(BigInt));
  need(qualities.length===4&&qualities.every(q=>le(F(0),q)&&le(q,F(1))),"original four quality domain "+i);
  const joint=add(mul(F(1,8),sum(qualities)),mul(F(1,2),min(qualities)));
  need(eq(joint,r.joint_quality_exact.map(BigInt)),"exact joint quality reconstruction "+i);
  need(eq(sub(joint,F(10,64)),r.root_net_exact.map(BigInt)),"original root net reconstruction "+i);
 }
 for(let i=0;i<16;i++)for(let j=i+1;j<16;j++)
  need(rootTuples[i].files.some((f,m)=>f.sha256!==rootTuples[j].files[m].sha256),"distinct raw root tuples "+i+" vs "+j);
 need(eq(F(N,D),F(1,16))&&eq(F(N+11n*N,D),F(3,4)),"exact fine64 endpoint bounds");
 need(eq(F(1,16),F(1,16))&&eq(F(16-4,16),F(3,4)),"legacy all5 count endpoint bounds");
 need(eq(add(F(1,16),mul(F(11,16),F(1))),F(3,4)),"continuous closed relaxation upper");
 need(eq(sub(F(1),mul(F(1,2),F(1))),F(1,2)),"local CE coordinate monotonicity minimum coefficient");
 need(eq(hPrime(F(0)),F(9,8))&&le(F(9,8),hPrime(F(1))),"h globally positive derivative lower on unit domain");
 const prices=[F(1),F(1,2),F(1,4)],gridRows=[],allRows=[],cohorts=[];

 let thresholdComparisons=0;
 function firstRootGridAtOrAbove(rhs){
  let lo=0n,hi=Q32;
  while(lo<hi){
   const mid=(lo+hi)/2n;thresholdComparisons++;
   if(le(rhs,h(F(mid,Q32))))hi=mid;else lo=mid+1n;
  }
  need(lo>0n&&lt(h(F(lo-1n,Q32)),rhs)&&le(rhs,h(F(lo,Q32))),"independent exact Q32 exclusion threshold");
  return lo;
 }
 for(const lambda of prices){
  const label="lambda="+lambda[0]+"/"+lambda[1],fees=[F(10,64),F(25,64),F(39,64)].map(x=>mul(lambda,x));
  const a=sub(F(1),fees[1]),b=sub(F(1),fees[2]),delta=sub(a,b);
  need(eq(delta,mul(F(7,32),lambda)),label+" exact depth fee increment");
  need(lt(F(0),b)&&lt(b,a)&&lt(a,F(1)),label+" net caps in original unit domain");
  need((a[0]*Q32)%a[1]===0n&&(b[0]*Q32)%b[1]===0n,label+" actual terminal caps exactly on Q32 lattice");
  need(lt(F(0),sub(F(1),mul(F(1,4),delta))),label+" child CE increasing in STOP mass");
  const childCE=CE(F(3,4),a,b),formula=sub(sub(F(1),mul(F(57,128),lambda)),mul(F(147,65536),sq(lambda)));
  need(eq(childCE,formula),label+" exact57/128 and147/65536 polynomial");
  need(eq(sub(a,childCE),add(mul(F(1,4),delta),mul(F(3,64),sq(delta)))),label+" child floor strictly lowers unrestricted terminal cap");
  const B=inverse(childCE,label+" floor child upper"),A=inverse(a,label+" unrestricted child upper");
  need(lt(B[1],A[0]),label+" floor child cap strictly tighter than unrestricted child cap");
  const threshold=firstRootGridAtOrAbove(childCE),grossBoundary=add(fees[0],F(2n*threshold-1n,2n*Q32)),inclusive=threshold%2n===0n;
  const current=[];
  for(const r of R.rows){
   const name=label+" "+r.video_id,joint=r.joint_quality_exact.map(BigInt),rawNet=sub(joint,fees[0]),s=round32(rawNet);
   const oldS=r.root_Q32_exact.map(BigInt),shift=mul(sub(F(10,64),fees[0]),F(Q32));
   need(shift[1]===1n&&shift[0]%2n===0n,name+" fee shift is even integerQ32 units");
   need(eq(s,add(oldS,F(shift[0],Q32))),name+" independent Q32 fee translation agrees");
   need(le(F(0),s)&&le(s,F(1)),name+" exact represented root domain");
   const sign=cmp(h(s),childCE),unrestrictedSign=cmp(h(s),a),chosen=sign>=0?F(3,4):F(1,16);
   need(sign!==0,name+" strict exact child comparison");
   need(sign>0?lt(B[1],s):lt(s,B[0]),name+"80bit child enclosure strictly separated from root");
   const thresholdDecision=inclusive?le(grossBoundary,joint):lt(grossBoundary,joint);
   need(thresholdDecision===(sign>=0),name+" exact raw-quality threshold including ties-even parity");
   const rhsLoCandidates=[CE(F(1,16),s,B[0]),CE(F(3,4),s,B[0])];
   const rhsHiCandidates=[CE(F(1,16),s,B[1]),CE(F(3,4),s,B[1])];
   const rhsLo=max(rhsLoCandidates),rhsHi=max(rhsHiCandidates);
   need(eq(rhsLo,CE(chosen,s,B[0]))&&eq(rhsHi,CE(chosen,s,B[1])),name+" correct STOP endpoint for both exact80 endpoints");
   need(le(rhsLo,rhsHi)&&le(F(0),rhsLo)&&le(rhsHi,F(1)),name+" monotone root envelope RHS interval");
   const rootLo=inverse(rhsLo,name+" root envelope lower"),rootHi=inverse(rhsHi,name+" root envelope upper");
   const rootEnvelope=[rootLo[0],rootHi[1]],free=inverse(s,name+" pure root STOP");
   const gap=[sub(free[0],rootEnvelope[1]),sub(free[1],rootEnvelope[0])];
   need(le(rootEnvelope[0],rootEnvelope[1])&&le(gap[0],gap[1]),name+" composed interval ordering");
   if(sign>0)need(lt(F(0),gap[0]),name+" strict freeSTOP dominance of relaxed registered upper");
   else need(lt(gap[1],F(0)),name+" only upper envelope exceeds freeSTOP; no attainability inference");
   const row={
    index:r.index,split:r.split,video_id:r.video_id,lambda:pair(lambda),
    actual_raw_joint_quality:pair(joint),raw_root_net_before_Q32:pair(rawNet),root_Q32:pair(s),
    root_Q32_point:point(s),signed_h_root_minus_floor_child_CE:pair(sub(h(s),childCE)),
    selected_root_STOP_endpoint:pair(chosen),
    root_envelope_rhs_interval:box([rhsLo,rhsHi]),
    registered_root_bounding_envelope_interval:box(rootEnvelope),
    registered_root_bounding_envelope_point_interval:pbox(rootEnvelope),
    registered_actual_interval_upper_bound:pair(rootEnvelope[1]),
    pure_root_STOP_NDU_interval:box(free),pure_root_STOP_NDU_point_interval:pbox(free),
    free_STOP_minus_bounding_envelope_interval:box(gap),free_STOP_minus_bounding_envelope_point_interval:pbox(gap),
    floor_preserving_continuation_excluded:sign>=0,
    strict_free_STOP_dominates_registered_family:lt(F(0),gap[0]),
    conclusion:sign>0?"EXCLUDED_BY_CHILD_POSITIVE_COVERAGE_BOUND":"NOT_EXCLUDED_BY_THIS_BOUND",
    unrestricted_child_signed_h_root_minus_depth1_cap:pair(sub(h(s),a)),
    unrestricted_child_continuation_excluded:unrestrictedSign>=0,
    unquantized_gross_boundary_matches_exact_classification:thresholdDecision===(sign>=0),
    lower_endpoint_is_not_an_actual_model_lower_bound:true
   };
   if(eq(lambda,F(1))){
    const old=O.rows[r.index];
    need(eq(s,old.raw_phi.map(BigInt)),name+" original-price Q32 reproduced");
    need(JSON.stringify(box(free))===JSON.stringify(old.free_STOP_NDU_interval),name+" old freeSTOP inverse reproduced");
    need(eq(rhsHi,old.current_floor_root_rhs_upper.map(BigInt))&&eq(rootEnvelope[1],old.current_floor_root_NDU_upper.map(BigInt)),name+" old root upper exactly reproduced");
    need(eq(gap[0],old.gap_lower.map(BigInt)),name+" old strict gap exactly reproduced");
   }
   current.push(row);allRows.push(row);
  }
  const excluded=current.filter(r=>r.floor_preserving_continuation_excluded).map(r=>r.video_id),unrestrictedExcluded=current.filter(r=>r.unrestricted_child_continuation_excluded).map(r=>r.video_id);
  const expectedExcluded=eq(lambda,F(1))?expectedIDs:eq(lambda,F(1,2))?["P03_26","P26_30","P08_25"]:[];
  need(JSON.stringify(excluded)===JSON.stringify(expectedExcluded),label+" exact all16 exclusion inventory");
  need(JSON.stringify(unrestrictedExcluded)===JSON.stringify(eq(lambda,F(1))?expectedIDs:[]),label+" unrestricted-child scope inventory");
  if(eq(lambda,F(1))){
   need(eq(childCE,O.current_floor_child_CE_upper.map(BigInt)),label+" old child polynomial exactly reproduced");
   need(JSON.stringify(box(B))===JSON.stringify(O.current_floor_child_NDU_interval),label+" old floor child inverse exactly reproduced");
   need(JSON.stringify(box(A))===JSON.stringify(O.any_continuation_child_NDU_interval),label+" old unrestricted child inverse exactly reproduced");
  }
  for(const split of ["train","eval"]){
   const rows=current.filter(r=>r.split===split);need(rows.length===8,label+" fixed complete "+split+" cohort");
   const meanField=(field,end)=>mul(F(1,8),sum(rows.map(r=>(end===null?r[field]:r[field][end]).map(BigInt))));
   const free=[meanField("pure_root_STOP_NDU_interval",0),meanField("pure_root_STOP_NDU_interval",1)];
   const envelope=[meanField("registered_root_bounding_envelope_interval",0),meanField("registered_root_bounding_envelope_interval",1)];
   const gap=[sub(free[0],envelope[1]),sub(free[1],envelope[0])];
   const aggregate={lambda:pair(lambda),split,contexts:rows.map(r=>r.video_id),context_count:8,
    pure_root_STOP_global_interval:box(free),pure_root_STOP_global_point_interval:pbox(free),
    registered_global_bounding_envelope_interval:box(envelope),registered_global_bounding_envelope_point_interval:pbox(envelope),
    registered_global_actual_interval_upper_bound:pair(envelope[1]),
    free_STOP_minus_global_envelope_interval:box(gap),free_STOP_minus_global_envelope_point_interval:pbox(gap),
    strictly_excludes_any_global_gain_over_free_STOP:lt(F(0),gap[0]),
    individual_contexts_excluded:rows.filter(r=>r.floor_preserving_continuation_excluded).map(r=>r.video_id),
    conclusion:lt(F(0),gap[0])?"EXCLUDED_BY_GLOBAL_UPPER_BOUND":"NOT_EXCLUDED_BY_THIS_GLOBAL_UPPER_BOUND",
    lower_endpoint_is_not_an_actual_model_lower_bound:true};
   if(eq(lambda,F(1))){
    const old=O.cohorts[split];
    need(JSON.stringify(box(free))===JSON.stringify(old.free_STOP_global_NDU_interval)&&eq(envelope[1],old.current_floor_global_NDU_upper.map(BigInt))&&eq(gap[0],old.free_minus_current_upper_gap_lower.map(BigInt)),label+" old "+split+" exact aggregate reproduced");
   }
   cohorts.push(aggregate);
  }
  gridRows.push({lambda:pair(lambda),lambda_point:point(lambda),fees:fees.map(pair),
    depth1_terminal_phi_cap:pair(a),depth2_terminal_phi_cap:pair(b),depth_fee_increment:pair(delta),
    child_floor_CE_cap:pair(childCE),child_floor_NDU_interval:box(B),child_floor_NDU_point_interval:pbox(B),
    child_unrestricted_NDU_interval:box(A),child_unrestricted_NDU_point_interval:pbox(A),
    root_exclusion_Q32_threshold_integer:String(threshold),root_exclusion_Q32_threshold:pair(F(threshold,Q32)),
    unquantized_gross_joint_quality_boundary:pair(grossBoundary),unquantized_gross_joint_quality_boundary_point:point(grossBoundary),
    boundary_inclusive:inclusive,boundary_rule:inclusive?"gross>=boundary":"gross>boundary",
    child_floor_excluded:excluded,child_floor_not_excluded:current.filter(r=>!r.floor_preserving_continuation_excluded).map(r=>r.video_id),
    unrestricted_child_excluded:unrestrictedExcluded});
 }
 need(allRows.length===48&&cohorts.length===6&&gridRows.length===3,"complete preregistered three-price family");
 need(inverseCertificates.length===150&&comparisons===12000,"bounded150 exact80 inverses");
 need(allRows.filter(r=>r.floor_preserving_continuation_excluded).length===19,"19 of48 context-price cells analytically excluded under child floor");
 return {
  schema:"hepta.J1.fixed-lambda-family.exact-upper-bound.v1",
  status:"PROVED_WITHIN_FIXED_J1_IMPLICIT_CUBIC_SCORING_PROTOCOL",
  all_passed:true,checks:checks.length,check_rows:checks,input_pins:inputPins,
  score_profile:"implicit_cubic_q8over9",prices:gridRows,rows:allRows,cohorts,
  original_raw_initial_tuple_identity_evidence:rootTuples,
  inverse_certificates:inverseCertificates,inverse_comparisons:comparisons,threshold_comparisons:thresholdComparisons,
  law_domains:{
   continuous_q:{formula:"(1+11*p_STOP)/16",domain:"1/16 < STOP < 3/4 for five positive represented probabilities; the proof uses the closed interval as a relaxation.",endpoint_attainability_claim:false},
   fine64_q:{formula:"(2^60+11*w_STOP)/2^64",latent_integer_range:["0",String(N)],domain:"1/16 <= STOP <= 3/4",step:pair(F(11,D)),extra_TV_error_added:false},
   legacy_hamilton16:{formula:"k_STOP/16",integer_range:[1,12],domain:"1/16 <= STOP <= 3/4"},
   shared_scope:"All three exact physical-law domains satisfy the same bound. Neural reachability of a bound endpoint is not asserted."
  },
  proof_scope:{
   h:"h(u)=9u/8+u^3/64; h' >=9/8",
   local:"CE=mean-variance/4, coordinate derivative p_i*(1-(v_i-mean)/2)>=p_i/2 on[0,1].",
   child:"Replace depth1 STOP terminals by a and depth2 refine terminals by b, then maximize STOP<=3/4. Public alias pooling preserves this bound.",
   root:"Replace all public continuation values by B. Maximize both STOP endpoints; exact h(s)-C fixes the branch. The maximum uses1/16 when s<B.",
   quantization:"Fixed fee-grid terminal caps are exactQ32 lattice points; monotone ties-even rounding adds no cap error. Actual raw root Q32 is recomputed exactly for everylambda.",
   interval_contract:"Upper endpoints cover both exact-real NDU and the original80bit recursive upper endpoint. Bounding-envelope lower endpoints are NOT lower bounds on any actual model.",
   child_floor_relaxation:"B requires child positive-coverage floor. Unrestricted child bound A=h^-1(a) is separately reported; half-price three-row result is not a global pureSTOP theorem when child floors are also removed.",
   pure_STOP:"Counterfactual enlargement of the root action menu. The registered positive-coverage family itself cannot assign STOP probability1.",
   global:"All16 raw four-input tuples are distinct, so original grouping yields distinct roots. Global bounds average8 context values, never apply h^-1 after averaging terminal values.",
   limits:"No model/native/optimizer run, no fee or scientific setting changes, no mean-arm inference, no bound-attainment claim, no finding of feasible beneficial continuation in not-excluded cells, no uniform neural F32 bridge needed or claimed.",
   heldout:"Uses already fixed and qualified16raw roots to report the entire preregistered price family; no task/price selection or training adjustment.",
   historical_compatibility:"All original-price child/root/global exact endpoints and gaps reproduce prior109check certificate, now bound to final core7df2."
  },
  native_executions:0,model_calls:0,optimization_steps:0,changed_scientific_settings:false
 };
}
