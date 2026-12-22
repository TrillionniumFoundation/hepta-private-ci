function fixedLawArithmetic() {
  const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
  const q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
  const add=(x,y)=>q(x[0]*y[1]+y[0]*x[1],x[1]*y[1]);
  const mul=(x,y)=>q(x[0]*y[0],x[1]*y[1]);
  const div=(x,y)=>q(x[0]*y[1],x[1]*y[0]);
  const rows=[];const check=(name,x,y)=>{if(x[0]!==y[0]||x[1]!==y[1])throw Error(name);rows.push({name,exact:x.map(String),pass:true});};
  const a=q(9,8),b=q(1,64),alpha=q(1,4),L=div(q(1),a);
  check("inverse_slope_upper",L,q(8,9));
  check("twice_alpha",mul(q(2),alpha),q(1,2));
  check("cubic_second_derivative_upper",mul(mul(q(6),b),L),q(1,12));
  const K=mul(L,add(q(1,2),mul(q(1,12),mul(L,L))));
  check("local_curvature_upper",K,q(1100,2187));
  const Ktree=mul(add(q(1),L),K);
  check("two_level_curvature_upper",Ktree,q(18700,19683));
  check("Taylor_half_curvature",div(Ktree,q(2)),q(9350,19683));
  check("local_law_TV_conservative_coefficient",div(add(q(1),mul(q(3),alpha)),a),q(14,9));
  check("two_nearest_Q32_rounding_budgets",mul(q(2),q(1,1n<<33n)),q(1,1n<<32n));
  return {schema:"hepta.ndu.fixed-law-peer-rational-checks.v1",checks:rows,count:rows.length,
    meaning:"Exact rational constants only; inequalities and applicability are proved in the accompanying analysis.",
    model_runs:0,Python_Rust_H_calls:0,formal_proof_assistant_used:false};
}
