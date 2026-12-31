'use strict';
// Visible tables and questions only. The native peer returns current row/column
// memories after every decision. No labels or frozen outputs enter this process.
const fs=require('node:fs'),path=require('node:path'),hash=require('node:crypto').createHash
const src=path.resolve(process.argv[2])
const {weights,arithmetic,sha}=require(path.join(src,'sheet_drive.cjs'))
const {action}=require(path.join(src,'sheet_model.cjs'))
const {describe}=require(path.join(src,'sheet_terms.cjs'))
const {locate}=require(path.join(src,'sheet_parse.cjs'))
const check=(x,m)=>{if(!x)throw Error(m)}
const input=fs.readFileSync(process.argv[3])
check(sha(input)==='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2','public input')
const rows=input.toString().trimEnd().split('\n').map(x=>JSON.parse(x))
const models=JSON.parse(fs.readFileSync(process.argv[4]))
const types=['A','J','S','full','recent','minimal'],arms=[...types,'one','reset','noCols']
const json=JSON.stringify
function send(obj){fs.writeSync(1,json(obj)+'\n')}
let data=''
const chunk=Buffer.alloc(16384)
function recv(){
 let i
 while((i=data.indexOf('\n'))<0){
   let n=fs.readSync(0,chunk,0,chunk.length,null);check(n>0,'peer')
   data+=chunk.toString('ascii',0,n)
 }
 const line=data.slice(0,i);data=data.slice(i+1)
 return JSON.parse(line)
}
const tables=new Map(),usage={},stats={}
function choose(table){
 const id=sha(json(table))
 if(!tables.has(id))tables.set(id,describe(table))
 return tables.get(id)
}
function initialize(){return {turns:0,changed:0,sessions:0,first:0,rows:0,columns:0}}
function has(a,b){return a.some((x,i)=>x!==b[i])||a.length!==b.length}
function sets(q){
 const r=new Set(),c=new Set()
 for(const [i,j]of q){r.add(i);c.add(j)}
 return [[...r].sort((a,b)=>a-b),[...c].sort((a,b)=>a-b)]
}
function processArm(tag){
 let panel=models[tag],counts=usage[tag]={}
 const arithmeticCheck=arithmetic(tag==='initial'?weights:models.weights)
 for(let k of Object.keys(arithmeticCheck)){
   check(panel[k].length===4096 && panel[k].every((v,i)=>v===arithmeticCheck[k][i]),'scores')
   counts[k]=0
 }
 const measured=Object.fromEntries(Object.entries(panel).map(([k,v])=>[k,new Proxy(v,{
   get(a,t){if(/^\d+$/.test(t))counts[k]++;return a[t]}
 })]))
 const hashes=arms.map(()=>hash('sha256'))
 const result=Object.fromEntries(arms.map(x=>[x,initialize()]))
 let total=0
 for(let [ix,[table,questions]]of rows.entries()){
   const t=choose(table),width=t.cols.length,N=t.n+width
   const lines=arms.map(()=>[])
   let previous=Array(N).fill(0),noCols=Array(N).fill(0)
   send(['start',tag,ix,t.n,width])
   let native=recv()
   for(let [turn,text] of questions.entries()){
     total++
     const p=locate(t,text),output=[],decisions=[]
     check(native.length===types.length,'mode count')
     for(let [k,name] of arms.entries()){
       const hist=k<types.length?[...Buffer.from(native[k],'hex')]:
           name==='one'?previous:name==='noCols'?noCols:Array(N).fill(0)
       check(hist.length===N,'history length')
       let chosen=action(t,p,k===0?measured:panel,hist.slice(0,t.n),hist.slice(t.n))
       const sel=sets(chosen),q=Array(N).fill(0)
       for(let i of sel[0])q[i]=128
       for(let i of sel[1])q[t.n+i]=128
       if(k<types.length)decisions.push(q.map(x=>x?1:0).join(''))
       else if(name==='one')previous=q
       else if(name==='noCols')noCols=q.map((x,i)=>i<t.n?x+(hist[i]>>1):0)
       lines[k].push(chosen)
       const a=result[name];a.turns++
       output.push(sel)
       if(json(chosen)!==json(lines[0][turn])){
         a.changed++;a.first+=Number(!turn)
         a.rows+=Number(has(sel[0],output[0][0]))
         a.columns+=Number(has(sel[1],output[0][1]))
       }
     }
     send(['step',...decisions])
     native=recv()
   }
   for(let [k,a]of arms.entries()){
     hashes[k].update(json(lines[k])+'\n')
     result[a].sessions+=Number(json(lines[k])!==json(lines[0]))
   }
   send(['finish']);check(recv()===true,'end')
 }
 for(let [k,a]of arms.entries())result[a].sha=hashes[k].digest('hex')
 check(total===12276,'turns')
 stats[tag]=result
}
for(let tag of ['initial','g6'])processArm(tag)
send(['done',{usage,stats,tables:tables.size,sessions:rows.length}])
