function auditFit240Core(input) {
"use strict";
const {files:f,weights:wd,policy:pd,baseline,sourcePins,freezePin}=input;
const Q=1n<<24n,Q2=Q*Q,N=240,P=801;
const counts={checks:0,dot_products:0,pair_gradient_products:0,gcd_steps:0,rational_constructions:0,rounding_coordinates:0};
const checks={};let phase="inputs";
function need(ok,name){counts.checks++;checks[phase]=(checks[phase]||0)+1;if(!ok)throw Error("FIT240 peer "+phase+": "+name);}
function abs(x){return x<0n?-x:x;}
function gcd(a,b){a=abs(a);b=abs(b);while(b){if(++counts.gcd_steps>1000000)throw Error("peer gcd cap");const t=a%b;a=b;b=t;}return a;}
function rat(n,d=1n){n=BigInt(n);d=BigInt(d);if(d<0n){n=-n;d=-d;}if(!d)throw Error("zero denominator");
if(++counts.rational_constructions>100000)throw Error("peer rational cap");
if(abs(n).toString(2).length>2048||d.toString(2).length>2048)throw Error("peer bit cap");const g=gcd(n,d);return[n/g,d/g];}
function read(v){need(Array.isArray(v)&&v.length===2,"fraction shape");const q=rat(v[0],v[1]);need(q[0].toString()===v[0]&&q[1].toString()===v[1],"canonical fraction");return q;}
function add(a,b){return rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);}
function sub(a,b){return rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);}
function mul(a,b){return rat(a[0]*b[0],a[1]*b[1]);}
function div(a,b){return rat(a[0]*b[1],a[1]*b[0]);}
function cmp(a,b){const d=a[0]*b[1]-b[0]*a[1];return d<0n?-1:d>0n?1:0;}
function eq(a,b,name){need(cmp(a,b)===0,name);}
function minimum(xs){return xs.reduce((a,b)=>cmp(a,b)<=0?a:b);}
function wire(x){return x.map(String);}
function near(x){return Number(x[0])/Number(x[1]);}
function rne(n,d){const sign=n<0n?-1n:1n,v=abs(n),q=v/d,r=v%d;return sign*(q+(2n*r>d||2n*r===d&&(q&1n)===1n?1n:0n));}
const zero=[0n,1n],one=[1n,1n],before=f["BEFORE_OBJECTIVE.json"],after=f["AFTER_OBJECTIVE.json"];
const p0=f["BEFORE_Q24.json"].columns_q24.map(a=>a.map(BigInt));
const p1=f["UPDATE_PRE_READER.json"].columns_q24.map(a=>a.map(BigInt));
need(pd.rows.length===N&&wd.rows.length===N,"240 rows");
need(p0.length===4&&p1.length===4&&p0.every(a=>a.length===P)&&p1.every(a=>a.length===P),"4 by 801");
const baseColumns=baseline.heads_q24.map((heads,a)=>[...heads[0],...heads[1],...baseline.control[a].weights_q24,baseline.control[a].bias_q24]);
for(let a=0;a<4;a++)for(let j=0;j<P;j++)need(p0[a][j]===BigInt(baseColumns[a][j]),"original parameter");
const bi=f["SOURCE_AND_INPUTS_BEFORE.json"],ai=f["SOURCE_AND_INPUTS_AFTER.json"];
need(JSON.stringify(bi)===JSON.stringify(ai),"16 physical input before/after");
need(Object.keys(bi).length===16,"16 physical input count");
for(const [name,pin]of Object.entries(sourcePins))need(JSON.stringify(bi[name].pin)===JSON.stringify(pin),"source pin "+name);
need(JSON.stringify(bi["SOURCE_FREEZE.json"].pin)===JSON.stringify(freezePin),"freeze pin");
const rows=[],lambda=read(wd.Lambda);let wsum=zero,lambdaSum=zero,D=1n;const keys=new Set();
for(let i=0;i<N;i++){
 const wr=wd.rows[i],pr=pd.rows[i];need(wr.index===i&&wr.canonical_public_key===pr.canonical_public_key,"public row join");
 need(!keys.has(pr.canonical_public_key),"unique public key");keys.add(pr.canonical_public_key);
 const[x,legal]=JSON.parse(pr.canonical_public_key);need(x.length===800&&x.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<=Number(Q)),"bounded public input");
 need(JSON.stringify(legal)===JSON.stringify(wr.legal_mask),"mask join");
 need(legal.length===4&&legal[3]===true&&legal[pr.selected_slot],"legal target");need(wr.target_slot===pr.selected_slot,"teacher target");
 const lam=read(wr.lambda),w=read(wr.training_target_weight);eq(w,div(lam,lambda),"lambda normalization");need(w[0]>=0n,"nonnegative weight");
 wsum=add(wsum,w);lambdaSum=add(lambdaSum,lam);D=D/gcd(D,w[1])*w[1];
 rows.push({x:[...x,Q.toString()].map(BigInt),legal,y:pr.selected_slot,w,gid:pr.audit_new_gid,key:pr.canonical_public_key});
}
eq(wsum,one,"weight mass one");eq(lambdaSum,lambda,"lambda total");
need(D.toString()===before.D&&D.toString()===f["INPUT_JOIN.json"].common_weight_denominator,"common denominator");
const mass=rows.map(r=>r.w[0]*(D/r.w[1]));need(mass.reduce((a,b)=>a+b,0n)===D,"integer weight total");

