function quantizeAtPointUp52(lpInput,lpSolution){
  "use strict";const Q=1n<<52n,need=(b,k)=>{if(!b)throw Error(k);},work={rational_operations:0,gcd_steps:0,row_checks:0};
  const caps={rational_operations:1000,gcd_steps:100000,row_checks:16};
  function hit(k){need(work[k]<caps[k],"cap:"+k);work[k]++;}
  function R(n,d=1n){hit("rational_operations");need(d>0n&&(n<0n?-n:n).toString(2).length<=8192&&d.toString(2).length<=8192,"rational_domain");let a=n<0n?-n:n,b=d;while(b){hit("gcd_steps");[a,b]=[b,a%b];}return [n/a,d/a];}
  const read=o=>R(BigInt(o.n),BigInt(o.d)),add=(a,b)=>R(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>R(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>R(a[0]*b[0],a[1]*b[1]),json=r=>({n:String(r[0]),d:String(r[1])});
  need(lpSolution.passed===true&&lpSolution.bound.same_bound_LP_point===true,"fixed_exact_solution");
  const t=read(lpSolution.solutions[1].point[1]),k=(t[0]*Q+t[1]-1n)/t[1];
  need(k>0n&&k<Q&&(k-1n)*t[1]<t[0]*Q&&t[0]*Q<=k*t[1],"ceil_q52_exact");
  const tq=R(k,Q),err=sub(tq,t),point=[R(Q-k,Q),tq,R(1n),R(0n)];
  need(err[0]>=0n&&err[0]*Q<err[1],"one_grid_error");
  function dot(coeff,scale){return point.reduce((s,x,j)=>add(s,mul(x,R(BigInt(coeff[j]),BigInt(scale)))),R(0n));}
  const bound={lo:json(dot(lpInput.lower.goal.a,lpInput.lower.goal.scale)),hi:json(dot(lpInput.upper.goal.a,lpInput.upper.goal.scale))};
  const rows=lpInput.upper.rows.map(row=>{hit("row_checks");const lhs=dot(row.a,row.scale),rhs=R(BigInt(row.b),BigInt(row.scale)),slack=sub(rhs,lhs);
    need(slack[0]>=0n,"quantized_upper_row:"+row.name);return {name:row.name,slack:json(slack)};});
  const slopeL=sub(R(BigInt(lpInput.lower.goal.a[1]),BigInt(lpInput.lower.goal.scale)),R(BigInt(lpInput.upper.goal.a[0]),BigInt(lpInput.upper.goal.scale)));
  const slopeU=sub(R(BigInt(lpInput.upper.goal.a[1]),BigInt(lpInput.upper.goal.scale)),R(BigInt(lpInput.lower.goal.a[0]),BigInt(lpInput.lower.goal.scale)));
  need(slopeL[0]>0n,"positive_uniform_slope");
  return {schema:"hepta.saved-at-token-halves.q52-point.v1",validated:true,
    t_exact:json(t),t_q52:json(tq),grid:String(Q),continue_I_count:String(k),Emit_count:String(Q-k),rounding:"ceil(t*Q)/Q",
    rounding_error:json(err),point:point.map(json),bound,upper_row_checks:rows,
    exact_optimum_bound:lpSolution.bound,
    objective_loss_to_exact_optimum:{lo:json(mul(err,slopeL)),hi:json(mul(err,slopeU))},
    direct_global_value_gap_upper:json(sub(read(bound.hi),read(lpSolution.bound.lo))),
    root_coin_required_by_terminal_law:false,existing_at_ticket_reuse_requires_conditional_uniformity:true,
    profile:"counterfactual_fixed_linear_MAC",physical_selector_cost:null,work,caps,new_exp:0,new_model:0,new_log:0};
}
