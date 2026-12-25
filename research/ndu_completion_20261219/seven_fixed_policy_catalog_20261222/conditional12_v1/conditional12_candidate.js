"use strict";
// Independent fixed12 proposal. Floating diagnostics never certify feasibility or optimality.
const CONDITIONAL12_PROPOSAL_LIMITS=Object.freeze({
  iterations:256,pivots:256,linear_solves:768,float_ops:64000000,
  row_evaluations:1100000,matrix_cells:327680,work_ms:20000
});
function proposeConditional12Basis(p,report={},reduced={},absoluteDeadline=null){
  const start=Date.now(),limits={...CONDITIONAL12_PROPOSAL_LIMITS};
  Object.assign(report,{limits,counts:{iterations:0,pivots:0,linear_solves:0,float_ops:0,
    row_evaluations:0,matrix_cells:0},started_ms:start,first_error:null,trace:[],
    validation_work:null,validation_complete:false,completed:false,exact_optimality_claim:false});
  let v=null;
  function fail(code,details=null){if(report.first_error===null)report.first_error={code,details};
    const e=Error(code);e.code=code;e.proposal=report;throw e;}
  function need(ok,code,details=null){if(!ok)fail(code,details);}
  function tick(k,n=1){
    need(Object.hasOwn(report.counts,k)&&Number.isSafeInteger(n)&&n>=0,"proposal_counter");
    report.counts[k]+=n;
    need(report.counts[k]<=limits[k],"proposal_"+k+"_cap",{attempted:report.counts[k],limit:limits[k]});
    if(v&&k==="float_ops"&&report.counts[k]%4096<n)v.checkpoint();
  }
  try{
    for(const[k,x]of Object.entries(reduced)){
      need(Object.hasOwn(limits,k)&&Number.isSafeInteger(x)&&x>=0&&x<=limits[k],"proposal_reduced_cap");
      limits[k]=x;
    }
    if(absoluteDeadline===null)absoluteDeadline=start+limits.work_ms;
    need(Number.isSafeInteger(absoluteDeadline)&&absoluteDeadline<=start+limits.work_ms,"proposal_deadline_parameter");
    report.deadline_ms=absoluteDeadline;
    v=makeConditional12Work({},absoluteDeadline);report.validation_work=v.state;
    checkConditional12Problem(p,v);report.validation_complete=true;
    const n=12,hard=4*p.contexts,tolerance=1e-11,pivotTolerance=1e-12;
    function f(x){need(Number.isFinite(x),"nonfinite_float_proposal");return x;}
    const add=(a,b)=>{tick("float_ops");return f(a+b);};
    const sub=(a,b)=>{tick("float_ops");return f(a-b);};
    const mul=(a,b)=>{tick("float_ops");return f(a*b);};
    const div=(a,b)=>{tick("float_ops");need(b!==0,"float_zero_divisor");return f(a/b);};
    function scalar(x,maxBits){
      v.tick("integer_ops",2);const shift=Math.max(0,maxBits-52),a=x<0n?-x:x;
      tick("float_ops",2);const z=div(Number(a>>BigInt(shift)),2**(maxBits-shift));
      if(x<0n){tick("float_ops");return f(-z);}return z;
    }
    tick("matrix_cells",13*p.A.length+12);
    const A=[],b=[];
    for(let i=0;i<p.A.length;i++){
      const bits=Math.max(...p.A[i].map(v.bits),v.bits(p.b[i]));
      A.push(p.A[i].map(x=>scalar(x,bits)));b.push(scalar(p.b[i],bits));
    }
    const exactD=Array.from({length:n},(_,j)=>v.sub(p.C[Math.floor(j/6)][j%6+1],p.C[Math.floor(j/6)][0]));
    const cbits=Math.max(...exactD.map(v.bits)),c=exactD.map(x=>scalar(x,cbits));
    const dot=(a,b)=>{let z=0;for(let j=0;j<n;j++)z=add(z,mul(a[j],b[j]));return z;};
    function solve(M,rhs){
      tick("linear_solves");tick("matrix_cells",156);
      const T=M.map((r,i)=>[...r,rhs[i]]);
      for(let k=0;k<n;k++){
        let pivot=k;
        for(let i=k+1;i<n;i++){tick("float_ops",2);if(Math.abs(T[i][k])>Math.abs(T[pivot][k]))pivot=i;}
        tick("float_ops");if(Math.abs(T[pivot][k])<=pivotTolerance)return null;
        if(pivot!==k)[T[pivot],T[k]]=[T[k],T[pivot]];
        const scale=T[k][k];for(let j=k;j<=n;j++)T[k][j]=div(T[k][j],scale);
        for(let i=0;i<n;i++)if(i!==k){
          const z=T[i][k];for(let j=k;j<=n;j++)T[i][j]=sub(T[i][j],mul(z,T[k][j]));
        }
      }
      return T.map(row=>row[n]);
    }
    let basis=Array.from({length:n},(_,j)=>hard+j),lastY=Array(n).fill(0),status="iteration_limit";
    const seen=new Set();
    for(let iteration=0;iteration<limits.iterations;iteration++){
      tick("iterations");v.checkpoint();
      const key=basis.slice().sort((a,b)=>a-b).join(",");
      if(seen.has(key)){status="cycle_detected";break;}seen.add(key);
      tick("matrix_cells",512);
      const row={iteration,basis:basis.slice(),phase:"basis_solve",point:null,multipliers:null,
        leaving_row:null,entering_row:null,step:null};report.trace.push(row);
      const B=basis.map(i=>A[i]),y=solve(B,basis.map(i=>b[i]));
      tick("float_ops",12);
      const lambda=solve(Array.from({length:n},(_,j)=>B.map(r=>r[j])),c.map(x=>f(-x)));
      if(y===null||lambda===null){status="numerical_singularity";row.phase=status;break;}
      lastY=y;row.point=y.slice();row.multipliers=lambda.slice();
      let violating=false;
      for(let i=0;i<A.length;i++){
        tick("row_evaluations");tick("float_ops");
        if(sub(dot(A[i],y),b[i])>tolerance)violating=true;
      }
      if(violating){status="floating_infeasible";row.phase=status;break;}
      let leave=-1;
      for(let j=0;j<n;j++){
        tick("float_ops");
        if(lambda[j]<-tolerance&&(leave<0||basis[j]<basis[leave]))leave=j;
      }
      if(leave<0){status="floating_stationary";row.phase=status;break;}
      const direction=solve(B,Array.from({length:n},(_,j)=>j===leave?-1:0));
      if(direction===null){status="direction_singular";row.phase=status;break;}
      let enter=-1,step=null;
      for(let i=0;i<A.length;i++)if(!basis.includes(i)){
        tick("row_evaluations");const denominator=dot(A[i],direction);tick("float_ops");
        if(denominator>tolerance){
          const raw=div(sub(b[i],dot(A[i],y)),denominator),t=Math.max(0,raw);
          tick("float_ops",3);
          if(step===null||t<step-tolerance||(Math.abs(t-step)<=tolerance&&i<enter)){step=t;enter=i;}
        }
      }
      if(enter<0){status="no_numerical_blocker";row.phase=status;break;}
      row.leaving_row=basis[leave];row.entering_row=enter;row.step=step;row.phase="pivot_proposed";
      tick("pivots");basis=basis.slice();basis[leave]=enter;
    }
    report.status=status;report.basis=basis;report.last_point=lastY;
    report.iterations=report.trace.length;v.checkpoint();report.completed=true;
    return report;
  }catch(e){
    if(report.validation_work===null&&e&&e.work)report.validation_work=e.work;
    if(report.first_error===null)report.first_error={code:e&&e.code||"proposal_exception",message:String(e&&e.message||e)};
    if(e&&typeof e==="object")e.proposal=report;
    throw e;
  }
}
function solveConditional12SavedProblem(p,proposalReduced={},sharedDeadline=null){
  const start=Date.now(),deadline=sharedDeadline===null?start+20000:sharedDeadline;
  const out={schema:"hepta.visibility-conditional12.solve.v1",status:"incomplete",phase:"proposal",
    started_ms:start,deadline_ms:deadline,proposal:{},certificate:null,verified:null,exact_work:null,
    first_error:null,basis_searches:1,exact_certificate_attempts:0,
    scope:"one bounded floating proposal, one exact reconstruction; frozen finite matrix only",
    data_binding_verified:false,physical_dispatcher:null,new_model:0,new_AD:0};
  try{
    if(!Number.isSafeInteger(deadline)||deadline>start+20000)throw Error("solve_deadline_parameter");
    proposeConditional12Basis(p,out.proposal,proposalReduced,deadline);
    out.phase="exact";out.exact_certificate_attempts=1;
    const w=makeConditional12Work({},deadline);out.exact_work=w.state;
    const exact=checkSuppliedConditional12Basis(p,out.proposal.basis,w);
    out.certificate=exact.certificate;out.verified=exact.verified;
    out.status=exact.verified.optimality;out.phase="completed";
  }catch(e){
    if(out.exact_work===null&&out.phase==="exact"&&e&&e.work)out.exact_work=e.work;
    out.first_error={phase:out.phase,code:e&&e.code||"solve_exception",message:String(e&&e.message||e)};
  }
  out.elapsed_ms=Date.now()-start;return out;
}
