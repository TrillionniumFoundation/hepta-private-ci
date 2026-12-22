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

function certifyAliasAwareTailRatios(material,derivative){
 const {F,add,sub,mul,div,eq,le,sum,pair,value}=rationalTools(),f=x=>F(...x);let checks=0;
 const check=(v,m)=>{checks++;if(!v)throw Error(m);},rowsByLeaf=new Map(derivative.rows.map(x=>[x.context+":"+x.leaf,x])),groups=new Map();
 for(const x of material.actual_feature_report.features.filter(x=>!x.early)){const k=x.features_f64.join(",");if(!groups.has(k))groups.set(k,[]);groups.get(k).push(x);}
 const out=[];let physicalLeaves=0;
 for(const [key,features]of groups){
  const rows=features.map(x=>{const ls=material.contexts[x.context].leaves.filter(l=>l.depth===2&&l.path[2]===3&&l.payload_ids[3]===x.payload_id);check(ls.length===1,"one actual terminal video leaf per head observation");const leaf=ls[0],d=rowsByLeaf.get(x.context+":"+leaf.leaf);check(d&&d.terminal_video_leaf&&d.smooth_video_joint_quality_slope!==null,"original smooth joint-quality branch");physicalLeaves++;return{leaf,d,context:x.context,payload_id:x.payload_id};});
  check(new Set(rows.map(x=>x.context)).size===1,"actual feature aliases share a fixed target context");
  for(const x of rows)check(eq(f(x.leaf.qualities[3]),f(rows[0].leaf.qualities[3])),"actual video quality identical within output alias");
  const w=rows.map(x=>mul(f(x.d.physical_mass),f(x.d.smooth_video_joint_quality_slope))),M=sum(w),lo=div(sum(rows.map((x,i)=>mul(w[i],f(x.d.NDU_per_mean_derivative_interval[0])))),M),hi=div(sum(rows.map((x,i)=>mul(w[i],f(x.d.NDU_per_mean_derivative_interval[1])))),M);
  check(le(F(0),M)&&!eq(F(0),M),"positive common-quality mean derivative");
  out.push({members:rows.map(x=>({context:x.context,leaf:x.leaf.leaf,payload_id:x.payload_id})),mean_derivative_wrt_common_video_quality:pair(M),NDU_per_mean_derivative_interval:[pair(lo),pair(hi)],approximate_ratio:[value(lo),value(hi)]});
 }
 check(groups.size===92&&physicalLeaves===128,"complete actual terminal alias grouping");
 const low=out.reduce((a,b)=>le(f(a.NDU_per_mean_derivative_interval[1]),f(b.NDU_per_mean_derivative_interval[1]))?a:b),high=out.reduce((a,b)=>le(f(a.NDU_per_mean_derivative_interval[0]),f(b.NDU_per_mean_derivative_interval[0]))?b:a),ratio=div(f(high.NDU_per_mean_derivative_interval[0]),f(low.NDU_per_mean_derivative_interval[1]));
 check(le(F(1001,1000),ratio)&&!eq(F(1001,1000),ratio),"alias-aware marginal preference reversal window");
 const deltaRatio=mul(F(1001,1000),div(f(high.mean_derivative_wrt_common_video_quality),f(low.mean_derivative_wrt_common_video_quality)));
 return {schema:"hepta-n11-alias-aware-video-tail-derivative-conditions-v1",checks,original_terminal_video_rows:128,exact_feature_alias_groups:92,all_aliases_inside_one_actual_target_context:true,groups:out,
  low_ratio_group:low,high_ratio_group:high,certified_high_over_low_ratio_lower:pair(ratio),approximate_high_over_low:value(ratio),
  conditional_example:{mean_gain_A_over_B:["1001","1000"],common_quality_gain_A_over_B:pair(deltaRatio),
   description:"If the original shared generator can realize sufficiently small nonnegative quality improvements in these respective complete output-alias groups while preserving all other original gates and outcomes, mean prefersA but NDU prefersB to first order. No such parameter pair has been produced here."},
  limitations:["Output aliases are respected, but92 quality directions are still not independently controllable by shared17-parameter head rows.","These are derivatives of the utility functional at the actual Q32 data, not derivatives of the hard F32/codec/Q32 parameter map.","Finite generated events require exact realized objective intervals, original parameter-ball and native checks; a derivative inequality is not an empirical advantage."],
  new_actual_target_optimizer_trajectories:0,new_model_calls:0,new_native_runs:0,new_cloud_runs:0};
}
return certifyAliasAwareTailRatios;
