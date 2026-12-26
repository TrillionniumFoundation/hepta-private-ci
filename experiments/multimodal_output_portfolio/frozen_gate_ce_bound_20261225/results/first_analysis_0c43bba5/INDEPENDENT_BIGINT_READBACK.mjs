function verifySavedLaw(input, result) {
 const started=Date.now();
 const abs=x=>x<0n?-x:x;
 const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;};
 const rat=(n,d=1n)=>{if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return [n/g,d/g];};
 const plus=(a,b)=>rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const minus=(a,b)=>rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const times=(a,b)=>rat(a[0]*b[0],a[1]*b[1]);
 const divide=(a,b)=>rat(a[0]*b[1],a[1]*b[0]);
 const cmp=(a,b)=>{const n=a[0]*b[1]-b[0]*a[1];return n<0n?-1:n>0n?1:0;};
 const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
 const zero=[0n,1n],one=[1n,1n],two=[2n,1n],four=[4n,1n];
 const word=x=>{
  if(typeof x!=="number"||!Number.isFinite(x))throw Error("finite F64 required");
  const a=new ArrayBuffer(8),v=new DataView(a);v.setFloat64(0,x,false);
  const h=v.getUint32(0,false),l=v.getUint32(4,false),e=(h>>>20)&2047;
  let m=(BigInt(h&1048575)<<32n)|BigInt(l);
  if(e!==0)m|=1n<<52n;
  if(h>>>31)m=-m;
  const p=e===0?-1074:e-1075;
  return p>=0?rat(m<<BigInt(p)):rat(m,1n<<BigInt(-p));
 };
 const read=q=>rat(BigInt(q.numerator),BigInt(q.denominator));
 const requireSame=(a,b,label)=>{if(!same(a,b))throw Error("exact mismatch "+label);};
 const cache=new Map();let exponentialRequests=0,advances=0;
 const scale=1n<<96n;
 const exp=z=>{
  exponentialRequests++;
  const key=z[0]+"/"+z[1];if(cache.has(key))return cache.get(key);
  const y=[abs(z[0]),z[1]];if(cmp(y,[8n,1n])>0)throw Error("registered exponential bound");
  if(y[0]===0n){const v=[one,one];cache.set(key,v);return v;}
  let term=one,total=one;
  for(let k=1;k<=64;k++){term=divide(times(term,y),[BigInt(k),1n]);total=plus(total,term);advances++;}
  const following=divide(times(term,y),[65n,1n]);
  let lo=total,hi=plus(total,divide(following,minus(one,divide(y,[66n,1n]))));
  if(z[0]<0n){const oldLo=lo;lo=divide(one,hi);hi=divide(one,oldLo);}
  const a=lo[0]*scale,b=hi[0]*scale;
  lo=rat(a/lo[1],scale);hi=rat((b+hi[1]-1n)/hi[1],scale);
  if(cmp(lo,hi)>0)throw Error("reversed interval");
  const v=[lo,hi];cache.set(key,v);return v;
 };
 const groups=Array.from({length:2},()=>({stop20:[],query37:[]}));
 if(input.passed!==true||input.joint_law.atoms.length!==180)throw Error("input admission");
 const keys=new Set();
 for(const row of input.joint_law.atoms){
  const [i,b,y,t,w,work,reward]=row,key=[i,b,y,t].join(",");
  if(row.length!==7||!Number.isInteger(i)||i<0||i>1||!Number.isInteger(b)||b<0||b>2||
     !Number.isInteger(y)||y<0||y>2||!Number.isInteger(t)||t<0||t>9||keys.has(key))throw Error("support");
  keys.add(key);
  if(work!==(b===0?20:37))throw Error("charge");
  const mass=word(w),r=word(reward);if(cmp(mass,zero)<=0)throw Error("mass");
  groups[i][b===0?"stop20":"query37"].push([mass,r]);
 }
 let bestLo=zero,bestHi=zero,stopLo=zero,stopHi=zero,dominance=true;
 const contextProofs=[];
 for(let i=0;i<2;i++){
  const current={};
  for(const action of ["stop20","query37"]){
   let mass=zero,lo=zero,hi=zero;
   for(const [w,r] of groups[i][action]){
    mass=plus(mass,w);
    const bounds=exp(times([-4n,1n],r));lo=plus(lo,times(w,bounds[0]));hi=plus(hi,times(w,bounds[1]));
   }
   lo=divide(lo,mass);hi=divide(hi,mass);current[action]=[lo,hi];
   const saved=result.contexts[i][action];
   requireSame(mass,read(saved.saved_action_mass_before_normalization),"group mass");
   requireSame(lo,read(saved.normalized_conditional_moment.lower),"action lower");
   requireSame(hi,read(saved.normalized_conditional_moment.upper),"action upper");
  }
  const [sl,su]=current.stop20,[ql,qu]=current.query37;
  const dominated=cmp(ql,su)>0;dominance=dominance&&dominated;
  if(dominated!==result.contexts[i].query_strictly_dominated_for_external_ce)throw Error("dominance");
  requireSame(minus(ql,su),read(result.contexts[i].query_minus_stop_moment.lower),"query-stop lower");
  requireSame(minus(qu,sl),read(result.contexts[i].query_minus_stop_moment.upper),"query-stop upper");
  bestLo=plus(bestLo,cmp(sl,ql)<=0?sl:ql);bestHi=plus(bestHi,cmp(su,qu)<=0?su:qu);
  stopLo=plus(stopLo,sl);stopHi=plus(stopHi,su);
  contextProofs.push({context:i,query_strictly_dominated:dominated});
 }
 bestLo=divide(bestLo,two);bestHi=divide(bestHi,two);
 stopLo=divide(stopLo,two);stopHi=divide(stopHi,two);
 const factor=exp(times([-4n,1n],word(.0005)));
 const baseLo=times(factor[0],stopLo),baseHi=times(factor[1],stopHi);
 const gapLo=minus(bestLo,baseHi),gapHi=minus(bestHi,baseLo);
 for(const [name,lo,hi] of [["best_free_gate_moment",bestLo,bestHi],["static_bypass_moment",baseLo,baseHi],["gate_best_minus_bypass_moment",gapLo,gapHi]]){
  requireSame(lo,read(result[name].lower),name+" lower");requireSame(hi,read(result[name].upper),name+" upper");
 }
 const excluded=cmp(gapLo,zero)>0;
 if(result.outcome!==(excluded?"all_gate_choices_excluded_on_declared_law":"not_excluded_by_fixed_bound"))throw Error("classification");
 if(result.all_contexts_query_dominated!==dominance)throw Error("all-context comparison");
 for(const [name,value] of [["atoms",keys.size],["exponential_requests",exponentialRequests],["unique_exponentials",cache.size],["series_advances",advances]])if(result.counts[name]!==value)throw Error("count "+name);
 return {schema:"hepta.saved-law-independent-js-readback.v1",passed:true,arithmetic:"independently implemented ECMAScript BigInt rational arithmetic; binary64 decoded from exact DataView words; no original Python imports",exact_all_action_moments_and_normalizations_match:true,exact_all_interval_products_minima_and_gap_match:true,contexts:contextProofs,strict_gap_lower_positive:excluded,gap_lower:{numerator:gapLo[0].toString(),denominator:gapLo[1].toString()},original_counts:result.counts,additional_readback_exponential_requests:exponentialRequests,additional_readback_unique_enclosures:cache.size,additional_readback_series_advances:advances,new_model_calls:0,new_data:0,original_graph_replays:0,elapsed_ms:Date.now()-started,scope:"declared normalized saved-atom law only; display log/float values are not used in comparisons"};
}
