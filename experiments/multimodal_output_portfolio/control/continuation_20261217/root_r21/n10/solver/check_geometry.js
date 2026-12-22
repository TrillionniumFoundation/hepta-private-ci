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

function verifyGuardedCountUnion(material,target,digest) {
 const R=rationalTools(),{F,add,sub,mul,div,square,eq,le,sum,pair,value,words}=R;
 let checks=0;
 function need(ok,why){checks++;if(!ok)throw Error(why);}
 function countbits(m){let n=0;for(let a=0;a<5;a++)n+=(m>>>a)&1;return n;}
 const gamma=F(1,4096),lower=F(16,175),B=F(...material.remaining_policy_ball_squared);
 const extra=2**-24,denominator=1152;
 const orig=words(material.origin_policy_f32_hex),cur=words(material.current_policy_f32_hex);
 function rows(w){return Array.from({length:5},(_,a)=>w.slice(22*a,22*a+22).concat([w[110+a]]));}
 const origin=rows(orig.exact),current=rows(cur.exact);
 const origNum=rows(orig.vals);
 function effective(r){return r.map(x=>x.slice(0,16).concat([sub(x[16],x[17]),sum(x.slice(17))]));}
 const baseQ=effective(origin),nowQ=effective(current),base=baseQ.map(r=>r.map(value));
 const start=base.map((r,a)=>r.map((_,i)=>value(sub(nowQ[a][i],baseQ[a][i]))));
 for(let a=0;a<5;a++){const d=start[a][16],e=start[a][17];start[a][16]=Math.sqrt(6/11)*d+e/Math.sqrt(66);start[a][17]=e/Math.sqrt(6);}
 function rowSet(counts,mask){
   const m=countbits(mask),floor=counts.map((k,a)=>k-1-((mask>>>a)&1)),out=[];
   need(floor.every(x=>Number.isInteger(x)&&x>=0)&&floor.reduce((a,b)=>a+b,0)===11-m,"Hamilton floor and award total");
   for(let a=0;a<5;a++){
     const low=[0,0,0,0,0],high=[0,0,0,0,0];low[a]=11;high[a]=-11;
     out.push({a:low,b:4096*floor[a]+1});
     out.push({a:high,b:-4096*(floor[a]+1)+1});
   }
   for(let a=0;a<5;a++)if(mask&(1<<a))for(let b=0;b<5;b++)if(!(mask&(1<<b))){
     const coeff=[0,0,0,0,0];coeff[a]=11;coeff[b]=-11;
     out.push({a:coeff,b:4096*(floor[a]-floor[b])+1});
   }
   return{mask,floor,rows:out,m};
 }
 function countRational(p){
   need(eq(sum(p),F(1)),"exact probability simplex");
   const q=p.map(x=>mul(F(11),x)),fl=q.map(x=>Number(x[0]/x[1])),m=11-fl.reduce((a,b)=>a+b,0);
   const order=[0,1,2,3,4].sort((a,b)=>{
     const d=sub(sub(q[a],F(fl[a])),sub(q[b],F(fl[b])));
     return d[0]>0n?-1:d[0]<0n?1:a-b;
   });
   for(const a of order.slice(0,m))fl[a]++;
   return fl.map(x=>x+1);
 }
 const groups=[],groupByKey=new Map(),byPublic=new Map(),nodeGroups=[];
 const maskTypes={},nodeRows=[];
 need(material.nodes.length===72&&target.cells.length===72,"whole72 states and target");


 for(let n=0;n<72;n++){
   const node=material.nodes[n],cell=target.cells[n],c=Math.floor(n/9),j=n%9;
   need(node.context===c&&node.node===j&&cell.index===n&&cell.context===c&&cell.node===j,"ordered node identities");
   const state=words(node.state_f32_hex),feature=words(node.features_23_f32_hex),t=j===0?1:.5;
   need(feature.exact.length===23&&feature.exact.slice(0,16).every((x,i)=>eq(x,state.exact[i])),"all16 original state words");
   const structural=[F(j===0?1:1,j===0?1:2),F(j===0?0:1,j===0?1:2),F(1),F(1),F(1),F(1),F(1)];
   need(feature.exact.slice(16).every((x,i)=>eq(x,structural[i])),"all7 original structural features");
   need(le(mul(B,sum(feature.exact.map(square))),F(49,625)),"actual shared sphere hypothesis");
   const z0=origin.map(row=>sum(row.map((a,i)=>mul(a,feature.exact[i]))));
   need(z0.slice(0,4).every(x=>le(F(-7,1000),x)&&le(x,F(-1,200)))&&le(F(1023,1000),z0[4])&&le(z0[4],F(513,500)),"exact original bound activations");
   const anchor=words(node.anchor_policy_f32_hex),anchorP=anchor.exact.map(x=>div(x,sum(anchor.exact)));
   const ac=countRational(anchorP);
   need(JSON.stringify(ac)===JSON.stringify(node.anchor_counts),"whole native anchor normalized Hamilton");
   const want=ac.slice();want[j===0?1:0]--;want[4]++;
   need(JSON.stringify(want)===JSON.stringify(cell.counts)&&want[4]===7&&want.slice(0,4).sort().join()==="2,2,2,3","frozen winner counts");
   const all=[],kept=[],removed=[],options=[];
   for(let mask=1;mask<=30;mask++){
     const model=rowSet(want,mask);all.push(mask);
     const bad=[0,1,2,3].filter(a=>!le(lower,div(sub(F(model.floor[a]+1),gamma),F(11))));
     if(bad.length)removed.push({mask,contradictory_nonstop_actions:bad});
     else{kept.push(mask);options.push(model);}
     const rem=want.map((_,a)=>F(mask&(1<<a)?3*model.m+5:3*model.m,20));
     const p=rem.map((r,a)=>div(add(F(model.floor[a]),r),F(11)));
     need(eq(sum(rem),F(model.m)),"exact remainder sum equals award count");
     for(const row of model.rows){
       const v=sub(sum(row.a.map((a,i)=>mul(F(a),p[i]))),F(row.b,4096));
       need(le(F(0),v),"full exact legal-cell interior witness");
     }
     need(JSON.stringify(countRational(p))===JSON.stringify(want),"every legal-cell witness realizes intended counts");
     if(!bad.length)need(p.slice(0,4).every(x=>le(lower,x)),"retained witness also satisfies necessary lower bound");
   }
   need(JSON.stringify(all)===JSON.stringify(cell.all_legal_masks)&&JSON.stringify(kept)===JSON.stringify(cell.retained_real_chart_masks)&&JSON.stringify(removed)===JSON.stringify(cell.real_chart_removed_masks),"complete30-mask union and exact pruning metadata");
   const high=want.slice(0,4).indexOf(3),expected=[1<<high,16,16|(1<<high)].sort((a,b)=>a-b);
   need(JSON.stringify(kept)===JSON.stringify(expected),"derived three nonempty subsets of high-count action and stop");
   maskTypes[kept.join(",")]=(maskTypes[kept.join(",")]||0)+1;
   const key=node.features_23_f32_hex,signature=JSON.stringify([node.anchor_policy_f32_hex,want,all,kept]);
   if(!groupByKey.has(key)){groupByKey.set(key,groups.length);groups.push({key,signature,x:feature.vals,xq:feature.exact,t,want,options,weight:0});}
   const group=groupByKey.get(key),g=groups[group];g.weight++;
   need(g.signature===signature&&group===node.feature_group&&group===cell.feature_group,"entire alias union identical");
   if(byPublic.has(node.public_history_sha256))need(byPublic.get(node.public_history_sha256)===node.anchor_policy_f32_hex,"public alias actor law");
   else byPublic.set(node.public_history_sha256,node.anchor_policy_f32_hex);
   nodeGroups.push(group);nodeRows.push({x:feature.vals,group,want});
 }
 need(groups.length===59&&groups.reduce((s,g)=>s+g.weight,0)===72,"whole59 groups weighted72");
 need(JSON.stringify(groups.map(g=>g.weight))===JSON.stringify(target.group_multiplicities),"original multiplicity weights");
 need(le(F(1,4096),F(3,20))&&le(F(1,4096),F(1,4)),"witness has original positive guard");
 need(!le(F(5,4096),F(0))&&!le(F(5),sub(F(5),F(5,4096))),"empty/full masks impossible under positive fractional floor guard");


 function F64(v){
   need(Number.isFinite(v),"finite represented binary64");
   const buf=new ArrayBuffer(8),dv=new DataView(buf);dv.setFloat64(0,v,false);
   const hi=dv.getUint32(0,false),lo=dv.getUint32(4,false),exp=(hi>>>20)&2047;
   let m=(BigInt(hi&1048575)<<32n)+BigInt(lo),power=exp===0?-1074:exp-1023-52;
   if(exp)m+=1n<<52n;if(hi>>>31)m=-m;
   return power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power));
 }
 function eff(q){
   return base.map((r,a)=>r.map((v,i)=>i<16?v+q[a][i]:i===16?v+(Math.sqrt(11/6)*q[a][16]-q[a][17]/Math.sqrt(6)):v+Math.sqrt(6)*q[a][17]));
 }
 function exactLift(q){
   const e=eff(q),lift=[],norms=[];
   for(let a=0;a<5;a++){
     const D=sub(F64(e[a][16]),baseQ[a][16]),E=sub(F64(e[a][17]),baseQ[a][17]);
     const du=div(add(mul(F(6),D),E),F(11)),dv=div(add(mul(F(-5),D),E),F(11)),dc=div(add(D,mul(F(2),E)),F(11));
     const row=e[a].slice(0,16).map(F64).concat([add(origin[a][16],du),add(origin[a][17],dv)],origin[a].slice(18).map(x=>add(x,dc)));
     need(row.length===23,"full original115 minimum lift");
     norms.push(sum(row.map((x,i)=>square(sub(x,origin[a][i])))));lift.push(row.map(value));
   }
   const norm=sum(norms);need(le(norm,B),"unprojected derivative probe exact original ball");
   return{lift,norm};
 }
 function actor(z){
   const tanh=z.map(Math.tanh),logit=tanh.map(x=>1.5*x),hi=Math.max(...logit),ex=logit.map(x=>Math.exp(x-hi)),s=ex.reduce((a,b)=>a+b,0);
   return{tanh,p:ex.map(x=>x/s)};
 }
 function branch(g,p,option){
   const residual=option.rows.map(row=>row.a.reduce((s,a,i)=>s+a*p[i],0)-row.b/4096);
   const violation=residual.map(r=>Math.max(0,extra-r));
   return{residual,violation,loss:.5*violation.reduce((s,x)=>s+x*x,0),minimum:Math.min(...residual)};
 }
 function chart(q,fixed=null){
   const e=eff(q),grad=Array.from({length:5},()=>Array(18).fill(0)),selected=[],allMinimum=[];
   let loss=0,unionLoss=0;
   groups.forEach((g,gi)=>{
     const x=g.x.slice(0,16).concat([g.t,1]),z=e.map(row=>row.reduce((s,v,i)=>s+v*x[i],0)),a=actor(z);
     const rows=g.options.map(option=>branch(g,a.p,option));let mini=0;
     for(let k=1;k<3;k++)if(rows[k].loss<rows[mini].loss)mini=k;
     const k=fixed===null?mini:g.options.findIndex(o=>o.mask===fixed[gi]);
     need(k>=0,"fixed branch membership");
     selected.push(g.options[k].mask);allMinimum.push(Math.max(...rows.map(r=>r.minimum)));
     loss+=g.weight*rows[k].loss/denominator;unionLoss+=g.weight*rows[mini].loss/denominator;
     const dp=Array(5).fill(0);
     rows[k].violation.forEach((v,r)=>{g.options[k].rows[r].a.forEach((c,j)=>dp[j]-=g.weight*v*c/denominator);});
     const dpsum=dp.reduce((s,v,j)=>s+v*a.p[j],0),xwhite=x.slice();xwhite[16]=Math.sqrt(11/6)*g.t;xwhite[17]=Math.sqrt(6)-g.t/Math.sqrt(6);
     for(let j=0;j<5;j++){const dz=1.5*(1-a.tanh[j]*a.tanh[j])*a.p[j]*(dp[j]-dpsum);for(let i=0;i<18;i++)grad[j][i]+=dz*xwhite[i];}
   });
   return{loss,unionLoss,grad,selected,unionMargin:Math.min(...allMinimum)};
 }
 function directOriginalLoss(q,fixed){
   const {lift,norm}=exactLift(q);let loss=0;
   for(const node of nodeRows){
     const z=lift.map(row=>row.reduce((s,v,i)=>s+v*node.x[i],0)),p=actor(z).p;
     const mask=fixed[node.group],floor=node.want.map((k,a)=>k-1-((mask>>>a)&1)),res=[];
     const rem=p.map((v,a)=>11*v-floor[a]);
     for(let a=0;a<5;a++){res.push(rem[a]-1/4096,1-1/4096-rem[a]);}
     for(let a=0;a<5;a++)if(mask&(1<<a))for(let b=0;b<5;b++)if(!(mask&(1<<b)))res.push(rem[a]-rem[b]-1/4096);
     loss+=.5*res.reduce((s,r)=>s+Math.max(0,extra-r)**2,0)/denominator;
   }
   return{loss,norm};
 }


 function arrayPin(values,type){
   const width=type==="u1"?1:8,buf=new ArrayBuffer(values.length*width),dv=new DataView(buf);
   values.forEach((v,i)=>{if(type==="u1")dv.setUint8(i,v);else if(type==="<i8")dv.setBigInt64(8*i,BigInt(v),true);else dv.setFloat64(8*i,v,true);});
   const bytes=new Uint8Array(buf);return{bytes:bytes.length,sha256:digest(bytes),dtype:type};
 }
 const A=[],b=[],valid=[],masks=[],X=[],X23=[],weights=[],nodeGroupValues=nodeGroups.slice();
 for(const g of groups){
   X.push(...g.x.slice(0,16),g.t,1);X23.push(...g.x);weights.push(g.weight);
   for(const o of g.options){masks.push(o.mask);for(let i=0;i<16;i++){
     if(i<o.rows.length){A.push(...o.rows[i].a);b.push(o.rows[i].b/4096);valid.push(1);}
     else{A.push(0,0,0,0,0);b.push(-1);valid.push(0);}
   }}
 }
 const arrayPins={X:arrayPin(X,"<f8"),X23:arrayPin(X23,"<f8"),A:arrayPin(A,"<f8"),b:arrayPin(b,"<f8"),
   valid:arrayPin(valid,"u1"),masks:arrayPin(masks,"u1"),weights:arrayPin(weights,"<f8"),node_groups:arrayPin(nodeGroupValues,"<i8")};
 need(A.length===59*3*16*5&&valid.reduce((s,v)=>s+v,0)===59*44,"all padded rows and active guards");
 const allZeroLoss=[0,0,0];let selectedTie=0;for(let k=1;k<3;k++)if(allZeroLoss[k]<allZeroLoss[selectedTie])selectedTie=k;
 need(selectedTie===0&&groups.every(g=>g.options[0].mask===Math.min(...g.options.map(o=>o.mask))),"lowest integer mask on exact loss ties");


 const radius=Math.sqrt(value(B)),step=radius*2**-18,zero=Array.from({length:5},()=>Array(18).fill(0));
 function shaped(flat){return Array.from({length:5},(_,i)=>flat.slice(18*i,18*i+18));}
 function unit(seed){const f=Array.from({length:90},(_,i)=>((17*i+seed)%29-14)/14),norm=Math.hypot(...f);return f.map(x=>x/norm);}
 const points=[{name:"origin",q:zero},{name:"half_actual_start",q:start.map(r=>r.map(x=>x/2))},
   {name:"interior_algebra_probe_1",q:shaped(unit(3).map(x=>x*radius/4))},
   {name:"interior_algebra_probe_2",q:shaped(unit(11).map(x=>x*radius/3))}];
 const fd=[],pointSummaries=[];let worst=0,maxGroupDifference=0;
 for(const point of points){
   const center=chart(point.q),direct=directOriginalLoss(point.q,center.selected),difference=Math.abs(center.loss-direct.loss);
   need(difference<=1e-12,"59 weighted branch loss equals expanded72 original115 branch loss");
   maxGroupDifference=Math.max(maxGroupDifference,difference);
   let pointWorst=0;
   for(let k=0;k<91;k++){
     const flat=k<90?Array.from({length:90},(_,i)=>i===k?1:0):unit(3),d=shaped(flat);
     const plus=point.q.map((r,a)=>r.map((x,i)=>x+step*d[a][i])),minus=point.q.map((r,a)=>r.map((x,i)=>x-step*d[a][i]));
     const upper=directOriginalLoss(plus,center.selected),lowerLoss=directOriginalLoss(minus,center.selected);
     const central=(upper.loss-lowerLoss.loss)/(2*step),analytic=center.grad.reduce((s,r,a)=>s+r.reduce((z,v,i)=>z+v*d[a][i],0),0);
     const error=Math.abs(central-analytic),tolerance=5e-7+1e-5*Math.max(Math.abs(central),Math.abs(analytic));
     need(Number.isFinite(error)&&error<=tolerance,"independent original115/expanded72 frozen-branch central derivative");
     worst=Math.max(worst,error);pointWorst=Math.max(pointWorst,error);
     fd.push({point:point.name,direction:k,analytic,central,error,tolerance});
   }
   pointSummaries.push({name:point.name,loss:center.loss,expanded_original115_loss:direct.loss,exact_original_ball_norm:pair(direct.norm),
     mask_hex:center.selected.map(x=>x.toString(16).padStart(2,"0")).join(""),worst_error:pointWorst});
 }
 return {schema:"N10.independent-finite-union-derive-and-original115-FD.v1",success:true,checks,
   original_nodes:72,exact_feature_groups:59,group_weights:groups.map(g=>g.weight),mask_types:maskTypes,
   legal_masks_per_node:30,retained_real_masks_per_node:3,legal_exact_interior_witnesses:72*30,
   empty_and_full_award_masks_excluded_by_positive_fractional_guard:true,original_margin:["1","4096"],
   array_pins:arrayPins,finite_difference_comparisons:fd.length,full_original115_expanded72_numeric_loss:true,
   analytic_gradient_in_whitened90_weighted59_coordinates:true,frozen_branch_only_no_nonsmooth_union_derivative_claim:true,
   maximum_absolute_FD_error:worst,maximum_59_vs72_loss_difference:maxGroupDifference,points:pointSummaries,comparisons:fd,
   native_F32_roundoff_bridge_proved:false,original_native_gates_still_required:true,
   fixed_count_reachability_or_infeasibility_claimed:false,optimizer_calls:0,model_calls:0,native_calls:0,cloud_jobs:0};
}
