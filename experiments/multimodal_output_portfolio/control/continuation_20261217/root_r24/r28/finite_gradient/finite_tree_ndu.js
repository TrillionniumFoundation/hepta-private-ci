function finiteTreeNDUCore(){
"use strict";
const MAX_NODES=8192,MAX_EDGES=65536,MAX_DEPTH=128;
const need=(v,m)=>{if(!v)throw Error("finite NDU: "+m);};
const finite=(x,m)=>{need(typeof x==="number"&&Number.isFinite(x),m);return x;};
const sum=a=>a.reduce((x,y)=>x+y,0);
const hp=x=>9/8+3*x*x/64;
function inverse(rhs){
 need(Number.isFinite(rhs)&&rhs>=0&&rhs<=1,"CE inverse cube RHS");
 let lo=0,hi=1;
 for(let k=0;k<64;k++){const mid=(lo+hi)/2;if(mid===lo||mid===hi)break;const h=9*mid/8+mid*mid*mid/64;if(h<rhs)lo=mid;else hi=mid;}
 const candidates=[lo,hi];let u=candidates[0];
 for(const x of candidates)if(Math.abs(9*x/8+x*x*x/64-rhs)<Math.abs(9*u/8+u*u*u/64-rhs))u=x;
 need(Math.abs(9*u/8+u*u*u/64-rhs)<=2e-15,"bounded numerical inverse residual");
 return u;
}
function local(values,weights,arm="ndu"){
 need(Array.isArray(values)&&values.length>0&&values.length===weights.length,"nonempty matching local arrays");
 need(arm==="ndu"||arm==="mean","fixed operator arm");
 for(const x of values)need(Number.isFinite(x)&&x>=0&&x<=1,"every successor value in cube");
 for(const w of weights)need(Number.isFinite(w)&&w>=0,"nonnegative finite original weights");
 const W=sum(weights);need(Number.isFinite(W)&&W>0,"positive finite normalizer");
 const p=weights.map(w=>w/W),mu=sum(p.map((q,i)=>q*values[i]));
 const variance=sum(p.map((q,i)=>q*(values[i]-mu)**2));
 const rhs=arm==="ndu"?mu-variance/4:mu;
 const u=arm==="ndu"?inverse(rhs):rhs,den=arm==="ndu"?hp(u):1;
 const A=values.map((y,i)=>p[i]*(arm==="ndu"?1+(mu-y)/2:1)/den);
 const B=values.map(y=>(arm==="ndu"?(1+mu/2)*y-y*y/4:y)/den);
 const Bbar=sum(p.map((q,i)=>q*B[i]));
 const rawWeight=B.map(b=>(b-Bbar)/W);
 need([mu,variance,rhs,u,den,...A,...B,...rawWeight].every(Number.isFinite),"finite local value and differentials");
 return {value:u,probabilities:p,weights_sum:W,mean:mu,variance,rhs,h_prime:den,value_factors:A,probability_factors:B,raw_weight_factors:rawWeight};
}
function lawFrom(node){
 const l=node.law;need(l&&typeof l==="object","declared law");
 if(l.kind==="weights"){
  need(Array.isArray(l.values)&&l.values.length===node.children.length,"raw weight shape");
  return {weights:l.values.slice(),kind:l.kind};
 }
 need(l.kind==="softmax-floor"&&Array.isArray(l.logits)&&l.logits.length===node.children.length,"softmax shape");
 l.logits.forEach(x=>finite(x,"finite original logit"));
 const floors=l.floors===undefined?l.logits.map(()=>0):l.floors.slice();
 need(floors.length===l.logits.length&&floors.every(x=>Number.isFinite(x)&&x>=0),"fixed nonnegative coverage floors");
 const scale=1-sum(floors);need(scale>=0&&scale<=1,"coverage simplex");
 const mx=Math.max(...l.logits),exps=l.logits.map(z=>Math.exp(z-mx)),Z=sum(exps);
 need(Z>0&&Number.isFinite(Z),"finite softmax normalizer");
 const r=exps.map(x=>x/Z),q=r.map((x,i)=>floors[i]+scale*x);
 return {weights:q,kind:l.kind,soft:r,floors,scale};
}
function evaluate(tree,arm="ndu"){
 need(tree&&Array.isArray(tree.nodes)&&tree.nodes.length>0&&tree.nodes.length<=MAX_NODES,"bounded nonempty graph");
 need(Array.isArray(tree.roots)&&tree.roots.length>0,"external roots");
 const nodes=new Map(),publicKeys=new Map();let edgeCount=0;
 for(const n of tree.nodes){
  need(n&&typeof n.id==="string"&&n.id.length>0&&!nodes.has(n.id),"unique node id");
  need(n.kind==="leaf"||n.kind==="decision","node kind");
  if(n.kind==="decision"){
   need(typeof n.publicKey==="string"&&n.publicKey.length>0&&!publicKeys.has(n.publicKey),"one decision node per complete public information key");
   publicKeys.set(n.publicKey,n.id);
   need(Array.isArray(n.children)&&n.children.length>0,"decision successors");
   edgeCount+=n.children.length;need(edgeCount<=MAX_EDGES,"edge bound");
  }else need(Number.isFinite(n.value)&&n.value>=0&&n.value<=1,"terminal utility cube");
  nodes.set(n.id,n);
 }
 need(tree.roots.every(r=>r&&nodes.has(r.id)&&Number.isFinite(r.weight)&&r.weight>=0),"valid external root weights");
 const rootMass=sum(tree.roots.map(r=>r.weight));need(Math.abs(rootMass-1)<=2e-14,"external weights sum one; do not insert an NDU stage");
 const state=new Map(),memo=new Map(),order=[];
 function visit(id,depth){
  need(depth<=MAX_DEPTH&&nodes.has(id),"finite depth and known child");
  if(state.get(id)===1)throw Error("finite NDU: cycle");
  if(state.get(id)===2)return memo.get(id);
  state.set(id,1);const n=nodes.get(id);let v;
  if(n.kind==="leaf")v={value:n.value,kind:"leaf"};
  else{
   const y=n.children.map(child=>visit(child,depth+1).value),law=lawFrom(n);
   v={...local(y,law.weights,arm),kind:"decision",law,children:n.children.slice(),successor_values:y};
  }
  state.set(id,2);memo.set(id,v);order.push(id);return v;
 }
 let value=0;for(const r of tree.roots)value+=r.weight*visit(r.id,0).value;
 need(memo.size===nodes.size,"no unexamined unreachable nodes");
 const suffixDepth=Object.create(null);
 for(const id of order){const n=nodes.get(id);suffixDepth[id]=n.kind==="leaf"?0:1+n.children.reduce((m,child)=>Math.max(m,suffixDepth[child]),0);}
 for(const r of tree.roots)need(suffixDepth[r.id]<=MAX_DEPTH,"longest root-to-leaf path exceeds budget depth");
 need(Number.isFinite(value)&&value>=0&&value<=1,"finite global conditional-root mean");
 return {schema:"finite-ndu-forward.v1",arm,value,order,records:Object.fromEntries(memo),nodes:Object.fromEntries(nodes),roots:tree.roots.map(r=>({...r})),edge_count:edgeCount};
}
function reverse(forward){
 const adj=Object.fromEntries(forward.order.map(id=>[id,0])),leaf=Object.create(null),laws=Object.create(null);
 for(const r of forward.roots)adj[r.id]+=r.weight;
 for(const id of forward.order.slice().reverse()){
  const rec=forward.records[id],n=forward.nodes[id],lambda=adj[id];
  if(rec.kind==="leaf"){leaf[id]=lambda;continue;}
  rec.children.forEach((child,j)=>{adj[child]+=lambda*rec.value_factors[j];});
  const raw=rec.raw_weight_factors.map(x=>lambda*x);
  let primitive;
  if(rec.law.kind==="weights")primitive=raw;
  else{
   const mean=sum(rec.law.soft.map((r,j)=>r*raw[j]));
   primitive=rec.law.soft.map((r,j)=>rec.law.scale*r*(raw[j]-mean));
  }
  laws[id]={kind:rec.law.kind,cotangent:primitive,raw_weight_cotangent:raw,
   simplex_probability_cotangent:rec.probability_factors.map(x=>lambda*x)};
 }
 need([...Object.values(adj),...Object.values(leaf),...Object.values(laws).flatMap(x=>x.cotangent)].every(Number.isFinite),"finite complete reverse accumulation");
 return {schema:"finite-ndu-reverse.v1",global_value:forward.value,node_value_adjoints:adj,terminal_cotangents:leaf,law_cotangents:laws};
}
function sharedGradient(tree,parameterCount,arm="ndu"){
 need(Number.isInteger(parameterCount)&&parameterCount>0&&parameterCount<=4096,"bounded explicit test Jacobian width");
 const f=evaluate(tree,arm),r=reverse(f),g=Array(parameterCount).fill(0);
 for(const n of tree.nodes){
  if(n.kind==="leaf"){
   need(Array.isArray(n.derivative)&&n.derivative.length===parameterCount&&n.derivative.every(Number.isFinite),"complete terminal parameter Jacobian");
   n.derivative.forEach((d,k)=>{g[k]+=r.terminal_cotangents[n.id]*d;});
  }else{
   const jac=n.law.jacobian,c=r.law_cotangents[n.id].cotangent;
   need(Array.isArray(jac)&&jac.length===c.length&&jac.every(row=>Array.isArray(row)&&row.length===parameterCount&&row.every(Number.isFinite)),"complete original-weight/logit parameter Jacobian");
   jac.forEach((row,j)=>row.forEach((d,k)=>{g[k]+=c[j]*d;}));
  }
 }
 need(g.every(Number.isFinite),"finite shared vector");
 return {forward:f,reverse:r,gradient:g};
}
function conditionalProbabilityJacobian(forward,nodeId,parameterCount){
 const n=forward.nodes[nodeId],rec=forward.records[nodeId],jac=n.law.jacobian;
 need(rec.kind==="decision"&&Array.isArray(jac)&&jac.length===rec.children.length,"actual local primitive Jacobian");
 let dw;
 if(rec.law.kind==="weights")dw=jac;
 else{
  const avg=Array(parameterCount).fill(0);
  for(let j=0;j<jac.length;j++)for(let k=0;k<parameterCount;k++)avg[k]+=rec.law.soft[j]*jac[j][k];
  dw=jac.map((row,j)=>row.map((d,k)=>rec.law.scale*rec.law.soft[j]*(d-avg[k])));
 }
 const W=rec.weights_sum,dW=Array(parameterCount).fill(0);
 for(const row of dw)for(let k=0;k<parameterCount;k++)dW[k]+=row[k];
 return dw.map((row,j)=>row.map((d,k)=>(d-rec.probabilities[j]*dW[k])/W));
}
function exactPathScoreExpectation(tree,parameterCount,arm="ndu",maxPaths=200000){
 need(Number.isInteger(parameterCount)&&parameterCount>0&&parameterCount<=4096,"bounded score Jacobian width");
 need(Number.isInteger(maxPaths)&&maxPaths>0&&maxPaths<=200000,"bounded positive integer score path limit");
 const f=evaluate(tree,arm),expected=Array(parameterCount).fill(0),leafExpected=Array(parameterCount).fill(0),rows=[];
 let paths=0;
 function walk(id,probability,riskMultiplier,score,route){
  const rec=f.records[id],n=f.nodes[id];
  if(rec.kind==="leaf"){
   need(++paths<=maxPaths,"bounded exhaustive path count");
   const derivative=n.derivative;
   need(Array.isArray(derivative)&&derivative.length===parameterCount,"leaf path derivative");
   const estimator=score.map((v,k)=>v+riskMultiplier*derivative[k]);
   for(let k=0;k<parameterCount;k++){expected[k]+=probability*estimator[k];leafExpected[k]+=probability*riskMultiplier*derivative[k];}
   rows.push({route:route.slice(),sampling_probability:probability,risk_multiplier:riskMultiplier,estimator});
   return;
  }
  const dp=conditionalProbabilityJacobian(f,id,parameterCount),p=rec.probabilities;
  need(p.every(x=>x>0),"score route requires parameter-independent strictly positive support");
  const center=sum(p.map((q,j)=>q*rec.probability_factors[j]));
  for(let j=0;j<p.length;j++){
   const add=dp[j].map(d=>riskMultiplier*(rec.probability_factors[j]-center)*d/p[j]);
   const nextScore=score.map((v,k)=>v+add[k]);
   walk(rec.children[j],probability*p[j],riskMultiplier*rec.value_factors[j]/p[j],nextScore,[...route,[id,j]]);
  }
 }
 for(const r of f.roots)walk(r.id,r.weight,1,Array(parameterCount).fill(0),[]);
 need(expected.every(Number.isFinite),"finite exhaustive expected score");
 return {schema:"finite-ndu-path-score-expectation.v1",value:f.value,gradient:expected,terminal_gradient:leafExpected,path_count:paths,paths:rows,
 exact_conditional_values_supplied:true,finite_F64_enumeration_not_an_unbiased_critic_claim:true};
}
return {local,inverse,hPrime:hp,evaluate,reverse,sharedGradient,conditionalProbabilityJacobian,exactPathScoreExpectation};
}