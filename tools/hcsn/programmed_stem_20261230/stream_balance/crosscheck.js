'use strict'
function crosscheck(model,panels,record) {
const check=(ok,s='numeric mismatch')=>{if(!ok)throw Error(s)}
const mean=x=>x.reduce((a,v)=>a+v,0)/x.length
const indices=[0,1,2,3,4,5,6,7]
const full=indices.map(i=>i?1/14:.5)
const thin=(...mask)=>full.map((x,i)=>mask.includes(i)?0:x)
const add=x=>x.reduce((a,b)=>a+b,0)
const normal=a=>a.map(x=>x/add(a))
const soft=s=>normal(s.map(x=>Math.exp(x-Math.max(...s))))
const arg=p=>p.indexOf(Math.max(...p))
const mix=(ds,w)=>[0,1,2,3,4,5].map(i=>add(w.map((c,j)=>c*ds[j][i])))
function validate(){
 const v=new DataView(model.compile().buffer)
 let count=0
 for(let row=0;row<257;row++){
    let [b,g,x,a,y,z]=[0,1,2,3,4,5].map(i=>v.getUint32(row*24+4*i,true))
    const L=1<<24
    for(let B of [0,1,L/2,L-1,L])for(let A of [0,1,L/2,L-1,L]){
       for(let [u,v,t] of [[b,g,x],[0,a,y],[b,0,z]]){
          let n=Math.floor((B*u+A*v+L/2)/L)+t
          check(n===Number((BigInt(B)*BigInt(u)+BigInt(A)*BigInt(v)+BigInt(L/2))/BigInt(L))+t)
          check(n>=0&&n<=L)
          count++
       }
    }
 }
 const k=17,y=3,buffer=Array.from({length:64},(_,i)=>[i%32,i%7-1,i%6])
 const explicit=Array(6).fill(.5)
 for(let i=0;i<buffer.length;i++){
    const a=buffer[i]
    const q=Array(39).fill(0),p=q.slice()
    q[k]=Math.sqrt(39)*Math.log(16);q[33+y]=Math.sqrt(39)*Math.log(4)
    p[a[0]]=1;p[33+a[1]]=1
    explicit[a[2]]+=Math.exp(add(q.map((u,i)=>u*p[i]))/Math.sqrt(39)+(63-i)*Math.log(7/8))
 }
 check(Math.max(...model.attend(k,y,buffer).map((v,i)=>Math.abs(v-normal(explicit)[i])))<1e-14)
 return count
}
let result={q24:validate(),panels:{}}
const def={
 full:{},reset:{reset:true},without_clock:{prior:thin(4,5)},linearize:{replace:[4,5]},
 without_fast:{prior:thin(0)},no_attention:{prior:thin(7)},no_theta:{prior:thin(3)},
 shared_boundary:{restart:1/8},coupled_only:{prior:indices.map(i=>+(i===4))},
 raw_fast:{prior:indices.map(i=>+(i===0))}
}
for(const [name,original] of Object.entries(record.details)){
 const domain=name.split('/')[0],strict=name.endsWith('strict'),kernel=domain==='HeptaKernel'
 const p=panels[kernel?'R14888':'R14889'],q=panels[kernel?'R15271':'R15272']
 let engine=model.field()
 for(let f of Object.values(p)){
    engine.open()
    for(let row of f){engine.offer(row[1]);engine.reveal(row[2])}
 }
 const configs=Object.entries(def).map(([k,s])=>({k,s,initial:normal(s.prior||full),stats:[],hist:Array(8).fill(0)}))
 for(let [tag,f] of Object.entries(q)){
    if(strict&&!(panels.R15274[domain][tag].score<.6))continue
    engine.open()
    for(const c of configs){
       c.score=0;c.hits=0;c.ll=Array(8).fill(0)
       c.start=c.s.reset?c.initial:soft(c.hist.map((v,i)=>Math.log(c.initial[i])+v))
       if(c.s.restart)c.start=c.start.map((v,i)=>v*(1-c.s.restart)+c.initial[i]*c.s.restart)
       c.weight=c.start.slice()
    }
    for(let row of f){
       let a=engine.offer(row[1]).out
       for(const c of configs){
          c.live=a.slice()
          if(c.s.replace){let [u,v]=c.s.replace;c.live[u]=c.live[v]}
          c.p=mix(c.live,c.weight);c.pick=arg(c.p)
       }
       const y=row[2]
       for(const c of configs){
          c.score-=Math.log(c.p[y]);c.hits+=+(c.pick===y)
          const likelihood=c.live.map(t=>t[y])
          c.ll=c.ll.map((u,i)=>u+Math.log(likelihood[i]))
          if(c.k==='full'||c.k==='reset'){
             check(Number.isFinite(c.score)&&c.score>=0)
          }
          c.weight=soft(c.ll.map((v,i)=>Math.log(c.start[i])+v))
       }
       engine.reveal(y)
    }
    for(const c of configs){
       let n=f.length
       c.hist=c.hist.map((x,i)=>(c.s.restart?Math.log(c.start[i]/c.initial[i]):x)+c.ll[i]/n)
       c.stats.push({n,loss:c.score,hit:c.hits})
    }
 }
 function metrics(c){
    let table=c.stats,k=c.k,r=original.per_file
    check(table.length===original.files)
    let j={full:8,reset:9,raw_fast:0,coupled_only:4}[k]
    if(j!=null)for(let i=0;i<table.length;i++){
       check(table[i].n===r[i].n)
       check(Math.abs(table[i].loss-r[i].loss[j])<1e-7)
       check(table[i].hit===r[i].hits[j],'tie mismatch')
    }
    const d=table.map((row,i)=>(row.loss-r[i].loss[8])/row.n)
    return {file:mean(table.map(x=>x.loss/x.n)),micro:add(table.map(x=>x.loss))/original.n,
       hit:add(table.map(x=>x.hit)),better:d.filter(x=>x< -1e-10).length,
       worse:d.filter(x=>x>1e-10).length,delta:mean(d)}
 }
 result.panels[name]=Object.fromEntries(configs.map(c=>[c.k,metrics(c)]))
}
return result
}
if(typeof module!=='undefined')module.exports=crosscheck
