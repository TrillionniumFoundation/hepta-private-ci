function analyzeSavedGradientMarginCap(input) {
"use strict";
const {files,policy,retained}=input,Q=1n<<24n,Q2=Q*Q;
let checks=0,products=0,gcdSteps=0;
function need(ok,name){checks++;if(!ok)throw Error("margin analysis: "+name);}
function abs(x){return x<0n?-x:x;}
function gcd(a,b){a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;if(++gcdSteps>200000)throw Error("analysis gcd cap");}return a;}
function rat(n,d=1n){if(d<0n){n=-n;d=-d;}need(d>0n,"positive denominator");need(abs(n).toString(2).length<=2048&&d.toString(2).length<=2048,"analysis bit cap");return[n,d];}
function read(v){return rat(BigInt(v[0]),BigInt(v[1]));}
function add(a,b){return rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);}
function sub(a,b){return rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);}
function mul(a,b){return rat(a[0]*b[0],a[1]*b[1]);}
function div(a,b){return rat(a[0]*b[1],a[1]*b[0]);}
function cmp(a,b){const z=a[0]*b[1]-b[0]*a[1];return z<0n?-1:z>0n?1:0;}
function wire(a){const g=gcd(a[0],a[1]);return[(a[0]/g).toString(),(a[1]/g).toString()];}
function num(a){return Number(a[0])/Number(a[1]);}
function min(a,b){return cmp(a,b)<=0?a:b;}
function down32(a){
 for(let shift=31;shift>=0;shift--){const den=1n<<BigInt(shift),v=a[0]*den/a[1];
  if(v<=4294967295n){const out=rat(v,den);need(cmp(out,a)<=0,"directed cap");return out;}}
 throw Error("cap external domain");
}
const bo=files["BEFORE_OBJECTIVE.json"],gd=BigInt(bo.common_gradient_denominator);
const gn=bo.partial_gradient_integer_sums.map(a=>a.map(x=>128n*BigInt(x)));
const dots=retained.dots[0].map(a=>a.map(BigInt)),pairs=[];
let minimumSlack=null,directionCap=null,critical=null,decreasing=0,flat=0,increasing=0;
for(let s=0;s<240;s++){
 const row=policy.rows[s],[x0,legal]=JSON.parse(row.canonical_public_key),x=[...x0,Q.toString()].map(BigInt),
 y=row.selected_slot,l1=x.reduce((t,v)=>t+abs(v),0n),threshold=3n*Q+l1;
 for(let b=0;b<4;b++)if(legal[b]&&b!==y){
  const K=dots[s][y]-dots[s][b],margin=rat(K,Q2),epsilon=rat(threshold,Q2),slack=sub(margin,epsilon);
  need(slack[0]>0n,"initial robust margin strictly positive");
  let T=0n;for(let j=0;j<801;j++){T+=(gn[y][j]-gn[b][j])*x[j];products++;}
  const d=rat(T,gd*Q);let cap=null;
  if(T>0n){decreasing++;cap=div(slack,mul([2n,1n],d));
   if(directionCap===null||cmp(cap,directionCap)<0){directionCap=cap;critical={row:s,gid:row.audit_new_gid,target:y,competitor:b,margin:wire(margin),threshold:wire(epsilon),directional_derivative:wire(d),half_slack_cap:wire(cap)};}
  }else if(T===0n)flat++;else increasing++;
  if(minimumSlack===null||cmp(slack,minimumSlack)<0)minimumSlack=slack;
  pairs.push({row:s,target:y,competitor:b,margin:wire(margin),threshold:wire(epsilon),d:wire(d),half_slack_cap:cap&&wire(cap)});
 }
}
need(pairs.length===400,"400 original legal comparisons");
const co=files["COEFFICIENTS.json"],pf=files["PROFILE.json"];
const geom=read(co.eta_max),capExact=directionCap===null?geom:min(geom,directionCap),cap=down32(capExact);
const r=read(pf.r),C0=read(pf.C0),L=read(co.L),A=read(co.m_upper),curvature=mul(L,A);
const eta=curvature[0]===0n?cap:min(cap,div(r,curvature));
const bound=sub(sub(mul(r,eta),div(mul(curvature,mul(eta,eta)),[2n,1n])),C0);
let minIdealSlack=null;
for(const item of pairs){
 const slack=sub(sub(read(item.margin),mul(eta,read(item.d))),read(item.threshold));
 need(slack[0]>0n,"proposed scalar range protects every pair");
 if(minIdealSlack===null||cmp(slack,minIdealSlack)<0)minIdealSlack=slack;
}
return {
 schema:"hepta.FIT240.saved-gradient-margin-cap-analysis.v2",
 status:"diagnostic_on_fixed_original_gradient_no_new_candidate",
 fixed_formula:"cap=min(original_geometry_cap,min_positive_d (margin-(3/Q+||phi||1/Q))/(2d)); eta=min(cap,r/(L*mhi))",
 counts:{checks,gradient_direction_products:products,gcd_steps:gcdSteps,legal_pairs:pairs.length,decreasing,flat,increasing},
 fractions:{minimum_initial_robust_slack:wire(minimumSlack),direction_cap:directionCap&&wire(directionCap),
 cap_exact:wire(capExact),cap_down32:wire(cap),scalar_eta_only:wire(eta),
 conservative_delta_at_scalar_eta:wire(bound),minimum_remaining_pair_slack:wire(minIdealSlack)},
 approximate:{direction_cap:directionCap&&num(directionCap),cap_down32:num(cap),
 scalar_eta_only:num(eta),conservative_delta_at_scalar_eta:num(bound),minimum_initial_robust_slack:num(minimumSlack)},
 critical,pairs,
 new_parameter_vectors:0,new_rounding:0,new_exports:0,new_reader_calls:0,new_gradient_calls:0,new_H:0,
 proof_scope:"Sufficient same native table after future Q24 rounding under original C/clip and law; not strict NDU improvement.",
 protocol_required_before_any_candidate:true
};
}