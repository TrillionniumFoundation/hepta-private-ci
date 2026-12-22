function rationalTools(){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){let z=a%b;a=b;b=z;}return a;}
 function F(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}if(!b)throw Error("zero denominator");let g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const square=a=>mul(a,a);
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const sum=xs=>xs.reduce(add,F(0));
 const pair=x=>x.map(String),value=x=>Number(x[0])/Number(x[1]);
 function words(hex){
  if(typeof hex!=="string"||hex.length%8||!/^[0-9a-f]+$/.test(hex))throw Error("whole F32 hex");
  const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bytes.buffer);
  const vals=[],exact=[];
  for(let i=0;i<bytes.length;i+=4){
   const word=dv.getUint32(i,true),v=dv.getFloat32(i,true),exponent=(word>>>23)&255;
   if(!Number.isFinite(v))throw Error("nonfinite F32");
   let m=BigInt(word&8388607),power=exponent===0?-149:exponent-127-23;
   if(exponent!==0)m+=1n<<23n;if(word>>>31)m=-m;
   exact.push(power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power)));vals.push(v);
  }
  return{vals,exact};
 }
 return{F,add,sub,mul,div,square,eq,le,sum,pair,value,words};
}

function checkMinimaxPrimitives(){
 const {F,add,sub,mul,div,square,eq,le,sum,pair,value}=rationalTools(),f=x=>F(...x);
 let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);},same=(a,b,m)=>check(eq(a,b),m),near=(a,b,t,m)=>check(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=t,m);
 function simplex(x){const u=x.slice().sort((a,b)=>b-a),cs=[];let s=-1,k=-1;for(let i=0;i<u.length;i++){s+=u[i];cs.push(s);if(u[i]-s/(i+1)>0)k=i;}check(k>=0,"projection threshold");const out=x.map(v=>Math.max(0,v-cs[k]/(k+1))),total=out.reduce((a,b)=>a+b,0);return out.map(x=>x/total);}
 const projectionCases=[];
 for(const mode of ["uniform","vertex","two_support","three_support"]){
  let x,expected;
  if(mode==="uniform"){x=Array(945).fill(0);expected=Array(945).fill(1/945);}
  if(mode==="vertex"){x=Array(945).fill(0);x[17]=2;expected=Array(945).fill(0);expected[17]=1;}
  if(mode==="two_support"){x=Array(945).fill(-10);x[0]=.4;x[1]=.2;x[2]=-.6;expected=Array(945).fill(0);expected[0]=.6;expected[1]=.4;}
  if(mode==="three_support"){x=Array(945).fill(-10);x[0]=.25;x[1]=.5;x[2]=.75;expected=Array(945).fill(0);expected[0]=1/12;expected[1]=1/3;expected[2]=7/12;}
  const p=simplex(x);near(p.reduce((a,b)=>a+b,0),1,2e-14,"945-simplex sum");let error=0;for(let i=0;i<945;i++){check(p[i]>=0,"nonnegative projected coordinate");error=Math.max(error,Math.abs(p[i]-expected[i]));}near(error,0,2e-14,"independent closed-form simplex answer");projectionCases.push({mode,coordinates:945,maximum_error:error});
 }
 const dot=(x,y)=>sum(x.map((a,i)=>mul(a,y[i]))),M=[F(3),F(4)],J=[[F(1),F(0)],[F(0),F(1)],[F(0),F(0)]],beta=F(1,2);

 function exactCase(name,b,lambda,d,rho,delta,expectedP,expectedD){
  const v=[lambda[0],lambda[1]],Md=d.map((x,i)=>mul(M[i],x)),Hdiag=M.map(x=>add(x,rho)),Hz=d.map((x,i)=>mul(Hdiag[i],x)),e=v.map((x,i)=>sub(x,Hz[i])),slack=b.map((x,i)=>sub(x,dot(J[i],d))),mx=slack.reduce((a,b)=>le(a,b)?b:a);
  const P=add(div(dot(d,Md),F(2)),mx),D=sub(sub(sub(add(dot(lambda,b),div(dot(d,Hz),F(2))),dot(v,d)),mul(div(rho,F(2)),square(delta))),div(dot(e,e),mul(F(2),beta)));
  same(P,expectedP,"closed-form primal");same(D,expectedD,"closed-form residual-corrected dual");
  check(le(dot(d,d),square(delta)),"trust feasible");check(le(D,P),"exact weak duality");
  const misleading=sub(mx,dot(lambda,slack));
  return{name,primal:pair(P),dual_lower:pair(D),gap:pair(sub(P,D)),linear_solve_residual_squared:pair(dot(e,e)),max_minus_lambda_slack:pair(misleading),d:d.map(pair),rho:pair(rho),delta:pair(delta)};
 }
 const exactCases=[
  exactCase("active_trust_exact_solution",[F(1,2),F(1,4),F(0)],[F(1),F(0),F(0)],[F(1,4),F(0)],F(1),F(1,4),F(11,32),F(11,32)),
  exactCase("inactive_trust_exact_solution",[F(1,2),F(0),F(0)],[F(1),F(0),F(0)],[F(1,3),F(0)],F(0),F(1),F(1,3),F(1,3)),
  exactCase("inexact_response_zero_naive_gap_is_not_certificate",[F(1,2),F(1,4),F(0)],[F(1),F(0),F(0)],[F(1,5),F(0)],F(1),F(1,4),F(9,25),F(247,800))
 ];
 same(f(exactCases[2].max_minus_lambda_slack),F(0),"naive approximate-response gap is misleadingly zero");
 same(f(exactCases[2].gap),F(41,800),"residual-corrected gap detects inexact response");
 const wrongNormalizedL=div(F(1),add(F(1,1152),F(1,1048576)));
 check(!le(wrongNormalizedL,F(1)),"normalizing M by1152 breaks unweighted L<=1");

 function response(lam,delta){
  const v=[lam[0],lam[1]],m=[3,4],b=[.5,.25,0];
  if(delta===0)return{d:[0,0],rho:null,D:lam[0]*b[0]+lam[1]*b[1],gradient:b.slice(),length:0};
  const inside=delta*(1-2**-36);let d=v.map((x,i)=>x/m[i]),rho=0,bracket=null;
  if(Math.hypot(...d)>inside){
   let lo=0,hi=2*Math.hypot(...v)/inside;
   check(Math.hypot(...v.map((x,i)=>x/(m[i]+hi)))<=inside,"explicit valid secular upper bracket");
   for(let k=0;k<48;k++){const mid=(lo+hi)/2;if(Math.hypot(...v.map((x,i)=>x/(m[i]+mid)))>inside)lo=mid;else hi=mid;}
   rho=hi;bracket=[lo,hi];d=v.map((x,i)=>x/(m[i]+rho));
  }
  check(Math.hypot(...d)<=delta,"inward numeric trust response");
  const D=lam[0]*b[0]+lam[1]*b[1]-.5*v.reduce((s,x,i)=>s+x*x/(m[i]+rho),0)-.5*rho*delta*delta;
  return{d,rho,D,gradient:[b[0]-d[0],b[1]-d[1],0],length:Math.hypot(...d),bracket};
 }
 const responseCases=[],FD=[],lambdas=[[.4,.35,.25],[.7,.1,.2],[.1,.7,.2],[.75,0,.25]],deltas=[0,.05,.25,1];
 let maxFD=0,maxLipschitzRatio=0;
 for(const delta of deltas){
  const local=lambdas.map(lam=>({lam,r:response(lam,delta)}));
  responseCases.push(...local.map(x=>({lambda:x.lam,delta,...x.r})));
  for(let i=0;i<local.length;i++)for(let j=i+1;j<local.length;j++){
   const dl=Math.hypot(...local[i].lam.map((v,k)=>v-local[j].lam[k])),dg=Math.hypot(...local[i].r.gradient.map((v,k)=>v-local[j].r.gradient[k]));
   check(dg<=dl+1e-12,"trust active/inactive gradient satisfies L<=1");maxLipschitzRatio=Math.max(maxLipschitzRatio,dg/dl);
  }
  for(const item of local){const h=2**-20,d=[1,0,-1],plus=response(item.lam.map((x,i)=>x+h*d[i]),delta),minus=response(item.lam.map((x,i)=>x-h*d[i]),delta),central=(plus.D-minus.D)/(2*h),analytic=item.r.gradient[0]-item.r.gradient[2],error=Math.abs(central-analytic);
   near(central,analytic,2e-6,"dual gradient incl active/inactive trust switch");maxFD=Math.max(maxFD,error);FD.push({delta,lambda:item.lam,central,analytic,error});
  }
 }
 const active=response([1,0,0],.25);near(active.rho,1,1e-9,"known active multiplier");near(active.d[0],.25,1e-10,"known active response");
 const zero=response([1,0,0],0);near(zero.D,.5,0,"explicit zero-radius dual");check(zero.d.every(x=>x===0),"explicit zero-radius response");
 return{schema:"hepta-n12-independent-minimax-primitive-check-v1",checks,projection_cases:projectionCases,exact_rational_trust_and_gap_cases:exactCases,
  normalization_counterexample_L:pair(wrongNormalizedL),numerical_trust_responses:responseCases,dual_gradient_FD:FD,maximum_dual_gradient_FD_error:maxFD,maximum_tested_dual_gradient_Lipschitz_ratio:maxLipschitzRatio,
  whole945_simplex_projection_checked:true,zero_radius_branch_checked:true,active_trust_rho_delta_term_checked:true,inexact_response_naive_gap_counterexample_checked:true,
  independent_proof_source:"04723a4bf4e48943b5dd392e31edaf4bb317ec95",
  limitations:["These are closed-form and finite-difference functional checks of numerical primitives, not an N12 trajectory or a new candidate on the private actual target.","General real-arithmetic validity follows from the separate convex-duality proof. Floating-point gaps remain estimates.","No native success, original96 acceptance, model reachability or nonlinear infeasibility follows."],
  new_actual_target_optimizer_trajectories:0,new_model_calls:0,new_native_runs:0,new_cloud_runs:0};
}
return checkMinimaxPrimitives;
