function verifyFiniteBudgetNdu(makeRational,input,I) {
"use strict";
const R=makeRational(),{F,plus:A,minus:S,times:M,over:D,cmp,abs,pair}=R;
const Z=F(0),O=F(1),K=F(1,4),G=1n<<80n,tau=F(1,G),half=F(1,2);
let checks=0,inverseCalls=0,inverseComparisons=0;
const need=(v,m)=>{checks++;if(!v)throw Error("finite NDU: "+m);},eq=(a,b)=>cmp(a,b)===0,le=(a,b)=>cmp(a,b)<=0,lt=(a,b)=>cmp(a,b)<0;
const sum=a=>a.reduce(A,Z),sq=x=>M(x,x),cube=x=>M(x,sq(x)),box=x=>x.map(pair),max=a=>a.reduce((x,y)=>cmp(x,y)>=0?x:y),min=a=>a.reduce((x,y)=>cmp(x,y)<=0?x:y);
const pins={assessment:"496220f29ebef58f818ae9a0331ce38c8f664295",core:"7df2baa1e8daac7fb930845b40462c78b96fcb2e",registration:"83e41bebd397a4d3aa1c1728eee3d87ff7e3cccd",jumpProof:"003962027b1363b8af4eeee3951b280e409f0b4f",protocol:"7234d313f71a7934fd355f04998c54a47ac03c4d",rational:"73f1a54100fbd54d31e521007cb88a7853704537"};
for(const[key,sha]of Object.entries(pins))need(typeof input[key]==="string"&&I.pinText(input[key]).git_blob===sha,"whole frozen input "+key);
need(input.assessment.includes("prior = F(len(members), 8)")&&input.assessment.includes("global_interval[0] += prior * interval[0]")&&input.assessment.includes("F(9, 8) * hi + hi ** 3 / 64"),"actual root averaging and cubic source");
need(input.core.includes("(v/8).backward()")&&input.core.includes('"encoder_VJP_calls":0')&&input.core.includes('"actual_codec_feedback_derivative":"held fixed"'),"actual proxy and frozen encoder boundary");
const g=x=>A(D(x,F(8)),D(cube(x),F(64))),h=(x,dt=O)=>A(x,M(dt,g(x))),hp=(x,dt=O)=>A(O,M(dt,A(F(1,8),D(M(F(3),sq(x)),F(64)))));
function moments(v,p,domain=true){
 need(v.length>0&&v.length===p.length&&p.every(x=>le(Z,x))&&eq(sum(p),O),"whole normalized probability law");
 if(domain)need(v.every(x=>le(Z,x)&&le(x,O)),"whole original value domain");
 const mu=sum(v.map((x,i)=>M(x,p[i]))),variance=sum(v.map((x,i)=>M(p[i],sq(S(x,mu)))));
 return{mu,variance,rhs:S(mu,M(K,variance))};
}
const ce=(v,p,domain=true)=>moments(v,p,domain).rhs;
function inv(rhs,dt=O){
 need(le(Z,rhs)&&le(rhs,O)&&lt(Z,dt),"inverse domain and positive clock scale");inverseCalls++;
 let k=0n;for(let bit=79;bit>=0;bit--){const trial=k+(1n<<BigInt(bit));inverseComparisons++;if(le(h(F(trial,G),dt),rhs))k=trial;}
 const lo=F(k,G),hi=eq(h(lo,dt),rhs)?lo:F(k+1n,G);
 need(le(Z,lo)&&le(lo,hi)&&le(hi,O)&&le(h(lo,dt),rhs)&&le(rhs,h(hi,dt))&&le(S(hi,lo),tau),"complete exact cubic endpoints");
 return[lo,hi];
}
function local(v,p,dt=O){return inv(ce(v,p),dt);}
function localBox(v,p,dt=O){
 const low=v.map(x=>x[0]),high=v.map(x=>x[1]),a=local(low,p,dt);
 if(low.every((x,i)=>eq(x,high[i])))return a;
 return[a[0],local(high,p,dt)[1]];
}
const grid=[Z,F(1,4),half,F(3,4),O],gridRows=[];
for(const p0 of grid)for(const x of grid)for(const y of grid){
 const p=[p0,S(O,p0)],v=[x,y],m=moments(v,p),a=p.map((q,i)=>M(q,S(O,M(F(1,2),S(v[i],m.mu)))));
 need(le(Z,m.rhs)&&le(m.rhs,O)&&le(m.variance,F(1,4)),"CE remains in cube");
 need(a.every((z,i)=>le(D(p[i],F(2)),z))&&eq(sum(a),O),"positive CE sensitivities and unit sum");
 for(let j=0;j<2;j++)for(const next of grid)if(le(v[j],next)){
  const w=v.slice();w[j]=next;const c=ce(w,p);need(le(m.rhs,c)&&le(S(c,m.rhs),S(next,v[j])),"ordered CE increment is monotone and nonexpansive");
 }
 gridRows.push({p0:pair(p0),values:v.map(pair),mean:pair(m.mu),variance:pair(m.variance),rhs:pair(m.rhs),sensitivities:a.map(pair)});
}
const terminal=[F(1,4),F(3,4)],jump=[[F(1,4),F(3,4)],[half,half]],dp=[terminal.map(x=>[x,x])],dpActions=[];
for(let b=1;b<=2;b++){
 const row=[],actions=[];for(let state=0;state<2;state++){
  const cand=[inv(terminal[state]),localBox(dp[b-1],jump[state])],value=[max(cand.map(x=>x[0])),max(cand.map(x=>x[1]))];
  const winner=lt(cand[0][1],cand[1][0])?1:lt(cand[1][1],cand[0][0])?0:null;
  need(winner!==null,"strict finite Bellman action gap");row.push(value);actions.push({state,winner,candidates:cand.map(box),value:box(value)});
 }
 dp.push(row);dpActions.push({remaining:b,states:actions});
}
function policy(bits){
 const memo=new Map();
 function value(b,state){
  if(b===0)return[terminal[state],terminal[state]];
  const key=b+":"+state;if(memo.has(key))return memo.get(key);
  const v=bits[(b-1)*2+state]===0?inv(terminal[state]):localBox([value(b-1,0),value(b-1,1)],jump[state]);
  memo.set(key,v);return v;
 }
 return value(2,0);
}
const policies=[];
for(let code=0;code<16;code++){const bits=Array.from({length:4},(_,j)=>(code>>j)&1);policies.push({code,bits,value:policy(bits)});}
const feedback=[max(policies.map(x=>x.value[0])),max(policies.map(x=>x.value[1]))];
need(eq(feedback[0],dp[2][0][0])&&eq(feedback[1],dp[2][0][1]),"complete16-policy enumeration equals Bellman");
const openLoop=[0,3,12,15].map(code=>policies[code]),open=[max(openLoop.map(x=>x.value[0])),max(openLoop.map(x=>x.value[1]))];
need(lt(open[1],feedback[0]),"strict feedback improvement over all4 open-loop controls");
const c=F(8,9),formerWidthBound=M(tau,A(O,c)),widthBound=M(F(2),formerWidthBound);
need(le(S(feedback[1],feedback[0]),widthBound),"two-level certified inverse width");
need(lt(formerWidthBound,S(feedback[1],feedback[0])),"actual two-level fixture rejects the old one-endpoint width formula");

const outsideLow=ce([Z,F(5)],[half,half],false),outsideHigh=ce([Z,F(6)],[half,half],false);
need(eq(outsideLow,F(15,16))&&eq(outsideHigh,F(3,4))&&lt(outsideHigh,outsideLow),"outside-domain order reversal despite valid RHS");
const rootValues=[F(1,4),F(3,4)],meanRoot=half,mixedRoot=local(rootValues,[half,half]),equalRoot=inv(half);
need(lt(mixedRoot[1],meanRoot)&&lt(equalRoot[1],meanRoot)&&eq(ce(rootValues,[half,half]),F(31,64)),"mean roots differs from prepended root NDU");
const flatTerminal=rootValues.map(x=>h(x)),flatOneShot=local(flatTerminal,[half,half]);
need(lt(mixedRoot[1],flatOneShot[0]),"two-level recursive NDU differs from flattened terminal law");
const b=F(113,256),conditionalA=F(7,16),conditionalB=b,flatA=ce([Z,O],[F(1,4),F(3,4)]),flatB=ce([b,O],[half,half]);
need(lt(conditionalA,conditionalB)&&lt(flatB,flatA)&&eq(flatA,F(45,64)),"strict conditional/flat terminal preference reversal");
const low=F(1,4),high=F(3,4),sharedValue=D(A(low,high),F(2));
need(le(h(high),O)&&eq(sharedValue,half)&&lt(sharedValue,high),"nonrectangular common-action class cannot paste distinct state optima");
const v0=[F(227,512),F(355,512)],p0=[half,half],u=half;
need(eq(ce(v0,p0),h(u))&&eq(h(u),F(289,512)),"nontrivial rational implicit-gradient fixture");
const mu=moments(v0,p0).mu,alpha=v0.map((y,j)=>D(M(p0[j],S(O,M(F(1,2),S(y,mu)))),hp(u)));
const beta=v0.map(y=>S(M(A(O,M(F(1,2),mu)),y),M(K,sq(y))));
need(eq(alpha[0],F(136,291))&&eq(alpha[1],F(120,291))&&eq(sum(alpha),D(O,hp(u))),"all implicit value adjoints");
const probDerivative=D(S(beta[1],beta[0]),hp(u)),valueDerivative=S(alpha[0],M(F(2),alpha[1])),jointDerivative=A(probDerivative,valueDerivative);
need(eq(probDerivative,F(64,291))&&eq(valueDerivative,F(-104,291))&&eq(jointDerivative,F(-40,291)),"probability and encoder-path contributions both required");
const dual=(v,d=Z)=>({v,d}),da=(a,b)=>dual(A(a.v,b.v),A(a.d,b.d)),dm=(a,b)=>dual(M(a.v,b.v),A(M(a.d,b.v),M(a.v,b.d))),ds=(a,b)=>dual(S(a.v,b.v),S(a.d,b.d));
const py=[dual(half,F(-1)),dual(half,O)],vy=[dual(v0[0],O),dual(v0[1],F(-2))];
const dmu=py.map((p,j)=>dm(p,vy[j])).reduce(da,dual(Z));
const second=py.map((p,j)=>dm(p,dm(vy[j],vy[j]))).reduce(da,dual(Z));
const rhsDual=ds(dmu,dm(dual(K),ds(second,dm(dmu,dmu))));
need(eq(rhsDual.v,h(u))&&eq(rhsDual.d,F(-5,32))&&eq(D(rhsDual.d,hp(u)),jointDerivative),"independent dual-number chain differential");
const eps=F(1,1n<<20n);
function perturb(t){return local([A(v0[0],t),S(v0[1],M(F(2),t))],[S(half,t),A(half,t)]);}
const pos=perturb(eps),neg=perturb(F(-eps.n,eps.d)),fd=[D(S(pos[0],neg[1]),M(F(2),eps)),D(S(pos[1],neg[0]),M(F(2),eps))];
need(le(abs(S(fd[0],jointDerivative)),F(1,1n<<12n))&&le(abs(S(fd[1],jointDerivative)),F(1,1n<<12n)),"independent interval centered difference bounds the exact derivative");
const generators=[[[F(-1),O],[half,F(-1,2)]],[[F(-1,2),half],[O,F(-1)]]],dts=[O,half,F(1,4),F(1,16)],generatorRows=[];
const Lambda=O,Mbound=F(89,64),Lbound=F(203,64),Cbound=F(2003,4096),Dbound=F(22073,8192);
need(eq(Mbound,A(F(5,4),F(9,64)))&&eq(Lbound,A(F(3),F(11,64)))&&eq(Cbound,A(K,M(F(11,64),Mbound)))&&eq(Dbound,A(Cbound,D(M(Lbound,Mbound),F(2)))),"all uniform finite-generator constants");
for(let action=0;action<generators.length;action++)for(const x of grid)for(const y of grid)for(const dt of dts)for(let i=0;i<2;i++){
 const Q=generators[action],values=[x,y],row=Q[i];
 need(eq(sum(row),Z)&&row.every((q,j)=>j===i||le(Z,q))&&le(F(-row[i].n,row[i].d),Lambda),"valid fixed finite generator");
 const p=row.map((q,j)=>A(j===i?O:Z,M(dt,q))),mom=moments(values,p),a=sum(row.map((q,j)=>M(q,values[j])));
 const gamma=sum(row.map((q,j)=>M(q,sq(S(values[j],values[i])))));
 const gammaOther=S(sum(row.map((q,j)=>M(q,sq(values[j])))),M(M(F(2),values[i]),a));
 need(eq(gamma,gammaOther)&&eq(mom.variance,S(M(dt,gamma),M(sq(dt),sq(a)))),"exact Euler variance includes whole reset jumps");
 const drift=S(S(a,M(K,gamma)),g(values[i])),first=A(values[i],M(dt,drift)),actual=inv(mom.rhs,dt),bound=M(Cbound,sq(dt));
 need(le(abs(S(actual[0],first)),bound)&&le(abs(S(actual[1],first)),bound),"exact inverse bracket satisfies uniform consistency bound");
 generatorRows.push({action,state:i,values:values.map(pair),dt:pair(dt),Qv:pair(a),gamma:pair(gamma),variance:pair(mom.variance),drift:pair(drift),actual:box(actual),error_bound:pair(bound)});
}

function expQuarter(){
 const x=F(1,4);let term=O,total=O;
 for(let k=1;k<=24;k++){term=D(M(term,x),F(k));total=A(total,term);}
 const next=D(M(term,x),F(25)),upper=A(total,D(next,S(O,D(x,F(26)))));
 need(lt(total,upper)&&lt(upper,F(2)),"positive exponential Taylor enclosure with geometric remainder");
 return[total,upper];
}
function sqrtBox(x){
 need(le(Z,x)&&le(x,O),"sqrt domain");let k=0n;
 for(let bit=79;bit>=0;bit--){const trial=k+(1n<<BigInt(bit));if(le(sq(F(trial,G)),x))k=trial;}
 const lo=F(k,G),hi=eq(sq(lo),x)?lo:F(k+1n,G);
 need(le(sq(lo),x)&&le(x,sq(hi)),"exact square-root endpoints");return[lo,hi];
}
const exponential=expQuarter(),inside=[D(F(8),S(M(F(33),exponential[1]),O)),D(F(8),S(M(F(33),exponential[0]),O))];
const ode=[sqrtBox(inside[0])[0],sqrtBox(inside[1])[1]],odeWidth=S(ode[1],ode[0]),clockRows=[];
need(lt(F(2,5),ode[0])&&lt(ode[1],half),"new finite-clock ODE retains positive nontrivial value");
const Dzero=F(297,8192);
need(eq(Dzero,A(M(F(11,64),F(9,64)),D(M(F(11,64),F(9,64)),F(2)))),"zero-generator exact global-error constant");
function power(x,n){let r=O;for(let j=0;j<n;j++)r=M(r,x);return r;}
for(const n of [1,2,4,8,16,32]){
 const dt=F(1,n);let scaled=[half,half],fixed=[half,half],geometric=Z,term=O;
 for(let j=0;j<n;j++){scaled=localBox([scaled],[O],dt);fixed=localBox([fixed],[O],O);geometric=A(geometric,term);term=M(term,c);}
 const bound=A(A(D(Dzero,F(n)),M(F(n),tau)),odeWidth),fixedUpper=A(M(half,power(c,n)),M(tau,geometric));
 need(le(abs(S(scaled[0],ode[1])),bound)&&le(abs(S(scaled[1],ode[0])),bound),"whole inverse intervals satisfy proved O(Delta) bound");
 need(le(fixed[1],fixedUpper),"fixed-h repeated-stage contraction, plus explicit inverse enclosure tolerance");
 if(n===32)need(lt(fixed[1],F(1,64))&&lt(F(2,5),scaled[0]),"same physical no-event horizon distinguishes the two definitions");
 clockRows.push({n,dt:pair(dt),fixed_h:box(fixed),scaled_h:box(scaled),ode_interval:box(ode),scaled_ode_error_bound:pair(bound),fixed_h_upper_bound:pair(fixedUpper)});
}
need(eq(S(h(half),half),F(33,512)),"fixed h is not an identity-consistent dt family");
return{schema:"hepta.finite-budget-ndu-and-jump-scheme-check.v1",passed:true,checks,inverse_calls:inverseCalls,inverse_comparisons:inverseComparisons,
 input_pins:Object.fromEntries(Object.keys(pins).map(k=>[k,I.pinText(input[k])])),
 local_domain_rows:gridRows,local_domain_row_count:gridRows.length,
 finite_budget:{states:2,decision_levels:2,terminal:terminal.map(pair),jump_probabilities:jump.map(v=>v.map(pair)),stop_convention:"STOP contributes its raw terminal payoff to the current fixed-h node; budget0 is the raw boundary",bellman:dpActions,all_feedback_policies:policies.map(r=>({...r,value:box(r.value)})),feedback_value:box(feedback),open_loop_codes:[0,3,12,15],best_open_loop:box(open),strict_feedback_gap_lower:pair(S(feedback[0],open[1])),inverse_width_bound:pair(widthBound),former_incorrect_one_endpoint_width_bound:pair(formerWidthBound),actual_interval_width:pair(S(feedback[1],feedback[0])),former_bound_rejected:true},
 counterexamples:{outside_value_domain:{before_values:[["0","1"],["5","1"]],after_values:[["0","1"],["6","1"]],rhs_before:pair(outsideLow),rhs_after:pair(outsideHigh),order_reversed:true},
 across_roots:{eight_root_values:[...Array(4).fill(low),...Array(4).fill(high)].map(pair),mean:pair(meanRoot),extra_root_rhs:pair(F(31,64)),extra_root_NDU:box(mixedRoot),identical_half_roots_extra_NDU:box(equalRoot),extra_root_stage_changes_preference:true},
 flattening:{recursive:box(mixedRoot),flat_terminal:box(flatOneShot),terminal_values:flatTerminal.map(pair)},
 time_inconsistent_flat_MV:{conditional_A:pair(conditionalA),conditional_B:pair(conditionalB),flat_global_A:pair(flatA),flat_global_B:pair(flatB),conditional_prefers:"B",flat_global_prefers:"A",strict_flat_gap:pair(S(flatA,flatB))},
 shared_parameter_or_alias_restriction:{policy_class:"two constant deterministic actions, shared across equally weighted opposite states",shared_global:pair(sharedValue),independently_pasted:pair(high),relaxation_gap:pair(S(high,sharedValue))}},
 gradient:{values:v0.map(pair),probabilities:p0.map(pair),U:pair(u),hprime:pair(hp(u)),value_adjoints:alpha.map(pair),probability_contribution:pair(probDerivative),value_path_contribution:pair(valueDerivative),joint_parameter_derivative:pair(jointDerivative),dual_rhs_derivative:pair(rhsDual.d),centered_difference_interval:box(fd),centered_difference_tolerance:pair(F(1,1n<<12n)),encoder_calls:0},
 jump_scheme:{Lambda:pair(Lambda),M:pair(Mbound),L:pair(Lbound),C:pair(Cbound),D:pair(Dbound),rows:generatorRows,row_count:generatorRows.length,exact_Euler_variance_identity:true,whole_squared_reset_values_retained:true},
 clock_limit:{g:"v/8+v^3/64",h_Delta:"v+Delta*g(v)",autonomous_finite_rate_definition_only:true,exp_quarter:box(exponential),ODE_solution:box(ode),rows:clockRows,fixed_h_gap_at_half:pair(F(33,512)),original_fixed_h_reinterpreted:false},
 scope:{general_theorems_proved_in_companion_text:true,finite_checks_do_not_prove_neural_attainability:true,actual_encoder_calls:0,actual_model_calls:0,H_calls:0,native_calls:0,ref_mutations:0,new_fixed_repository_semantic_coverage:0}};
}
