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
function buildGuardedCountUnionTarget(m,ranking,bound){
 const{F,add,sub,mul,div,eq,le,pair}=rationalTools();
 let checks=0;function need(v,s){checks++;if(!v)throw Error(s);}
 const choice=ranking.frozen_next_proposal_target;
 need(choice.catalogue_id==="root_8_child_4"&&JSON.stringify(choice.root_event)==="[1,4]"&&
 JSON.stringify(choice.child_event)==="[0,4]","complete catalogue winner frozen");
 const pLower=F(...bound.conclusion.each_nonstop_probability_at_least),guard=F(1,4096);
 need(eq(pLower,F(16,175)),"certified fixed real-chart lower bound");
 const cells=[],groups=new Map(),signatureByGroup=new Map();
 for(let index=0;index<72;index++){
  const node=m.nodes[index],event=node.node===0?choice.root_event:choice.child_event,k=node.anchor_counts.slice();
  k[event[0]]--;k[event[1]]++;
  need(JSON.stringify(k)===JSON.stringify(choice.all72_target_counts[index]),"original complete selected count table");
  need(k[4]===7&&JSON.stringify(k.slice(0,4).sort((a,b)=>a-b))==="[2,2,2,3]","derived one3 three2 stop7 shape");
  const legal=[],kept=[],removed=[];
  for(let mask=1;mask<31;mask++){
   const floor=k.map((v,a)=>v-1-((mask>>a)&1));
   if(floor.some(v=>v<0))continue;
   legal.push(mask);
   const witnesses=[];
   for(let a=0;a<4;a++){
    const upper=div(sub(F(floor[a]+1),guard),F(11));
    if(!le(pLower,upper))witnesses.push(a);
   }
   if(witnesses.length)removed.push({mask,contradictory_nonstop_actions:witnesses});
   else kept.push(mask);
  }
  need(legal.length===30&&kept.length===3&&removed.length===27,"complete derived30-to3 mask union");
  const high=k.slice(0,4).findIndex(v=>v===3),derived=[1<<high,16,(1<<high)|16].sort((a,b)=>a-b);
  need(JSON.stringify(kept)===JSON.stringify(derived),"three masks derived after complete enumeration");
  const signature=JSON.stringify([k,legal,kept]);
  if(!signatureByGroup.has(node.feature_group))signatureByGroup.set(node.feature_group,signature);
  need(signatureByGroup.get(node.feature_group)===signature,"same actual feature alias has same entire target union");
  groups.set(node.feature_group,(groups.get(node.feature_group)||0)+1);
  cells.push({index,context:node.context,node:node.node,feature_group:node.feature_group,counts:k,
   all_legal_masks:legal,retained_real_chart_masks:kept,real_chart_removed_masks:removed});
 }
 need(cells.length===72&&groups.size===59,"all72 nodes and59 weighted aliases");
 return {schema:"N10.private-guarded-count-union-target.v1",classification:"private-model-derived",
  label:"necessary_screened_common_catalogue_winner_v1",catalogue_id:choice.catalogue_id,
  root_event:choice.root_event,child_event:choice.child_event,margin:["1","4096"],
  extra_numeric_margin:["1","16777216"],original_global_radius_squared:["1","64"],
  real_chart_uniform_nonstop_lower:pair(pLower),cells,
  group_multiplicities:Array.from({length:59},(_,g)=>groups.get(g)),
  objective_denominator:1152,mask_tie_rule:"minimum squared-hinge loss, then smallest integer mask",
  finite_union_not_a_preselected_single_cell:true,
  real_chart_pruning_scope:"only exact-real original-ball surrogate; not a proved native-F32 bound",
  native_F32_guarded_union_uses_all_legal_masks:true,
  all117_reachable_claimed:false,target_counts_reachable_claimed:false,
  original_96_fee_and_native_cold_gates_unchanged:true,checks,
  new_optimizer_model_native_or_cloud_calls:0,executable_job:false};
}
