'use strict'
// Original synthetic tables. Public synthetic inputs, no scorer or dataset dependency.
const {session}=require('./sheet_model.cjs')
const {weights,arithmetic}=require('./sheet_drive.cjs')
const check=(v,msg)=>{if(!v)throw Error(msg)}
const J=JSON.stringify
const child=structuredClone(weights)
for(const [key,i,d]of [['scope',0,8],['answer',8,8],['ask',4,8],['cell',10,8],['measure',3,-8],['measure',7,-8]])child[key][i]+=d
const table=[['Item','Color','City'],['Dahlia','cobalt','Dover'],['Basil','saffron','Irvine'],
 ['Cedar','indigo','Milton'],['Alder','vermilion','Logan'],['Lotus','ochre','Taunton']]
const make=(rows,cols)=>rows.flatMap(i=>cols.map(j=>[i,j]))
const first=a=>'Which city is cobalt or saffron'+(a?' or vermilion':'')+'?'
const follow=(b,c)=>'Which city'+(c?' and item':'')+' is indigo'+(b?' or vermilion':'')+'?'
function local(g){
 const records=[]
 for(let a of [0,1])for(let b of [0,1])for(let c of [0,1]){
   const probes=['Which other items?','Which of them?'].map(x=>{
      const m=session(table,'hcsn',g)
      check(J(m.turn(first(a)))===J(make(a?[0,1,3]:[0,1],[2])),'prior')
      check(J(m.turn(follow(b,c)))===J(make(b?[2,3]:[2],c?[0,2]:[2])),'previous')
      return m.turn(x)
   })
   records.push({a,b,c,probes})
 }
 check(new Set(records.map(r=>J(r.probes))).size===8,'local discrimination')
 return records
}
function globalProbe(g){
 const names=['cobalt','saffron','indigo','vermilion','ochre','lilac']
 const opt=['copper weight','silver width','gold volume']
 const sheet=[['Product Name','Shade',...opt],...names.map((s,i)=>['Petal'+String.fromCharCode(65+i),s,...opt.map((k,j)=>''+(i*100+j+25))])]
 const ask=(r,cols)=>'Which product name'+cols.map(i=>' and '+opt[i]).join('')+' is '+r.map(i=>names[i]).join(' or ')+'?'
 const all=n=>Array.from({length:1<<n},(_,x)=>Array.from({length:n},(_,j)=>j).filter(i=>(x>>i)&1))
 const rs=all(names.length).filter(x=>x.length>=2)
 const cs=all(opt.length)
 const probe='Give the product name and '+opt.map(s=>s.split(' ')[0]).join(' and ')+'.'
 const signatures=new Set()
 let cases=0
 for(const a of rs)for(const b of rs)if(a.length===b.length)for(const c of cs){
   const wanted=[0,...c.map(i=>i+2)]
   const sig=['Please list.',probe].map((q,j)=>{
     const s=session(sheet,'hcsn',g)
     check(J(s.turn(ask(a,[])))===J(make(a,[0])),'prior subset')
     check(J(s.turn(ask(b,c)))===J(make(b,wanted)),'current subset')
     const read=s.turn(q)
     check(J(read)===J(j?make(b,wanted):make(a,[0])),'observed output')
     return read
   })
   signatures.add(J(sig));cases++
 }
 check(cases===7096&&signatures.size===cases,'global discrimination')
 return {rows:6,cols:5,cases,bits:Math.ceil(Math.log2(cases))}
}
function completions(g){
 // All target histories share the final row bits 00 and column bit 0.
 const count=Array.from({length:8},()=>new Set())
 for(let u=0;u<64;u++)for(let v=0;v<128;v++){
  const s=session(table,'hcsn',g)
  let r=0,c=0
  for(let k=0;k<15;k++){
    const b=((u>>k)&1),e=((v>>k)&1)
    const read=s.turn(follow(b,e))
    check(J(read)===J(make(b?[2,3]:[2],e?[0,2]:[2])),'reachable history')
    r=(r>>1)|(b<<7);c=(c>>1)|(e<<7)
    if(k>=7)count[k-7].add(256*r+c)
  }
 }
 const sizes=count.map(x=>x.size)
 check(sizes.every((n,d)=>n===2**(Math.max(0,6-d)+Math.max(0,7-d))),'completions')
 return sizes
}
function run(g){return {local:local(g),global:globalProbe(g),completions:completions(g)}}
const a=run(arithmetic()),b=run(arithmetic(child))
check(J(a)===J(b),'two generations')
console.log(J({models:2,...a}))
