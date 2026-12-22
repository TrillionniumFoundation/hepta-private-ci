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

function certifyRawQualityDomain(compact,assessment,cap) {
 const {F,add,sub,mul,div,square,eq,le,sum,pair,value,words}=rationalTools();
 const f=x=>F(...x),one=F(1),zero=F(0),neg=x=>F(-x[0],x[1]),lt=(a,b)=>le(a,b)&&!eq(a,b),abs=x=>x[0]<0n?neg(x):x;
 let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error(m)};
 const scale=10n**18n,claims=[];
 function floor(x){const q=x[0]/x[1];return x[0]<0n&&x[0]%x[1]!==0n?q-1n:q}
 const down=x=>F(floor(mul(x,F(scale))),scale),up=x=>neg(down(neg(x)));
 function expI(x){need(le(F(-3),x)&&le(x,F(3)),"bounded exponential argument");
  if(x[0]<0n){const e=expI(neg(x));return[down(div(one,e[1])),up(div(one,e[0]))]}
  let term=one,total=one;for(let k=1;k<=32;k++){term=div(mul(term,x),F(k));total=add(total,term)}
  const next=div(mul(term,x),F(33)),tail=div(next,sub(one,div(x,F(34))));
  const result=[down(total),up(add(total,tail))];claims.push({x:pair(x),interval:result.map(pair),terms:32});
  return result;
 }
 function tanhI(x){const e=expI(mul(F(2),x)),t=y=>div(sub(y,one),add(y,one));return[down(t(e[0])),up(t(e[1]))]}
 need(eq(f(compact.original_radius_squared),F(1,64)),"original full sphere");
 const w=words(compact.origin_policy_f32_hex).exact;need(w.length===115,"whole original115 policy");
 const nsLo=F(-6472,1000000),nsHi=F(-5328,1000000),stopLo=F(1021313,1000000),box=[];
 for(let a=0;a<5;a++){const row=w.slice(22*a,22*a+22),base=add(w[110+a],sum(row.slice(18,22))),h=sum(row.slice(0,16).map(abs)),tLo=le(row[16],row[17])?row[16]:row[17],tHi=le(row[16],row[17])?row[17]:row[16],lo=sub(add(base,tLo),h),hi=add(add(base,tHi),h);
 need(a<4?le(nsLo,lo)&&le(hi,nsHi):le(stopLo,lo),"all-state origin preactivation box");
 box.push({action:a,lower:pair(lo),upper:pair(hi)});
 }

 const threeHalves=F(3,2),ellLo=mul(threeHalves,tanhI(nsLo)[0]),ellHi=mul(threeHalves,tanhI(nsHi)[1]),ellStopLo=mul(threeHalves,tanhI(stopLo)[0]);
 const D0lo=add(mul(F(3),expI(sub(ellLo,ellHi))[0]),expI(sub(ellStopLo,ellHi))[0]);
 need(le(F(619,100),D0lo),"uniform origin denominator at least6.19");
 const featureNormSquared=F(22),logOddsGradientSquared=F(9,2),dropSquared=mul(mul(featureNormSquared,F(1,64)),logOddsGradientSquared),drop=F(311,250);
 need(eq(dropSquared,F(99,64))&&lt(dropSquared,square(drop)),"whole shared ball logodds change below1.244");
 const dropExp=expI(drop)[1];need(lt(dropExp,F(347,100)),"exp1.244 below3.47");
 const policyUpper=F(347,966),u=F(5,16),continuousUpper=div(add(one,mul(F(11),policyUpper)),F(16)),fineUpper=add(continuousUpper,F(11,1n<<64n));
 need(lt(policyUpper,F(4,11)),"Hamilton11 floor at most3");
 need(lt(continuousUpper,u)&&lt(fineUpper,u),"continuous and fine64 physical probabilities below5/16");
 const s0=F(1,16),alpha=add(square(sub(one,u)),mul(s0,u));
 need(eq(alpha,F(63,128)),"two event no-refinement probability lower bound");
 const h=x=>add(mul(F(9,8),x),div(mul(square(x),x),F(64))),ci=cap.map(f),rhs=F(12285,16384);
 need(le(h(ci[0]),rhs)&&le(rhs,h(ci[1]))&&le(sub(ci[1],ci[0]),F(1,1n<<80n)),"same original NDU cap80");
 const base=assessment.laws.legacy_hamilton16.quality;need(base.length===32,"original32 quality floors");
 for(const name of ["legacy_hamilton16","continuous_q","fine64_q"]){const q=assessment.laws[name].quality;need(q.length===32,"whole law quality rows");for(let i=0;i<32;i++)need(q[i].context===base[i].context&&q[i].modality===base[i].modality&&eq(f(q[i].floor),f(base[i].floor)),"all three laws share literal floors");}
 const grid=1n<<32n;
 function round32(x){need(x[0]>=0n,"nonnegative root reward lower bound");const t=mul(x,F(grid)),q=t[0]/t[1],r=t[0]%t[1];return F(q+(2n*r>t[1]||2n*r===t[1]&&q%2n!==0n?1n:0n),grid)}
 const cases=[];

 for(let c=0;c<8;c++){const rows=base.filter(x=>x.context===c);need(rows.length===4&&rows.every((x,i)=>x.modality===i),"ordered original context floors");
 const floors=rows.map(x=>f(x.floor));for(const x of floors)need(le(zero,x)&&le(x,one),"quality range");
 const lower=floors.map(x=>{const y=sub(one,div(sub(one,x),alpha));return le(zero,y)?y:zero});
 const mn=lower.reduce((a,b)=>le(a,b)?a:b),joint=add(div(sum(lower),F(8)),div(mn,F(2))),reward=sub(joint,F(5,32)),phi=round32(reward),gap=sub(phi,ci[1]);
 need(lt(zero,gap),"every original floor slot excludes NDU-root-continue band");
 cases.push({context:c,literal_floor:floors.map(pair),required_root_modality_quality_lower:lower.map(pair),root_joint_quality_lower:pair(joint),root_reward_lower:pair(reward),root_Q32_phi_lower:pair(phi),root_phi_lower_approx:value(phi),strict_gap_over_NDU_cap:pair(gap),gap_approx:value(gap)});
 }
 const minimum=cases.reduce((a,b)=>le(f(a.strict_gap_over_NDU_cap),f(b.strict_gap_over_NDU_cap))?a:b);
 return {schema:"raw-difficulty-original-floor-real-domain-certificate.v1",checks,status:"EXACT_REAL_POLICY_OBSTRUCTION_NATIVE_F32_BRIDGE_UNPROVED",origin_preactivation_full_h_box:box,feature_norm_squared_bound:pair(featureNormSquared),logodds_gradient_squared_bound:pair(logOddsGradientSquared),whole_original_ball_squared:["1","64"],drop_squared:pair(dropSquared),drop_upper:pair(drop),origin_denominator_lower:pair(D0lo),exp_drop_upper:pair(dropExp),nonstop_softmax_probability_upper:pair(policyUpper),three_law_nonstop_physical_probability_upper:pair(u),continuous_upper:pair(continuousUpper),fine64_upper:pair(fineUpper),two_event_unmodified_modality_mass_lower:pair(alpha),original_NDU_continuation_cap:cap,all_eight_literal_floor_slots_excluded:true,cases,minimum_gap_context:minimum.context,minimum_gap:minimum.strict_gap_over_NDU_cap,transcendental_enclosures:claims,
 assumptions:["All four modalities requested; original full115 policy centered at theta0 and total parameter radius1/8.","For each candidate, all states h16 lie in[-1,1], t in[0,1]; use exact-real linear/tanh/softmax policy.","The original two-event tree replaces only the selected modality output; an unselected modality keeps that candidate's root payload.","Original three allocation laws, original literal32 floors, fee5/32,15/64,19/64, jointquality, Q32 and recursive NDU are unchanged.","The statement is pointwise for every candidate; it does not require the root payload to be frozen across different candidates."],
 exclusions:["No uniform error bridge for actual native F32 matmul/tanh/softmax is proved.","No claim that the full Hepta research concept is impossible, or that another action/horizon/latent-control protocol has the same obstruction.","No new raw inputs, encoder evaluations, parameter candidates, model runs, optimization or native/remote execution."]};
}
return certifyRawQualityDomain;
