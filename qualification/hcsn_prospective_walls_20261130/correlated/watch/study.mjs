import { readFileSync } from 'node:fs'
import { correlatedPair, gaussLegendre } from '../correlated_passage.mjs'

const sum=v=>v.reduce((a,b)=>a+b,0)
const mean=v=>sum(v)/v.length
const dot=(a,b)=>sum(a.map((v,i)=>v*b[i]))
function sd(v){const m=mean(v);return Math.sqrt(sum(v.map(x=>(x-m)**2))/(v.length-1))}
function median(v){const a=v.toSorted((x,y)=>x-y),n=a.length;return (a[(n-1)>>1]+a[n>>1])/2}
function corr(a,b){const m=mean(a),n=mean(b),scale=sd(a)*sd(b);return scale===0?0:sum(a.map((x,i)=>(x-m)*(b[i]-n)))/((a.length-1)*scale)}
const clip=(x,lo,hi)=>Math.min(hi,Math.max(lo,x))
const sigmoid=x=>x>=0?1/(1+Math.exp(-x)):Math.exp(x)/(1+Math.exp(x))
const logit=p=>Math.log(clip(p,1e-10,1-1e-10)/(1-clip(p,1e-10,1-1e-10)))
const crossEntropy=(y,p)=>-(y?Math.log(clip(p,1e-12,1-1e-12)):Math.log1p(-clip(p,1e-12,1-1e-12)))

function parseTs(raw){
  const records=raw.split(/@data\s*/i).at(-1).trim().split(/\r?\n/).map(line=>line.trim().split(':').slice(0,6).map(ch=>ch.split(',').map(Number)))
  if(records.length!==40 || records.some(r=>r.length!==6 || r.some(ch=>ch.length!==100||!ch.every(Number.isFinite)))) throw Error('unexpected BasicMotions data')
  return records
}
function windows(records){
  return records.flatMap((r,record)=>Array.from({length:6},(_,i)=>{
    const start=16*i
    const past=[r[0],r[3]].map(c=>c.slice(start,start+12)),future=[r[0],r[3]].map(c=>c.slice(start+12,start+16))
    const delta=past.map(c=>c.slice(1).map((v,j)=>v-c[j]))
    return {record,start,past,future,delta}
  }))
}
function cdf(x){
  const h=Math.abs(x)/2, value=gaussLegendre(24).reduce((s,[u,w])=>s+w*Math.exp(-.5*(h*(u+1))**2),0)*h/Math.sqrt(2*Math.PI)
  return .5+Math.sign(x)*value
}
const one=(a,b)=>cdf(-a-b)+Math.exp(-2*a*b)*cdf(b-a)
export function forecast(rawTrain,rawTest){
  const train=windows(parseTs(rawTrain))
  const floor=[0,1].map(j=>Math.max(1e-6,.05*median(train.map(w=>sd(w.delta[j])))))
  function make(w){
    const sig=w.delta.map((v,j)=>Math.max(sd(v),floor[j]))
    const q=w.past.map((v,j)=>(v[11]-mean(v))/Math.max(sd(v),floor[j]))
    const a=[.8+.4*Math.tanh(q[0]),.9+.35*Math.tanh(q[1])]
    const b=w.delta.map((v,j)=>clip(2*mean(v)/sig[j],-.75,.75))
    const rho=.6*corr(...w.delta)
    const threshold=w.past.map((v,j)=>v[11]-2*a[j]*sig[j])
    const crossed=w.future.map((v,j)=>v.some(x=>x<=threshold[j]))
    const singles=a.map((v,j)=>one(v,b[j]))
    const x=[...a,...b,rho,...sig.map(Math.log),...w.delta.map(v=>corr(v.slice(1),v.slice(0,-1)))]
    const raw={joint:correlatedPair(a,b,rho).fire,independent:1-(1-singles[0])*(1-singles[1]),zeroDrift:correlatedPair(a,[0,0],rho).fire,reverseCorrelation:correlatedPair(a,b,-rho).fire,accel:singles[0],gyro:singles[1]}
    return {record:w.record,start:w.start,x,raw,crossed,y:Number(crossed.some(Boolean)),threshold}
  }
  return {floor,train:train.map(make),test:windows(parseTs(rawTest)).map(make)}
}

