function must(x,s){if(!x)throw Error(s)}
function coefficients(d=0.525){
 return [-32,32].map(pre=>{
  const x=.825-pre,y=Math.max(0,x),z=Math.exp(-y),u=-Math.expm1(-y)
  const call=u*u*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+(640/3711)*(y*Math.exp(-4*y)-u)
  const put=(1+3*y)*Math.exp(-3*y),hit=x>=0?(.625+.5*y)*z*z:1-.375*Math.exp(2*x)
  const f=.5+hit,r=.5/f,b=.75,t=Math.exp(-b*d),w=Math.exp(-f*d)
  const level=(3*Math.min(1,Math.max(0,call))+9*put+4*r*hit)/16
  const g=.1875*hit*(t-w)/(f-b)
  return [t,g,(1-t)*level-g*r,w,(1-w)*r]
 })
}
function bank(q,d=.525){return coefficients(d).map(row=>row.map(x=>Math.floor(q*x+.5)))}
function step(q,[B,A],[u,v,w,x,y],drift=0){
 const F=t=>Math.min(q,Math.max(0,Math.floor(t/q+.5)+drift))
 return [F(u*B+v*A+w*q),F(x*A+y*q)]
}
function frame(q,T,p,k,drift=0){
 for(let i=0;i<5;i++)p=step(q,p,T[i][Number(i===k)],drift)
 return p
}
function limit(q,T,p,k,d){
 let seen=new Set()
 for(;;){
  let v=p[0]+(q+1)*p[1];must(!seen.has(v),'no convergence');seen.add(v)
  let t=frame(q,T,p,k,d)
  if(t[0]===p[0]&&t[1]===p[1])return t
  p=t
 }
}
function clock(q,a){
 const first=.05+.95/(1+Math.exp(-a/4))
 return [bank(q,first),...Array(4).fill(bank(q))]
}
function certify(q,ids,r=1){
 const tables=ids.map(a=>clock(q,a))
 const start=limit(q,clock(q,0),[0,0],-1,0)
 const cells=[]
 for(let k=0;k<4;k++){
  let lo=start,hi=start,iterations=0
  for(;;){
   let b=lo.slice(),v=hi.slice()
   for(const tab of tables)for(const f of [-1,k]){
    let s=frame(q,tab,lo,f,-r),t=frame(q,tab,hi,f,r)
    for(let j=0;j<2;j++){b[j]=Math.min(s[j],b[j]);v[j]=Math.max(t[j],v[j])}
   }
   iterations++
   if(b[0]===lo[0]&&v[0]===hi[0]&&b[1]===lo[1]&&v[1]===hi[1])break
   must(iterations<=4*q+2,'invariant')
   lo=b;hi=v
  }
  cells.push({k,lo,hi,iterations})
 }
 const tests=tables.map((T,i)=>{
  const ranges=cells.map(({k,lo,hi})=>[frame(q,T,hi,-1,r)[0],frame(q,T,lo,k,-r)[0]])
  const max0=Math.max(...ranges.map(z=>z[0])),min1=Math.min(...ranges.map(z=>z[1]))
  return {id:ids[i],ranges,max0,min1,global:min1-max0,separate:Math.min(...ranges.map(([x,y])=>y-x))}
 })
 return {q,ids,r,start,cells,tests}
}
function choose(q,r){
 const pool=[]
 for(let id=1;id<=16;id++){
  const s=certify(q,[0,id],r)
  pool.push([id,s.tests[0].separate,s.tests[1].global])
 }
 const list=pool.filter(a=>a[1]>0&&a[2]>0).sort((x,y)=>y[2]-x[2]||x[0]-y[0])
 if(!list.length)return {pool,id:null}
 const id=list[0][0],s=certify(q,[0,id],r)
 const old=s.tests[0].ranges.map(([u,v])=>Math.ceil((u+v)/2)),fresh=s.tests[1]
 const cut=Math.ceil((fresh.max0+fresh.min1)/2)
 return {pool,id,s,old,cut}
}
function compile(state){
 const {q,ids,start}=state.s
 return {denominator:q,first_logit_quarters:ids[1],start,
  cold:clock(q,0)[0],pulse:clock(q,ids[1])[0],threshold:[state.old,[state.cut]]}
}
function independent(bank,range,r){
 const {cold,pulse,threshold}=bank
 const tests=Array.from({length:2},()=>Array.from({length:4},()=>[0,255]))
 let cases=0
 for(let {k,lo,hi}of range){
  for(let b=lo[0];b<=hi[0];b++)for(let a=lo[1];a<=hi[1];a++){
   for(let version=0;version<2;version++)for(let bit=0;bit<2;bit++){
    for(let sign of [-1,1]){
     let x=b,y=a
     for(let t=0;t<5;t++){
      const [u,v,w,h,z]=((version===1&&t===0)?pulse:cold)[+(t===k&&bit===1)]
      const R=m=>Math.max(0,Math.min(255,Math.trunc((m+127)/255)+sign*r))
      const next=R(u*x+v*y+255*w)
      y=R(y*h+255*z);x=next
     }
     must(x>=lo[0]&&x<=hi[0]&&y>=lo[1]&&y<=hi[1],'closure')
     const v=tests[version][k]
     if(bit)v[1]=Math.min(x,v[1]);else v[0]=Math.max(x,v[0])
     must(+(x>=threshold[version][version?0:k])===bit,'round-trip')
     cases++
    }
   }
  }
 }
 return {cases,tests}
}
function witness(q,rate,k,sign,r,bits){
 const T=clock(q,rate)
 let p=limit(q,clock(q,0),[0,0],-1,0)
 return Array.from(bits,b=>p=frame(q,T,p,b==='1'?k:-1,sign*r))
}
function weights(){
 const result=choose(255,1)
 must(result.id===7,'selection')
 const w=compile(result)
 must(JSON.stringify(w.cold)===JSON.stringify([[172,0,16,196,59],[172,14,49,116,46]]),'cold')
 must(JSON.stringify(w.pulse)===JSON.stringify([[134,0,23,166,89],[134,16,73,70,62]]),'time')
 return w
}

