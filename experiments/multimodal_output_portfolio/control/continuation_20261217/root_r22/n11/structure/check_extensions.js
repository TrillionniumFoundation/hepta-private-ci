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

function structuralProtocolPrimitives(floors,cap80){
 const {F,add,sub,mul,div,eq,le,sum,pair,value}=rationalTools(),q=x=>F(...x),one=F(1),zero=F(0);let checks=0;
 const check=(x,m)=>{checks++;if(!x)throw Error(m)},pow=(x,n)=>{let r=one;for(let i=0;i<n;i++)r=mul(r,x);return r};
 function rnd(x){const t=mul(x,F(1n<<32n)),n=t[0]/t[1],r=t[0]%t[1];check(x[0]>=0n,"positive endpoint");return F(n+(2n*r>t[1]||2n*r===t[1]&&n%2n!==0n?1n:0n),1n<<32n)}
 const h=x=>add(mul(F(9,8),x),div(mul(mul(x,x),x),F(64)));
 function inv(rhs){let lo=0n,hi=1n<<80n,grid=hi;while(hi-lo>1n){const mid=(lo+hi)>>1n;if(le(h(F(mid,grid)),rhs))lo=mid;else hi=mid}const z=F(eq(h(F(lo,grid)),rhs)?lo:hi,grid);check(le(rhs,h(z)),"outward inverse upper");return z}
 function cap(fees){let v=rnd(sub(one,fees.at(-1)));for(let d=fees.length-2;d>=1;d--){const s=rnd(sub(one,fees[d])),out=[F(1,16),F(3,4)].map(p=>sub(add(mul(p,s),mul(sub(one,p),v)),div(mul(mul(p,sub(one,p)),mul(sub(s,v),sub(s,v))),F(4))));v=inv(le(out[0],out[1])?out[1]:out[0])}return v}
 const ff=floors.map(row=>row.map(q)),baseFees=[F(5,32),F(15,64),F(19,64)],oldcap=cap(baseFees);check(eq(oldcap,q(cap80[1])),"original exact80 cap reproduced");
 function lower(r){return ff.map((row,slot)=>{const qs=row.map(f=>{const x=sub(one,div(sub(one,f),r));return le(zero,x)?x:zero}),mn=qs.reduce((a,b)=>le(a,b)?a:b),Q=add(div(sum(qs),F(8)),div(mn,F(2))),phi=rnd(sub(Q,baseFees[0]));return{slot,root_phi_lower:pair(phi),approx:value(phi)}})}
 const scenarios=[];
 for(let H=1;H<=16;H++){let r=one;for(let j=0;j<H;j++)r=add(F(1,16),mul(F(5,8),r));const closed=add(F(1,6),mul(F(5,6),pow(F(5,8),H)));check(eq(r,closed),"longer-horizon closed form");
 if(H>=2){const fees=[baseFees[0],baseFees[1],...Array(H-1).fill(baseFees[2])],c=cap(fees),rows=lower(r);scenarios.push({kind:"single_modality",H,no_update_lower:pair(r),relaxed_continuation_cap:pair(c),cap_approx:value(c),root_floor_rows:rows,not_excluded_slots:rows.filter(x=>le(q(x.root_phi_lower),c)&&!eq(q(x.root_phi_lower),c)).map(x=>x.slot)})}}
 let r=one;for(let H=1;H<=16;H++){r=add(F(1,16),mul(zero,r));check(eq(r,F(1,16)),"all-modal forward no-update mass");}
 const joint=lower(F(1,16));scenarios.push({kind:"all_modal_forward",H:2,no_update_lower:["1","16"],relaxed_continuation_cap:pair(oldcap),cap_approx:value(oldcap),root_floor_rows:joint,not_excluded_slots:joint.filter(x=>le(q(x.root_phi_lower),oldcap)&&!eq(q(x.root_phi_lower),oldcap)).map(x=>x.slot)});
 const limitRows=lower(F(1,6)),allHBlocked=limitRows.filter(x=>le(oldcap,q(x.root_phi_lower))).map(x=>x.slot);check(allHBlocked.includes(0),"slot0 blocked even at infinite-horizon no-update limit under original fee lower bounds");
 const unrounded=F(2,3),rounded=rnd(unrounded);check(le(unrounded,rounded)&&!eq(unrounded,rounded),"nondyadic fee can round quality endpoint upwards");
 return{schema:"raw-structural-preflight-primitives.v1",checks,old_cap:pair(oldcap),nondyadic_fee_rounding_counterexample:{fee:["1","3"],unrounded:pair(unrounded),Q32_endpoint:pair(rounded),positive_difference:pair(sub(rounded,unrounded))},scenarios,infinite_horizon_quality_relaxation:{no_update_mass_lower:["1","6"],root_floor_rows:limitRows,all_finite_horizons_blocked_slots:allHBlocked,comparison_cap:pair(oldcap),assumption:"Original depth1/2 cumulative fee lower bounds and nonnegative-domain recursive NDU remain; any deeper continuation is at most the original depth2 quality/fee ceiling."},scope:["Exact algebra and finite upper envelopes only; no raw/model/optimizer/native execution.","Longer horizons use optimistic cumulative fee lower bound19/64 after depth2. Their actual physical pricing and normalized time-feature source are pending.","Joint-forward old price vector is an explicitly conditional optimistic envelope, not an asserted actual cost of joint outputs.","A slot not excluded by the upper envelope is not a reachable model or a candidate success.","No native F32 uniform policy error bound is proved."]};
}
return structuralProtocolPrimitives;
