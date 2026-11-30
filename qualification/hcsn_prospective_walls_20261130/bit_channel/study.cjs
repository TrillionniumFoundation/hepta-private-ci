// Stationary He–Xiong endpoint quotes. The short log-grid uses the initial-value
// form of the equity ODE, which avoids subtracting two global resolvent tails.
const gain = 0.2935240822179327;
const low = Math.log1p(-gain), high = Math.log1p(gain);
const grid = [.075, .225, .375, .525];
const reset = [0, .5, .5, 0];
const variance = .23 ** 2, mu = .08 - .02 - variance / 2;
const speed = Math.hypot(mu, .23 * Math.sqrt(.16));
const eta = 2 * .08 / (speed + mu), gamma = (speed + mu) / variance;
function normal(x) {
  // Gaussian tail calculation via the regularized incomplete gamma at 1/2.
  if (Math.abs(x) > 12) return x < 0 ? 0 : 1;
  const z = x*x/2;
  if (z === 0) return .5;
  let tail;
  const factor = Math.exp(-z + .5*Math.log(z)) / Math.sqrt(Math.PI);
  if (z < 1.5) {
    let term=2, sum=2;
    for (let k=1;k<100;k++) {
      term *= z/(.5+k); sum += term;
      if (Math.abs(term) < 2e-16*Math.abs(sum)) break;
    }
    tail = .5*(1 - factor*sum);
  } else {
    let b=z+.5, c=1e30, d=1/b, h=d;
    for (let k=1;k<250;k++) {
      const a=-k*(k-.5); b+=2; d=1/(b+a*d); c=b+a/c;
      const update=d*c; h*=update; if(Math.abs(update-1)<3e-15) break;
    }
    tail=.5*factor*h;
  }
  return x < 0 ? tail : 1-tail;
}
function simpson(fn, a, b, n) {
  const step = (b-a)/n;
  let sum = fn(a)+fn(b);
  for(let i=1;i<n;i++) sum+=(i%2 ? 4 : 2)*fn(a+i*step);
  return sum*step/3;
}
function hit(x,discount) {
  const v=Math.hypot(mu,.23*Math.sqrt(2*discount));
  return Math.exp(-(mu+v)*x/variance)*normal((v-x)/.23)
       + Math.exp(-(mu-v)*x/variance)*normal((-v-x)/.23);
}
function quoteTable() {
  const discountedRate=.09, c=6.39, recovery=.60;
  const moment = q=>simpson(x=>Math.exp(-eta*x)*hit(x,q),0,3,1800);
  const f = moment(0), g=moment(discountedRate);
  return [.72,1.28].map(factor=>{
    const p=61.68*factor, coupon=c/discountedRate;
    const forward=Math.exp(-discountedRate)*(p-coupon);
    const cash0=-(1-.27)*c + coupon + forward-p;
    const wall=(-cash0/eta+forward*f+coupon*g)/(.02/(eta-1)+recovery*g);
    const cash=y=>.02*wall*Math.exp(y)+cash0-forward*hit(y,0)+(recovery*wall-coupon)*hit(y,discountedRate);
    const equity=grid.map(x=>-simpson(y=>(Math.exp(eta*(x-y))-Math.exp(-gamma*(x-y)))*cash(y),0,x,160)/speed);
    const put=grid.map(x=>wall/gamma*Math.exp(-gamma*x));
    return {wall,equity,put};
  });
}
const quotes=quoteTable();
function transport(live, drift) {
  const dt=.25, scale=.23*Math.sqrt(dt), cuts=[0,.15,.30,.45,Infinity];
  const next=[0,0,0,0];
  let fired=0;
  for(let i=0;i<4;i++) {
    const x=grid[i], tilt=Math.exp(-2*drift*x/variance);
    const a=x+drift*dt, b=-x+drift*dt;
    function bin(mean,lo,hi) {
      const l=(lo-mean)/scale,r=(hi-mean)/scale;
      return l>0 ? normal(-l)-normal(-r) : normal(r)-normal(l);
    }
    fired+=live[i]*(normal(-a/scale)+tilt*normal(b/scale));
    for(let j=0;j<4;j++) next[j]+=live[i]*Math.max(0,bin(a,cuts[j],cuts[j+1])-tilt*bin(b,cuts[j],cuts[j+1]));
  }
  return {next,fired};
}
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
function physicalFeatures(word, priced) {
  let mark=0, fired=0, live=reset.slice();
  let equity=dot(reset,quotes[0].equity.map((v,i)=>(v+quotes[1].equity[i])/2));
  let put=dot(reset,quotes[0].put.map((v,i)=>(v+quotes[1].put[i])/2));
  const out=[1];
  for(let t=0;t<6;t++) {
    const decoded=(word>>t)&1 ? high : low;
    const drive=Math.tanh(decoded/gain+.1*mark+.25*fired);
    const nextMark=Math.log1p(gain*drive), active=live.reduce((a,b)=>a+b,0);
    const center=active>0 ? dot(live,grid)/active : .30;
    const recovery=priced ? .20*Math.tanh(equity/20)*(.30-center) : 0;
    const panic=priced ? .20*Math.tanh(put/20) : 0;
    const step=transport(live, mu-.7*drive+recovery-panic+(mark-nextMark)/.25);
    live=step.next.map((a,i)=>a+fired*reset[i]); fired=step.fired;
    if(Math.abs(fired+live.reduce((a,b)=>a+b,0)-1)>1e-9) throw Error("mass conservation");
    mark=nextMark;
    const fraction=.5*(1+drive);
    const meanQuote=key=>dot(live,quotes[0][key].map((a,i)=>a+fraction*(quotes[1][key][i]-a)));
    equity=meanQuote("equity"); put=meanQuote("put");
    out.push(mark,fired,equity/20,put/20);
  }
  return out;
}