phase="independent_affine_and_pair_gradient";
const dots=[[],[]],blocks=[[],[]],loss=[0n,0n],rowLoss=[[],[]],G=Array.from({length:4},()=>Array(P).fill(0n));
let active=[0,0],pairs=0,smooth=0n,radial=0n;
for(let k=0;k<2;k++){
 const params=k?p1:p0,actual=k?after:before;
 for(let i=0;i<N;i++){
  const r=rows[i],d=[],split=[];
  for(let a=0;a<4;a++){
   const sums=[0n,0n,0n];
   for(let j=0;j<P;j++){const term=params[a][j]*r.x[j];counts.dot_products++;sums[j<384?0:j<768?1:2]+=term;}
   split.push(sums);d.push(sums[0]+sums[1]+sums[2]);need(d[a].toString()===actual.affine_numerators[i][a],"affine value");
  }
  dots[k].push(d);blocks[k].push(split);let rowN=0n,legalPairs=0;
  for(let b=0;b<4;b++)if(r.legal[b]&&b!==r.y){
   legalPairs++;const K=d[r.y]-d[b],h0=Q2-64n*K+192n*Q,h=h0>0n?h0:0n;if(h>0n)active[k]++;
   rowN+=mass[i]*h*h;
   if(k===0){const term=mass[i]*h;
    for(let j=0;j<P;j++){const signed=term*r.x[j];counts.pair_gradient_products++;G[r.y][j]-=signed;G[b][j]+=signed;}
    radial+=term*K;
   }
  }
  rowLoss[k].push(rowN);loss[k]+=rowN;
  if(k===0){pairs+=legalPairs;smooth+=mass[i]*BigInt(legalPairs)*r.x.reduce((s,v)=>s+v*v,0n);}
 }
 need(active[k]===actual.active_pairs,"active pair count");
 need(loss[k].toString()===actual.partial_loss_numerator,"loss numerator");
 eq(rat(loss[k],D*Q2*Q2),read(actual.loss),"loss");
}
need(pairs===before.legal_pairs&&pairs===after.legal_pairs,"pair total");
need(smooth.toString()===before.partial_smoothness_numerator,"global trace numerator");
const Ltrace=rat(16384n*smooth,D*Q2),gradientDen=D*Q*Q*Q;
eq(Ltrace,read(before.global_trace_smoothness),"global smoothness");
need(gradientDen.toString()===before.common_gradient_denominator,"gradient common denominator");
let sumSq=0n,radialParam=0n;const gn=G.map(a=>a.map(x=>128n*x));
for(let a=0;a<4;a++)for(let j=0;j<P;j++){
 need(G[a][j].toString()===before.partial_gradient_integer_sums[a][j],"pairwise gradient accumulation");
 eq(rat(gn[a][j],gradientDen),read(before.full_gradient[a][j]),"gradient coordinate");
 sumSq+=gn[a][j]*gn[a][j];radialParam+=p0[a][j]*gn[a][j];
}
for(let j=0;j<P;j++)need(gn.reduce((s,a)=>s+a[j],0n)===0n,"action gradient conservation");
need(radial.toString()===before.radial_pair_numerator,"radial pair numerator");
need(radialParam===-128n*radial&&radialParam.toString()===before.radial_parameter_numerator,"independent radial identity");
const M=rat(sumSq,gradientDen*gradientDen);eq(M,read(before.moment),"exact squared gradient");
const beforeLoss=rat(loss[0],D*Q2*Q2),afterLoss=rat(loss[1],D*Q2*Q2),drop=sub(beforeLoss,afterLoss);
eq(drop,read(after.actual_drop),"actual loss drop");
phase="geometry";const hValues=[];
for(let k=0;k<2;k++){
 const p=k?p1:p0,g=f[k?"AFTER_GEOMETRY.json":"BEFORE_GEOMETRY.json"],gaps=[];
 for(let a=0;a<4;a++){
  for(let s=0;s<2;s++){
   const pp=p[a].slice(s*384,(s+1)*384),square=pp.reduce((z,v)=>z+v*v,0n),l1=pp.reduce((z,v)=>z+abs(v),0n),record=g.columns[a].sides[s];
   need(square.toString()===record.square_numerator,"side square");need(l1===BigInt(record.l1_q24)&&64n*square<=Q2&&l1<=3n*Q,"side C");
   const lo=read(record.norm_lower),hi=read(record.norm_upper),n2=rat(square,Q2);eq(n2,read(record.norm_squared),"side norm squared");
   need(cmp(mul(lo,lo),n2)<=0&&cmp(mul(hi,hi),n2)>=0,"sqrt enclosure");
   need(cmp(sub(hi,lo),rat(1n,1n<<40n))<=0,"sqrt dyadic width");gaps.push(sub(rat(1n,8n),hi));
  }
  const l1=p[a].slice(768,800).reduce((z,v)=>z+abs(v),0n),bias=abs(p[a][800]);
  need(l1===BigInt(g.columns[a].control_l1_q24)&&bias===BigInt(g.columns[a].bias_abs_q24),"control/bias values");
  need(2n*l1<=Q&&8n*bias<=Q,"control/bias C");
  gaps.push(div(sub(rat(1n,2n),rat(l1,Q)),rat(6n)));gaps.push(sub(rat(1n,8n),rat(bias,Q)));
 }
 for(const d of dots[k])for(const v of d){const slack=sub(sub(rat(1n,16n),rat(3n,2n*Q)),rat(abs(v),Q2));
  need(slack[0]>=0n,"all-four clip headroom");gaps.push(div(slack,rat(29n)));
 }
 const h=minimum(gaps);eq(h,read(g.safe_ball_lower),"uniform safe ball");hValues.push(h);
}

