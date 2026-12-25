"use strict";
// Bounded floating active-set proposal only. Every result requires exact reconstruction.
function proposeSevenBasis(p,w) {
  checkSevenProblem(p,w);
  const hard=4*p.contexts,tolerance=1e-11,pivotTolerance=1e-12;
  function f(v){w.need(Number.isFinite(v),"nonfinite_float_proposal");return v;}
  const add=(a,b)=>{w.tick("float_ops");return f(a+b);};
  const sub=(a,b)=>{w.tick("float_ops");return f(a-b);};
  const mul=(a,b)=>{w.tick("float_ops");return f(a*b);};
  const div=(a,b)=>{w.tick("float_ops");w.need(b!==0,"float_zero_divisor");return f(a/b);};
  function scalar(v,maxBits){
    w.tick("integer_ops",2);const shift=Math.max(0,maxBits-52),a=v<0n?-v:v;
    const z=Number(a>>BigInt(shift))/2**(maxBits-shift);return v<0n?-z:z;
  }
  const A=[],b=[];
  for(let i=0;i<p.A.length;i++){const bits=Math.max(...p.A[i].map(w.bits),w.bits(p.b[i]));A.push(p.A[i].map(v=>scalar(v,bits)));b.push(scalar(p.b[i],bits));}
  const exactD=p.C.slice(1).map(v=>w.sub(v,p.C[0])),cbits=Math.max(...exactD.map(w.bits)),c=exactD.map(v=>scalar(v,cbits));
  const dot=(a,b)=>{let z=0;for(let j=0;j<6;j++)z=add(z,mul(a[j],b[j]));return z;};
  function solve(M,rhs){
    const T=M.map((r,i)=>[...r,rhs[i]]);
    for(let k=0;k<6;k++){
      let pivot=k;for(let i=k+1;i<6;i++){w.tick("float_ops",2);if(Math.abs(T[i][k])>Math.abs(T[pivot][k]))pivot=i;}
      w.tick("float_ops");if(Math.abs(T[pivot][k])<=pivotTolerance)return null;
      if(pivot!==k)[T[pivot],T[k]]=[T[k],T[pivot]];
      const v=T[k][k];for(let j=k;j<=6;j++)T[k][j]=div(T[k][j],v);
      for(let i=0;i<6;i++)if(i!==k){const z=T[i][k];for(let j=k;j<=6;j++)T[i][j]=sub(T[i][j],mul(z,T[k][j]));}
    }
    return T.map(r=>r[6]);
  }
  let basis=Array.from({length:6},(_,j)=>hard+j),lastY=Array(6).fill(0),status="iteration_limit";
  const seen=new Set(),trace=[];w.state.proposal_trace=trace;
  for(let iteration=0;iteration<256;iteration++){
    const key=basis.slice().sort((a,b)=>a-b).join(",");
    if(seen.has(key)){status="cycle_detected";break;}seen.add(key);
    const record={iteration,basis:basis.slice(),phase:"basis_solve",point:null,multipliers:null,leaving_row:null,entering_row:null,step:null};trace.push(record);
    const B=basis.map(i=>A[i]),y=solve(B,basis.map(i=>b[i]));
    const lambda=solve(Array.from({length:6},(_,j)=>B.map(r=>r[j])),c.map(v=>-v));
    if(y===null||lambda===null){status="numerical_singularity";record.phase=status;break;}
    lastY=y;record.point=y.slice();record.multipliers=lambda.slice();
    let violating=false;
    for(let i=0;i<A.length;i++){w.tick("float_ops");if(sub(dot(A[i],y),b[i])>tolerance)violating=true;}
    if(violating){status="floating_infeasible";record.phase=status;break;}
    let leave=-1;
    for(let j=0;j<6;j++){w.tick("float_ops");if(lambda[j]<-tolerance&&(leave<0||basis[j]<basis[leave]))leave=j;}
    if(leave<0){status="floating_stationary";record.phase=status;break;}
    const direction=solve(B,Array.from({length:6},(_,j)=>j===leave?-1:0));
    if(direction===null){status="direction_singular";record.phase=status;break;}
    let enter=-1,step=null;
    for(let i=0;i<A.length;i++)if(!basis.includes(i)){
      const denominator=dot(A[i],direction);w.tick("float_ops");
      if(denominator>tolerance){
        const raw=div(sub(b[i],dot(A[i],y)),denominator),t=Math.max(0,raw);
        w.tick("float_ops",3);
        if(step===null||t<step-tolerance||(Math.abs(t-step)<=tolerance&&i<enter)){step=t;enter=i;}
      }
    }
    if(enter<0){status="no_numerical_blocker";record.phase=status;break;}
    record.leaving_row=basis[leave];record.entering_row=enter;record.step=step;record.phase="pivot_proposed";
    w.tick("pivots");basis=basis.slice();basis[leave]=enter;
  }
  return {status,basis,last_point:lastY,iterations:trace.length,exact_optimality_claim:false,trace};
}
function solveSevenSavedProblem(p,w) {
  const proposal=proposeSevenBasis(p,w);
  const certificate=recoverSevenBasis(p,proposal.basis,w);
  const verified=verifySevenCertificate(p,certificate,w);
  return {proposal,certificate:{basis:certificate.basis,D:String(certificate.D),N:certificate.N.map(String),M:certificate.M.map(String)},verified,
    scope:"fixed saved-table finite catalog only; no physical dispatcher or parameter interpolation",
    work:w.state};
}
