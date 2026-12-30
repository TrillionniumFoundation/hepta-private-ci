function exactSavedNumbers(){
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const r=a%b;a=b;b=r;}return a;};
const q=(n,d=1n)=>{if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
const add=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>q(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>q(a[0]*b[1],a[1]*b[0]),abs=a=>[a[0]<0n?-a[0]:a[0],a[1]],lt=(a,b)=>a[0]*b[1]<b[0]*a[1];
const lift=x=>{if(!Number.isFinite(x))throw Error("nonfinite saved number");const v=new DataView(new ArrayBuffer(8));v.setFloat64(0,x,false);const u=v.getBigUint64(0,false),e=Number((u>>52n)&2047n),f=u&((1n<<52n)-1n),m=e===0?f:(1n<<52n)+f,p=e===0?-1074:e-1075,n=(u>>63n)?-m:m;return p<0?q(n,1n<<BigInt(-p)):q(n<<BigInt(p));};
const mean=a=>div(a.reduce(add,q(0n)),q(BigInt(a.length))),sq=a=>mul(a,a),view=a=>({n_hex:(a[0]<0n?"-0x"+(-a[0]).toString(16):"0x"+a[0].toString(16)),d_hex:"0x"+a[1].toString(16),display:Number(a[0])/Number(a[1])});
return{q,add,sub,mul,div,abs,lt,lift,mean,sq,view};}

function runTimeScaling(menu, math) {
  const {q,add,sub,mul,div,abs,lt,mean,sq,view}=math;
  const rows=[],checks=[],counters={closed_form_scaled_backups:0,fixed_h_values:0,started_cases:0};
  const zero=q(0n),one=q(1n),two=q(2n),half=q(1n,2n);
  const neg=a=>sub(zero,a),eq=(a,b)=>sub(a,b)[0]===0n;
  const check=(name,ok)=>{checks.push({name,passed:!!ok});if(!ok)throw Error(name);};
  const frac=s=>{const x=s.split("/");return q(BigInt(x[0]),x.length===2?BigInt(x[1]):1n);};
  let failure=null;
  try {
    const rho=frac(menu.rho),beta=frac(menu.beta),phi=frac(menu.phi),
      drift=frac(menu.drift),timeSlope=frac(menu.time_slope),reward=frac(menu.reward);
    for (const entry of menu.pythagorean_z) for (const k of menu.k) {
      const id="affine/"+entry.z+"/"+k; counters.started_cases++;
      const dt=q(1n,4n**BigInt(k)),sqrtDt=q(1n,2n**BigInt(k)),
        z=frac(entry.z),psi=frac(entry.psi),center=add(phi,mul(dt,add(drift,timeSlope))),
        amplitude=mul(z,sqrtDt),ys=[sub(center,amplitude),add(center,amplitude)],
        mu=mean(ys),variance=mean(ys.map(y=>sq(sub(y,mu))));
      check(id+"/mean",eq(mu,center));
      check(id+"/variance",eq(variance,mul(dt,sq(z))));
      check(id+"/positive-root-identity",lt(zero,psi)&&eq(sq(psi),add(one,div(variance,dt))));
      const weights=ys.map(y=>mul(half,sub(one,div(mul(beta,sub(y,mu)),psi))));
      check(id+"/nonnegative-weights",weights.every(w=>!lt(w,zero)));
      check(id+"/unit-weight-sum",eq(add(weights[0],weights[1]),one));
      const spanBound=mul(beta,mul(two,amplitude));
      check(id+"/common-box-monotone",!lt(one,spanBound));
      const risk=mul(mul(dt,beta),sub(psi,one)),denominator=add(one,mul(rho,dt)),
        value=div(sub(add(mu,mul(dt,reward)),risk),denominator);
      counters.closed_form_scaled_backups++;
      const generator=sub(sub(add(add(timeSlope,drift),reward),mul(rho,phi)),mul(beta,sub(psi,one))),
        difference=div(sub(value,phi),dt),error=sub(difference,generator),
        predicted=neg(div(mul(mul(rho,dt),generator),denominator));
      check(id+"/exact-generator-error",eq(error,predicted));
      rows.push({id,kind:"affine-consistency",dt:view(dt),z:view(z),
        continuation:ys.map(view),mu:view(mu),variance:view(variance),
        positive_psi:view(psi),weights:weights.map(view),beta_span:view(spanBound),
        backup_value:view(value),limiting_generator:view(generator),
        discrete_generator:view(difference),signed_error:view(error),
        exact_error_formula:view(predicted)});
    }
    for (const k of menu.k) {
      const id="policy-reversal/"+k; counters.started_cases++;
      const dt=q(1n,4n**BigInt(k)),sqrtDt=q(1n,2n**BigInt(k)),
        b=frac(menu.policy_b),sigma=frac(menu.policy_sigma),
        center=mul(b,dt),amplitude=mul(sigma,sqrtDt),
        ys=[sub(center,amplitude),add(center,amplitude)],mu=mean(ys),
        variance=mean(ys.map(y=>sq(sub(y,mu)))),psi=q(5n,3n),
        scaledRhs=sub(mu,mul(mul(dt,beta),sub(psi,one))),
        scaledValue=div(scaledRhs,add(one,mul(rho,dt)));
      counters.closed_form_scaled_backups++;
      check(id+"/mean",eq(mu,center));
      check(id+"/variance",eq(variance,mul(sq(sigma),dt)));
      check(id+"/scaled-B-positive",lt(zero,scaledRhs)&&eq(scaledRhs,div(dt,q(24n))));
      const quotient=div(b,beta),squaredThreshold=sq(add(one,mul(quotient,dt))),
        fixedRiskRadicand=add(one,variance),margin=sub(fixedRiskRadicand,squaredThreshold);
      check(id+"/fixed-D-negative-by-positive-squaring",lt(zero,margin));
      check(id+"/finite-threshold",lt(dt,q(40n,81n)));
      const spanBound=mul(beta,mul(two,amplitude));
      check(id+"/joint-box-monotone",!lt(one,spanBound)&&!lt(zero,ys[0])&&!lt(ys[1],zero));
      rows.push({id,kind:"policy-reversal",dt:view(dt),continuation_B:ys.map(view),
        action_A_rhs:view(zero),scaled_risk_rhs_B:view(scaledRhs),
        scaled_risk_value_B:view(scaledValue),fixed_D_radicand:view(fixedRiskRadicand),
        fixed_D_positive_comparison_squared:view(squaredThreshold),positive_squared_margin:view(margin),
        beta_span:view(spanBound),scaled_risk_unique_choice:"B",fixed_D_unique_choice:"A",
        fixed_D_risk_root_numerically_evaluated:false});
    }
    let previousMagnitude=null;
    for (const k of menu.k) {
      const id="unscaled-h/"+k; counters.started_cases++;
      const dt=q(1n,4n**BigInt(k)),r=q(1n,2n),
        fixedValue=div(one,add(one,r)),scaledValue=div(one,add(one,mul(r,dt))),
        fixedGenerator=div(sub(fixedValue,one),dt),
        scaledGenerator=div(sub(scaledValue,one),dt);
      counters.closed_form_scaled_backups++;counters.fixed_h_values++;
      check(id+"/fixed-value",eq(fixedValue,q(2n,3n)));
      check(id+"/fixed-divergence-formula",eq(fixedGenerator,neg(div(one,mul(q(3n),dt)))));
      check(id+"/scaled-finite-generator",eq(scaledGenerator,neg(div(r,add(one,mul(r,dt))))));
      const magnitude=abs(fixedGenerator);
      check(id+"/increasing-fixed-magnitude",previousMagnitude===null||lt(previousMagnitude,magnitude));
      previousMagnitude=magnitude;
      rows.push({id,kind:"unscaled-h",dt:view(dt),fixed_h_value:view(fixedValue),
        scaled_h_value:view(scaledValue),fixed_h_generator:view(fixedGenerator),
        scaled_h_generator:view(scaledGenerator),scaled_limit:view(neg(r))});
    }
    check("complete-36-case-menu",rows.length===36&&counters.started_cases===36);
    check("complete-closed-form-counts",counters.closed_form_scaled_backups===36&&counters.fixed_h_values===6);
  } catch (error) {failure={type:error.name,message:error.message};}
  return {schema:"hepta.ndu.time_scaling.exact_actual.v1",status:failure?"FAILED_WITH_PREFIX":"PASSED_EXACT_FIXED_MENU",
    scope:"pure rational finite-kernel mathematics, no trained model, no asymptotic convergence qualification",
    failure,counters,checks,rows,new_model_calls:0,new_native_calls:0,new_numerical_root_calls:0,
    new_backward_calls:0,new_training_updates:0,retries:0};
}
