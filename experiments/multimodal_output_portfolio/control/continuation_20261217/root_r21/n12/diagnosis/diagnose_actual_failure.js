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

function buildCountUnionDiagnosticContext(material,target,digest) {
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



 return {R,groups,nodeRows,base,baseQ,start,B,extra,denominator,eff,exactLift,actor,branch,chart,directOriginalLoss,arrayPins,F64,checks};
}

function diagnoseActualN10(material,target,envelope,digest){
 const ctx=buildCountUnionDiagnosticContext(material,target,digest),{R,groups,B,extra,denominator}=ctx,{F,add,sub,mul,div,square,eq,le,sum,pair,value}=R,f=x=>F(...x);
 let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);},near=(a,b,t,m)=>check(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=t,m);
 const n=envelope.numerical_result,journal=n.complete_mask_journal;
 check(envelope.success===false&&n.success===false&&n.policy===null&&n.termination==="iteration_cap","whole actual numerical rejection");
 check(envelope.model_calls===0&&n.model_calls===0&&n.actual_F32_actor_calls===0&&envelope.solver_calls===1,"actual compute scope");
 check(n.iterations_entered===1024&&journal.length===2063&&n.counters.chart_calls===2063&&n.counters.chart_returns===2063,"whole actual journal");
 const decisions={},masks=new Set();journal.forEach((x,i)=>{check(x.chart===i+1&&x.selected_masks_by59_group_hex.length===118,"complete chart identity/masks");check(x.changed_groups_from_previous===0,"no actual mask transition");masks.add(x.selected_masks_by59_group_hex);decisions[x.decision]=(decisions[x.decision]||0)+1;});
 check(masks.size===1&&decisions.accepted_trial===1024&&decisions.rejected_trial===1020,"actual fixed union branch, all decisions");
 let best=journal[0];for(const x of journal)if(x.best_union_minimum_residual>best.best_union_minimum_residual||x.best_union_minimum_residual===best.best_union_minimum_residual&&x.true_union_loss<best.true_union_loss)best=x;
 check(best.chart===36&&best.decision==="accepted_trial","actual best chart identified");near(best.best_union_minimum_residual,n.best_original_F64_union_margin,0,"reported best margin");near(best.true_union_loss,n.best_hinge_loss,0,"reported best loss");
 const accepted=journal.filter(x=>x.decision==="accepted_trial");for(let i=1;i<accepted.length;i++)check(accepted[i].true_union_loss<accepted[i-1].true_union_loss,"all actual accepted steps descend average hinge");
 const last=accepted[accepted.length-1];check(last.true_union_loss<best.true_union_loss&&last.best_union_minimum_residual<best.best_union_minimum_residual,"loss/worst-guard conflict");
 const maxExact=f(n.maximum_exact_evaluated_policy_metric);check(le(maxExact,B)&&!eq(maxExact,B),"all actual charts strictly inside original ball");near(value(maxExact),Math.max(...journal.map(x=>x.exact_original_metric_approx)),1e-15,"full observed maximum metric");
 for(const k of Object.keys(ctx.arrayPins))for(const field of ["bytes","dtype","sha256"])check(ctx.arrayPins[k][field]===n.independent_whole_input_array_pins[k][field],"every original array pin");

 function unpack(hex){check(hex.length===90*16&&/^[0-9a-f]+$/.test(hex),"whole binary64 saved point");const b=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),d=new DataView(b.buffer);return Array.from({length:5},(_,a)=>Array.from({length:18},(_,i)=>d.getFloat64(8*(18*a+i),true)));}
 const q=unpack(n.best_white_F64_hex),savedE=unpack(n.best_effective_F64_hex),E=ctx.eff(q),replay=ctx.chart(q),direct=ctx.directOriginalLoss(q,replay.selected);
 let maximumEffectiveDifference=0;for(let a=0;a<5;a++)for(let i=0;i<18;i++)maximumEffectiveDifference=Math.max(maximumEffectiveDifference,Math.abs(E[a][i]-savedE[a][i]));
 near(maximumEffectiveDifference,0,1e-15,"saved effective/white point consistency");
 near(replay.loss,n.best_hinge_loss,1e-17,"independent saved-point hinge replay");near(replay.unionMargin,n.best_original_F64_union_margin,1e-12,"independent saved-point union margin replay");near(direct.loss,replay.loss,1e-17,"original115/expanded72 loss replay");
 near(value(direct.norm),best.exact_original_metric_approx,1e-15,"saved-point exact original metric");
 check(replay.selected.map(x=>x.toString(16).padStart(2,"0")).join("")===best.selected_masks_by59_group_hex,"saved point whole union masks");
 const allRows=[],active=[],grad=Array(90).fill(0),groupDetails=[];let leastAlternativeGap=Infinity,minInactiveResidual=Infinity,minRootResidual=Infinity;
 groups.forEach((g,gi)=>{
  const x=g.x.slice(0,16).concat([g.t,1]),xw=g.x.slice(0,16).concat([Math.sqrt(11/6)*g.t,Math.sqrt(6)-g.t/Math.sqrt(6)]),z=E.map(w=>w.reduce((s,v,i)=>s+v*x[i],0)),a=ctx.actor(z),br=g.options.map(o=>ctx.branch(g,a.p,o));
  const order=[0,1,2].sort((i,j)=>br[i].loss-br[j].loss||g.options[i].mask-g.options[j].mask),selected=order[0],option=g.options[selected];
  check(option.mask===replay.selected[gi],"same selected smooth union branch");
  leastAlternativeGap=Math.min(leastAlternativeGap,br[order[1]].loss-br[selected].loss);
  const D=a.tanh.map(t=>1.5*(1-t*t)),DD=a.tanh.map(t=>-3*t*(1-t*t));
  groupDetails.push({group:gi,weight:g.weight,t:g.t,mask:option.mask,probabilities:a.p,preactivations:z,all3_branch_loss:br.map(b=>b.loss),all3_branch_minimum:br.map(b=>b.minimum)});
  option.rows.forEach((row,ri)=>{
   const residual=br[selected].residual[ri],violation=Math.max(0,extra-residual),yp=row.a.reduce((s,c,i)=>s+c*a.p[i],0),gy=a.p.map((p,i)=>p*(row.a[i]-yp)),dz=gy.map((v,i)=>v*D[i]),J=dz.flatMap(v=>xw.map(x=>v*x));
   const HZ=Array.from({length:5},(_,i)=>Array.from({length:5},(_,j)=>D[i]*D[j]*((i===j?gy[i]:0)-a.p[i]*a.p[j]*(row.a[i]+row.a[j]-2*yp))+(i===j?gy[i]*DD[i]:0)));
   const obj={group:gi,row:ri,weight:g.weight,mask:option.mask,coefficients:row.a,rhs_numerator_over4096:row.b,residual,violation,J,HZ,xw};
   allRows.push(obj);
   if(violation>0){active.push(obj);for(let k=0;k<90;k++)grad[k]-=g.weight*violation*J[k]/denominator;}
   else minInactiveResidual=Math.min(minInactiveResidual,residual);
   if(g.t===1)minRootResidual=Math.min(minRootResidual,residual);
  });
 });

 check(allRows.length===944&&active.length===51&&active.reduce((s,x)=>s+x.weight,0)===64,"whole selected guards and active child multiplicity");
 for(const r of active)check(groups[r.group].t===.5&&r.coefficients[0]===0&&r.coefficients[2]===0&&r.coefficients[4]===0&&r.coefficients[1]===-r.coefficients[3]&&Math.abs(r.coefficients[1])===11&&r.rhs_numerator_over4096===1,"only original child action1/action3 award ordering active");
 const flatgrad=replay.grad.flat();for(let k=0;k<90;k++)near(grad[k],flatgrad[k],1e-15,"independent active Jacobian produces original gradient");
 const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),weighted=(u,v)=>active.reduce((s,r)=>s+r.weight*dot(r.J,u)*dot(r.J,v)/denominator,0);
 function curvature(d){return active.reduce((s,r)=>{const zz=Array.from({length:5},(_,a)=>dot(d.slice(a*18,a*18+18),r.xw)),second=zz.reduce((u,zi,i)=>u+zi*dot(r.HZ[i],zz),0);return s+r.weight*(dot(r.J,d)**2-r.violation*second)/denominator;},0);}
 const fast=Array(90).fill(0),feature=Array(90).fill(0);fast[1*18+17]=1/Math.sqrt(2);fast[3*18+17]=-1/Math.sqrt(2);feature[1*18+11]=1/Math.sqrt(2);feature[3*18+11]=-1/Math.sqrt(2);
 const alpha=weighted(fast,feature)/weighted(fast,fast),slowRaw=feature.map((x,i)=>x-alpha*fast[i]),slowNorm=Math.hypot(...slowRaw),slow=slowRaw.map(x=>x/slowNorm);
 const fastG=weighted(fast,fast),slowG=weighted(slow,slow),fastH=curvature(fast),slowH=curvature(slow);
 check(fastG>0&&slowG>0&&fastG/slowG>10000,"large actual active-Jacobian anisotropy");
 const child=groups.map((g,i)=>({g,i})).filter(x=>x.g.t===.5),positive=child.filter(x=>x.g.want[1]===3),negative=child.filter(x=>x.g.want[3]===3);
 check(positive.length===8&&negative.length===43&&positive.reduce((s,x)=>s+x.g.weight,0)===16&&negative.reduce((s,x)=>s+x.g.weight,0)===48,"complete actual two child classes");
 const amin=positive.map(x=>x.g.xq[11]).reduce((a,b)=>le(a,b)?a:b),amax=positive.map(x=>x.g.xq[11]).reduce((a,b)=>le(a,b)?b:a),bmin=negative.map(x=>x.g.xq[11]).reduce((a,b)=>le(a,b)?a:b),bmax=negative.map(x=>x.g.xq[11]).reduce((a,b)=>le(a,b)?b:a),gap=sub(bmin,amax),threshold=div(add(amax,bmin),F(2));
 check(le(F(0),gap)&&!eq(F(0),gap),"actual exact single-coordinate linear separability");
 for(const x of positive)check(le(x.g.xq[11],amax),"positive bound");
 for(const x of negative)check(le(bmin,x.g.xq[11]),"negative bound");

 function originalRows(point){const {lift,norm}=ctx.exactLift(point),res=[];groups.forEach((g,gi)=>{const z=lift.map(w=>dot(w,g.x)),p=ctx.actor(z).p,o=g.options.find(o=>o.mask===replay.selected[gi]);for(const row of o.rows)res.push(dot(row.a,p)-row.b/4096);});return {res,norm};}
 let orderingProofCases=0;for(const {g} of child){const hi=g.want[1]===3?1:3,lo=hi===1?3:1;for(let mask=1;mask<31;mask++){const ah=(mask>>>hi)&1,al=(mask>>>lo)&1,fh=g.want[hi]-1-ah,fl=g.want[lo]-1-al,d=fh-fl;check(d>=0,"count3 versus count2 floor relation");if(d===0)check(ah===1&&al===0,"equal-floor counts force award/nonaward order");else check(le(F(1,4096),add(F(d-1),F(2,4096))),"floor interval implies at least original award gap");orderingProofCases++;}}
 const fd=[],eps=Math.sqrt(value(B))*2**-18,mixed=Array.from({length:90},(_,i)=>((17*i+3)%29-14)/14),mixedNorm=Math.hypot(...mixed),directions=[["fast_constant",fast],["centered_h11",slow],["h11",feature],["mixed",mixed.map(x=>x/mixedNorm)]];
 let maxJacobianError=0,maxGradientError=0,maxHessianError=0;
 for(const [name,d] of directions){
  const plus=q.map((r,a)=>r.map((x,i)=>x+eps*d[a*18+i])),minus=q.map((r,a)=>r.map((x,i)=>x-eps*d[a*18+i])),pr=originalRows(plus),mr=originalRows(minus),pc=ctx.chart(plus,replay.selected),mc=ctx.chart(minus,replay.selected);
  let je=0;
  for(let k=0;k<allRows.length;k++){check((pr.res[k]<extra)===(allRows[k].violation>0)&&(mr.res[k]<extra)===(allRows[k].violation>0),"both smooth-branch FD points preserve hinge activity");const a=dot(allRows[k].J,d),c=(pr.res[k]-mr.res[k])/(2*eps),e=Math.abs(a-c);near(a,c,2e-7,"independent original115 row Jacobian");je=Math.max(je,e);}
  const pLoss=ctx.directOriginalLoss(plus,replay.selected).loss,mLoss=ctx.directOriginalLoss(minus,replay.selected).loss,analytic=dot(grad,d),central=(pLoss-mLoss)/(2*eps),hessian=curvature(d),centralH=dot(pc.grad.flat().map((x,i)=>(x-mc.grad.flat()[i])/(2*eps)),d);
  near(analytic,central,2e-9,"independent original115 hinge gradient");near(hessian,centralH,2e-7,"independent fixed-active Hessian directional derivative");
  maxJacobianError=Math.max(maxJacobianError,je);maxGradientError=Math.max(maxGradientError,Math.abs(analytic-central));maxHessianError=Math.max(maxHessianError,Math.abs(hessian-centralH));
  fd.push({direction:name,epsilon:eps,maximum_row_Jacobian_error:je,analytic_gradient:analytic,central_original115_gradient:central,analytic_Hessian_quadratic:hessian,central_gradient_Hessian_quadratic:centralH,plus_exact_original_metric:pair(pr.norm),minus_exact_original_metric:pair(mr.norm)});
 }
 const compactNodes=material.nodes;
 const publicActive=active.map(r=>({group:r.group,row:r.row,weight:r.weight,mask:r.mask,coefficients:r.coefficients,rhs_numerator_over4096:r.rhs_numerator_over4096,residual:r.residual,violation:r.violation,
  actual_nodes:compactNodes.filter(n=>n.feature_group===r.group).map(n=>({context:n.context,node:n.node})),Jacobian90:r.J}));
 const sphereRemainder=sub(B,direct.norm);

 return {schema:"hepta-n10-actual-failure-active-geometry-diagnostic-v1",scope:"Read-only mathematical replay of a whole actual saved point and complete actual journal; no optimizer rerun.",
  checks:checks+ctx.checks,diagnostic_checks:checks,original_union_derivation_checks:ctx.checks,all8_array_pins_match_actual:true,
  actual_run:{success:false,policy:null,termination:n.termination,iterations:n.iterations_entered,journal_entries:journal.length,decision_counts:decisions,distinct_mask_vectors:masks.size,changed_mask_groups:0,counters:n.counters},
  actual_best:best,actual_final_accepted:last,
  objective_mismatch:{all1024_accepted_steps_lower_sum_hinge:true,later_best_loss_has_worse_maximum_violation:true,minimum_hinge_is_not_same_as_maximum_worst_guard:true},
  original_sphere:{remaining_policy_radius_squared:pair(B),largest_actual_evaluated_metric:pair(maxExact),smallest_observed_squared_slack:pair(sub(B,maxExact)),best_exact_metric:pair(direct.norm),best_squared_slack:pair(sphereRemainder),approximate_best_squared_slack:value(sphereRemainder),active_ball_constraint_at_saved_best:false},
  independent_saved_point_replay:{loss:replay.loss,original115_expanded72_loss:direct.loss,union_margin:replay.unionMargin,maximum_effective_coordinate_difference:maximumEffectiveDifference,gradient_norm:Math.hypot(...grad),gradient90:grad,
   smallest_alternative_mask_loss_gap:leastAlternativeGap,minimum_inactive_guard_residual:minInactiveResidual,minimum_root_guard_residual:minRootResidual},
  active_constraints:{selected_guard_rows:allRows.length,active_alias_rows:active.length,active_physical_rows:active.reduce((s,r)=>s+r.weight,0),only_child_action1_action3_award_rank:true,rows:publicActive},
  exact_necessary_classifier:{feature_zero_based_index:11,positive_group_count:positive.length,positive_node_count:16,negative_group_count:negative.length,negative_node_count:48,
   positive_feature_range:[pair(amin),pair(amax)],negative_feature_range:[pair(bmin),pair(bmax)],exact_gap:pair(gap),exact_separating_threshold:pair(threshold),approximate_gap:value(gap),
   all_three_retained_guarded_masks_imply_ordering:true,all30_guarded_mask_ordering_proof_cases:orderingProofCases,universal_necessary_probability_gap:["1","45056"],
   implication:"The actual child labels have an exact linear separator. This rules out identical-state or linear-label inconsistency as the explanation, but does not certify the required probability margin, nonlinear union, radius, F32 or original native gates."},
  directional_conditioning:{coordinates:"90 original-115-metric white coordinates",active_Gauss_Newton_definition:"sum(weight * J_i outer J_i) /1152",
   fast_constant_direction:fast,centered_feature_direction:slow,feature_center_coefficient:alpha,
   fast_Gauss_Newton_curvature:fastG,slow_Gauss_Newton_curvature:slowG,fast_over_slow_ratio:fastG/slowG,
   fast_true_hinge_Hessian_curvature:fastH,slow_true_hinge_Hessian_curvature:slowH,
   fast_gradient:dot(grad,fast),slow_gradient:dot(grad,slow),
   implication:"The observed curvature ratio is a numerical diagnostic on the saved smooth branch, not a proof of nonlinear infeasibility. A single scalar step is limited by the constant mode while the centered feature mode progresses slowly."},
  independent_checks:{directions:fd,guard_row_derivative_comparisons:fd.length*allRows.length,maximum_Jacobian_error:maxJacobianError,maximum_gradient_error:maxGradientError,maximum_Hessian_error:maxHessianError,probes_are_not_optimizer_steps:true},
  all59_group_probabilities:groupDetails,
  conclusion_boundaries:{numeric_failure_preserved:true,no_original_constraint_relaxed:true,no_feasibility_or_infeasibility_claim:true,no_native_candidate:true,no_NDU_advantage_claim:true},
  new_optimizer_runs:0,new_model_calls:0,new_F32_actor_calls:0,new_encoder_calls:0,new_native_runs:0,new_cloud_runs:0};
}
return diagnoseActualN10;