function compileHeads(files){
 const C='results/blocks/',scores={}
 for(const n of ['role_direct','bind_head']){
  for(const [k,v]of Object.entries(files[C+n+'.json']))scores[n+'.'+k]=v.coefficients
 }
 files[C+'world_write.json'].banks.forEach((v,i)=>scores['write.'+i]=v.coefficients)
 for(const [k,v]of Object.entries(files['results/openpi/openpi_ports.json']))scores['openpi.'+k]=v.assignment.coefficients
 for(const n of ['readout','online','selector','loc','live'])scores['process.'+n]=files['weights/process_'+n+'.json'].coefficients
 must(Object.keys(scores).length===26,'heads')
 for(let z of Object.values(scores))must(z.length===12&&z.every(x=>Number.isInteger(x)&&Math.abs(x)<=127),'byte')
 const coords=files[C+'world_coords.json'].ops
 must(coords.length===9&&coords.every(row=>row.length===4&&row.every(n=>Number.isInteger(n)&&Math.abs(n)<4)),'coords')
 return {scores,coords,selector_bias:files['weights/process_selector.json'].bias}
}
class Stream {
 constructor(w){
  this.w=w;this.s=Array.from({length:40},()=>w.start.slice())
 }
 process(words,version,noise,erase=false){
  const w=this.w
  must(words.length===4&&words.every(n=>Number.isInteger(n)&&n>=0&&n<1024),'word')
  must(version===1||version===0,'version')
  for(let t=0;t<5;t++){
   let row=version&&t===0?w.pulse:w.cold
   for(let i=0;i<40;i++){
    const k=Math.floor(i/10),fire=+(k===t&&((words[k]>>(i%10))&1)!==0)
    const [u,v,a,j,b]=row[fire]
    const [x,y]=erase?w.start:this.s[i]
    const R=(z,axis)=>Math.min(255,Math.max(0,Math.floor((z+127)/255)+noise(t,i,axis)))
    this.s[i][0]=R(x*u+y*v+255*a,0)
    this.s[i][1]=R(y*j+255*b,1)
   }
  }
  let out=[0,0,0,0]
  for(let i=0;i<40;i++){
   const k=Math.floor(i/10)
   out[k]|=+(this.s[i][0]>=w.threshold[version][version?0:k])<<(i%10)
  }
  return out
 }
}
const EQ=(x,y)=>x.length===y.length&&x.every((v,i)=>v===y[i])
function inference(head,w){
 const mask=(w[0]&63)|((w[1]&63)<<6)
 const scores=Object.entries(head.scores).map(([k,s])=>{
  let raw=0
  for(let i=0;i<12;i++)if(mask&(1<<i))raw+=s[i]
  return raw+(k==='process.selector'?head.selector_bias:0)
 })
 const coord=head.coords.map(q=>q.reduce((a,n,i)=>a+n*(w[i]<512?w[i]:w[i]-1024),0))
 return scores.concat(coord)
}
function expected(h,m){
 const z=[m[0]%64,m[1]%64].flatMap(n=>Array.from({length:6},(_,j)=>Math.floor(n/(2**j))%2))
 let rows=[]
 for(let key of Object.keys(h.scores)){
  let a=key==='process.selector'?h.selector_bias:0
  for(let i=0;i<z.length;i++)a+=z[i]*h.scores[key][i]
  rows.push(a)
 }
 const bits=[1,2,4,8,16,32,64,128,256,-512]
 for(let op of h.coords){
  let x=0
  for(let j=0;j<4;j++)for(let t=0;t<10;t++)x+=op[j]*bits[t]*((m[j]>>t)&1)
  rows.push(x)
 }
 return rows
}
function traffic(model){
 let stream=new Stream(model),empty=new Stream(model)
 let state=191009
 const next=()=>state=(Math.imul(1664525,state)+1013904223)>>>0
 let switched=0,prior=0,packets=0,erased=0,edits=0,rollbacks=0
 function one(words,version,noise,control){
  let dec=stream.process(words,version,noise)
  if(prior!==version){switched++;if(version)edits++;else rollbacks++}
  prior=version;packets++
  must(EQ(words,dec)&&EQ(inference(model,dec),expected(model,words)),'readout')
  if(control){
   const e=empty.process(words,version,()=>0,true)
   must(e.every(x=>x===0),'erase')
   erased+=!EQ(e,words)
  }
 }
 for(let k=0;k<4096;k++)one([k%64,k>>6,0,0],k&1,()=>0,true)
 for(let t=0;t<4;t++)for(let j=0;j<1024;j++){
  const v=[0,0,0,0];v[t]=j
  one(v,(j>>1)&1,()=>j%2===1?1:-1,false)
 }
 for(let j=0;j<8192;j++){
  const w=Array.from({length:4},()=>next()>>>22)
  const version=next()>>>31
  one(w,version,()=>next()%3-1,false)
 }
 return {packets,switched,edits,rollbacks,bits:packets*40,reads:packets*35,
  events:packets*26,coordinates:packets*9,erased_changed_packets:erased,erased_control:4096,
  failures:0,final_state:stream.s}
}

