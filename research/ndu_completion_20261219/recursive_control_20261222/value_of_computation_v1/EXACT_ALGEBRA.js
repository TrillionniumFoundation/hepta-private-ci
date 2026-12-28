function verifyComputationThreshold(){
 const abs=x=>x<0n?-x:x;const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;};
 function r(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];}
 const add=(a,b)=>r(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>add(a,[-b[0],b[1]]),mul=(a,b)=>r(a[0]*b[0],a[1]*b[1]),div=(a,b)=>r(a[0]*b[1],a[1]*b[0]);
 const cmp=(a,b)=>{const z=a[0]*b[1]-b[0]*a[1];return z<0n?-1:z>0n?1:0;},eq=(a,b)=>cmp(a,b)===0;
 const threshold=(E,C)=>add(sub(r(-1,2),C),div(mul(r(4),add(r(1),C)),add(r(4),mul(sub(E,r(1)),sub(r(3),C)))));
 const lo=r(17,16),hi=r(16,15),fee=r(89,200),Q=1n<<32n,raw=89n*Q/200n,feeQ=r(raw,Q);
 const checks=[];const check=(name,passed)=>checks.push({name,passed:!!passed});
 const t0=[threshold(hi,r(0)),threshold(lo,r(0))],t1=[threshold(hi,r(1)),threshold(lo,r(1))];
 check("C0 threshold lower",eq(t0[0],r(19,42)));check("C0 threshold upper",eq(t0[1],r(61,134)));
 check("C1 threshold lower",eq(t1[0],r(27,62)));check("C1 threshold upper",eq(t1[1],r(29,66)));
 check("C0 fee gap",eq(sub(t0[0],fee),r(31,4200)));
 check("C1 fee gap",eq(sub(fee,t1[1]),r(37,6600)));
 const factor=r(225,256),g0=mul(factor,r(31,4200)),g1=mul(factor,r(37,6600));
 check("C0 value margin",eq(g0,r(93,14336)));check("C1 value margin",eq(g1,r(111,22528)));
 check("Q32 fee is floor",cmp(feeQ,fee)<=0&&cmp(sub(fee,feeQ),r(1,Q))<0);
 check("Q32 C1 margin remains positive",cmp(sub(r(37,6600),r(1,Q)),r(0))>0);
 check("prior action means",eq(div(add(r(-1,2),r(-3,2)),r(2)),r(-1))&&eq(div(add(r(-13,8),r(-1,2)),r(2)),r(-17,16)));
 for(const C of [r(0),r(1)])for(const y of [r(-1,2),r(-3,2),r(-13,8),r(-1,2)]){const final=sub(sub(y,C),fee);check("complete terminal domain "+[C.map(String),y.map(String)].join(":"),cmp(final,r(-4))>=0&&cmp(final,r(0))<=0);}
 return{schema:"hepta.value-of-computation-exact-algebra.v1",passed:checks.every(x=>x.passed),checks:checks.length,results:checks,fee_q32_raw:String(raw),fee_reference:["89","200"],native_executions:0,model_executions:0,old_experiment_reexecutions:0,scope:"Exact rational checks for the analytic two-world service contract."};
}
return verifyComputationThreshold();
