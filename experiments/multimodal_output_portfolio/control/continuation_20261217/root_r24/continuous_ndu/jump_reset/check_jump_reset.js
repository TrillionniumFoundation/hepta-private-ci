function verifyJumpNduSupplement(makeRational) {
  "use strict";
  const O=makeRational(),F=O.F,A=O.plus,S=O.minus,M=O.times,D=O.over,C=O.cmp,P=O.pair;
  let checks=0;function ok(v,label){checks++;if(!v)throw Error(label);}function eq(x,y,label){ok(C(x,y)===0,label);}
  const one=F(1),sum=xs=>xs.reduce(A,F(0)),sq=x=>M(x,x);
  function generator(Q,v){return Q.map(row=>sum(row.map((q,j)=>M(q,v[j]))));}
  function verifyQ(Q){for(let i=0;i<Q.length;i++){eq(sum(Q[i]),F(0),"generator row sum:"+i);for(let j=0;j<Q.length;j++)if(i!==j)ok(C(Q[i][j],F(0))>=0,"generator offdiagonal:"+i+":"+j);}}
  const Q=[[F(-3,2),F(1),F(1,2)],[F(1,4),F(-3,4),F(1,2)],[F(0),F(0),F(0)]],v=[F(0),F(1,4),F(1)],k=F(1,4);
  verifyQ(Q);
  const L=generator(Q,v),L2=generator(Q,v.map(sq));
  const gamma=L2.map((z,i)=>S(z,M(F(2),M(v[i],L[i]))));
  const direct=Q.map((row,i)=>sum(row.map((q,j)=>i===j?F(0):M(q,sq(S(v[j],v[i]))))));
  for(let i=0;i<3;i++)eq(gamma[i],direct[i],"exact jump carre du champ:"+i);
  const shifted=v.map(x=>A(x,F(7,3))),scaled=v.map(x=>M(F(-5,2),x));
  for(const [vv,multiplier,label]of [[shifted,F(1),"shift"],[scaled,F(25,4),"scale"]]){
    const lv=generator(Q,vv),l2=generator(Q,vv.map(sq));
    for(let i=0;i<3;i++)eq(S(l2[i],M(F(2),M(vv[i],lv[i]))),M(multiplier,gamma[i]),"Gamma "+label+":"+i);
  }
  const rows=[];
  for(const denominator of [2,4,16,256,65536,1048576]){
    const dt=F(1,denominator),Pmat=Q.map((row,i)=>row.map((q,j)=>A(i===j?one:F(0),M(dt,q))));
    for(let i=0;i<3;i++){
      eq(sum(Pmat[i]),one,"transition mass:"+denominator+":"+i);
      for(let j=0;j<3;j++)ok(C(Pmat[i][j],F(0))>=0,"transition nonnegative:"+denominator+":"+i+":"+j);
      const mean=sum(Pmat[i].map((p,j)=>M(p,v[j]))),second=sum(Pmat[i].map((p,j)=>M(p,sq(v[j])))),variance=S(second,sq(mean));
      eq(variance,S(M(dt,gamma[i]),M(sq(dt),sq(L[i]))),"exact Euler variance:"+denominator+":"+i);
      const ce=S(mean,M(k,variance)),rate=D(S(ce,v[i]),dt),limit=S(L[i],M(k,gamma[i]));
      eq(S(rate,limit),M(k,M(dt,sq(L[i]))),"exact mean-variance rate remainder:"+denominator+":"+i);
      rows.push({dt:P(dt),state:i,mean:P(mean),variance:P(variance),CE:P(ce),rate:P(rate),limit:P(limit),remainder:P(S(rate,limit))});
    }
  }

  function expMinusHalf(terms){
    let term=one,partial=one;
    for(let n=1;n<=terms;n++){term=D(M(term,F(-1,2)),F(n));partial=A(partial,term);}
    const next=D(M(term,F(-1,2)),F(terms+1)),other=A(partial,next);
    return C(partial,other)<0?[partial,other]:[other,partial];
  }
  const expInterval=expMinusHalf(16);
  ok(C(expInterval[0],F(0))>0,"exp(-1/2) positive lower");
  ok(C(expInterval[1],F(5,8))<0,"exp(-1/2)<5/8 strictly");
  const gInterval=expInterval.map(x=>S(x,F(5,8)));
  ok(C(gInterval[1],F(0))<0,"nonzero Cole-Hopf jump residual");
  const twoState={values:[P(F(0)),P(F(1))],rate:P(F(1)),kappa:P(k),jump_generator:P(F(1)),jump_gamma:P(F(1)),mean_variance_rate:P(F(3,4)),omit_jump_variance_rate:P(F(1)),exponential_residual_interval:gInterval.map(P)};
  eq(S(F(1),M(k,F(1))),F(3,4),"two-state exact risk penalty");
  const entropicInterval=[M(F(2),S(one,expInterval[1])),M(F(2),S(one,expInterval[0]))];
  ok(C(entropicInterval[0],F(3,4))>0,"entropic and mean-variance jump rates differ");
  eq(D(M(F(-1),M(F(8),M(M(k,k),k))),F(6)),F(-1,48),"noncancelled third-order coefficient");
  const gHalf=A(D(F(1,2),F(8)),D(M(M(F(1,2),F(1,2)),F(1,2)),F(64)));
  eq(gHalf,F(33,512),"J1 fixed h gap at half");
  const independent=Array.from({length:16},(_,mask)=>({p:F(1,16),d:Array.from({length:4},(_,j)=>F((mask>>j)&1?1:-1,4))}));
  const common=[{p:F(1,2),d:Array(4).fill(F(1,4))},{p:F(1,2),d:Array(4).fill(F(-1,4))}];
  const anti=[{p:F(1,2),d:[F(1,4),F(-1,4),F(1,4),F(-1,4)]},{p:F(1,2),d:[F(-1,4),F(1,4),F(-1,4),F(1,4)]}];
  const uniform=Array(4).fill(F(1,4)),vertices=Array.from({length:4},(_,i)=>Array.from({length:4},(_,j)=>F(i===j?1:0)));
  const covariance=[];
  for(const [name,law,wantUniform]of [["independent",independent,F(1,64)],["common",common,F(1,16)],["paired_anticorrelated",anti,F(0)]]){
    eq(sum(law.map(x=>x.p)),one,"joint mark mass:"+name);
    const J=Array.from({length:4},(_,i)=>Array.from({length:4},(_,j)=>sum(law.map(x=>M(x.p,M(x.d[i],x.d[j]))))));
    for(let i=0;i<4;i++){eq(sum(law.map(x=>M(x.p,x.d[i]))),F(0),"mean-zero joint mark:"+name+":"+i);eq(J[i][i],F(1,16),"same marginal variance:"+name+":"+i);}
    const values=[];
    for(const w of [uniform,...vertices]){
      eq(sum(w),one,"feasible simultaneous shares");
      const direct=sum(law.map(x=>M(x.p,sq(sum(x.d.map((d,i)=>M(w[i],d)))))));
      const quadratic=sum(w.map((wi,i)=>sum(w.map((wj,j)=>M(M(wi,wj),J[i][j])))));
      eq(direct,quadratic,"joint variance equals full covariance quadratic:"+name);
      values.push(direct);
    }
    eq(values[0],wantUniform,"uniform joint law effect:"+name);
    for(let i=1;i<5;i++)eq(values[i],F(1,16),"same single modality law:"+name+":"+i);
    covariance.push({name,marks:law.map(x=>({probability:P(x.p),jump:x.d.map(P)})),matrix:J.map(row=>row.map(P)),uniform_gamma:P(values[0]),vertex_gamma:values.slice(1).map(P)});
  }
  return {schema:"hepta.ndu.jump-supplement.exact.v1",checks,generator:Q.map(row=>row.map(P)),values:v.map(P),generator_value:L.map(P),gamma_from_generator:gamma.map(P),gamma_from_squared_jumps:direct.map(P),euler_rows:rows,two_state_counterexample:twoState,exp_minus_half_interval:expInterval.map(P),entropic_jump_rate_interval:entropicInterval.map(P),third_order_coefficient_at_kappa_quarter:P(F(-1,48)),fixed_h_gap_at_half:P(gHalf),joint_portfolio_covariance_examples:covariance,scope:"finite-generator exact arithmetic and an exact alternating-series exponential enclosure; no H/native, original model or continuous control optimizer executed",nonclaims:["threshold/predictable resets are not automatically finite-rate Poisson jumps","no existing HCSN Call/Risk feature is identified with global NDU","pure diffusion cancellation leaves a nonlocal jump residual","original J1 fixed h is not replaced by h_dt"]};
}
