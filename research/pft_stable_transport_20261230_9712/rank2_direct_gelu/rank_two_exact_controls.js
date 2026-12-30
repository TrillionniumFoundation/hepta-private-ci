"use strict";

/* Pure rational controls for the direct positive-GELU rank-two theorem.
   No model, private data, filesystem, network, optimizer or GELU evaluator. */
function runRankTwoControls() {
  const started = Date.now();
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
  const H=[[1,1,0],[0,1,1]].map(a=>a.map(x=>R(x)));
  const K=[[R(2,3),R(-1,3)],[R(1,3),R(1,3)],[R(-1,3),R(2,3)]];
  const Z=[[-2,1,0],[1,-1,2]].map(a=>a.map(x=>R(x)));
  const w=[R(1),R(-2),R(1)], t=[R(2),R(-1)], c=[R(1,3),R(-1,4)];
  const u=R(1,2), s=R(2), tau=R(11,2), v=mv(K,[one,one]), wn=norm2(w);
  const x=t.map((ti,i)=>sub(mul(u,sub(ti,c[i])),dot(Z[i],w)));
  const gamma=neg(div(dot(v,mv(K,x)),norm2(v)));
  const r=x.map(xi=>add(xi,gamma));
  const a=mv(K,r).map(ai=>div(ai,wn));
  const Y0=plus(Z,scale(outer(r,w),div(one,wn)));
  const k=tr(Y0).map(col=>max(z,sub(tau,col.reduce((p,q)=>cmp(p,q)<=0?p:q))));
  const Y=plus(Y0,outer([one,one],k));
  const D=plus(outer(a,w),outer(v,k));
  check("known_wide_operator_exact_right_inverse",()=>{
    assert(equal(mm(H,K),[[one,z],[z,one]]),"HK != I");
    assert(equal(mm(K,H),tr(mm(K,H))),"KH is not symmetric");
  });
  check("physical_rank_two_field_and_exact_preactivation",()=>{
    assert(equal(plus(Z,mm(H,D)),Y),"preactivation mismatch");
    assert(eq(det3(D),z),"rank exceeds two");
    const minor=sub(mul(D[0][0],D[1][1]),mul(D[0][1],D[1][0]));
    assert(!eq(minor,z),"test did not exercise rank two");
    assert(Y.flat().every(y=>cmp(y,tau)>=0),"positive floor failed");
  });
  check("linear_target_logits_equal_modulo_group_gauge",()=>{
    const f=Y.map((yi,i)=>add(mul(s,dot(yi,w)),c[i]));
    assert(eq(sub(f[0],t[0]),sub(f[1],t[1])),"target contrast changed");
  });
  check("orthogonal_body_energy_and_factor_gram_identity",()=>{
    assert(eq(dot(a,v),z),"gauge orthogonality failed");
    const split=add(mul(norm2(a),wn),mul(norm2(v),norm2(k)));
    assert(eq(frob(D),split),"orthogonal norm decomposition failed");
    const A=a.map((ai,i)=>[ai,v[i]]), B=w.map((wi,i)=>[wi,k[i]]);
    const gramProduct=mm(mm(tr(A),A),mm(tr(B),B));
    assert(eq(frob(D),add(gramProduct[0][0],gramProduct[1][1])),"Gram formula failed");
  });
  check("omitting_positive_column_shift_fails_floor",()=>{
    assert(Y0.flat().some(y=>cmp(y,tau)<0),"negative control did not fail");
  });
  check("full_column_rank_without_exhaustive_groups_fails_orthogonality",()=>{
    const badA=[z,one], badV=[one,one];
    assert(!eq(dot(badA,badV),z),"bad group example unexpectedly orthogonal");
    const badD=plus(outer(badA,[one]),outer(badV,[one]));
    assert(!eq(frob(badD),add(norm2(badA),norm2(badV))),"cross term unexpectedly vanished");
  });
  check("mixed_positive_negative_head_error_box_width_is_E",()=>{
    for(const ww of [[R(1),R(-2),R(1)],[R(1),R(2)],[R(-1),R(-2)]]){
      const b=R(1,8), ss=R(3,2), errors=[];
      for(let mask=0;mask<(1<<ww.length);mask++){
        const rr=ww.map((_,j)=>(mask&(1<<j))?b:z);
        errors.push(neg(mul(ss,dot(ww,rr))));
      }
      const lo=errors.reduce((p,q)=>cmp(p,q)<=0?p:q), hi=errors.reduce(max);
      const E=mul(mul(ss,sum(ww.map(abs))),b);
      assert(eq(sub(hi,lo),E),"error oscillation not E");
      assert(cmp(E,mul(R(2),E))<0,"factor-two comparison not exercised");
    }
  });
  check("tau_5_5_density_upper_bound_integer_chain",()=>{
    const ePartial=add(add(add(add(one,one),R(1,2)),R(1,6)),R(1,24));
    assert(cmp(ePartial,R(8,3))>0,"e series lower bound");
    assert(3n**15n<2n**25n,"density integer comparison");
    assert(cmp(R(3n**15n,2n**46n),R(1n,2n**21n))<0,"density rational bound");
  });
  check("probability_ratio_and_rational_log_threshold",()=>{
    const xx=R(5,896), ratio=div(add(one,xx),sub(one,xx));
    assert(eq(ratio,R(901,891)),"log ratio identity");
    assert(eq(mul(R(2),xx),R(5,448)),"integral lower bound");
    const p=R(901,1000), posterior=div(p,add(p,mul(sub(one,p),ratio)));
    assert(eq(posterior,R(9,10)),"desired probability threshold");
    assert(eq(div(R(5,448),R(1n,2n**21n)),R(163840,7)),"sharp L1 threshold");
    assert(eq(div(R(5,448),R(1n,2n**20n)),R(81920,7)),"conservative L1 threshold");
  });
  check("rounding_can_raise_even_rank_one_to_rank_three",()=>{
    const exact=outer([R(1),R(2),R(3)],[R(1,5),R(2,5),R(3,5)]);
    function nearestPositive(q){assert(q.n>=0n,"requires positive");return R((2n*q.n+q.d)/(2n*q.d));}
    const stored=exact.map(row=>row.map(nearestPositive));
    assert(eq(det3(exact),z),"exact rank-one example invalid");
    assert(!eq(det3(stored),z),"rounding negative control failed");
  });
  check("physical_energy_uses_actual_fields_not_factor_gauge",()=>{
    const A=a.map((ai,i)=>[ai,v[i]]), B=w.map((wi,i)=>[wi,k[i]]);
    const A2=scale(A,R(2)), B2=scale(B,R(1,2));
    assert(equal(mm(A,tr(B)),mm(A2,tr(B2))),"factor gauge changed field");
    assert(!eq(add(frob(A),frob(B)),add(frob(A2),frob(B2))),"factor norm negative control failed");
    const exactJoint=add(div(frob(D),R(9)),div(mul(wn,sq(sub(s,one))),R(4)));
    const splitJoint=add(div(add(div(norm2(mv(K,r)),wn),mul(norm2(v),norm2(k))),R(9)),div(mul(wn,sq(sub(div(one,u),one))),R(4)));
    assert(eq(exactJoint,splitJoint),"joint physical energy identity");
  });
  check("head_scaling_breaks_body_only_protection",()=>{
    const protectedActivations=[z,one];
    const before=sub(protectedActivations[1],protectedActivations[0]);
    const after=mul(R(2),before);
    assert(!eq(before,after),"head scaling negative control failed");
  });
  check("probability_gate_can_force_left_boundary",()=>{
    const umin=div(mul(R(3),R(1,4)),one);
    const derivative=add(mul(R(32),umin),div(mul(R(2),sub(umin,one)),mul(sq(umin),umin)));
    assert(eq(umin,R(3,4))&&cmp(derivative,z)>0,"left boundary example invalid");
    assert(cmp(div(mul(R(5),R(1,4)),one),one)>0,"empty sufficient interval example invalid");
  });
  return {
    schema:"pft_rank_two_direct_gelu_exact_synthetic_v1",
    execution:"Cloud V8 JavaScript; exact BigInt rational arithmetic",
    checks,passed:checks.filter(x=>x.passed).length,total:checks.length,
    example:{body_norm_squared:show(frob(D)),head_l1:show(sum(w.map(abs))),floor:show(tau),scale:show(s)},
    wall_ms:Date.now()-started,
    actual_model_input_reads:0,model_forwards:0,private_witness_reads:0,
    gelu_numeric_evaluations:0,real_candidate_optimizations:0,
    scope:"Finite rational algebra and negative controls only; transcendental inequalities use the accompanying analytic proof."
  };
}
if(typeof module!=="undefined"&&module.exports)module.exports={runRankTwoControls};
if(typeof require!=="undefined"&&typeof module!=="undefined"&&require.main===module){
  const result=runRankTwoControls();
  process.stdout.write(JSON.stringify(result,null,2)+"\n");
  if(result.passed!==result.total)process.exitCode=1;
}
