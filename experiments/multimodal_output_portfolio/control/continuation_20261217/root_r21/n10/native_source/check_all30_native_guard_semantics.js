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

function checkNativeAll30Semantics(material,target){
 const {F,add,sub,mul,div,eq,le,sum,pair,value,words}=rationalTools();
 const gamma=F(1,4096);let checks=0,rowChecks=0;
 const need=(x,msg)=>{checks++;if(!x)throw Error(msg);};
 function f32hex(p){
  const b=new ArrayBuffer(20),d=new DataView(b);p.forEach((x,i)=>d.setFloat32(4*i,value(x),true));
  return [...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,"0")).join("");
 }
 function evalAll(raw,counts){
  const f=words(raw).exact,p=f.map(x=>div(x,sum(f))),quota=p.map(x=>mul(F(11),x));
  const fl=quota.map(x=>Number(x[0]/x[1])),rem=quota.map((x,a)=>sub(x,F(fl[a])));
  const left=11-fl.reduce((a,b)=>a+b,0),order=[0,1,2,3,4].sort((a,b)=>{
   const d=sub(rem[a],rem[b]);return d[0]>0n?-1:d[0]<0n?1:a-b;
  });
  const award=order.slice(0,left),actual=fl.map((x,a)=>1+x+Number(award.includes(a)));
  const actualMask=award.reduce((s,a)=>s|(1<<a),0),countOK=actual.every((x,a)=>x===counts[a]);
  let direct=countOK&&rem.every(x=>le(gamma,x)&&le(x,sub(F(1),gamma)));
  for(const a of award)for(let b=0;b<5;b++)if(!award.includes(b))direct=direct&&le(gamma,sub(rem[a],rem[b]));
  const passing=[];
  for(let mask=1;mask<=30;mask++){
   const floor=counts.map((x,a)=>x-1-((mask>>>a)&1)),r=p.map((x,a)=>sub(mul(F(11),x),F(floor[a]))),v=[];
   for(const x of r)v.push(sub(x,gamma),sub(sub(F(1),gamma),x));
   for(let a=0;a<5;a++)if(mask&(1<<a))for(let b=0;b<5;b++)if(!(mask&(1<<b)))v.push(sub(sub(r[a],r[b]),gamma));
   rowChecks+=v.length;
   if(v.every(x=>le(F(0),x)))passing.push(mask);
  }
  need(JSON.stringify(passing)===JSON.stringify(direct?[actualMask]:[]),"all30 union equals direct Hamilton guarded count membership");
  return{passing,actual,actualMask,countOK};
 }
 const patterns=[...new Map(target.cells.map(c=>[c.counts.join(","),c.counts])).values()],witnesses=[];
 need(patterns.length===3,"three actual target count patterns");
 for(const counts of patterns)for(let mask=1;mask<=30;mask++){
  const m=[0,1,2,3,4].reduce((n,a)=>n+((mask>>>a)&1),0),floor=counts.map((x,a)=>x-1-((mask>>>a)&1));
  const p=floor.map((f,a)=>div(add(F(f),F(mask&(1<<a)?3*m+5:3*m,20)),F(11))),raw=f32hex(p),r=evalAll(raw,counts);
  need(r.countOK&&r.passing.length===1&&r.passing[0]===mask,"each of all30 cells survives this explicit F32 witness rounding");
  witnesses.push({counts,expected_mask:mask,synthetic_probability_F32_hex:raw,passing_masks:r.passing});
 }
 const anchor=[];
 for(let i=0;i<72;i++){
  const r=evalAll(material.nodes[i].anchor_policy_f32_hex,target.cells[i].counts);
  need(!r.countOK&&r.passing.length===0,"every inherited actualzero actor rejected for the changed count target");
  anchor.push({index:i,actual_counts:r.actual,target_counts:target.cells[i].counts,union_pass:false});
 }
 need(rowChecks===(90+72)*460,"all exact native-style original guard rows checked");
 return{schema:"N10.independent-all30-native-guard-functional-check.v1",success:true,checks,exact_guard_rows_checked:rowChecks,
  synthetic_F32_probability_witnesses:90,real_ball_reachability_of_synthetic_witnesses_claimed:false,
  all30_masks_exercised_per_actual_target_pattern:true,inherited_actual_anchor_rows_rejected:72,
  direct_Hamilton_guard_equivalence:true,uniform_actual_F32_roundoff_bridge_proved:false,
  optimizer_calls:0,new_actual_model_calls:0,native_jobs:0,cloud_jobs:0,witnesses,anchor};
}
