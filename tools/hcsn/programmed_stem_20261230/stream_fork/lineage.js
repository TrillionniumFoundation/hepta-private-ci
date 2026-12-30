'use strict'
function lineage() {
const Q=2**24, CHECK=(x,s='invalid')=>{if(!x)throw Error(s)}
const range=n=>Array.from({length:n},(_,i)=>i)
const arms=['fast','slow','flat','theta','coupled','uncoupled','share','attn']
const all=arms.concat(['guard','per_file','key','fixed_key','frozen'])
const prior=[.5,...Array(7).fill(1/14)]
const ln=x=>Math.log(x)
const sum=x=>x.reduce((a,b)=>a+b,0)
const top=x=>x.indexOf(Math.max(...x))
function mix(arr,w){
  let z=[0,0,0,0,0,0]
  for(let k=0;k<arr.length;k++)for(let i=0;i<6;i++)z[i]+=w[k]*arr[k][i]
  return z
}
function soft(v){
  let m=Math.max(...v),c=v.map(x=>Math.exp(x-m)),s=sum(c)
  return c.map(x=>x/s)
}
function nearest(x) {
  let a=Math.floor(x)
  return x-a===.5?a+(a%2!==0?1:0):Math.round(x)
}
function compile(){
  let data=new Uint8Array(257*24),v=new DataView(data.buffer)
  for(let i=0;i<=256;i++){
    const x=.825-i/256,z=Math.max(0,x),t=Math.exp(-z),r=-Math.expm1(-z)
    const c=r*r*((469/2474)*(2+t)+(2944/11133)*(3+2*t+t*t))+(640/3711)*(z*Math.exp(-4*z)-r)
    const p=(1+3*z)*Math.exp(-3*z),hit=x>=0?(.625+.5*z)*t*t:1-.375*Math.exp(2*x)
    const rate=.5+hit,eq=.5/rate,dt=.525,b=Math.exp(-.75*dt),a=Math.exp(-rate*dt),d=Math.abs(rate-.75)*dt
    const g=.1875*hit*dt*Math.max(a,b)*(d===0?1:-Math.expm1(-d)/d)
    const u=(1-b)*(3*Math.min(1,Math.max(0,c))+9*p+4*eq*hit)/16
    const w=[b,g,u-g*eq,a,(1-a)*eq,u].map(x=>Math.floor(Q*x))
    CHECK(Math.min(...w)>=0 && sum(w.slice(0,3))<=Q && w[3]+w[4]<=Q && w[0]+w[5]<=Q)
    w.forEach((n,j)=>v.setUint32(i*24+4*j,n,true))
  }
  return data
}
function body(){
 const v=compile(),b=new DataView(v.buffer)
 return range(257).map(j=>range(6).map(i=>b.getUint32(j*24+i*4,true)))
}
// A true causal single head. Features are 32 keys, 7 predecessor labels.
// QK^T / sqrt(39) plus a time bias, with a six-vector one-hot value.
// Six half-mass null keys keep all six outputs positive on an empty prefix.
function attend(k,y,buffer){
 let s=Array(6).fill(.5)
 for(let age=0;age<buffer.length;age++){
    let [a,p,v]=buffer[buffer.length-1-age]
    let q=(k===a?Math.log(16):0)+(p===y?Math.log(4):0)+age*Math.log(7/8)
    s[v]+=Math.exp(q)
 }
 const z=sum(s)
 return s.map(x=>x/z)
}
function field(rows=body()){
 let tables=range(6).map(()=>new Map())
 let F=Array(6).fill(0),S=F.slice(),M=Array(6).fill(1/6)
 let B=Array(6).fill(Q/2),A=B.slice(),U=B.slice()
 let pending=null,local=[],frozen=null
 function open(){
    CHECK(!pending)
    local=[]
 }
 function address(k){
    CHECK(Number.isInteger(k)&&k>=0&&k<32)
    let m=local.length,prev=m?local[m-1][2]:-1,x=k
    let tags=[k,k*7+prev+1]
    for(let j=0;j<4;j++){
        let p=local[m-j-1]
        x=x*193+(p?1+p[0]*6+p[2]:0)
        tags.push(x)
    }
    return [tags,prev]
 }
 function dists(tags,storage){
    let prev=Array(6).fill(1/6)
    return tags.map((k,i)=>{
      let r=storage[i].get(k)
      if(r)prev=prev.map((x,j)=>(3*x+r[j])/(3+r[6]))
      return prev
    })
 }
 function offer(k){
    CHECK(!pending)
    const [tags,last]=address(k),ds=dists(tags,tables)
    let weights=[soft(F),soft(S),Array(6).fill(1/6),soft(F.map((x,i)=>(x+S[i])/2)),
                 soft(B.map(x=>8*x/Q)),soft(U.map(x=>8*x/Q)),M]
    let out=weights.map(w=>mix(ds,w)).concat([attend(k,last,local)])
    let fr=frozen?dists(tags,frozen.tables):ds
    pending={tags,ds,k,last}
    return {out,key:ds[0],fixed_key:fr[0],frozen:mix(fr,frozen?frozen.w:weights[0])}
 }
 function reveal(y){
    CHECK(pending&&Number.isInteger(y)&&y>=0&&y<6)
    let {tags,ds,k,last}=pending
    pending=null
    local.push([k,last,y])
    if(local.length>64)local.shift()
    let p=ds.map(d=>d[y]),center=ln(sum(p)/6),z=sum(p.map((x,j)=>M[j]*x))
    for(let j=0;j<6;j++){
       let key=tags[j],row=tables[j].get(key)
       if(!row){row=new Uint32Array(7);tables[j].set(key,row)}
       row[y]++;row[6]++
       let log=ln(p[j])
       M[j]=M[j]*p[j]/z*(7/8)+1/48
       F[j]=F[j]*(7/8)+log
       S[j]=S[j]*(127/128)+log
       let drive=Math.max(0,Math.min(256,nearest(128+32*(log-center))))
       let [b,g,i,a,d,u]=rows[drive]
       B[j]=Math.floor((b*B[j]+g*A[j]+Q/2)/Q)+i
       A[j]=Math.floor((a*A[j]+Q/2)/Q)+d
       U[j]=Math.floor((b*U[j]+Q/2)/Q)+u
       CHECK(Math.max(B[j],A[j],U[j])<=Q)
    }
 }
 function inherit(table,clock){
   CHECK(!pending)
   let copied=0,values=0
   if(!table)tables=range(6).map(()=>new Map())
   else tables=tables.map(m=>new Map(Array.from(m,([k,v])=>{copied++; values+=v[6]; return [k,v.slice()]})))
   if(!clock){
       F=Array(6).fill(0);S=F.slice();M=Array(6).fill(1/6)
       B=Array(6).fill(Q/2);A=B.slice();U=B.slice()
   }
   frozen=null
   open()
   return {copied,values,states:clock?36:0}
 }
 function freeze(){
    CHECK(!pending && !frozen)
    frozen={w:soft(F),tables:tables.map(m=>new Map(Array.from(m,([k,row])=>[k,row.slice()])))}
 }
 return {open,offer,reveal,freeze,inherit,sizes:()=>tables.map(m=>m.size)}
}
function ledger(){
 let W=prior.map(ln),undo=[],history=null
 function open(){
    CHECK(!history)
    history={n:0,intra:W.slice(),untied:prior.map(ln),ll:Array(8).fill(0),pending:null}
 }
 function offer(p){
    CHECK(history&&!history.pending)
    const {out,key,fixed_key,frozen}=p
    history.pending=out
    return out.concat([mix(out,soft(history.intra)),mix(out,soft(history.untied)),key,fixed_key,frozen])
 }
 function reveal(y){
    CHECK(history&&history.pending)
    history.pending.forEach((d,i)=>{
       const u=ln(d[y])
       history.intra[i]+=u
       history.untied[i]+=u
       history.ll[i]+=u
    })
    history.pending=null
    history.n++
 }
 function seal(){
    CHECK(history&&history.n&&!history.pending)
    undo.push(W.slice())
    W=W.map((x,i)=>x+history.ll[i]/history.n)
    history=null
 }
 function pop(){
    CHECK(!history&&undo.length)
    W=undo.pop()
 }
 return {open,offer,reveal,seal,pop,image:()=>W.slice()}
}
function scenario(warm,hold,audit,strict,port){
 const stores={},f=[],logs=[],details=[]
 for(let k=0;k<4;k++){
   const u=field()
   for(let g of Object.values(warm)){
      u.open()
      for(let item of g){u.offer(item[1]);u.reveal(item[2])}
   }
   stores[k]=u.inherit(k&1,k&2)
   f.push(u)
   logs.push(ledger())
 }
 const names=['cold','counts','clocks','both'].flatMap(x=>[x+'_carry',x+'_reset'])
 names.push('paired','entire','exponential','trajectory','isolated','share','source_safe','session')
 const table=[]
 const lambda=1/8
 let last=[0,0,0,0],sequence=[0,0],epoch=[0,0]
 let total=Array(names.length).fill(0),maxgap=0
 let past=0
 for(let [file,group] of Object.entries(hold)){
    if(strict&&!(audit[file].score<.60))continue
    f.forEach(c=>c.open())
    logs.forEach(c=>c.open())
    let losses=names.map(()=>0),hits=names.map(()=>0)
    let local=field()
    let starter=last.slice()
    for(let row of group){
       const offers=f.map((c,i)=>logs[i].offer(c.offer(row[1])))
       const predictions=offers.flatMap(x=>x.slice(8,10))
       const children=offers.map(x=>x[9])
       const endpoints=[children[0],children[3]]
       const il=[losses[1],losses[7]]
       const fileLoss=children.map((_,i)=>losses[i*2+1])
       predictions.push(mix(endpoints,soft(il.map(v=>-v))))
       predictions.push(mix(children,soft(fileLoss.map(v=>-v))))
       predictions.push(mix(children,soft(starter.map((v,i)=>v-fileLoss[i]))))
       predictions.push(mix(endpoints,soft(sequence.map((v,i)=>v-il[i]))))
       const isolated=local.offer(row[1]).out
       predictions.push(mix(isolated,prior))
       predictions.push(mix([predictions[1],predictions[11]],soft([Math.log(1-lambda)-losses[1],Math.log(lambda)-losses[11]])))
       predictions.push(mix([predictions[1],predictions[10]],soft(epoch.map((v,i)=>v-losses[i?10:1]))))
       predictions.push(mix(children,soft(fileLoss.map((v,i)=>ln(i?.125:.625)-v))))
       if(port)port.offer(predictions[1],predictions[14])
       const picks=predictions.map(top),y=row[2]
       if(port)port.reveal(y)
       predictions.forEach((p,i)=>{
          CHECK(Math.min(...p)>0&&Math.abs(sum(p)-1)<1e-10)
          losses[i]-=ln(p[y])
          hits[i]+=+(picks[i]===y)
       })
       f.forEach(c=>c.reveal(y));logs.forEach(c=>c.reveal(y));local.reveal(y)
    }
    if(port)port.end()
    let n=group.length
    last=last.map((v,i)=>v*7/8-losses[2*i+1]/n)
    sequence=sequence.map((v,i)=>v-losses[i?7:1]/n)
    epoch=epoch.map((v,i)=>v-losses[i?10:1]/n)
    logs.forEach(c=>c.seal())
    for(let j=0;j<names.length;j++)total[j]+=losses[j]/n
    for(let j of [1,10]){
       CHECK(total[14]-total[j]<=ln(2)+1e-7)
       maxgap=Math.max(maxgap,total[14]-total[j])
    }
    CHECK(losses[15]-losses[1]<=ln(1/.625)+1e-7)
    CHECK(losses[8]-Math.min(losses[1],losses[7])<=ln(2)+1e-7)
    table.push({losses,hits,n});past+=n
 }
 const count=table.length
 const metrics=Object.fromEntries(names.map((k,i)=>[k,{file:total[i]/count,
       micro:sum(table.map(x=>x.losses[i]))/past,hit:sum(table.map(x=>x.hits[i])),
       better:table.filter(x=>x.losses[i]<x.losses[1]-1e-10).length,
       worse:table.filter(x=>x.losses[i]>x.losses[1]+1e-10).length,
       peak:Math.max(...table.map(x=>x.losses[i]-x.losses[1]))}]))
 for(const x of logs)for(let i=0;i<count;i++)x.pop()
 for(const x of logs)CHECK(x.image().every((v,j)=>Object.is(v,ln(prior[j]))))
 const factorial={}
 for(let k=0;k<2;k++){
    const [a,b,c,d]=range(4).map(i=>total[2*i+k]/count)
    factorial[k?'reset':'carry']={counts:b-a,clocks:c-a,interaction:d-b-c+a,total:d-a}
 }
 return {count,past,metrics,stores,maxgap,factorial}
}
function assess(panels,ref){
 let out={}
 for(let strict of [false,true]){
    const tag=strict?'unique':'all'
    const v=scenario(panels.R14888,panels.R15271,panels.R15274.HeptaKernel,strict)
    for(let [a,b]of [['both','warm'],['cold','cold']])for(let [t,j] of [['carry',8],['reset',9]]){
        let u=ref.details[b+'/'+tag],w=v.metrics[a+'_'+t]
        CHECK(Math.abs(w.file-u.loss[j])<1e-8&&Math.abs(w.micro-u.micro[j])<1e-8&&w.hit===u.hits[j])
    }
    out[tag]=v
 }
 return out
}
return {assess,scenario}
}
if(typeof module!=='undefined')module.exports=lineage