const frames=6, words=1<<frames;
function parseTS(raw) {
  const lines=raw.split(/\r?\n/);
  const start=lines.findIndex(line=>line.trim().toLowerCase()==="@data");
  if(start<0) throw Error("missing data section");
  return lines.slice(start+1).filter(s=>s.trim() && !s.trim().startsWith("#")).map(s=>{
    const fields=s.trim().split(":"), label=fields.pop();
    const series=fields.map(f=>f.split(",").map(Number));
    if(series.some(ch=>ch.length<frames || ch.length!==series[0].length || !ch.every(Number.isFinite))) throw Error("bad series");
    return {label,x:Array.from({length:frames},(_,t)=>series.flatMap(channel=>{
      const n=channel.length, block=channel.slice(Math.floor(t*n/frames),Math.floor((t+1)*n/frames));
      return [block.reduce((s,v)=>s+v,0)/block.length,Math.sqrt(dot(block,block)/block.length)];
    }))};
  });
}
function prepare(trainRaw,testRaw) {
  const train=parseTS(trainRaw), test=parseTS(testRaw);
  const trainRows=train.flatMap(s=>s.x), d=trainRows[0].length;
  const mean=Array.from({length:d},(_,j)=>trainRows.reduce((s,x)=>s+x[j],0)/trainRows.length);
  const std=mean.map((m,j)=>Math.max(1e-8,Math.sqrt(trainRows.reduce((s,x)=>s+(x[j]-m)**2,0)/trainRows.length)));
  const labels=Array.from(new Set(train.map(e=>e.label))).sort();
  for(const s of [...train,...test]) {
    s.y=labels.indexOf(s.label); if(s.y<0) throw Error("unknown class");
    s.x=s.x.map(x=>x.map((v,j)=>(v-mean[j])/std[j])); s.raw=[1,...s.x.flat()];
  }
  return {train,test,labels};
}
function random(seed) {
  let state=seed>>>0;
  return ()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state/4294967296;};
}
function receiver(arm) {
  let features=Array.from({length:words},(_,w)=> arm==="plain"
    ? [1,...Array.from({length:frames},(_,t)=>2*((w>>t)&1)-1)]
    : physicalFeatures(w,arm!=="noFeedback"));
  // This standardization uses the known alphabet, independent of the corpus.
  for(let j=1;j<features[0].length;j++) {
    const m=features.reduce((s,x)=>s+x[j],0)/words;
    const std=Math.max(1e-6,Math.sqrt(features.reduce((s,x)=>s+(x[j]-m)**2,0)/words));
    for(const x of features) x[j]=(x[j]-m)/std;
  }
  return features;
}
function sender(x,param,d) {
  let prior=0;
  const q=[], slope=[];
  for(const row of x) {
    let u=param[d]+.5*prior;
    for(let j=0;j<d;j++) u+=row[j]*param[j];
    const s=Math.tanh(u);
    prior=Math.log1p(gain*s);
    q.push((prior-low)/(high-low)); slope.push(gain*(1-s*s)/(1+gain*s));
  }
  return {q,slope};
}
function head(features,par,offset,k) {
  const scores=new Float64Array(k);
  for(let j=0;j<features.length;j++) for(let l=0;l<k;l++) scores[l]+=features[j]*par[offset+j*k+l];
  const mx=Math.max(...scores), logZ=mx+Math.log(scores.reduce((s,v)=>s+Math.exp(v-mx),0));
  return {ce:scores.map(v=>logZ-v),prob:scores.map(v=>Math.exp(v-logZ)),guess:scores.indexOf(mx)};
}
function objective(data,par,k,features,arm) {
  const d=data[0].x[0].length, offset=arm==="raw"?0:d+1, grad=new Float64Array(par.length);
  let nll=0,acc=0;
  if(arm==="raw") {
    for(const {raw,y} of data) {
      const h=head(raw,par,0,k);
      nll+=h.ce[y]; acc+=Number(h.guess===y);
      for(let j=0;j<raw.length;j++) for(let l=0;l<k;l++) grad[j*k+l]+=raw[j]*(h.prob[l]-Number(l===y));
    }
  } else {
    const heads=features.map(f=>head(f,par,offset,k));
    const counts=Array.from({length:words},()=>new Float64Array(k));
    const losses=Array.from({length:k},(_,l)=>heads.map(h=>h.ce[l]));
    const prob=new Float64Array(words), work=new Float64Array(words);
    const prefix=Array.from({length:frames},(_,t)=>new Float64Array(1<<t));
    for(const {x,y} of data) {
      const {q,slope}=sender(x,par,d); prob[0]=1;
      for(let t=0;t<frames;t++) {
        const half=1<<t;
        for(let i=0;i<half;i++) {
          const old=prob[i]; prefix[t][i]=old;
          prob[i+half]=old*q[t]; prob[i]=old*(1-q[t]);
        }
      }
      work.set(losses[y]);
      for(let w=0;w<words;w++) {
        counts[w][y]+=prob[w];
        if(heads[w].guess===y) acc+=prob[w];
      }
      let nextAdj=0;
      for(let t=frames-1;t>=0;t--) {
        const half=1<<t; let dq=0;
        for(let i=0;i<half;i++) {
          const delta=work[i+half]-work[i];
          dq+=prefix[t][i]*delta; work[i]+=q[t]*delta;
        }
        const du=(dq/(high-low)+nextAdj)*slope[t]; nextAdj=.5*du;
        if(arm!=="frozen") {
          for(let j=0;j<d;j++) grad[j]+=du*x[t][j]; grad[d]+=du;
        }
      }
      nll+=work[0];
    }
    for(let w=0;w<words;w++) {
      const total=counts[w].reduce((a,b)=>a+b,0);
      for(let l=0;l<k;l++) {
        const residual=total*heads[w].prob[l]-counts[w][l];
        for(let j=0;j<features[w].length;j++) grad[offset+j*k+l]+=features[w][j]*residual;
      }
    }
  }
  return {loss:nll/data.length,accuracy:acc/data.length,grad:grad.map(v=>v/data.length)};
}
function fit(split, arm, seed, features) {
  const {train,test,labels}=split, d=train[0].x[0].length, k=labels.length;
  const rng=random(seed), offset=arm==="raw" ? 0 : d+1;
  const par=Float64Array.from({length:offset+k*(arm==="raw"?train[0].raw.length:features[0].length)},(_,j)=>
    (rng()-.5)*(j<offset ? .7/Math.sqrt(d):.04));
  const initial=par.slice(); let gradError=0;
  if(arm==="physical" && seed===17) {
    const subset=train.slice(0,Math.min(12,train.length)), g=objective(subset,par,k,features,arm).grad;
    for(let j=0;j<par.length;j++) {
      const orig=par[j], h=1e-5;
      par[j]=orig+h; const hi=objective(subset,par,k,features,arm).loss;
      par[j]=orig-h; const lo=objective(subset,par,k,features,arm).loss;
      par[j]=orig; gradError=Math.max(gradError,Math.abs((hi-lo)/(2*h)-g[j]));
    }
    if(gradError>1e-7) throw Error("gradient finite-difference failure");
  }
  const first=new Float64Array(par.length), second=first.slice();
  for(let t=1;t<=100;t++) {
    const {grad}=objective(train,par,k,features,arm);
    for(let j=0;j<par.length;j++) {
      first[j]=.9*first[j]+.1*grad[j]; second[j]=.999*second[j]+.001*grad[j]**2;
      par[j]-=.03*first[j]/(1-.9**t)/(Math.sqrt(second[j]/(1-.999**t))+1e-8);
    }
  }
  const held=objective(test,par,k,features,arm);
  return {seed,accuracy:held.accuracy,nll:held.loss,sender_update:Math.hypot(...par.slice(0,offset).map((v,j)=>v-initial[j])),
          gradient_error:arm==="physical" && seed===17 ? gradError:null};
}
function runCorpus(trainRaw,testRaw) {
  const split=prepare(trainRaw,testRaw), result={train:split.train.length,test:split.test.length,classes:split.labels,arms:{}};
  for(const arm of ["physical","frozen","plain","noFeedback","raw"]) {
    const features=arm==="raw" ? null : receiver(arm);
    result.arms[arm]=[17,41,73].map(seed=>fit(split,arm,seed,features));
  }
  return result;
}

