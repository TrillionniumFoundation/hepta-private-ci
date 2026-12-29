function reviewSaved(result,counts,frames,sourceAfter,sourceManifest){
const fail=m=>{throw Error(m);},check=(v,m)=>{if(!v)fail(m);};
const pairs=[],rank=[];
const centralNames=Object.keys(result.checks).filter(k=>k.startsWith("local_")||k==="physical16_joint"||k==="input_bridge_physical16_joint");
for(const label of centralNames)for(const row of result.checks[label]){
 const fd=(row.plus-row.minus)/(2*row.h),err=Math.abs(fd-row.analytic),tol=5e-9+2e-5*Math.abs(row.analytic);
 check(Object.is(fd,row.central)&&Object.is(err,row.absolute_error)&&Object.is(tol,row.tolerance),"Exact saved central arithmetic "+label);
 check(err<=tol,"Original central gate "+label);
 pairs.push({label,h:row.h,kind:"central",absolute_error:err,tolerance:tol,passed:true});
}
for(const label of ["endpoint_0","endpoint_1"])for(const row of result.checks[label]){
 const fd=(row.changed-row.base)/row.h,err=Math.abs(fd-row.analytic),tol=1e-5+2e-5*Math.abs(row.analytic);
 check(Object.is(fd,row.one_sided)&&Object.is(err,row.error)&&Object.is(tol,row.tolerance),"Exact saved one-sided arithmetic "+label);
 check(err<=tol,"Original one-sided gate "+label);
 pairs.push({label,h:row.h,kind:"one_sided",absolute_error:err,tolerance:tol,passed:true});
}
function determinantLeibniz(matrix){
 const n=matrix.length;let total=0n;
 function perm(prefix,rest){
  if(!rest.length){
   let product=1n,inversions=0;
   for(let i=0;i<n;i++){product*=matrix[i][prefix[i]];for(let j=i+1;j<n;j++)if(prefix[i]>prefix[j])inversions++;}
   total+=inversions%2?-product:product;return;
  }
  for(let i=0;i<rest.length;i++)perm(prefix.concat(rest[i]),rest.slice(0,i).concat(rest.slice(i+1)));
 }
 perm([],Array.from({length:n},(_,i)=>i));return total;
}
let matrixEntries=0,minorsChecked=0;
for(const entry of result.checks.fixed_missing_exact_rank){
 const r=entry.result,p=BigInt(r.margin.numerator),q=BigInt(r.margin.denominator);
 const matrix=r.integer_margin_matrix.map(row=>row.map(BigInt));
 const grams=r.integer_gram.map(row=>row.map(BigInt)),norms=r.norm_numerators.map(BigInt);
 for(let i=0;i<4;i++)for(let j=0;j<4;j++){
  const wanted=(i===j?3072n*(q-p)*norms[i]:0n)-q*grams[i][j];
  check(matrix[i][j]===wanted,"Saved integer congruence "+entry.label);matrixEntries++;
 }
 const minors=[];
 for(let k=1;k<=4;k++){
  const det=determinantLeibniz(matrix.slice(0,k).map(row=>row.slice(0,k)));
  check(det===BigInt(r.leading_principal_minors[k-1]),"Independent Leibniz minor "+entry.label);
  minors.push(det.toString());minorsChecked++;
 }
 const pd=minors.every(x=>BigInt(x)>0n);
 check(pd===r.positive_definite&&pd===entry.expected_strict_positive,"Declared rank case "+entry.label);
 rank.push({label:entry.label,positive_definite:pd,leading_minors:minors,integer_operations:r.integer_operations,peak_integer_bits:r.peak_integer_bits});
}
const expected={"initial.forward":54,"initial.pullback":6,"physical.rollout":10,"physical.pullback":2,
 "input.forward":5,"input.pullback":1,"initial.make_owner":54,"initial.project":54,
 "initial.project_pullback":6,"physical.initial_state":3,"physical.initial_pullback":2,
 "physical.step":160,"input.weights":5,"exact_rank":5,"softmax_minor_eigenvalues":1};
let actualCalls=0;
check(Object.keys(counts.by_role).length===Object.keys(expected).length,"Role membership");
for(const [role,n]of Object.entries(expected)){
 const r=counts.by_role[role];check(!!r,"Role exists");
 for(const name of ["attempted","request_retained","computed_returned","return_retained"])check(r[name]===n,"Actual "+role+" "+name);
 for(const name of ["raised","error_retained","admission_refused","capture_failures"])check(r[name]===0,"Failure "+role+" "+name);
 check(frames.by_role[role].REQUEST===n&&frames.by_role[role].RETURN===n,"Reader role agreement");actualCalls+=n;
}
check(actualCalls===368&&counts.call_id_upper_bound===368&&counts.wrapped_api_attempts===368,"Actual call sum");
check(frames.frames===738&&counts.complete_durable_events===738&&frames.requests===368&&frames.all_requests_closed,"Original full-frame ledger");
check(Object.keys(counts.open_calls).length===0&&counts.recording_failures.length===0&&!counts.unknown_or_incomplete_tail,"Closed clean original ledger");
check(sourceAfter.unchanged&&Object.keys(sourceAfter.files).length===Object.keys(sourceManifest.files).length,"Source closure");
for(const [name,row]of Object.entries(sourceManifest.files))check(sourceAfter.files[name].bytes===row.bytes&&sourceAfter.files[name].sha256===row.sha256,"Source member unchanged "+name);
const central=pairs.filter(r=>r.kind==="central"),oneSided=pairs.filter(r=>r.kind==="one_sided");
check(central.length===22&&oneSided.length===4,"Original FD matrix");
return {schema:"hepta.walsh.saved-result-independent-readback.v1",passed:true,
 saved_float_rows:pairs,central_max:Math.max(...central.map(r=>r.absolute_error)),
 one_sided_max:Math.max(...oneSided.map(r=>r.absolute_error)),rank,
 independent_integer_matrix_entries:matrixEntries,independent_Leibniz_minors:minorsChecked,
 actual_role_calls:actualCalls,complete_typed_frames:frames.frames,
 source_members_verified:Object.keys(sourceManifest.files).length,
 no_models_solvers_or_old_qualification_replayed:true,
 full_binary_archive_scope:"Frozen executed outer verified77 members SHA/CRC; this JS readback independently uses complete saved RESULT/counts/reader/manifest and does not redownload or re-scan binary archive."};
}
