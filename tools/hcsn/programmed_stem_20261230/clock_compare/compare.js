'use strict';
// Local CPU kernels. Inputs passed from measure.py by stdin.
function run(payload) {
const orig=payload.raw
const Q=16777216, X=Q/2, U32=Uint32Array, U8=Uint8Array, U16=Uint16Array, F=Float64Array
const T=U32.from(payload.t), W=F.from(payload.w)
function check(v){if(!v)throw Error('numeric mismatch')}
check(Math.abs(W.reduce((x,y)=>x+y)-1)<1e-14)
const pw=U32.from({length:11},(_,i)=>3**i), off=pw.map(x=>(x-1)/2)
function round(x){const v=Math.floor(x);return v+ +(x-v>.5||(x-v===.5&&v%2===1))}
function publish(y){return Math.min(65536,round(y))}
function step(A,lo,c,m){
  for(let j=0;j<m;j++)A[lo+j]=Math.floor((A[lo+j]*(Q-T[j])+c*X*T[j])/Q)
}
function value(A,lo,c,m){
  let z=0
  for(let j=0;j<27;j++)z+=(j<m?A[lo+j]:c*X)*W[j]
  return z/128
}
function compile(){
  const size=88573
  const all=new U32(size), raw=new F(size), p=new U32(364),s=new U32(364)
  const corr=new U8(Math.ceil(size/8))
  let prev=new U32(27)
  for(let k=1;k<=10;k++){
    const dst=new U32(27*pw[k])
    for(let id=0;id<pw[k];id++){
      const parent=Math.floor(id/3)*27
      for(let j=0;j<27;j++)dst[id*27+j]=prev[parent+j]
      step(dst,id*27,id%3,27)
      const r=value(dst,id*27,id%3,27)
      raw[off[k]+id]=r
      all[off[k]+id]=publish(r)
    }
    prev=dst
  }
  for(let k=0;k<=5;k++)for(let id=0;id<pw[k];id++){
    s[off[k]+id]=Math.floor(16*raw[off[k]+id])
    p[off[k]+id]=Math.floor(16*raw[off[k+5]+id*243])
  }
  let ones=0
  for(let k=0;k<=10;k++)for(let id=0;id<pw[k];id++){
    const a=off[k]+id
    const r=all[a]-gain(k,id)
    check(r===0||r===1)
    corr[a>>3]|=r<<(a&7);ones+=r
    check(all[a]===gain(k,id))
  }
  function gain(k,id){
    const a=off[k]+id
    const v=p[off[Math.max(0,k-5)]+Math.floor(id/243)]+s[off[Math.min(5,k)]+id%243]
    return Math.min(65536,((v+7)>>4)+((corr[a>>3]>>(a&7))&1))
  }
  check(ones===6574)
  for(let k=0;k<=10;k++)for(let id=0;id<pw[k];id++){
    check(gain(k,id)===payload.levels[k][id])
  }
  return {gain,ones,bytes:p.byteLength+s.byteLength+corr.byteLength}
}
const table=compile(), gain=table.gain
// Verify the frequency counts in the actual ordered readback.
const hist=[0,188,31,0,0,0,0,0,0,279,70,38,3,0,0,0,0,0,101,74,125,2,0,1,0,0,0]
let rnd=712893
function sample(n){rnd=(Math.imul(1664525,rnd)+1013904223)>>>0;return Math.floor(n*(rnd/4294967296))}
function coefficients(k){
  const z=new F(k),p=new F(k), keys=new F(2*k);let den=0
  for(let i=0;i<k;i++){
    keys[2*i]=i;keys[2*i+1]=-i*i
    z[i]=Math.exp(-Math.log(3)*i);den+=z[i]
    for(let j=0;j<27;j++)p[i]+=W[j]*(T[j]/Q)*(1-T[j]/Q)**(k-1-i)
  }
  for(let i=0;i<k;i++)z[i]/=den
  return {alpha:z,impulse:p,keys}
}
function arraysEqual(a,b){return a.length===b.length&&a.every((e,i)=>e===b[i])}
function scenario(k,rows,raw){
  const n=k*rows, A=new U32(27*rows), C=new F(rows), ids=new U16(rows)
  const {alpha,impulse,keys}=coefficients(k)
  const kv=new F(n), out=new U32(n)
  function modes(m){
    A.fill(0,0,m*rows)
    for(let t=0;t<k;t++)for(let i=0;i<rows;i++){
      const x=raw[t*rows+i]
      step(A,m*i,x,m)
      out[t*rows+i]=publish(value(A,m*i,x,m))
    }
  }
  function positional(){
    C.fill(0)
    let s=0
    for(let t=0;t<k;t++){
      s=3*s+1
      for(let i=0;i<rows;i++){
        C[i]+=(raw[t*rows+i]-C[i])/s
        out[t*rows+i]=gain(t+1,round(s*C[i]))
      }
    }
  }
  function direct(){
    ids.fill(0)
    for(let t=0;t<k;t++)for(let i=0;i<rows;i++){
      ids[i]=3*ids[i]+raw[t*rows+i]
      out[t*rows+i]=gain(t+1,ids[i])
    }
  }
  function terminal(kind,materialize){
    if(materialize)kv.set(raw)
    const v=materialize?kv:raw
    const w=kind?impulse:alpha
    C.fill(0)
    for(let t=0;t<k;t++)for(let i=0;i<rows;i++)C[i]+=w[t]*v[t*rows+i]
    for(let i=0;i<rows;i++)out[i]=kind?publish(65536*C[i]):gain(k,round(C[i]/alpha[k-1]))
  }
  function pop(){
    const cache=initial
    for(let r=1;r<=k;r++)for(let i=0;i<rows;i++)
      out[(r-1)*rows+i]=gain(k-r,Math.floor(cache[i]/pw[r]))
  }
  function focus(i,t){
    let norm=0,z=0
    for(let j=0;j<k;j++){
      const a=Math.exp(6*t*keys[2*j]+3*keys[2*j+1]-3*t*t)
      norm+=a;z+=a*kv[j*rows+i]
    }
    return round(z/norm)
  }
  modes(27)
  const gold=out.slice()
  direct()
  check(arraysEqual(gold,out))
  const initial=ids.slice()
  kv.set(raw)
  const tape=raw.slice()
  const edits=4096
  const schedule=new U32(edits*3)
  for(let r=0;r<edits;r++){
    schedule[3*r]=sample(rows);schedule[3*r+1]=sample(k);schedule[3*r+2]=sample(3)
  }
  schedule.set([454,2,0])
  const logs=new U8(edits), answers=new U32(2*edits), running=new F(rows)
  for(let j=0;j<k;j++)for(let i=0;i<rows;i++)running[i]+=impulse[j]*raw[j*rows+i]
  const reference=running.slice()
  function feedback(mode){
    for(let e=0;e<2*edits;e++){
      const row=e<edits?e:2*edits-1-e
      const col=schedule[3*row],t=schedule[3*row+1]
      const v=e<edits?schedule[3*row+2]:logs[row]
      const a=t*rows+col,weight=pw[k-t-1]
      const old=mode===1?Math.floor(ids[col]/weight)%3:mode===2?focus(col,t):mode===3?kv[a]:tape[a]
      if(e<edits)logs[row]=old
      if(mode===2||mode===3)kv[a]=v
      else if(mode!==1)tape[a]=v
      if(mode===0){
        A.fill(0,0,18)
        for(let j=0;j<k;j++)step(A,0,tape[j*rows+col],18)
        answers[e]=publish(value(A,0,tape[(k-1)*rows+col],18))
      }else if(mode===3){
        let z=0
        for(let j=0;j<k;j++)z+=alpha[j]*kv[j*rows+col]
        answers[e]=gain(k,round(z/alpha[k-1]))
      }else if(mode===4){
        running[col]+=impulse[t]*(v-old)
        answers[e]=publish(65536*running[col])
      }else{
        ids[col]+=weight*(v-old)
        answers[e]=gain(k,ids[col])
      }
    }
  }
  feedback(0)
  const ref=answers.slice(),logRef=logs.slice()
  check(arraysEqual(raw,tape))
  const tag={}
  const modesRun={q24_full:()=>modes(27),q24_reduced:()=>modes(18),trit_stream:positional,address:direct}
  const last={kv_trits:()=>terminal(0,true),kv_impulse:()=>terminal(1,true),compiled_trits:()=>terminal(0,false),compiled_impulse:()=>terminal(1,false)}
  const updates={replay18:()=>feedback(0),address:()=>feedback(1),softmax_key:()=>feedback(2),softmax_trits:()=>feedback(3),cached_impulse:()=>feedback(4),tape_address:()=>feedback(5)}
  let sink=0
  function measure(items,denom,arr){
    const result={}
    for(const [name,fn] of Object.entries(items)){
      fn()
      let batch=2
      while(batch<65536){
        const start=Date.now()
        for(let j=0;j<batch;j++){fn();sink+=arr[j%arr.length]}
        if(Date.now()-start>=14)break
        batch*=2
      }
      const vals=[]
      for(let r=0;r<5;r++){
        const start=process.cpuUsage()
        for(let j=0;j<batch;j++){fn();sink+=arr[j%arr.length]}
        const diff=process.cpuUsage(start)
        vals.push(Math.round((diff.user+diff.system)*1e5/(batch*denom))/100)
      }
      vals.sort((x,y)=>x-y)
      result[name]={batch,min:vals[0],median:vals[2],max:vals[4]}
    }
    return result
  }
  for(const fn of Object.values(modesRun)){fn();check(arraysEqual(gold,out))}
  for(const [name,fn] of Object.entries(last)){
    fn()
    const misses=gold.slice(-rows).reduce((v,x,i)=>v+(out[i]!==x),0)
    if(name.endsWith('trits'))check(!misses)
    tag[name]=misses
  }
  pop()
  for(let r=1;r<=k;r++)for(let i=0;i<rows;i++)
      check(out[(r-1)*rows+i]===(r===k?0:gold[(k-r-1)*rows+i]))
  for(const [name,fn] of Object.entries(updates)){
    fn()
    check(arraysEqual(raw,tape)&&arraysEqual(raw,kv)&&arraysEqual(ids,initial)&&arraysEqual(logRef,logs))
    const misses=ref.reduce((v,x,i)=>v+(answers[i]!==x),0)
    if(name!=='cached_impulse')check(!misses)
    tag[name]=misses
  }
  const steps=measure(modesRun,n,out),terminal_only=measure(last,n,out),sets=measure(updates,2*edits,answers),undo=measure({pop},n,out)
  check(arraysEqual(raw,tape)&&arraysEqual(raw,kv)&&arraysEqual(ids,initial)&&arraysEqual(logRef,logs))
  return {k,rows,steps,terminal_only,sets,undo,misses:tag,first_edit:ref[0],
          max_repeated_cache_drift:running.reduce((m,v,i)=>Math.max(m,Math.abs(v-reference[i])),0),
          changes:edits,reverse:edits,sink}
}
const data=new U8(orig)
check(data.length===912*3)
const counts=new U32(27)
for(let i=0;i<912;i++)counts[9*data[i]+3*data[912+i]+data[1824+i]]++
check(arraysEqual(counts,hist))
const augmented=new U8(10*912);augmented.set(data)
for(let i=data.length;i<augmented.length;i++)augmented[i]=sample(3)
const a=scenario(3,912,data),b=scenario(10,912,augmented)
check(a.first_edit===3679)
return {source:'ordered_readback',unit:'process_cpu_ns',runtime:process.version,shared:table.bytes,corrections:table.ones,observed:a,mixed:b}
}
if(typeof module!=='undefined')module.exports=run
if(typeof require!=='undefined'&&require.main===module){
 const raw=JSON.parse(require('fs').readFileSync(0,'utf8'))
 console.log(JSON.stringify(run(raw),null,1))
}
