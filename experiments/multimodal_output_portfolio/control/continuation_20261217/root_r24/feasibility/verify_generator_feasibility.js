function deriveResidualAnchor(inputs,I){
"use strict";
let checks=0;function need(x,m){checks++;if(!x)throw Error(m);}
const pins={raw:"4946c4e75e1610fa5ba10e2afbb22fcb1a36cced",audit:"06f4deacaddc42f9ad09a319941e32f14d1cef00",core:"7df2baa1e8daac7fb930845b40462c78b96fcb2e",codec:"1e6ede5207f0a41ab642e5d551460e025e1b5f97",model:"281650ab9c84f747bf87d44b771c5837e12ae51b",ndu:"496220f29ebef58f818ae9a0331ce38c8f664295"};
for(const [k,p] of Object.entries(pins))need(typeof inputs[k]==="string"&&I.pinText(inputs[k]).git_blob===p,"complete input "+k);
function gcd(a,b){a=a<0n?-a:a;while(b){const t=a%b;a=b;b=t;}return a;}
function R(n,d=1n){need(typeof n==="bigint"&&typeof d==="bigint"&&d>0n,"rational");const g=gcd(n,d);return [n/g,d/g];}
function r(v){need(Array.isArray(v)&&v.length===2&&v.every(x=>typeof x==="string"&&/^-?\d+$/.test(x))&&BigInt(v[1])>0n,"stored exact rational");return R(BigInt(v[0]),BigInt(v[1]));}
const add=(a,b)=>R(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>R(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>R(a[0]*b[0],a[1]*b[1]);
const cmp=(a,b)=>{const z=a[0]*b[1]-b[0]*a[1];return z<0n?-1:z>0n?1:0;};
const p=a=>a.map(String),point=a=>Number(a[0])/Number(a[1]);
function round32(a){need(a[0]>=0n,"positive identity reward");const z=a[0]*(1n<<32n);let k=z/a[1],rem=z%a[1];if(2n*rem>a[1]||(2n*rem===a[1]&&k%2n))k++;return R(k,1n<<32n);}
const raw=JSON.parse(inputs.raw),audit=JSON.parse(inputs.audit),zero=R(0n),one=R(1n),quarter=R(1n,4n),modes=["text","image","audio","video"];
need(raw.all_passed===true&&raw.rows.length===16,"prior independently decoded 16 raw rows");
need(audit.contexts.length===8,"actual eight TRAIN trees");
need(inputs.core.includes('need(set(packet)=={"inputs","embedding","mask"}, "target-free actor input")'),"existing inference interface");
need(inputs.core.includes('def emit_four(pre,sigma):')&&inputs.core.includes('current=emit_four(pre,sigma)')&&inputs.core.includes('final=emit_four(seconds[b],tau)'),"actual all-four overwrite route");
need(inputs.ndu.includes('min(q + f) >= F(1, 16)')&&inputs.ndu.includes('counts = [value + int(j in legal) for j, value in enumerate(counts)]'),"original three positive-floor laws");
need(inputs.codec.includes('return sum(values, F(0))/8 + min(values)/2'),"original joint quality");
need(inputs.model.includes('("adapter_w", (4, 4, 768))')&&inputs.model.includes('(d, 16) if kind == "w"'),"existing low-dimensional decoder/fusion contract");
const scales=[R(1n),R(1n,2n),R(1n,4n)],fees=[R(10n,64n),R(25n,64n),R(39n,64n)],rows=[],byId=new Map();
let minimum=null;
for(const row of raw.rows){
 need(!byId.has(row.video_id)&&["train","eval"].includes(row.split),"distinct raw row");
 need(row.qualities.length===4&&row.qualities.every((q,i)=>q.modality===modes[i]),"typed modal quality order");
 const q=row.qualities.map(x=>r(x.exact));for(const x of q)need(cmp(x,zero)>=0&&cmp(x,one)<=0,"raw quality domain");
 let qmin=q[0];for(const x of q.slice(1))if(cmp(x,qmin)<0)qmin=x;
 const joint=add(mul(q.reduce(add,zero),R(1n,8n)),mul(qmin,R(1n,2n)));
 need(cmp(joint,r(row.joint_quality_exact))===0,"independent original joint quality");
 const domains=[];
 for(const scale of scales)for(let depth=0;depth<3;depth++){
  const charge=mul(scale,fees[depth]),net=sub(joint,charge),q32=round32(net);
  need(cmp(net,zero)>=0&&cmp(net,one)<=0&&cmp(q32,zero)>=0&&cmp(q32,one)<=0,"identity anchor payoff and Q32 domain");
  const item={scale:p(scale),depth,fee:p(charge),reward:p(net),Q32:p(q32)};
  domains.push(item);
  if(minimum===null||cmp(net,minimum.net)<0)minimum={video_id:row.video_id,split:row.split,scale:p(scale),depth,net,Q32:q32};
 }
 const out={video_id:row.video_id,split:row.split,raw_qualities:q.map(p),raw_joint_quality:p(joint),identity_reward_domains:domains};
 rows.push(out);byId.set(row.video_id,{source:row,q});
}
need(rows.filter(x=>x.split==="train").length===8&&rows.filter(x=>x.split==="eval").length===8,"actual TRAIN/EVAL membership");
const leafCounts=modes.map(mode=>({mode,depth1:{less:0,equal:0,greater:0},depth2:{less:0,equal:0,greater:0}})),actorOnly=[],minimumModes={0:{},1:{},2:{}};
let physicalLeaves=0,nonstopLeaves=0;
for(const c of audit.contexts){
 const rr=byId.get(c.video_id);need(rr&&rr.source.split==="train","actual tree belongs to fixed TRAIN");
 need(c.leaves.length===73&&c.leaves[0].depth===0,"actual complete 73-leaf tree");
 const max=[null,null,null,null];let d1=0,d2=0;
 for(const leaf of c.leaves){
  physicalLeaves++;need(leaf.quality.length===4,"full four actual quality records");
  const q=leaf.quality.map(r);for(const x of q)need(cmp(x,zero)>=0&&cmp(x,one)<=0,"actual modal quality domain");
  const ix=q.map((x,i)=>[x,i]).filter(([x])=>q.every(y=>cmp(x,y)<=0)).map(([,i])=>modes[i]).join("+");
  minimumModes[leaf.depth][ix]=(minimumModes[leaf.depth][ix]||0)+1;
  if(leaf.depth===0){for(let m=0;m<4;m++)need(cmp(q[m],rr.q[m])===0,"original root is actual raw anchor");continue;}
  need(leaf.depth===1||leaf.depth===2,"registered horizon");
  if(leaf.depth===1)d1++;else d2++;nonstopLeaves++;
  for(let m=0;m<4;m++){
   const s=cmp(q[m],rr.q[m]),b=leafCounts[m]["depth"+leaf.depth];
   b[s<0?"less":s>0?"greater":"equal"]++;
   if(max[m]===null||cmp(q[m],max[m])>0)max[m]=q[m];
   need(m===0?s>0:s<0,"actual every generated text leaf improves and every numeric leaf degrades");
  }
 }
 need(d1===8&&d2===64,"physical depth counts");
 for(let m=1;m<4;m++){
  const delta=sub(rr.q[m],max[m]);need(cmp(delta,zero)>0,"strict generator-wide nonSTOP gap");
  const forcedDeficit=mul(quarter,delta);
  actorOnly.push({video_id:c.video_id,mode:modes[m],raw_quality:p(rr.q[m]),best_nonSTOP_quality:p(max[m]),delta:p(delta),any_original_floor_policy_expected_deficit_lower:p(forcedDeficit),point:point(forcedDeficit)});
 }
}
need(physicalLeaves===584&&nonstopLeaves===576&&actorOnly.length===24,"all actual leaves and modal actor-only certificates");
need(minimum.video_id==="P22_105"&&minimum.depth===2&&minimum.scale[0]==="1"&&minimum.scale[1]==="1","worst anchor event");
need(cmp(minimum.net,R(29073915169506197n,290262211430400000n))===0,"exact minimum anchor reward");
return {schema:"hepta.j1.next-residual-feasibility.derived.v1",status:"EXACT_FIXED_DATA_DERIVATION_NOT_NEW_MODEL_EXECUTION",passed:true,checks,input_pins:pins,identity_anchor:{scope:"Hypothetical next-version byte-preserving identity transition over these already legal restoration inputs; not the actual J1 generator",all16_all3prices_all3depths_payoff_domain:true,rows,minimum:{video_id:minimum.video_id,split:minimum.split,scale:minimum.scale,depth:minimum.depth,reward:p(minimum.net),reward_point:point(minimum.net),Q32:p(minimum.Q32)},expected_quality_margins:"Exactly zero for each modality/context/law because each terminal decoded output equals that context's original raw output; 96 TRAIN and separately 96 EVAL equalities, not newly executed outputs",not_proven:["nontrivial quality or utility improvement","control-distinct native gate","new codec/runtime correctness","general requested-output generation without a valid anchor","global optimality"]},actual_fixed_generator:{physical_leaves:physicalLeaves,nonSTOP_leaves:nonstopLeaves,leaf_comparisons:leafCounts,min_quality_mode_counts:minimumModes,actor_only_certificates:actorOnly,claim:"For this frozen actual generator tree, any replacement actor retaining all four refinement action probabilities at least 1/16 has expected modal quality <= raw - delta/4 for image/audio/video. Changing generator parameters or update architecture is outside this certificate."},scope:{native_executions:0,model_calls:0,encoder_calls:0,optimizer_calls:0,refs_changed:0,current_24_slot_experiment_changed:false,numbers_used_for_decisions:"BigInt rationals only; floating display points are non-authoritative"}};
}