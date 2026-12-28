function verifyEvaluationCostAlgebra(){
 const abs=x=>x<0n?-x:x;
 const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;};
 function r(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];}
 const add=(a,b)=>r(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>add(a,[-b[0],b[1]]);
 const mul=(a,b)=>r(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>r(a[0]*b[1],a[1]*b[0]);
 const cmp=(a,b)=>{const n=a[0]*b[1]-b[0]*a[1];return n<0n?-1:n>0n?1:0;};
 const eq=(a,b)=>cmp(a,b)===0;
 const F=(E,y)=>div(mul(mul(r(4),E),y),sub(r(4),mul(sub(E,r(1)),y)));
 const checks=[];const check=(name,passed)=>checks.push({name,passed:!!passed});
 const low=r(17,16),high=r(16,15),A0=r(-19,18),A1=r(-37,18);
 const B0=[F(high,r(-1)),F(low,r(-1))],B1=[F(high,r(-2)),F(low,r(-2))];
 check("lower exponential bracket exceeds 37/35",cmp(low,r(37,35))>0);
 check("upper exponential bracket is below 57/53",cmp(high,r(57,53))<0);
 check("C0 lower endpoint",eq(B0[0],r(-64,61)));
 check("C0 upper endpoint",eq(B0[1],r(-68,65)));
 check("C1 lower endpoint",eq(B1[0],r(-64,31)));
 check("C1 upper endpoint",eq(B1[1],r(-68,33)));
 const margin0=sub(B0[0],A0),margin1=sub(A1,B1[1]);
 check("C0 strict delayed margin",eq(margin0,r(7,1098))&&cmp(margin0,r(0))>0);
 check("C1 strict immediate margin",eq(margin1,r(1,198))&&cmp(margin1,r(0))>0);
 check("post-selection translation retains the wrong ordering",cmp(sub(B0[0],r(1)),A1)>0);
 check("fee placement is not cash invariant",cmp(sub(B0[0],r(1)),B1[1])>0);
 check("minimum coefficient",eq(div(sub(sub(r(4),r(1)),r(1)),r(256)),r(1,128)));
 check("maximum coefficient",eq(div(sub(sub(r(4),r(-1)),r(-1)),r(256)),r(3,128)));
 check("maximum time derivative bound",eq(mul(r(4),r(3,128)),r(3,32)));
 const display=q=>q.map(String);
 return {schema:"hepta.evaluation-cost-exact-algebra.v1",passed:checks.every(c=>c.passed),checks:checks.length,results:checks,exponential_bracket:{lower:display(low),upper:display(high),basis:"Analytic positive-series inequalities, not a numerical exponential call"},C0:{delayed: B0.map(display),immediate:display(A0),margin_lower:display(margin0)},C1:{delayed:B1.map(display),immediate:display(A1),margin_lower:display(margin1)},native_runs:0,model_runs:0,old_experiment_reexecutions:0,scope:"Exact arithmetic check of the analytic ledger counterexample and coefficient constants."};
}
return verifyEvaluationCostAlgebra();
