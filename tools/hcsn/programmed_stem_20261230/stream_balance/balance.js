'use strict'
function balance() {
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
 function freeze(){
    CHECK(!pending && !frozen)
    frozen={w:soft(F),tables:tables.map(m=>new Map(Array.from(m,([k,row])=>[k,row.slice()])))}
 }
 return {open,offer,reveal,freeze,sizes:()=>tables.map(m=>m.size)}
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
function batch(warm,hold,audit,strict=false){
 const f=field()
 let nw=0
 for(let group of Object.values(warm)){
   f.open()
   for(let row of group){f.offer(row[1]);f.reveal(row[2]);nw++}
 }
 f.freeze()
 const before=f.sizes(),reg=ledger(),initial=reg.image(),out=[]
 let n=0,active=0,maxErr=0
 let total=all.map(()=>0),micro=total.slice(),hits=total.slice(),worst=arms.map(()=>-1e12)
 for(let [name,group]of Object.entries(hold)){
    CHECK(group.length===audit[name].n)
    if(strict&&!(audit[name].score<.60))continue
    let acc=all.map(()=>0),right=acc.slice()
    const start=reg.image()
    f.open();reg.open()
    for(let row of group){
       const proposal=reg.offer(f.offer(row[1]))
       const picks=proposal.map(top)
       for(const dist of proposal)CHECK(Math.min(...dist)>0&&Math.abs(sum(dist)-1)<1e-10)
       const y=row[2]
       for(let j=0;j<proposal.length;j++){
          acc[j]-=ln(proposal[j][y]);right[j]+=+(picks[j]===y)
       }
       f.reveal(y);reg.reveal(y)
    }
    const m=group.length
    reg.seal()
    let expected=sum(soft(start).map((p,j)=>p*Math.exp(-(acc[j]-Math.min(...acc.slice(0,8))))))
    let err=Math.abs(acc[8]-Math.min(...acc.slice(0,8))+ln(expected))
    maxErr=Math.max(maxErr,err)
    CHECK(err<1e-6)
    for(let j=0;j<all.length;j++){total[j]+=acc[j]/m;micro[j]+=acc[j];hits[j]+=right[j]}
    for(let j=0;j<arms.length;j++){
       let v=total[8]-total[j]+ln(prior[j])
       CHECK(v<=1e-7,'bound')
       worst[j]=Math.max(worst[j],v)
    }
    n+=m
    active+=+(acc[8]<acc[0])
    out.push({n:m,loss:acc,hits:right})
 }
 CHECK(n>0)
 const end=reg.image()
 for(let j=0;j<out.length;j++)reg.pop()
 CHECK(reg.image().every((v,j)=>Object.is(v,initial[j])))
 let totalFiles=out.length
 return {warm:nw,n,files:totalFiles,before,after:f.sizes(),wins:active,maxErr,worst,initial,end,
  loss:total.map(x=>x/totalFiles),micro:micro.map(x=>x/n),hits,
  pass:total[8]<total[0]&&micro[8]<=micro[0]&&hits[8]>=hits[0],per_file:out}
}
function run(panels){
 let out={}
 for(let [domain,warm,test]of [['HeptaKernel','R14888','R15271'],['Trillionnium-Chain','R14889','R15272']]){
    let u=panels[warm],v=panels[test],a=panels.R15274[domain]
    for(let t of [u,v])CHECK(Object.keys(t).join()===Object.keys(t).sort().join())
    for(let strict of [false,true]){
        let r=batch(u,v,a,strict)
        out[domain+(strict?'/strict':'/all')]=r
    }
 }
 return {arms:all,prior,details:out}
}
return {compile,field,ledger,attend,arms,all,run}
}
if(typeof module!=='undefined')module.exports=balance