if(require.main===module) {
  const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
  const manifest={
  "BasicMotions": {
    "TRAIN": {
      "path": "aeon/datasets/data/BasicMotions/BasicMotions_TRAIN.ts",
      "sha": "49452c6e6309742dc0609896136aa3e727428533"
    },
    "TEST": {
      "path": "aeon/datasets/data/BasicMotions/BasicMotions_TEST.ts",
      "sha": "f44be88c557bb914c3d30098ac809795a269c41d"
    }
  },
  "ItalyPowerDemand": {
    "TRAIN": {
      "path": "aeon/datasets/data/ItalyPowerDemand/ItalyPowerDemand_TRAIN.ts",
      "sha": "a310296a2fcdec5b358f0d0d99ceca5b2b39c0a6"
    },
    "TEST": {
      "path": "aeon/datasets/data/ItalyPowerDemand/ItalyPowerDemand_TEST.ts",
      "sha": "4303ddce190876efffa8a91e054c387913e83425"
    }
  },
  "JapaneseVowels": {
    "TRAIN": {
      "path": "aeon/datasets/data/JapaneseVowels/JapaneseVowels_TRAIN.ts",
      "sha": "e50606ea9c7acdcc1677d5e5b79602200bb2ba97"
    },
    "TEST": {
      "path": "aeon/datasets/data/JapaneseVowels/JapaneseVowels_TEST.ts",
      "sha": "9c46401a48f491c3770a8ad120905ec5984c2f1d"
    }
  }
};
  const result={};
  for(const [name,parts] of Object.entries(manifest)) {
    const read=part=>{
      const spec=parts[part], raw=fs.readFileSync(path.join(process.argv[2],name+"_"+part+".ts"));
      const oid=crypto.createHash("sha1").update("blob "+raw.length+"\0").update(raw).digest("hex");
      if(oid!==spec.sha) throw Error("source hash mismatch: "+spec.path);
      return raw.toString("utf8");
    };
    result[name]=runCorpus(read("TRAIN"),read("TEST"));
  }
  process.stdout.write(JSON.stringify(result,null,2)+"\n");
}
module.exports={prepare,receiver,random,fit,runCorpus,quotes,physicalFeatures};
