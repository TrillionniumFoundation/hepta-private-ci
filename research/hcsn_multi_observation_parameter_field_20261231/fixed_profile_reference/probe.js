function runMultiObservationProbe(meta, onRecord) {
"use strict";
const counts={work_units:0,rational_constructions:0,gcd_steps:0,author:0,
 parse_task:0,cache_admit:0,load:0,forward:0,observe:0,reference:0,dense:0};
const MAX_WORK=5000000, MAX_BITS=1024;
const files={}, events=[], started=Date.now();
function demand(ok,msg){if(!ok)throw new Error(msg);}
function tick(){counts.work_units++;demand(counts.work_units<=MAX_WORK,"work budget");}
function abs(n){return n<0n?-n:n;}
function bits(n){return abs(n).toString(2).length;}
function R(n,d=1n){
 tick();counts.rational_constructions++;
 demand(typeof n==="bigint"&&typeof d==="bigint"&&d!==0n,"rational input");
 demand(bits(n)<=2*MAX_BITS+2&&bits(d)<=2*MAX_BITS+2,"transient bit budget");
 if(d<0n){n=-n;d=-d;}
 let a=abs(n),b=d;
 while(b){tick();counts.gcd_steps++;const z=a%b;a=b;b=z;}
 n/=a;d/=a;
 demand(bits(n)<=MAX_BITS&&bits(d)<=MAX_BITS,"reduced bit budget");
 return Object.freeze({n,d});
}
function add(a,b){return R(a.n*b.d+b.n*a.d,a.d*b.d);}
function sub(a,b){return R(a.n*b.d-b.n*a.d,a.d*b.d);}
function mul(a,b){return R(a.n*b.n,a.d*b.d);}
function div(a,b){return R(a.n*b.d,a.d*b.n);}
function neg(a){return R(-a.n,a.d);}
function cmp(a,b){tick();const d=a.n*b.d-b.n*a.d;return d<0n?-1:d>0n?1:0;}
function str(x){return x.n.toString()+"/"+x.d.toString();}
function read(x){
 demand(typeof x==="string"&&x.length<=64&&/^-?(0|[1-9][0-9]*)\/[1-9][0-9]*$/.test(x),"ratio spelling");
 const a=x.split("/"),v=R(BigInt(a[0]),BigInt(a[1]));
 demand(bits(v.n)<=32&&bits(v.d)<=32&&str(v)===x,"32-bit canonical ratio");
 return v;
}
function canon(value){
 function ordered(x){
  if(Array.isArray(x))return x.map(ordered);
  if(x&&typeof x==="object"){
   const y=Object.create(null);
   for(const k of Object.keys(x).sort())y[k]=ordered(x[k]);
   return y;
  }
  return x;
 }
 return JSON.stringify(ordered(value));
}
function copy(x){return JSON.parse(JSON.stringify(x));}
function frozen(x){
 if(x&&typeof x==="object"){for(const v of Object.values(x))frozen(v);Object.freeze(x);}
 return x;
}
function record(stage,data){
 const e={ordinal:events.length+1,stage,data:copy(data)};
 events.push(e);
 if(onRecord)onRecord(e);
}
const z=R(0n),one=R(1n),half=R(1n,2n);
function sum(xs){return xs.reduce(add,z);}
function best(xs){let v=xs[0];for(const x of xs.slice(1))if(cmp(x,v)>0)v=x;return v;}
function exact(a,b){return cmp(a,b)===0;}
function argmax(xs){const v=best(xs);return xs.findIndex(x=>exact(x,v));}
const I=[-2,-1,0,1,2],S=[-1,0,1],Z=[-2,2],saved=[-4,-3,-2,-1,0,1,2,3,4];
const authoredQ=["1/730","1/244","1/82","1/28","1/10","1/4","1/2",
 "3/4","9/10","27/28","81/82","243/244","729/730"].map(read);
const originalCache={schema:"hepta.fixed-five-state-absorption.v1",
 continuing_indices:S,stopping_indices:Z,selected_channels:[0,1,0],
 H:[["13/16","3/16"],["1/2","1/2"],["3/16","13/16"]],
 M:[["1/1","3/8"],["0/1","1/1"],["1/1","3/8"]]};
const baseline={prior:"1/2",odds_base:"3/1",steps:[1,2],
 costs:["2/25","7/50"],utilities:[["1/1","0/1"],["0/1","1/1"]]};
const changedCost=copy(baseline);changedCost.costs[0]="41/500";
const abstain=copy(baseline);abstain.utilities.push(["3/4","3/4"]);
const rejectedCost=copy(baseline);rejectedCost.costs[0]="1/12";
function qWritten(k){
 demand(Number.isInteger(k)&&k>=-6&&k<=6,"authored posterior extent");
 return authoredQ[k+6];
}
function posteriorForEnvelope(k){
 demand(Number.isInteger(k)&&Math.abs(k)<=64,"envelope scan budget");
 const n=3n**BigInt(Math.abs(k));
 return k<0?R(1n,1n+n):R(n,1n+n);
}
function parseTask(raw){
 counts.parse_task++;
 demand(raw&&typeof raw==="object"&&!Array.isArray(raw),"task object");
 demand(canon(Object.keys(raw).sort())===canon(["costs","odds_base","prior","steps","utilities"]),"task keys");
 demand(raw.prior==="1/2"&&raw.odds_base==="3/1"&&canon(raw.steps)==="[1,2]","fixed observation law");
 demand(Array.isArray(raw.costs)&&raw.costs.length===2,"cost extent");
 const costs=raw.costs.map(read);demand(costs.every(c=>cmp(c,z)>0),"positive costs");
 demand(Array.isArray(raw.utilities)&&raw.utilities.length>=1&&raw.utilities.length<=16,"utility extent");
 const utilities=raw.utilities.map(row=>{
  demand(Array.isArray(row)&&row.length===2,"utility row");
  return row.map(read);
 });
 return {raw:copy(raw),costs,utilities};
}
function terminal(q,task){return task.utilities.map(u=>add(mul(q,u[0]),mul(sub(one,q),u[1])));}
function stop(q,task){return best(terminal(q,task));}
function probability(k,j){
 const q=qWritten(k);
 return j===0?add(R(1n,4n),mul(half,q)):add(R(1n,10n),mul(R(4n,5n),q));
}
function requiredIndices(task){
 const r0=best(task.utilities.map(u=>u[0])),r1=best(task.utilities.map(u=>u[1]));
 const c=cmp(task.costs[0],task.costs[1])<=0?task.costs[0]:task.costs[1];
 let lo=z,hi=one;
 for(const u of task.utilities){
  const a=sub(r0,u[0]),b=sub(r1,u[1]),slope=sub(a,b);
  if(exact(slope,z)){if(cmp(b,c)<=0)return [];continue;}
  const edge=div(sub(c,b),slope);
  if(cmp(slope,z)>0){if(cmp(edge,lo)>0)lo=edge;}
  else if(cmp(edge,hi)<0)hi=edge;
  if(cmp(lo,hi)>=0)return [];
 }
 demand(cmp(lo,z)>0&&cmp(hi,one)<0,"finite positive-cost envelope");
 demand(cmp(posteriorForEnvelope(-64),lo)<=0&&cmp(posteriorForEnvelope(64),hi)>=0,"envelope scan budget");
 const required=[];
 for(let k=-64;k<=64;k++){
  const q=posteriorForEnvelope(k);
  if(cmp(q,lo)>0&&cmp(q,hi)<0)required.push(k);
 }
 return required;
}
function admitCache(raw){
 counts.cache_admit++;
 demand(raw&&canon(Object.keys(raw).sort())===canon(Object.keys(originalCache).sort()),"cache keys");
 for(const k of ["schema","continuing_indices","stopping_indices","selected_channels"])
  demand(canon(raw[k])===canon(originalCache[k]),"cache source mapping");
 function matrix(name,width){
  const m=raw[name];
  demand(Array.isArray(m)&&m.length===3&&m.every(a=>Array.isArray(a)&&a.length===width),"cache shape");
  return m.map(a=>a.map(read));
 }
 const H=matrix("H",2),M=matrix("M",2);
 const P=S.map(()=>S.map(()=>z)),B=S.map(()=>Z.map(()=>z)),C=S.map(()=>[z,z]);
 for(let i=0;i<S.length;i++){
  const k=S[i],j=originalCache.selected_channels[i],step=j+1,a=probability(k,j);
  C[i][j]=one;
  for(const [to,p] of [[k-step,sub(one,a)],[k+step,a]]){
   const v=S.indexOf(to);
   if(v>=0)P[i][v]=add(P[i][v],p);
   else {const w=Z.indexOf(to);demand(w>=0,"complete absorption boundary");B[i][w]=add(B[i][w],p);}
  }
 }
 for(let i=0;i<3;i++){
  demand(H[i].every(x=>cmp(x,z)>=0)&&exact(sum(H[i]),one),"absorption mass");
  demand(M[i].every(x=>cmp(x,z)>=0),"negative occupation");
  for(let j=0;j<2;j++){
   demand(exact(sub(H[i][j],sum(P[i].map((p,k)=>mul(p,H[k][j])))),B[i][j]),"absorption residual");
   demand(exact(sub(M[i][j],sum(P[i].map((p,k)=>mul(p,M[k][j])))),C[i][j]),"occupation residual");
  }
 }
 return {H,M};
}
function author(rawTask,rawCache){
 counts.author++;
 const task=parseTask(rawTask),cache=admitCache(rawCache),required=requiredIndices(task);
 demand(required.every(k=>I.includes(k)),"new envelope exceeds saved interior");
 const boundary=Z.map(k=>stop(qWritten(k),task)),V={};
 for(let i=0;i<S.length;i++)
  V[S[i]]=sub(sum(cache.H[i].map((h,j)=>mul(h,boundary[j]))),
              sum(cache.M[i].map((m,j)=>mul(m,task.costs[j]))));
 function value(k){return Object.hasOwn(V,k)?V[k]:stop(qWritten(k),task);}
 const rows=saved.map(k=>{
  const q=qWritten(k),weights=terminal(q,task);
  for(let j=0;j<2;j++){
   const a=probability(k,j),d=j+1;
   weights.push(sub(add(mul(sub(one,a),value(k-d)),mul(a,value(k+d))),task.costs[j]));
  }
  const action=argmax(weights),channel=action-task.utilities.length;
  const children=channel>=0?[saved.indexOf(k-channel-1),saved.indexOf(k+channel+1)]:[-1,-1];
  return {index:k,belief:str(q),weights:weights.map(str),value:str(value(k)),action,children};
 });
 record("authored_rows_before_check",{input:copy(rawTask),rows:copy(rows)});
 for(const row of rows){
  const ws=row.weights.map(read);
  demand(str(best(ws))===row.value,"whole-interior Bellman optimality");
  if(row.action>=task.utilities.length)demand(row.children.every(i=>i>=0),"selected child extent");
 }
 return {schema:"hepta.multi-observation-authored-probe.v1",
  source_blob:meta.source_blob,protocol_blob:meta.protocol_blob,
  input:copy(rawTask),cache:copy(rawCache),old_internal_indices:I,
  new_required_indices:required,initial_row:4,rows};
}
function strictObject(text){
 demand(typeof text==="string"&&text.length<=131072,"head byte budget");
 let depth=0,quoted=false,escaped=false;
 for(const ch of text){
  demand(ch.charCodeAt(0)<128,"ASCII head");
  if(quoted){if(escaped)escaped=false;else if(ch==="\\")escaped=true;else if(ch==='"')quoted=false;}
  else if(ch==='"')quoted=true;
  else if(ch==="["||ch==="{"){depth++;demand(depth<=32,"head depth");}
  else if(ch==="]"||ch==="}"){depth--;demand(depth>=0,"head depth");}
 }
 const raw=JSON.parse(text);demand(canon(raw)===text,"canonical head");return raw;
}
function loadHead(text){
 counts.load++;
 const raw=strictObject(text);
 demand(raw.source_blob===meta.source_blob&&raw.protocol_blob===meta.protocol_blob,"head source binding");
 const expected=author(raw.input,raw.cache);
 demand(canon(expected)===text,"complete saved head");
 return frozen({identity:text,body:expected});
}
function state(head,row){return {head_id:head.identity,row};}
function checkState(head,s){
 demand(s&&Object.keys(s).length===2&&typeof s.head_id==="string"&&s.head_id===head.identity,"state identity");
 demand(Number.isInteger(s.row)&&s.row>=0&&s.row<head.body.rows.length,"state row");
}
function forward(head,s){
 counts.forward++;checkState(head,s);const row=head.body.rows[s.row];
 return {head_id:head.identity,row:s.row,weights:row.weights.slice(),value:row.value,action:row.action};
}
function observe(head,s,channel,observation){
 counts.observe++;checkState(head,s);
 demand(Number.isInteger(channel)&&channel>=0&&channel<2,"channel");
 demand(Number.isInteger(observation)&&(observation===-1||observation===1),"observation");
 const row=head.body.rows[s.row],chosen=row.action-head.body.input.utilities.length;
 demand(chosen>=0,"terminal state");demand(chosen===channel,"selected observation channel");
 return state(head,row.children[observation===1?1:0]);
}
function referencePosterior(k){
 let power=1n;for(let n=0;n<Math.abs(k);n++){tick();power*=3n;}
 return k>=0?R(power,power+1n):R(1n,power+1n);
}
function referenceProbability(k,j){
 const odds=j===0?3n:9n,p=R(odds,odds+1n),q=referencePosterior(k);
 return add(mul(q,p),mul(sub(one,q),sub(one,p)));
}
function dense(A,b){
 counts.dense++;
 const n=b.length,w=A.map((row,i)=>[...row,b[i]]);
 for(let c=0;c<n;c++){
  let pivot=c;while(pivot<n&&w[pivot][c].n===0n)pivot++;
  demand(pivot<n,"reference singular policy");
  [w[c],w[pivot]]=[w[pivot],w[c]];
  const divisor=w[c][c];for(let j=c;j<=n;j++)w[c][j]=div(w[c][j],divisor);
  for(let i=0;i<n;i++)if(i!==c&&w[i][c].n!==0n){
   const factor=w[i][c];for(let j=c;j<=n;j++)w[i][j]=sub(w[i][j],mul(factor,w[c][j]));
  }
 }
 return w.map(row=>row[n]);
}
function reference(rawTask,label){
 counts.reference++;
 const task={costs:rawTask.costs.map(read),utilities:rawTask.utilities.map(u=>u.map(read))};
 const systems=[],optimal=I.map(()=>null);
 for(let code=0;code<243;code++){
  let ordinal=code;const policy=I.map(()=>{const choice=ordinal%3;ordinal=Math.floor(ordinal/3);return choice;});
  const A=I.map((_,i)=>I.map((__,j)=>i===j?one:z)),rhs=I.map(()=>z);
  for(let i=0;i<I.length;i++){
   const k=I[i],choice=policy[i];
   if(choice===0){rhs[i]=stop(referencePosterior(k),task);continue;}
   const j=choice-1,p=referenceProbability(k,j),d=j+1;
   rhs[i]=neg(task.costs[j]);
   for(const [to,chance] of [[k-d,sub(one,p)],[k+d,p]]){
    const at=I.indexOf(to);
    if(at>=0)A[i][at]=sub(A[i][at],chance);
    else rhs[i]=add(rhs[i],mul(chance,stop(referencePosterior(to),task)));
   }
  }
  const savedSystem={code,policy,A:A.map(row=>row.map(str)),rhs:rhs.map(str)};
  systems.push(savedSystem);record("reference_input",{label,system:copy(savedSystem)});
  const x=dense(A,rhs);savedSystem.x=x.map(str);record("reference_return",{label,code,x:x.map(str)});
  for(let i=0;i<I.length;i++){
   demand(exact(sum(A[i].map((a,j)=>mul(a,x[j]))),rhs[i]),"reference residual");
   if(optimal[i]===null||cmp(x[i],optimal[i])>0)optimal[i]=x[i];
  }
  savedSystem.residual_exact=true;
 }
 function v(k){const n=I.indexOf(k);return n>=0?optimal[n]:stop(referencePosterior(k),task);}
 const rows=saved.map(k=>{
  const q=referencePosterior(k),weights=terminal(q,task);
  for(let j=0;j<2;j++){
   const p=referenceProbability(k,j),d=j+1;
   weights.push(sub(add(mul(sub(one,p),v(k-d)),mul(p,v(k+d))),task.costs[j]));
  }
  demand(exact(best(weights),v(k)),"independent Bellman envelope");
  return {index:k,belief:str(q),weights:weights.map(str),value:str(v(k)),action:argmax(weights)};
 });
 const result={label,task:copy(rawTask),internal:I,systems,rows};
 files[label+"/REFERENCE.json"]=result;return result;
}
function refusal(name,expected,fn){
 record("negative_enter",{name});let error=null;
 try{fn();}catch(e){error=String(e.message||e);}
 record("negative_return",{name,error});
 demand(error!==null&&error.includes(expected),"expected refusal: "+name);
 return {name,error};
}
try{
 demand(meta&&/^[a-f0-9]{40}$/.test(meta.source_blob)&&/^[a-f0-9]{40}$/.test(meta.protocol_blob),"immutable source/protocol binding");
 record("begin",{source_blob:meta.source_blob,protocol_blob:meta.protocol_blob,
 runtime:"functions.exec managed V8 isolate; engine version and OS limits not exposed",
 numerical_limits:{max_work_units:MAX_WORK,max_reduced_fraction_bits:MAX_BITS,states:5,policies_per_reference:243}});
 files["CACHE.json"]=copy(originalCache);
 const positives=[["baseline",baseline],["cost_edit",changedCost],["new_abstain",abstain]],heads={};
 let forwards=0,observationSuccess=0,observationTerminalRefusals=0,qScalars=0;
 for(const [label,task] of positives){
  const body=author(task,originalCache),text=canon(body);files[label+"/HEAD.json"]=body;
  record("author_return",{label,head:body});
  const head=loadHead(text);heads[label]=head;
  for(let i=0;i<saved.length;i++){
   const st=state(head,i),before=canon(st),out=forward(head,st);
   record("forward_return",{label,input_before:JSON.parse(before),returned:out,state_after:copy(st)});
   const stored=body.rows[i];
   demand(canon(out)===canon({head_id:head.identity,row:i,weights:stored.weights,value:stored.value,action:stored.action}),"complete actual forward return");
   demand(canon(st)===before,"forward input state unchanged");
   forwards++;qScalars+=out.weights.length;
   const chosen=head.body.rows[i].action-task.utilities.length;
   for(const observation of [-1,1]){
    let returned=null,error=null;
    try{returned=observe(head,st,chosen>=0?chosen:0,observation);}catch(e){error=String(e.message||e);}
    record("observe_return",{label,input_before:JSON.parse(before),channel:chosen>=0?chosen:0,observation,returned,error,state_after:copy(st)});
    demand(canon(st)===before,"observe input state unchanged");
    if(chosen>=0){
     const destination=saved.indexOf(stored.index+observation*(chosen+1));
     demand(error===null&&canon(returned)===canon({head_id:head.identity,row:destination})&&destination>=0,"complete actual observation return");
     observationSuccess++;
    }
    else{demand(returned===null&&error==="terminal state","terminal observation refusal");observationTerminalRefusals++;}
   }
  }
  const ref=reference(task,label);
  for(let i=0;i<saved.length;i++){
   const actual=body.rows[i],wanted=ref.rows[i];
   for(const key of ["index","belief","weights","value","action"])
    demand(canon(actual[key])===canon(wanted[key]),"independent head comparison");
   const channel=wanted.action-task.utilities.length;
   const expectedChildren=channel>=0?[saved.indexOf(wanted.index-channel-1),saved.indexOf(wanted.index+channel+1)]:[-1,-1];
   demand(canon(actual.children)===canon(expectedChildren),"independent complete child comparison");
  }
 }
 const negatives=[];
 negatives.push(refusal("changed-cost-needs-new-policy","Bellman optimality",()=>author(rejectedCost,originalCache)));
 const failedCandidate=events.filter(e=>e.stage==="authored_rows_before_check"&&e.data.input.costs[0]==="1/12").at(-1);
 demand(failedCandidate!==undefined,"failed edit raw rows retained");
 const badRow=failedCandidate.data.rows[3];
 demand(badRow.value==="917/1200"&&badRow.weights[3]==="3057/4000","failed edit exact row");
 demand(str(sub(read(badRow.weights[3]),read(badRow.value)))==="1/12000","failed edit Bellman gap");
 files["REJECTED_EDIT_WITNESS.json"]={source:"retained candidate rows before rejection",row:copy(badRow),gap:"1/12000",new_reference_solves:0};
 const expanded=copy(baseline);expanded.costs[0]="1/100";
 negatives.push(refusal("expanded-envelope","exceeds saved interior",()=>author(expanded,originalCache)));
 const badH=copy(originalCache);badH.H[0]=["329/400","71/400"];
 negatives.push(refusal("corrupt-H-preserving-row-mass","absorption residual",()=>author(baseline,badH)));
 const badM=copy(originalCache);badM.M[0][1]="1/2";
 negatives.push(refusal("corrupt-M","occupation residual",()=>author(baseline,badM)));
 const badZ=copy(originalCache);badZ.stopping_indices=[2,-2];
 negatives.push(refusal("reordered-absorption-boundary","cache source mapping",()=>author(baseline,badZ)));
 const corruptHead=copy(heads.baseline.body);corruptHead.rows[4].weights[2]="1/2";
 negatives.push(refusal("corrupt-stored-Q","complete saved head",()=>loadHead(canon(corruptHead))));
 const zero=copy(baseline);zero.costs[0]="0/1";
 negatives.push(refusal("zero-cost","positive costs",()=>author(zero,originalCache)));
 const spelling=copy(baseline);spelling.costs[0]="04/50";
 negatives.push(refusal("noncanonical-ratio","ratio spelling",()=>author(spelling,originalCache)));
 const floating=copy(baseline);floating.costs[0]=0.08;
 negatives.push(refusal("floating-cost","ratio spelling",()=>author(floating,originalCache)));
 negatives.push(refusal("wrong-selected-channel","selected observation channel",()=>observe(heads.baseline,state(heads.baseline,4),0,1)));
 negatives.push(refusal("invalid-observation","observation",()=>observe(heads.baseline,state(heads.baseline,4),1,0)));
 negatives.push(refusal("parent-state-on-edited-head","state identity",()=>forward(heads.cost_edit,state(heads.baseline,4))));
 negatives.push(refusal("out-of-range-channel","channel",()=>observe(heads.baseline,state(heads.baseline,4),2,1)));
 const changedLaw=copy(baseline);changedLaw.steps=[1,3];
 negatives.push(refusal("changed-observation-law","fixed observation law",()=>author(changedLaw,originalCache)));
 demand(counts.dense===729&&counts.reference===3,"fixed reference budget");
 demand(forwards===27&&observationSuccess===18&&observationTerminalRefusals===36&&qScalars===117,"fixed output budget");
 demand(negatives.length===14,"fixed negative budget");
 const expectedCalls={author:16,parse_task:16,cache_admit:12,load:4,forward:28,observe:57,reference:3,dense:729};
 demand(Object.entries(expectedCalls).every(([key,wanted])=>counts[key]===wanted),"exact entered API counts");
 for(const [label,head] of Object.entries(heads))
  demand(canon(head.body)===head.identity&&canon(files[label+"/HEAD.json"])===head.identity,"all parent heads unchanged");
 files["RESULT.json"]={status:"passed",new_authored_heads:3,stored_rows:27,stored_Q_scalars:qScalars,
 independent_reference_tasks:3,new_dense_systems:counts.dense,successful_forward:forwards,
 observation_attempts_over_all_stored_rows:54,successful_observe:observationSuccess,
 terminal_observation_refusals:observationTerminalRefusals,explicit_negative_refusals:negatives,
 cached_operator_candidate_policy_solves:0,gradients:0,native:0,core_vm:0,gpu:0,natural_samples:0,
 actual_cold_processes:0,same_objective_improvement_claim:false,counts:{...counts},
 wall_elapsed_milliseconds:Date.now()-started,source_blob:meta.source_blob,protocol_blob:meta.protocol_blob,
 runtime:"functions.exec managed V8 isolate; no OS CPU/memory limit claims"};
}catch(error){
 files["RESULT.json"]={status:"failed",error:String(error.message||error),counts:{...counts},
 wall_elapsed_milliseconds:Date.now()-started,source_blob:meta&&meta.source_blob,
 protocol_blob:meta&&meta.protocol_blob,automatic_retry:false};
}
files["EVENTS.json"]={events};
return {files,result:files["RESULT.json"]};
}