function run(files){
 const fit=choose(255,1)
 const model={...weights(),...compileHeads(files)}
 const boundary=independent(model,fit.s.cells,1)
 must(EQ(boundary.tests.flat(2),fit.s.tests.map(t=>t.ranges).flat(2)),'box extremes')
 const other=choose(255,2)
 must(other.id===null,'scope')
 const traces=[]
 for(let [id,r]of [[0,1],[7,2]]){
  const zero=witness(255,id,3,1,r,'1110')
  const one=witness(255,id,0,-1,r,'0001')
  must(zero[3][0]>=one[3][0],'separation counterexample')
  traces.push({id,r,zero,one})
 }
 const checkSlope=coefficients().map(p=>p.map(x=>Math.floor(x*255+.5)))
 must(EQ(checkSlope.flat(),model.cold.flat()),'rates')
 const full=traffic(model)
 return {model,report:{fit,boundary,traces,double_perturbation:other,full}}
}
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto')
const pins=require('./time_inputs.json')
const source={}
for(const [name,h] of Object.entries(pins)){
 const b=fs.readFileSync(path.join(__dirname,'../../..',name))
 if(crypto.createHash('sha256').update(b).digest('hex')!==h)throw Error(name)
 source[name]=JSON.parse(b.toString('utf8'))
}
const {model,report}=run(source)
for(const [key,contents] of Object.entries({time_bank:model,time_receipt:report})){
 const data=fs.readFileSync(path.join(__dirname,key+'.json'),'utf8')
 if(data!==JSON.stringify(contents,null,1)+'\n')throw Error(key)
}
console.log('certified',report.boundary.cases,report.full.reads)
