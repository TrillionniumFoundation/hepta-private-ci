"use strict";
/* Pure finite rational controls; no model, private input or transcendental evaluation. */
function runProtectionControls(){
  const started=Date.now();
  function gcd(a,b) { a=a<0n?-a:a; b=b<0n?-b:b; while(b){const t=a%b;a=b;b=t;} return a; }
  function R(n,d=1n) { n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return {n:n/g,d:d/g}; }
  const z=R(0), one=R(1);
  const add=(a,b)=>R(a.n*b.d+b.n*a.d,a.d*b.d);
  const neg=a=>R(-a.n,a.d);
  const sub=(a,b)=>add(a,neg(b));
  const mul=(a,b)=>R(a.n*b.n,a.d*b.d);
  const div=(a,b)=>R(a.n*b.d,a.d*b.n);
  const sq=a=>mul(a,a);
  const eq=(a,b)=>a.n===b.n&&a.d===b.d;
  const cmp=(a,b)=>{const v=a.n*b.d-b.n*a.d;return v<0n?-1:v>0n?1:0;};
  const max=(a,b)=>cmp(a,b)>=0?a:b;
  const abs=a=>a.n<0n?neg(a):a;
  const sum=a=>a.reduce(add,z);
  const dot=(a,b)=>sum(a.map((x,i)=>mul(x,b[i])));
  const norm2=a=>dot(a,a);
  const tr=A=>A[0].map((_,j)=>A.map(row=>row[j]));
  const mm=(A,B)=>{const Bt=tr(B);return A.map(a=>Bt.map(b=>dot(a,b)));};
  const mv=(A,b)=>A.map(a=>dot(a,b));
  const outer=(a,b)=>a.map(x=>b.map(y=>mul(x,y)));
  const plus=(A,B)=>A.map((a,i)=>a.map((x,j)=>add(x,B[i][j])));
  const minus=(A,B)=>A.map((a,i)=>a.map((x,j)=>sub(x,B[i][j])));
  const scale=(A,c)=>A.map(a=>a.map(x=>mul(x,c)));
  const frob=A=>sum(A.map(norm2));
  const equal=(A,B)=>A.length===B.length&&A.every((a,i)=>a.length===B[i].length&&a.every((x,j)=>eq(x,B[i][j])));
  const det3=A=>sub(add(mul(A[0][0],sub(mul(A[1][1],A[2][2]),mul(A[1][2],A[2][1]))),mul(A[0][2],sub(mul(A[1][0],A[2][1]),mul(A[1][1],A[2][0])))),mul(A[0][1],sub(mul(A[1][0],A[2][2]),mul(A[1][2],A[2][0]))));
  const assert=(value,message)=>{if(!value)throw Error(message);};
  const show=a=>a.d===1n?String(a.n):String(a.n)+"/"+String(a.d);
  const checks=[];
  function check(name,fn){try{fn();checks.push({name,passed:true});}catch(e){checks.push({name,passed:false,error:String(e.message||e)});}}
  function solve(A,b){
    const n=A.length,m=A[0].length;
    const T=A.map((row,i)=>row.concat([b[i]])),pivots=[];
    let rank=0;
    for(let j=0;j<m&&rank<n;j++){
      let k=rank;while(k<n&&eq(T[k][j],z))k++;
      if(k===n)continue;
      [T[k],T[rank]]=[T[rank],T[k]];
      const p=T[rank][j];T[rank]=T[rank].map(x=>div(x,p));
      for(let i=0;i<n;i++)if(i!==rank){
        const c=T[i][j];T[i]=T[i].map((x,l)=>sub(x,mul(c,T[rank][l])));
      }
      pivots.push(j);rank++;
    }
    const consistent=T.every(row=>!row.slice(0,m).every(x=>eq(x,z))||eq(row[m],z));
    if(!consistent)return {consistent:false,rank};
    const d=Array(m).fill(z);pivots.forEach((p,i)=>{d[p]=T[i][m];});
    assert(mv(A,d).every((x,i)=>eq(x,b[i])),"RREF solution residual");
    return {consistent:true,rank,d};
  }
  function boxes(Y,q,tau){
    const lower=Array(Y[0].length).fill(null),upper=Array(Y[0].length).fill(null);
    for(let i=0;i<Y.length;i++)for(let j=0;j<Y[i].length;j++){
      const rhs=sub(tau,Y[i][j]);
      if(eq(q[i],z)){if(cmp(rhs,z)>0)return {feasible:false,reason:"zero_direction_floor"};continue;}
      const bound=div(rhs,q[i]);
      if(cmp(q[i],z)>0)lower[j]=lower[j]===null?bound:max(lower[j],bound);
      else upper[j]=upper[j]===null?bound:(cmp(upper[j],bound)<=0?upper[j]:bound);
    }
    const feasible=lower.every((lo,j)=>lo===null||upper[j]===null||cmp(lo,upper[j])<=0);
    return {feasible,lower,upper};
  }
  function boxImage(box,w){
    assert(box.feasible,"box infeasible");
    let lower=z,upper=z;
    w.forEach((wi,j)=>{
      if(eq(wi,z))return;
      const l=cmp(wi,z)>0?box.lower[j]:box.upper[j];
      const h=cmp(wi,z)>0?box.upper[j]:box.lower[j];
      lower=lower===null||l===null?null:add(lower,mul(wi,l));
      upper=upper===null||h===null?null:add(upper,mul(wi,h));
    });
    return {lower,upper,contains_zero:(lower===null||cmp(lower,z)<=0)&&(upper===null||cmp(upper,z)>=0)};
  }
  function positiveLift(Y,q,w,tau,requireZero){
    assert(q.every(qi=>cmp(qi,z)>0),"strictly positive lift required");
    const box=boxes(Y,q,tau);
    if(!box.feasible)return {feasible:false};
    let a=box.lower.slice();
    if(!requireZero)return {feasible:true,a:a.map(ai=>max(z,ai)),box};
    const need=neg(dot(w,a));
    if(!eq(need,z)){
      const j=w.findIndex(wj=>cmp(wj,z)===cmp(need,z));
      if(j<0)return {feasible:false,box};
      const increment=div(need,w[j]);
      assert(cmp(increment,z)>=0,"negative correction");
      a[j]=add(a[j],increment);
    }
    assert(eq(dot(w,a),z),"head-null correction failed");
    return {feasible:true,a,box};
  }
  const H=[[1,0],[0,1],[0,1]].map(r=>r.map(x=>R(x)));
  const W0=[[2,0],[3,1]].map(r=>r.map(x=>R(x))),Z=mm(H,W0);
  const w=[one,R(-1)],s=R(2),tau=one,target=[R(4),R(2),R(2)];
  const rhs=target.map((ti,i)=>sub(div(ti,s),dot(Z[i],w)));
  const compatible=solve(H,rhs),d=compatible.d;
  const X0=scale(outer(d,w),div(one,norm2(w))),Y0=plus(Z,mm(H,X0));
  const v=[one,one],q=mv(H,v),lift=positiveLift(Y0,q,w,tau,true);
  const X=plus(X0,outer(v,lift.a)),Y=plus(Z,mm(H,X));
  check("rank_deficient_stacked_operator_is_compatible",()=>{
    assert(compatible.consistent&&compatible.rank===2&&H.length===3,"rank-deficient setup");
    const leftNull=[z,one,R(-1)];
    assert(mv(tr(H),leftNull).every(x=>eq(x,z)),"left kernel");
    assert(eq(dot(leftNull,rhs),z),"compatibility orthogonality");
  });
  check("incompatible_duplicate_protection_is_rejected",()=>{
    const bad=rhs.slice();bad[2]=add(bad[2],R(1,2));
    assert(!solve(H,bad).consistent,"incompatible target accepted");
    const lambda=[z,one,R(-1)];
    assert(!eq(dot(lambda,bad),z),"left-kernel obstruction absent");
  });
  check("mixed_sign_head_preserves_full_protected_logits_with_rank_two",()=>{
    assert(lift.feasible&&eq(dot(w,lift.a),z),"joint head-null lift");
    assert(Y.flat().every(x=>cmp(x,tau)>=0),"new positive floor");
    const f=Y.map(row=>mul(s,dot(row,w)));
    assert(f.every((x,i)=>eq(x,target[i])),"stacked target mismatch");
    assert(eq(dot(Z[1],w),target[1])&&eq(dot(Z[2],w),target[2]),"protection did not reference original linear output");
    const determinant=sub(mul(X[0][0],X[1][1]),mul(X[0][1],X[1][0]));
    assert(!eq(determinant,z),"rank-two branch not exercised");
    assert(!Y[1].every((x,j)=>eq(x,Z[1][j])),"test failed to change protected body");
  });
  check("body_projection_minimum_norm_identity",()=>{
    const B=[[R(1),R(2),R(-1)],[R(3),z,R(2)]],ww=[one,R(-2),R(3)];
    const dw=mv(B,ww),parallel=scale(outer(dw,ww),div(one,norm2(ww)));
    const perpendicular=minus(B,parallel);
    assert(mv(perpendicular,ww).every(x=>eq(x,z)),"head-null projection");
    assert(eq(frob(B),add(frob(parallel),frob(perpendicular))),"Pythagorean field split");
    assert(eq(frob(parallel),div(norm2(dw),norm2(ww))),"minimum rank-one representative");
  });
  check("probability_gauge_can_restore_rank_deficient_compatibility",()=>{
    const HH=[[one],[R(-1)]],full=[R(3),R(3)],C=[[one,R(-1)]];
    assert(!solve(HH,full).consistent,"absolute target unexpectedly compatible");
    const contrasted=mv(C,full);
    assert(solve(mm(C,HH),contrasted).consistent,"gauge-compatible differences rejected");
    assert(eq(contrasted[0],z),"uniform target contrast");
  });
  check("conflicting_edit_and_protection_differences_are_rejected",()=>{
    const HH=[[one,z],[z,one],[one,z],[z,one]];
    const C=[[one,R(-1),z,z],[z,z,one,R(-1)]],A=mm(C,HH),b=[one,z];
    const lambda=[one,R(-1)];
    assert(!solve(A,b).consistent,"conflicting differences accepted");
    assert(mv(tr(A),lambda).every(x=>eq(x,z))&&!eq(dot(lambda,b),z),"difference obstruction");
  });
  check("farkas_obstruction_separates_linear_and_positive_feasibility",()=>{
    const HH=[[one],[R(-1)]],ww=[one,R(-1)],b=[one,R(-1)];
    assert(solve(HH,b).consistent,"linear part must be feasible");
    const U=[[one,one],[one,one]],T=[[one,one],[one,one]];
    assert(mm(tr(HH),U).flat().every(x=>eq(x,z)),"dual stationarity");
    assert(cmp(sum(U.flat().map((x,i)=>mul(x,T.flat()[i]))),z)>0,"strict Farkas inequality");
    assert(norm2(ww).n>0n,"nonzero head");
  });
  check("full_output_protection_can_require_rank_three",()=>{
    const J=Array.from({length:3},()=>[one,one,one]);
    const I=Array.from({length:3},(_,i)=>Array.from({length:3},(_,j)=>i===j?one:z));
    const original=plus(I,scale(J,R(5,3)));
    assert(original.every(row=>eq(sum(row),R(6))),"original protected logits");
    const required=minus(J,original);
    assert(eq(det3(required),R(-3)),"rank-three necessary update");
    assert(J.every(row=>eq(mul(R(2),sum(row)),R(6))),"scaled protection equality");
    assert(J.flat().every(x=>cmp(x,one)>=0),"positive floor");
    assert(!eq(det3(required),z),"rank-two impossibility negative control");
  });
  check("fixed_positive_lift_failure_does_not_prove_global_failure",()=>{
    const yy=[[z,R(3)],[R(3),z]],ww=[one,one];
    const positive=boxes(yy,[one,one],one);
    assert(positive.feasible&&!boxImage(positive,ww).contains_zero,"positive-lift obstruction");
    const mixed=boxes(yy,[one,R(-1)],one);
    assert(mixed.feasible&&boxImage(mixed,ww).contains_zero,"mixed lift incorrectly rejected");
    const correction=outer([one,R(-1)],[one,R(-1)]),newY=plus(yy,correction);
    assert(newY.flat().every(x=>cmp(x,one)>=0),"alternative lift floor");
    assert(newY.every((row,i)=>eq(sum(row),sum(yy[i]))),"alternative lift output");
  });
  check("allowed_gauge_lift_preserves_differences_but_not_absolute_outputs",()=>{
    const yy=[[z,R(3)],[R(3),z]],ww=[one,one],qq=[one,one],C=[[one,R(-1)]];
    const lifted=positiveLift(yy,qq,ww,one,false);
    assert(lifted.feasible&&eq(mv(C,qq)[0],z),"gauge lift setup");
    const newY=plus(yy,outer(qq,lifted.a));
    const before=mv(yy,ww),after=mv(newY,ww);
    assert(eq(mv(C,before)[0],mv(C,after)[0]),"difference changed");
    assert(!eq(before[0],after[0]),"absolute-output negative control");
  });
  check("one_sign_head_and_zero_direction_boundaries",()=>{
    const bad=[[z,z]],good=[[R(2),z]];
    assert(!positiveLift(bad,[one],[one,one],one,true).feasible,"positive head impossible floor accepted");
    assert(!positiveLift(bad,[one],[R(-1),R(-1)],one,true).feasible,"negative head impossible floor accepted");
    assert(positiveLift(good,[one],[one,one],one,true).feasible,"positive head boundary rejected");
    assert(positiveLift(good,[one],[R(-1),R(-1)],one,true).feasible,"negative head boundary rejected");
    assert(!boxes([[z,R(2)],[R(2),R(2)]],[z,one],one).feasible,"zero-direction floor failure missed");
  });
  check("zero_head_cannot_edit_linear_output",()=>{
    const zero=[z,z],arbitrary=[[R(9),R(-2)],[one,R(7)]],c=[R(3),R(-1)];
    const output=mv(arbitrary,zero).map((x,i)=>add(mul(R(8),x),c[i]));
    assert(output.every((x,i)=>eq(x,c[i])),"zero head changed output");
  });
  check("sign_tail_bounds_distinguish_absolute_and_contrast_protection",()=>{
    const P=R(3,16),N=R(3,32),E=add(P,N),delta=[neg(P),N,neg(P)],contrast=[R(2),R(-3),one];
    assert(eq(sum(contrast),z),"contrast must be zero-sum");
    assert(eq(abs(dot(contrast,delta)),mul(div(E,R(2)),sum(contrast.map(abs)))),"contrast tail constant");
    const constant=[neg(P),neg(P)];
    assert(eq(sub(constant[0],constant[1]),z)&&cmp(abs(constant[0]),z)>0,"absolute vs gauge distinction");
  });
  check("common_softmax_multiplier_preserves_all_probabilities",()=>{
    const weights=[R(2),R(3),R(5)],factor=R(7,3),changed=weights.map(x=>mul(x,factor));
    const p=weights.map(x=>div(x,sum(weights))),pp=changed.map(x=>div(x,sum(changed)));
    assert(p.every((x,i)=>eq(x,pp[i])),"common gauge probability");
    const wrong=[mul(weights[0],R(2)),weights[1],weights[2]];
    assert(!eq(div(wrong[0],sum(wrong)),p[0]),"noncommon multiplier negative control");
  });
  check("sharp_total_variation_R_four_and_coordinate_bounds",()=>{
    const p=[R(2,3),R(1,3)],k=[one,R(4)],mu=dot(p,k);
    const pp=p.map((x,i)=>div(mul(x,k[i]),mu));
    const tv=div(sum(pp.map((x,i)=>abs(sub(x,p[i])))),R(2));
    assert(eq(mu,R(2))&&eq(tv,R(1,3)),"sharp TV example");
    assert(eq(tv,div(sub(R(2),one),add(R(2),one))),"tanh E/4 ratio structure");
    p.forEach((pi,i)=>{
      const odds=div(sub(one,pi),pi);
      const lo=div(one,add(one,mul(odds,R(4))));
      const hi=div(one,add(one,div(odds,R(4))));
      assert(cmp(pp[i],lo)>=0&&cmp(pp[i],hi)<=0,"coordinate probability bounds");
    });
  });
  check("incorrect_half_exponent_TV_constant_fails",()=>{
    const p=[R(4,5),R(1,5)],k=[one,R(16)],mu=dot(p,k);
    const pp=p.map((x,i)=>div(mul(x,k[i]),mu));
    const tv=div(sum(pp.map((x,i)=>abs(sub(x,p[i])))),R(2));
    const correct=div(sub(R(4),one),add(R(4),one));
    const wrong=div(sub(R(2),one),add(R(2),one));
    assert(eq(tv,correct)&&cmp(tv,wrong)>0,"wrong E/8 TV bound not detected");
  });
  return {
    schema:"pft_stacked_protection_exact_controls_v1",
    execution:"Cloud V8 JavaScript; exact BigInt rational arithmetic",
    checks,passed:checks.filter(x=>x.passed).length,total:checks.length,
    example:{stacked_rows:H.length,feature_dimension:H[0].length,operator_rank:compatible.rank,
      scale:show(s),floor:show(tau),field:X.map(row=>row.map(show)),
      linear_outputs:Y.map(row=>show(mul(s,dot(row,w)))),
      body_norm_squared:show(frob(X)),rank_three_obstruction_determinant:"-3"},
    wall_ms:Date.now()-started,
    actual_model_input_reads:0,model_forwards:0,private_witness_reads:0,
    gelu_numeric_evaluations:0,exponential_numeric_evaluations:0,
    real_candidate_optimizations:0,
    scope:"Exact finite linear compatibility, rank-two sufficient constructions, rank-three and Farkas negative controls, rational probability reweighting. No native/model or unseen-quality conclusion."
  };
}
if(typeof module!=="undefined"&&module.exports)module.exports={runProtectionControls};
if(typeof require!=="undefined"&&typeof module!=="undefined"&&require.main===module){
  const result=runProtectionControls();
  process.stdout.write(JSON.stringify(result,null,2)+"\n");
  if(result.passed!==result.total)process.exitCode=1;
}
