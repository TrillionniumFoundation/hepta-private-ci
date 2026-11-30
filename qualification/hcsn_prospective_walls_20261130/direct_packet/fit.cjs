// Same-graph fitting of the priced six-bit receiver from terminal labels.
const fs = require("node:fs"), path = require("node:path"), crypto = require("node:crypto");
const {prepare, receiver, random} = require("../bit_channel/study.cjs");
const gain = .2935240822179327, lo = Math.log1p(-gain), span = Math.log1p(gain)-lo;
const T = 6, L = 1<<T, ridge = .001;
const zeros=n=>new Float64Array(n);
const matrix=(n,m)=>Array.from({length:n},()=>zeros(m));
let calls={sender_sequences:0,word_weighted_head_solves:0,hidden_ls_solves:0};
function probabilities(x,w) {
  calls.sender_sequences++;
  const q=zeros(T), slopes=zeros(T);
  let prev=0;
  x.forEach((row,t)=>{
    let u=w[row.length]+.5*prev;
    for(let j=0;j<row.length;j++) u+=w[j]*row[j];
    const s=Math.tanh(u);
    prev=Math.log1p(gain*s); q[t]=(prev-lo)/span;
    slopes[t]=gain*(1-s*s)/(1+gain*s);
  });
  const prob=zeros(L); prob[0]=1;
  for(let t=0;t<T;t++) for(let i=0;i<(1<<t);i++) {
    const old=prob[i];
    prob[i+(1<<t)]=old*q[t]; prob[i]=old*(1-q[t]);
  }
  return {q,slopes,prob};
}
function solve(gram,rhs) {
  const n=gram.length,k=rhs[0].length, lower=matrix(n,n);
  for(let i=0;i<n;i++) for(let j=0;j<=i;j++) {
    let v=gram[i][j];
    for(let a=0;a<j;a++) v-=lower[i][a]*lower[j][a];
    if(i===j && !(v>0)) throw Error("non-positive system");
    lower[i][j]=i===j ? Math.sqrt(v) : v/lower[j][j];
  }
  const out=matrix(n,k);
  for(let i=0;i<n;i++) for(let c=0;c<k;c++) {
    let b=rhs[i][c];
    for(let j=0;j<i;j++) b-=lower[i][j]*out[j][c];
    out[i][c]=b/lower[i][i];
  }
  for(let i=n-1;i>=0;i--) for(let c=0;c<k;c++) {
    let b=out[i][c];
    for(let j=i+1;j<n;j++) b-=lower[j][i]*out[j][c];
    out[i][c]=b/lower[i][i];
  }
  return out;
}
function headSolve(data,w,features,k) {
  calls.word_weighted_head_solves++;
  const d=features[0].length, gram=matrix(d,d), rhs=matrix(d,k), count=matrix(L,k);
  for(const s of data) {
    const {prob}=probabilities(s.x,w);
    for(let i=0;i<L;i++) count[i][s.y]+=prob[i]/data.length;
  }
  for(let i=0;i<L;i++) {
    const mass=count[i].reduce((a,b)=>a+b,0);
    for(let j=0;j<d;j++) {
      for(let a=0;a<=j;a++) gram[j][a]+=mass*features[i][j]*features[i][a];
      for(let c=0;c<k;c++) rhs[j][c]+=features[i][j]*count[i][c];
    }
  }
  for(let j=1;j<d;j++) gram[j][j]+=ridge;
  return solve(gram,rhs);
}
function tables(features,head,k) {
  const sq=matrix(k,L), ce=matrix(k,L), scores=matrix(L,k), pred=new Int32Array(L);
  for(let i=0;i<L;i++) {
    for(let c=0;c<k;c++) for(let j=0;j<head.length;j++) scores[i][c]+=features[i][j]*head[j][c];
    const max=Math.max(...scores[i]), norm=max+Math.log(scores[i].reduce((s,v)=>s+Math.exp(v-max),0));
    pred[i]=scores[i].indexOf(max);
    const sqNorm=scores[i].reduce((s,v)=>s+v*v,0);
    for(let c=0;c<k;c++){sq[c][i]=sqNorm+1-2*scores[i][c]; ce[c][i]=norm-scores[i][c];}
  }
  return {sq,ce,scores,pred};
}
function differences(q,loss) {
  // Conditional interventions do not divide by a probability; q=0 or 1 is valid.
  const steps=[],prefix=zeros(L); prefix[0]=1;
  for(let t=0;t<T;t++) {
    const n=1<<t; steps.push(prefix.slice(0,n));
    for(let i=0;i<n;i++){const v=prefix[i]; prefix[i+n]=v*q[t]; prefix[i]=v*(1-q[t]);}
  }
  const work=Float64Array.from(loss), delta=zeros(T);
  for(let t=T-1;t>=0;t--) for(let i=0;i<(1<<t);i++) {
    const v=work[i+(1<<t)]-work[i]; delta[t]+=steps[t][i]*v; work[i]+=q[t]*v;
  }
  return delta;
}
function risk(data,w,f,head,k,withGrad=false) {
  const lut=tables(f,head,k), g=zeros(w.length), gh=matrix(head.length,k);
  const counts=withGrad?matrix(L,k):null;
  let error=0,nll=0,correct=0,penalty=0;
  for(const {x,y} of data) {
    const {q,slopes,prob}=probabilities(x,w);
    for(let i=0;i<L;i++) {
      error+=prob[i]*lut.sq[y][i]; nll+=prob[i]*lut.ce[y][i]; correct+=prob[i]*(lut.pred[i]===y);
      if(withGrad) counts[i][y]+=prob[i]/data.length;
    }
    if(withGrad) {
      const effects=differences(q,lut.sq[y]); let carry=0;
      for(let t=T-1;t>=0;t--) {
        const du=slopes[t]*(effects[t]/span+carry); carry=.5*du;
        for(let j=0;j<x[t].length;j++) g[j]+=du*x[t][j]/data.length;
        g[w.length-1]+=du/data.length;
      }
    }
  }
  for(let j=1;j<head.length;j++) for(let c=0;c<k;c++) penalty+=ridge*head[j][c]**2;
  if(withGrad)for(let i=0;i<L;i++){
    const mass=counts[i].reduce((a,b)=>a+b,0);
    for(let c=0;c<k;c++)for(let j=0;j<head.length;j++) gh[j][c]+=2*f[i][j]*(mass*lut.scores[i][c]-counts[i][c]);
  }
  if(withGrad)for(let j=1;j<head.length;j++)for(let c=0;c<k;c++)gh[j][c]+=2*ridge*head[j][c];
  return {obj:error/data.length+penalty,mse:error/data.length,nll:nll/data.length,accuracy:correct/data.length,g,gh};
}
function proposal(data,w,lut,eta) {
  calls.hidden_ls_solves++;
  const d=w.length, gram=matrix(d,d), rhs=matrix(d,1);
  for(const s of data) {
    const {q}=probabilities(s.x,w), effect=differences(q,lut.sq[s.y]);
    let desiredPrev=0;
    for(let t=0;t<T;t++) {
      const p=Math.min(1-1e-10,Math.max(1e-10,q[t]));
      const logodds=Math.log(p)-Math.log1p(-p)-eta*effect[t];
      const next=Math.max(1e-9,Math.min(1-1e-9,1/(1+Math.exp(-logodds))));
      const desired=lo+span*next;
      const target=Math.atanh(Math.expm1(desired)/gain)-.5*desiredPrev;
      desiredPrev=desired;
      const row=[...s.x[t],1];
      for(let j=0;j<d;j++){rhs[j][0]+=row[j]*target;for(let i=0;i<=j;i++)gram[j][i]+=row[j]*row[i];}
    }
  }
  for(let j=0;j<d;j++){gram[j][j]+=1e-7;rhs[j][0]+=1e-7*w[j];}
  return Float64Array.from(solve(gram,rhs),row=>row[0]);
}
function adam(param,grad,first,second,t) {
  for(let j=0;j<param.length;j++) {
    first[j]=.9*first[j]+.1*grad[j]; second[j]=.999*second[j]+.001*grad[j]**2;
    param[j]-=.03*first[j]/(1-.9**t)/(Math.sqrt(second[j]/(1-.999**t))+1e-8);
  }
}
function run(train,test,k,method,seed) {
  const t0=process.hrtime.bigint(), f=receiver("physical"), d=train[0].x[0].length, rng=random(seed);
  let w=Float64Array.from({length:d+1},()=>(rng()-.5)*.7/Math.sqrt(d)), start=w.slice();
  let h=headSolve(train,w,f,k);
  const loss0=risk(train,w,f,h,k).obj, log=[loss0];
  const first=zeros(w.length),second=zeros(w.length), m=matrix(h.length,k),v=matrix(h.length,k);
  const steps=({frozen:0,direct:24,reducedBP:24,BP:100})[method];
  if(steps===undefined)throw Error("unknown method");
  for(let t=1;t<=steps;t++) {
    if(method==="direct") {
      const lut=tables(f,h,k); let best=w, bestLoss=log.at(-1);
      for(const eta of [1,4]) {
        const target=proposal(train,w,lut,eta);
        for(const mix of [1,.5,.25]){
          const candidate=w.map((a,i)=>a+mix*(target[i]-a));
          const loss=risk(train,candidate,f,h,k).obj;
          if(loss<bestLoss){bestLoss=loss;best=candidate;}
        }
      }
      w=best; h=headSolve(train,w,f,k);
    } else {
      const {g,gh}=risk(train,w,f,h,k,true);
      adam(w,g,first,second,t);
      if(method==="reducedBP") h=headSolve(train,w,f,k);
      else for(let j=0;j<h.length;j++) adam(h[j],gh[j],m[j],v[j],t);
    }
    const value=risk(train,w,f,h,k).obj;
    if(method==="direct" && value>log.at(-1)+1e-10) throw Error("lost monotonicity");
    log.push(value);
  }
  const summarize=({obj,mse,nll,accuracy})=>({obj,mse,nll,accuracy});
  return {seed,method,train:summarize(risk(train,w,f,h,k)),held:summarize(risk(test,w,f,h,k)),
          initial:loss0,curve:log,sender_move:Math.hypot(...w.map((val,j)=>val-start[j])),
          calls,fit_plus_score_seconds:Number(process.hrtime.bigint()-t0)*1e-9};
}
if(require.main===module) {
  const [dir,name,method,seed]=process.argv.slice(2);
  const manifest=require("./sources.json");
  const read=part=>{
    const raw=fs.readFileSync(path.join(dir,name+"_"+part+".ts"));
    const oid=crypto.createHash("sha1").update("blob "+raw.length+"\0").update(raw).digest("hex");
    if(oid!==manifest[name][part].sha)throw Error("dataset hash");
    return raw.toString("utf8");
  };
  const {train,test,labels}=prepare(read("TRAIN"),read("TEST"));
  console.log(JSON.stringify(run(train,test,labels.length,method,Number(seed))));
}
module.exports={headSolve,risk,proposal,probabilities,differences,tables};