function solve(A,b){
  const n=A.length,M=A.map((row,i)=>[...row,b[i]])
  for(let i=0;i<n;i++){
    let k=i
    for(let j=i+1;j<n;j++)if(Math.abs(M[j][i])>Math.abs(M[k][i])) k=j
    ;[M[i],M[k]]=[M[k],M[i]]
    if(Math.abs(M[i][i])<1e-14)throw Error('singular Newton system')
    for(let j=i+1;j<n;j++){
      const mult=M[j][i]/M[i][i]
      for(let h=i;h<=n;h++)M[j][h]-=mult*M[i][h]
    }
  }
  const x=Array(n).fill(0)
  for(let i=n-1;i>=0;i--){
    let y=M[i][n]
    for(let j=i+1;j<n;j++)y-=M[i][j]*x[j]
    x[i]=y/M[i][i]
  }
  return x
}
const loss=(logit,y)=>Math.max(logit,0)-y*logit+Math.log1p(Math.exp(-Math.abs(logit)))
function logistic(X,Y,lambda,center) {
  let v=center.slice(),n=v.length
  v[0]=logit(mean(Y))
  const obj=w=>sum(X.map((x,i)=>loss(dot(x,w),Y[i])))+.5*lambda*sum(w.slice(1).map((z,j)=>(z-center[j+1])**2))
  for(let it=0;it<80;it++){
    const g=v.map((z,j)=>j?lambda*(z-center[j]):0)
    const H=v.map((_,j)=>v.map((_,k)=>j>0&&j===k?lambda:0))
    for(let i=0;i<X.length;i++){
      const x=X[i],p=sigmoid(dot(x,v)),e=p-Y[i],h=p*(1-p)
      for(let j=0;j<n;j++){
        g[j]+=e*x[j]
        for(let k=0;k<=j;k++)H[j][k]+=h*x[j]*x[k]
      }
    }
    if(Math.max(...g.map(Math.abs))<1e-8)break
    for(let j=0;j<n;j++)for(let k=0;k<j;k++)H[k][j]=H[j][k]
    const step=solve(H,g), l0=obj(v)
    let rate=1, nv
    do {nv=v.map((z,j)=>z-rate*step[j]);if(obj(nv)<=l0+1e-11)break;rate*=.5}while(rate>1e-8)
    v=nv
    if(Math.max(...step.map(z=>Math.abs(z)*rate))<1e-9)break
  }
  return v
}
function standardizer(train) {
  const m=train[0].x.map((_,j)=>mean(train.map(row=>row.x[j])))
  const s=m.map((_,j)=>Math.max(sd(train.map(row=>row.x[j])),1e-8))
  return x=>x.map((v,j)=>(v-m[j])/s[j])
}
function poly(x){
  const z=[1,...x]
  for(let i=0;i<x.length;i++)for(let j=i;j<x.length;j++)z.push(x[i]*x[j])
  return z
}
function learn(train,method,hyper) {
  const normalize=standardizer(train), Z=train.map(w=>normalize(w.x)),Y=train.map(w=>w.y)
  if(method==='poly'){
    const X=Z.map(poly),v=logistic(X,Y,hyper,X[0].map(()=>0))
    return w=>sigmoid(dot(v,poly(normalize(w.x))))
  }
  return w=>{
    const x=normalize(w.x)
    const n=Z.map((z,i)=>[Math.sqrt(sum(z.map((v,j)=>(v-x[j])**2))),i]).sort((u,v)=>u[0]-v[0]).slice(0,hyper)
    const weights=n.map(([d])=>1/(1e-6+d))
    return dot(weights,n.map(([,i])=>Y[i]))/sum(weights)
  }
}
function strong(train,test,method,options){
  const ranks=options.map(h=>{
    let brier=0
    for(let f=0;f<5;f++){
      const fit=learn(train.filter(r=>r.record%5!==f),method,h)
      for(const r of train.filter(r=>r.record%5===f))brier+=(fit(r)-r.y)**2
    }
    return [brier/train.length,h]
  }).sort((u,v)=>u[0]-v[0])
  const fit=learn(train,method,ranks[0][1])
  return {rank:ranks,p:test.map(fit)}
}
function metrics(Y,p){
  const bins=Array.from({length:5},()=>[])
  for(let i=0;i<Y.length;i++)bins[Math.min(4,Math.floor(p[i]*5))].push([Y[i],p[i]])
  return {brier:mean(p.map((z,j)=>(z-Y[j])**2)),nll:mean(p.map((z,j)=>crossEntropy(Y[j],z))),meanForecast:mean(p),bins:bins.map(bin=>bin.length?{n:bin.length,rate:mean(bin.map(x=>x[0])),forecast:mean(bin.map(x=>x[1]))}:{n:0})}
}
function uncertainty(pair){
  let x=3092459
  const rng=()=>{x=(Math.imul(x,1664525)+1013904223)>>>0;return x/4294967296}
  const res=Array.from({length:5000},()=>mean(pair.map(()=>pair[Math.floor(rng()*pair.length)]))).sort((a,b)=>a-b)
  return {mean:mean(pair),descriptiveRecordingResample95:[res[124],res[4874]],perRecord:pair}
}
export function evaluate(features) {
  const {train,test,floor}=features, Y=train.map(r=>r.y), T=test.map(r=>r.y)
  const p={},coefficients={},selection={}
  for(const key of Object.keys(train[0].raw)){
    const x=train.map(row=>[1,logit(row.raw[key])]), v=logistic(x,Y,1,[0,1])
    p[key]=test.map(r=>r.raw[key])
    p[key+'Cal']=test.map(r=>sigmoid(v[0]+v[1]*logit(r.raw[key])))
    coefficients[key]=v
  }
  for(const [method,options] of [['poly',[.1,1,10,100]],['knn',[7,15,31]]]){
    const s=strong(train,test,method,options);p[method]=s.p;selection[method]=s.rank
  }
  p.prevalence=test.map(()=>mean(Y))
  const scores=Object.fromEntries(Object.entries(p).map(([k,v])=>[k,metrics(T,v)]))
  function difference(arm1,arm2) {
    return uncertainty(Array.from({length:40},(_,r)=>mean(T.slice(6*r,6*r+6).map((y,j)=>(p[arm1][6*r+j]-y)**2-(p[arm2][6*r+j]-y)**2))))
  }
  return {floor,trainWindows:train.length,testWindows:test.length,trainPositive:sum(Y),testPositive:sum(T),trainRecordings:40,testRecordings:40,
    testChannelEvents:[0,1].map(j=>sum(test.map(r=>Number(r.crossed[j])))),testJointBoth:sum(test.map(r=>Number(r.crossed.every(Boolean)))),
    coefficients,selection,scores,
    paired:{primary:difference('independentCal','jointCal'),raw:difference('independent','joint'),drift:difference('zeroDriftCal','jointCal'),reversed:difference('reverseCorrelationCal','jointCal'),poly:difference('poly','jointCal'),knn:difference('knn','jointCal')},
    rows:test.map((r,i)=>({record:r.record,start:r.start,y:r.y,channelEvents:r.crossed,threshold:r.threshold,x:r.x,p:Object.fromEntries(Object.entries(p).map(([k,v])=>[k,v[i]]))}))}
}
if(import.meta.url===new URL(process.argv[1],'file:').href){
  const [train,test]=process.argv.slice(2).map(path=>readFileSync(path,'utf8'))
  console.log(JSON.stringify(evaluate(forecast(train,test)),null,2))
}
