function runNduTimeScaleExperiment(protocolText,pinText){
 "use strict";
 const cfg=JSON.parse(protocolText),checks=[];
 const need=(v,n)=>{if(!v)throw Error(n);checks.push(n);};
 const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const r=a%b;a=b;b=r;}return a;};
 function R(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const q=gcd(n,d);return[n/q,d/q];}
 const read=p=>R(p[0],p[1]),pair=r=>r.map(String),zero=R(0),one=R(1);
 const add=(a,b)=>R(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b));
 const mul=(a,b)=>R(a[0]*b[0],a[1]*b[1]),div=(a,b)=>R(a[0]*b[1],a[1]*b[0]),sq=a=>mul(a,a);
 const cmp=(a,b)=>{const x=a[0]*b[1]-b[0]*a[1];return x<0n?-1:x>0n?1:0;};
 const sum=a=>a.reduce(add,zero),pow=(r,n)=>R(r[0]**BigInt(n),r[1]**BigInt(n));
 const display=r=>Number(r[0]*1000000000000000000n/r[1])/1e18;
 const alpha=read(cfg.alpha),beta=read(cfg.beta),kappa=read(cfg.kappa),g=read(cfg.terminal_value),T=read(cfg.horizon);
 need(cmp(alpha,R(1,8))===0&&cmp(beta,R(1,64))===0&&cmp(kappa,R(1,4))===0&&cmp(g,R(3,4))===0&&cmp(T,one)===0,"frozen model and terminal data");
 need(cfg.inverse_bits===96&&cfg.exp_positive_taylor_degree===40&&JSON.stringify(cfg.steps)==="[1,2,4,8,16,32,64,128,256,512,1024]","fixed finite refinement protocol");
 const exponent=mul(mul(R(2),alpha),T);let term=one,partial=one;
 for(let j=1;j<=40;j++){term=mul(term,div(exponent,R(j)));partial=add(partial,term);}
 const firstOmitted=mul(term,div(exponent,R(41))),ratio=div(exponent,R(42));
 const expBox=[partial,add(partial,div(firstOmitted,sub(one,ratio)))];
 need(cmp(ratio,one)<0&&cmp(expBox[0],expBox[1])<0,"positive exponential Taylor tail geometric enclosure");
 const z=e=>sub(mul(e,add(div(one,sq(g)),div(beta,alpha))),div(beta,alpha));
 const zBox=expBox.map(z),G=1n<<96n,G2=G*G;
 function inverseSqrtFloor(q){let a=0n,b=G;while(b-a>1n){const n=(a+b)>>1n;if(n*n*q[0]<=G2*q[1])a=n;else b=n;}return a;}
 const low=inverseSqrtFloor(zBox[1]),upperFloor=inverseSqrtFloor(zBox[0]);
 const high=upperFloor*upperFloor*zBox[0][0]===G2*zBox[0][1]?upperFloor:upperFloor+1n;
 const exactBox=[R(low,G),R(high,G)];
 need(cmp(mul(sq(exactBox[0]),zBox[1]),one)<=0&&cmp(mul(sq(exactBox[1]),zBox[0]),one)>=0,"closed-form inverse square-root enclosure");
 function inverseGrid(rhs,N){
  let a=0n,b=G;const target=64n*BigInt(N)*rhs*G2;
  const numerator=x=>(64n*BigInt(N)+8n)*x*G2+x*x*x;
  while(b-a>1n){const n=(a+b)>>1n;if(numerator(n)<=target)a=n;else b=n;}
  const hi=numerator(a)===target?a:a+1n;
  if(numerator(a)>target||numerator(hi)<target)throw Error("exact scalar inverse enclosure");
  return[a,hi];
 }
 const initial=g[0]*G/g[1];need(initial*g[1]===g[0]*G,"exact initial grid");
 const rho=x=>add(mul(alpha,x),mul(beta,mul(sq(x),x))),rhoPrime=x=>add(alpha,mul(R(3),mul(beta,sq(x))));
 const localResidualC=div(mul(rho(g),rhoPrime(g)),R(2)),rows=[];
 for(const N of cfg.steps){
  let scaled=[initial,initial],fixed=[initial,initial];
  for(let j=0;j<N;j++){
   scaled=[inverseGrid(scaled[0],N)[0],inverseGrid(scaled[1],N)[1]];
   fixed=[inverseGrid(fixed[0],1)[0],inverseGrid(fixed[1],1)[1]];
  }
  const box=scaled.map(x=>R(x,G)),error=[sub(box[0],exactBox[1]),sub(box[1],exactBox[0])];
  const L=R(8*N,8*N+1),bound=mul(div(localResidualC,mul(alpha,R(N))),sub(one,pow(L,N)));
  need(cmp(error[0],zero)>=0,"convex-flow discrete upper bound N="+N);
  need(cmp(error[1],bound)<=0,"proved finite-step error bound N="+N);
  const fixedBound=mul(g,pow(R(8,9),N)),fixedLow=R(fixed[0],G),rawFixedHigh=R(fixed[1],G);
  need(cmp(fixedLow,fixedBound)<=0,"fixed-h analytic collapse bound N="+N);
  const fixedHigh=cmp(rawFixedHigh,fixedBound)<0?rawFixedHigh:fixedBound;
  rows.push({steps:N,dt:pair(R(1,N)),scaled_h_value_interval:box.map(pair),scaled_error_interval:error.map(pair),
   proved_error_upper:pair(bound),unscaled_h_value_interval:[fixedLow,fixedHigh].map(pair),
   unscaled_collapse_upper:pair(fixedBound),display:{scaled_value:display(box[0]),scaled_error:display(error[0]),proved_upper:display(bound),unscaled_value_lower:display(fixedLow),unscaled_value_upper:display(fixedHigh)}});
 }
 const uniform=[R(1,4),R(1,4),R(1,4),R(1,4)],vertices=[0,1,2,3].map(i=>[0,1,2,3].map(j=>R(i===j?1:0)));
 const controls=[];
 for(const c of cfg.local_allocation_cases){
  const d=c.drift.map(read),w=c.expected_w.map(read),nu=read(c.nu),p=read(c.p),H=read(c.H);
  const q=sub(mul(R(2),mul(kappa,sq(p))),H),objective=x=>sub(sum(x.map((v,i)=>mul(d[i],v))),div(mul(q,sum(x.map(sq))),R(2)));
  need(cmp(q,one)===0&&cmp(sum(w),one)===0&&w.every(x=>cmp(x,zero)>=0),"positive quadratic tangent and simplex "+c.name);
  const slack=w.map((x,i)=>sub(add(mul(q,x),nu),d[i]));
  need(slack.every(x=>cmp(x,zero)>=0)&&slack.every((x,i)=>cmp(mul(x,w[i]),zero)===0),"full KKT and active complementarity "+c.name);
  const optimal=objective(w),baselines=[{name:"uniform",w:uniform},...vertices.map((v,i)=>({name:"vertex"+i,w:v}))];
  const comparisons=baselines.map(b=>({name:b.name,value:pair(objective(b.w)),strict_gap:pair(sub(optimal,objective(b.w)))}));
  need(comparisons.every(x=>cmp(read(x.strict_gap),zero)>0),"strict interior/face versus declared simple baselines "+c.name);
  controls.push({name:c.name,Q_diagonal:pair(q),w:w.map(pair),nu:pair(nu),slack:slack.map(pair),optimal_hamiltonian:pair(optimal),comparisons});
 }
 const Qbad=sub(mul(R(2),kappa),R(2)),badValue=x=>neg(div(mul(Qbad,sum(x.map(sq))),R(2)));
 need(cmp(Qbad,zero)<0&&cmp(badValue(vertices[0]),badValue(uniform))>0,"positive value curvature invalidates concave-allocation shortcut");
 return{schema:"hepta.ndu.time-scale-and-local-allocation.result.v1",protocol:pinText(protocolText),passed:true,
  exact_arithmetic:"Reduced BigInt rationals, positive Taylor remainder and 96-bit scalar inverse enclosures; display values are not used in acceptance.",
  checks:checks.length,check_names:checks,closed_form:{positive_exp_interval:expBox.map(pair),value_interval:exactBox.map(pair),display:display(exactBox[0]),local_h_residual_coefficient:pair(localResidualC)},
  refinement:rows,local_quadratic_controls:controls,nonconcave_counterexample:{Q_diagonal:pair(Qbad),uniform:pair(badValue(uniform)),vertex:pair(badValue(vertices[0]))},
  scope:{fixed_finite_protocol:true,neural_forward_calls:0,gradient_calls:0,encoder_training:false,media_outputs:0,native_calls:0,original_J1_J2_J3_unchanged:true,
   general_PDE_existence_or_convergence_established:false,interpretation:"Exact scalar time-scaling experiment and conditional local quadratic examples; complete multidimensional PDE assumptions and proof are stated separately."}};
}