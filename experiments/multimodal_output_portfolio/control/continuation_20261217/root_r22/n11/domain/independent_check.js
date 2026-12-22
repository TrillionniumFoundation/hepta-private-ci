function peerGlobalDomain(compact, assessment, received) {
  const checks=[];
  function need(ok,name){checks.push({name,passed:!!ok}); if(!ok)throw Error(name);}
  const abs=x=>x<0n?-x:x;
  function rat(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("denominator");if(d<0n){n=-n;d=-d;}let a=abs(n),b=d;while(b){const r=a%b;a=b;b=r;}return[n/a,d/a];}
  const cv=x=>rat(x[0],x[1]),add=(x,y)=>rat(x[0]*y[1]+y[0]*x[1],x[1]*y[1]),neg=x=>[-x[0],x[1]],sub=(x,y)=>add(x,neg(y)),mul=(x,y)=>rat(x[0]*y[0],x[1]*y[1]),div=(x,y)=>rat(x[0]*y[1],x[1]*y[0]),less=(x,y)=>x[0]*y[1]<y[0]*x[1],le=(x,y)=>!less(y,x),eq=(x,y)=>x[0]*y[1]===y[0]*x[1],p=x=>x.map(String),sum=xs=>xs.reduce(add,rat(0)),square=x=>mul(x,x);
  function f32(hex){const word=BigInt("0x"+hex.match(/../g).reverse().join(""));const sign=word>>31n?-1n:1n;const e=Number((word>>23n)&255n);if(e===255)throw Error("nonfinite");const m=(word&8388607n)+(e===0?0n:8388608n),k=e===0?-149:e-150;return k>=0?rat(sign*(m<<BigInt(k))):rat(sign*m,1n<<BigInt(-k));}
  const words=compact.origin_policy_f32_hex.match(/.{8}/g).map(f32),rows=[];
  need(words.length===115,"independent115worddecode");
  need(eq(cv(compact.original_radius_squared),rat(1,64)),"originalR2");
  for(let a=0;a<5;a++){let lower=words[110+a],upper=words[110+a];for(let j=0;j<16;j++){const w=words[a*22+j],v=rat(abs(w[0]),w[1]);lower=sub(lower,v);upper=add(upper,v);}const t0=words[a*22+16],t1=words[a*22+17];lower=add(lower,less(t0,t1)?t0:t1);upper=add(upper,less(t0,t1)?t1:t0);for(let j=18;j<22;j++){lower=add(lower,words[a*22+j]);upper=add(upper,words[a*22+j]);}rows.push({action:a,lower:p(lower),upper:p(upper)});need(eq(lower,cv(received.origin_preactivation_full_h_box[a].lower))&&eq(upper,cv(received.origin_preactivation_full_h_box[a].upper)),"independentoriginbox"+a);need(a<4?le(rat(-6472,1000000),lower)&&le(upper,rat(-5328,1000000)):le(rat(1021313,1000000),lower),"coarseoriginbox"+a);}
  // Forty-term exact rational enclosure with a separate outward 24-decimal grid.
  const grid=10n**24n;
  function down(x){const v=mul(x,rat(grid)),q=v[0]/v[1];return rat(q-(v[0]<0n&&v[0]%v[1]!==0n?1n:0n),grid);}
  const up=x=>neg(down(neg(x)));
  function expBounds(x){if(less(x,rat(0))){const [l,h]=expBounds(neg(x));return[down(div(rat(1),h)),up(div(rat(1),l))];}if(!le(x,rat(3)))throw Error("exp domain");let t=rat(1),s=rat(1);for(let k=1;k<=40;k++){t=div(mul(t,x),rat(k));s=add(s,t);}const t41=div(mul(t,x),rat(41)),tail=div(t41,sub(rat(1),div(x,rat(42))));return[down(s),up(add(s,tail))];}
  function tanhBounds(x){const e=expBounds(mul(rat(2),x));const f=z=>div(sub(z,rat(1)),add(z,rat(1)));return[down(f(e[0])),up(f(e[1]))];}
  const ellLo=mul(rat(3,2),tanhBounds(rat(-6472,1000000))[0]),ellHi=mul(rat(3,2),tanhBounds(rat(-5328,1000000))[1]),ellStop=mul(rat(3,2),tanhBounds(rat(1021313,1000000))[0]);
  const denLo=add(mul(rat(3),expBounds(sub(ellLo,ellHi))[0]),expBounds(sub(ellStop,ellHi))[0]);
  need(less(rat(619,100),denLo),"independent40termD0lower");
  need(eq(add(add(rat(16),rat(1)),add(rat(4),rat(1))),rat(22)),"feature22includesbias");
  need(eq(mul(mul(rat(22),rat(1,64)),rat(9,2)),rat(99,64)),"sharedparameterlogoddsradius");
  need(less(rat(99,64),square(rat(311,250))),"dropstrict1.244");
  need(less(expBounds(rat(311,250))[1],rat(347,100)),"independent40termexp1.244");
  const odds=div(rat(347,100),rat(619,100)),pu=div(odds,add(rat(1),odds));
  need(eq(pu,rat(347,966)),"oddsprobabilityconversion");
  need(less(pu,rat(4,11)),"legacyfloor11pbelow4");
  const continuous=div(add(rat(1),mul(rat(11),pu)),rat(16)),fine=add(continuous,rat(11,1n<<64n));
  need(less(continuous,rat(5,16))&&less(fine,rat(5,16)),"bothnonHamiltonphysicalcaps");
  need(eq(continuous,cv(received.continuous_upper))&&eq(fine,cv(received.fine64_upper)),"samephysicaluppers");
  const noRef=(u0,u1,s)=>add(mul(sub(rat(1),u1),sub(rat(1),u0)),mul(s,u1));
  need(eq(noRef(rat(3,4),rat(3,4),rat(1,16)),rat(7,64)),"coverageonlycoarsenorefine");
  const alpha=noRef(rat(5,16),rat(5,16),rat(1,16));
  need(eq(alpha,rat(63,128))&&eq(alpha,cv(received.two_event_unmodified_modality_mass_lower)),"globalcapnorefine63over128");
  const top1=rat(49,64),top2=rat(45,64),s=rat(3,4),mean=add(mul(s,top1),mul(sub(rat(1),s),top2)),variance=mul(mul(s,sub(rat(1),s)),square(sub(top1,top2))),rhs=sub(mean,div(variance,rat(4)));
  need(eq(mean,rat(3,4))&&eq(variance,rat(3,4096))&&eq(rhs,rat(12285,16384)),"independenttightcontinuationcapRHS");
  const h=x=>add(mul(rat(9,8),x),div(mul(square(x),x),rat(64))),cap=received.original_NDU_continuation_cap.map(cv);
  need(le(h(cap[0]),rhs)&&le(rhs,h(cap[1]))&&le(sub(cap[1],cap[0]),rat(1,1n<<80n)),"cap80enclosure");
  function q32(x){if(less(x,rat(0)))throw Error("negative lower");const y=mul(x,rat(1n<<32n)),k=y[0]/y[1],r=y[0]%y[1];return rat(k+(2n*r>y[1]||(2n*r===y[1]&&k%2n===1n)?1n:0n),1n<<32n);}
  const cases=[];
  for(let c=0;c<8;c++){const fs=assessment.laws.legacy_hamilton16.quality.filter(x=>x.context===c);need(fs.length===4&&fs.every((x,i)=>x.modality===i),"originalfloororder"+c);const lower=fs.map(x=>{const b=sub(rat(1),div(sub(rat(1),cv(x.floor)),alpha));return less(b,rat(0))?rat(0):b;});const min=lower.reduce((a,b)=>less(a,b)?a:b),joint=add(div(sum(lower),rat(8)),div(min,rat(2))),phi=q32(sub(joint,rat(5,32))),gap=sub(phi,cap[1]);need(less(rat(0),gap),"strictrootgap"+c);need(eq(phi,cv(received.cases[c].root_Q32_phi_lower))&&eq(gap,cv(received.cases[c].strict_gap_over_NDU_cap)),"independentrootbounds"+c);cases.push({context:c,root_phi_lower:p(phi),gap:p(gap)});}
  const theoretical_softmax_slack=sub(rat(4,11),pu),physical_slack=sub(rat(5,16),fine);
  return{schema:"N11.global-domain-independent-algebra-peer.v1",status:"EXACT_REAL_ONLY",checks:checks.length,rows:checks,origin_boxes:rows,cases,softmax_slack_to_4over11:p(theoretical_softmax_slack),all_three_laws_sufficient_uniform_error_strict_bound:p(sub(theoretical_softmax_slack,rat(16,1n<<64n))),fine64_physical_slack:p(physical_slack),bridge_proved:false,native_runs:0,model_runs:0};
}
return peerGlobalDomain;