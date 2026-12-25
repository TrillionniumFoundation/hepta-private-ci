"use strict";

function runStochasticEndpointChecks(){
  let quadratureEvaluations=0;
  const results=[];
  const near=(name,a,b,atol=2e-10,rtol=2e-10)=>{
    const error=Math.abs(a-b),limit=atol+rtol*Math.max(Math.abs(a),Math.abs(b));
    results.push({name,actual:a,expected:b,error,limit,passed:Number.isFinite(a)&&Number.isFinite(b)&&error<=limit});
  };
  function integrate(f,a,b,tol=2e-12){
    const value=x=>{quadratureEvaluations++; const z=f(x);if(!Number.isFinite(z))throw Error("nonfinite integrand");return z;};
    const fa=value(a),fb=value(b),m=(a+b)/2,fm=value(m);
    const whole=(b-a)*(fa+4*fm+fb)/6;
    function split(lo,hi,flo,fmid,fhi,old,budget,depth){
      const mid=(lo+hi)/2,lm=(lo+mid)/2,rm=(mid+hi)/2;
      const flm=value(lm),frm=value(rm);
      const left=(mid-lo)*(flo+4*flm+fmid)/6,right=(hi-mid)*(fmid+4*frm+fhi)/6;
      const delta=left+right-old;
      const roundingAllowance=64*Number.EPSILON*(Math.abs(left)+Math.abs(right)+Math.abs(old));
      if(Math.abs(delta)<=15*budget+roundingAllowance)return left+right+delta/15;
      if(depth===0)throw Error("quadrature unresolved");
      return split(lo,mid,flo,flm,fmid,left,budget/2,depth-1)+split(mid,hi,fmid,frm,fhi,right,budget/2,depth-1);
    }
    return split(a,b,fa,fm,fb,whole,tol,30);
  }
  const log2=Math.log(2);
  const softEnergy=0.5*integrate(t=>1/(2-t)-0.25,0,1);
  near("scalar_soft_energy_from_moments_integral",softEnergy,0.5*log2-0.125);
  near("scalar_soft_terminal_penalty_from_mean_variance",(0.5+0.25)/2,3/8);
  near("scalar_soft_total",softEnergy+3/8,1/4+0.5*log2);
  const gaussianEnergy=0.5*integrate(t=>0.25+3/(4-3*t),0,1);
  near("specified_gaussian_energy_from_affine_drift",gaussianEnergy,1/8+log2);
  near("specified_gaussian_energy_from_density_ratio",0.5*(1+0.25-1+Math.log(4)),1/8+log2);
  near("mean_only_energy",0.5*integrate(()=>1,0,1),0.5);
  for(const end of [0.5,0.9,0.99]){
    const bridge=0.5*integrate(t=>1+t/(1-t),0,end);
    near("bridge_truncated_"+end,bridge,0.5*Math.log(1/(1-end)));
    const degenerate=0.5*integrate(t=>(1+t)/(1-t)**2,0,end);
    near("degenerate_normalized_truncated_"+end,degenerate,1/(1-end)-1+0.5*Math.log(1-end),1e-9,1e-10);
  }
  near("degenerate_physical_energy",0.5*integrate(t=>1+t,0,1),0.75);
  near("anticipated_formal_energy",0.5*(1+1),1);
  const generalCases=[
    {d:1,T:1,sigma:1,eta:1,dist2:1},
    {d:3,T:2.4,sigma:1.7,eta:0.3,dist2:5.25},
    {d:4,T:0.7,sigma:0.25,eta:2,dist2:0},
    {d:2,T:1.2,sigma:2,eta:1e-4,dist2:8}
  ];
  for(let i=0;i<generalCases.length;i++){
    const {d,T,sigma,eta,dist2}=generalCases[i],c=sigma*sigma*T,q0=eta+c;
    const energy=0.5*integrate(u=>{
      const qt=q0*Math.exp(-u);
      const t=-Math.expm1(-u)*q0/(sigma*sigma);
      const squaredMeanError=dist2*qt*qt/(q0*q0);
      const coordinateVariance=sigma*sigma*t*qt/q0;
      const expectedSquaredControl=sigma*sigma*(squaredMeanError+d*coordinateVariance)/(qt*qt);
      return expectedSquaredControl*qt/(sigma*sigma);
    },0,Math.log1p(c/eta),2e-11);
    const closed=c*dist2/(2*q0*q0)+d/2*(Math.log1p(c/eta)-c/q0);
    near("general_soft_energy_"+i,energy,closed,3e-9,1e-10);
    const penalty=eta*dist2/(2*q0*q0)+d*c/(2*q0);
    const total=dist2/(2*q0)+d/2*Math.log1p(c/eta);
    near("general_soft_cost_split_"+i,energy+penalty,total,3e-9,1e-10);
  }
  const q24=2**-24,bandCostLower=24*Math.log(2)+0.5*Math.log(2*Math.PI),bandExactWidth=2**-51;
  const passed=results.every(x=>x.passed);
  return {
    schema:"hepta.stochastic-endpoint.analytic-self-check.v1",
    status:passed?"passed":"failed",
    check_kind:"author self-consistency checks; not independent peer review",
    runtime:"functions.exec JavaScript V8 isolate; no local executor, Python, model, HIA or remote job",
    numerical_method:"adaptive Simpson quadrature of independently stated SDE moment expressions versus analytic energy/density formulas; local binary64 roundoff allowance, not a validated integral enclosure",
    prior_attempts:[{source_git_blob:"d7d012a0e01adf492b6e86b28358f8e9e73f4f8f",status:"unresolved",reason:"recursion budget below binary64 roundoff in truncated degenerate-noise integral"},{source_git_blob:"e5bc84a566a4dae0a4436493e05814f128c11b46",status:"unresolved",reason:"near-terminal subtraction caused quadrature noise for eta=1e-4"}],
    numerical_corrections:"local 64*epsilon Simpson rounding allowance; general soft integral uses u=log(q0/q(t)), dt=q(t)/sigma^2 du with expm1 for t; all original cases and final comparison thresholds retained",
    count:results.length,passed:results.filter(x=>x.passed).length,quadrature_evaluations:quadratureEvaluations,
    q24_tolerance_band:{width:q24,negative_log_probability_lower:bandCostLower,proven_exact_interval_width:"2^-51",interval_width_numeric:bandExactWidth,comment:"analytic bounds; binary64 may not resolve this tiny interval; this is a declared continuous tolerance event, not a native rounding claim"},
    cases:results,
    stochastic_simulations:0,model_forwards:0,hardware_training_runs:0
  };
}

if (typeof module !== "undefined" && module.exports) module.exports = { runStochasticEndpointChecks };
if (typeof require !== "undefined" && require.main === module) {
  const result = runStochasticEndpointChecks();
  console.log(JSON.stringify(result, null, 2));
  if (result.status !== "passed") process.exitCode = 1;
}