phase="coefficients_and_guarantee";
const c=f["COEFFICIENTS.json"],pr=f["PROFILE.json"];
const mlo=read(c.m_lower),mhi=read(c.m_upper),L=read(c.L),B=read(c.B_bound),Rg=read(c.R_g),
 rho=read(c.rho),cap=read(c.eta_max),eta=read(pr.eta);
need(c.external_fraction_bits===32,"coefficient external cap");
for(const v of [mlo,mhi,L,B,Rg,cap])need(abs(v[0]).toString(2).length<=32&&v[1].toString(2).length<=32,"32-bit coefficient");
eq(M,read(c.exact_moment),"exact moment copy");eq(Ltrace,read(c.exact_global_L),"trace copy");
need(cmp(mlo,M)<=0&&cmp(M,mhi)<=0&&cmp(Ltrace,L)<=0,"directed moment and L");
need(cmp(mhi,mul(B,B))<=0&&cmp(mhi,mul(Rg,Rg))<=0,"uniform gradient bound");
eq(rho,rat(57n,2n*Q),"uniform rho");eq(B,Rg,"bound equality");eq(read(c.A[0]),mhi,"second moment upper");
const exactCap=minimum([rat(1n,64n),div(sub(hValues[0],rho),B)]);
eq(exactCap,read(c.eta_max_exact),"geometric exact cap");need(cmp(cap,exactCap)<=0&&cap[0]>0n,"directed cap");
need(cmp(add(mul(cap,B),rho),hValues[0])<=0,"uniform C and clip ball");
const r=sub(mlo,mul(mul(L,B),rho)),C0=add(mul(Rg,rho),div(mul(L,mul(rho,rho)),rat(2n)));
eq(r,read(pr.r),"r");eq(C0,read(pr.C0),"C0");need(r[0]>0n,"positive robust linear term");
eq(eta,minimum([cap,div(r,mul(L,mhi))]),"analytic eta");
const delta=sub(sub(mul(r,eta),div(mul(mul(L,mhi),mul(eta,eta)),rat(2n))),C0),derivative=sub(r,mul(mul(L,mhi),eta));
eq(derivative,read(pr.eta_derivative),"eta derivative");
need(derivative[0]>=0n&&mul(derivative,sub(cap,eta))[0]===0n,"cap KKT");
eq(delta,read(pr.robust_descent_bound),"robust bound");need(delta[0]>0n&&cmp(drop,delta)>=0,"positive actual drop at least guarantee");
eq(read(pr.H),rat(1n,600n),"cost H");eq(read(pr.z),div(eta,rat(600n)),"profile z");
eq(read(pr.F),mul(mhi,rat(600n)),"profile F");eq(read(pr.lower),div(delta,rat(600n)),"rate lower");
eq(read(pr.upper),div(delta,rat(600n)),"rate upper of surrogate guarantee");
eq(read(f["DECISION.json"].actual_drop),drop,"decision drop");eq(read(f["DECISION.json"].surrogate_drop_bound),delta,"decision guarantee");
phase="3204_signed_RNE";
const rr=f["ROUNDING.json"],den=eta[1]*gradientDen;
need(rr.attempted_coordinates===3204&&rr.returned_coordinates===3204,"one coordinate pass");
need(BigInt(rr.ideal_parameter_common_denominator)===Q*den&&BigInt(rr.rounding_error_common_denominator)===Q*den,"rounding denominators");
let errSq=0n,ties=0,changed=0;
for(let a=0;a<4;a++)for(let j=0;j<P;j++){
 const num=p0[a][j]*den-Q*eta[0]*gn[a][j],got=rne(num,den),err=got*den-num;counts.rounding_coordinates++;
 if(2n*(abs(num)%den)===den)ties++;if(got!==p0[a][j])changed++;
 need(num.toString()===rr.ideal_parameter_numerators[a][j],"ideal numerator");
 need(got===p1[a][j]&&got===BigInt(rr.rounded_columns[a][j]),"signed RNE word");
 need(err.toString()===rr.rounding_error_numerators[a][j],"rounding error numerator");need(2n*abs(err)<=den,"half tick");errSq+=err*err;
}
const err2=rat(errSq,Q2*den*den);eq(err2,read(rr.actual_rounding_radius_squared),"exact rounding norm squared");
need(cmp(err2,mul(rho,rho))<=0,"uniform vector rounding bound");
phase="scope_and_counts";const st=f["SCIENCE_STATE.json"];
need(st.gradient_evaluations===1&&st.updates_attempted===1&&st.updates_completed===1&&st.rounded_candidates_returned===1,"single update identity");
need(st.new_exports===8&&st.new_reader_rows===240,"original exporter/Reader counts");
need(st.encoder_calls===0&&st.teacher_calls===0&&st.graph_or_flow_calls===0&&st.real_risk_or_NDU_evaluations===0,"no new model/NDU");
const lim=f["PROCESS_LIMITS.json"];need(lim.nice>=15&&lim.affinity.length===1,"process sharing controls");
need(lim.rlimits.some(x=>x.resource===0&&x.actual[0]===550&&x.actual[1]===560),"CPU bound under 600");
const result={schema:"hepta.FIT240.independent-cache-core-audit.v1",passed:true,checks,counts,
 new_training_calls:0,original_reader_calls:0,new_candidate_updates:0,
 fractions:{loss_before:wire(beforeLoss),loss_after:wire(afterLoss),drop:wire(drop),guaranteed_drop:wire(delta),eta:wire(eta),
 M:wire(M),L_trace:wire(Ltrace),actual_rounding_radius_squared:wire(err2)},
 approximate:{loss_before:near(beforeLoss),loss_after:near(afterLoss),drop:near(drop),guaranteed_drop:near(delta),eta:near(eta),M:near(M),L_trace:near(Ltrace)},
 rounding_ties:ties,changed_parameters:changed,legal_pairs:pairs,active_pairs:active,
 complete_process_CPU_seconds:{source:"Root-reported external time, not in this 45-member capsule",user:"5.49",system:"0.03",sum:"5.52",printed_precision_only:true},
 no_risk_or_NDU_inheritance_claimed:true};
const retained={dots:dots.map(a=>a.map(b=>b.map(String))),blocks:blocks.map(a=>a.map(b=>b.map(c=>c.map(String)))),
 row_loss_numerators:rowLoss.map(a=>a.map(String)),weight_numerators:mass.map(String),weight_denominator:D.toString()};
return{result,retained};
}