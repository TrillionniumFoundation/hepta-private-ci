'use strict'
// Candidate outputs never leave memory. No scoring code or labels.
const fs=require('node:fs'),{createHash}=require('node:crypto')
const {arithmetic,sha}=require('./sheet_drive.cjs')
const {select,W}=require('./sheet_types.cjs')
const {describe}=require('./sheet_terms.cjs'),{locate}=require('./sheet_parse.cjs')
const {signal,push}=require('./trim.cjs')
const J=JSON.stringify,check=(v,m)=>{if(!v)throw Error(m)},hash=()=>createHash('sha256')
const py=process.argv[4]==='native'?require('./guard_features.cjs'):null
const input=fs.readFileSync(process.argv[2])
check(sha(input)==='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2','train identity')
const obs=input.toString().trimEnd().split('\n').map(s=>JSON.parse(s))
const parent={...arithmetic(JSON.parse(fs.readFileSync(process.argv[3])).weights),...arithmetic(W)}
const cases=[]
for(const [h,k]of Object.keys(W).entries())for(let i=0;i<12;i++)for(const d of [-4,4]){
 let tab=parent[k].slice()
 for(let m=0;m<4096;m++)if(m>>i&1)tab[m]+=d
 cases.push({op:[k,i,d],bank:{...parent,[k]:tab},old:2*h+Number(d<0),id:2*h+Number(d>0),bit:1<<i,digest:hash(),
   stats:{calls:0,history:0,skip:0,delta:0,sameHistoryDelta:0,propagatedDelta:0,historyOnly:0,recentOnly:0,
          newCalls:0,newSkip:0,newDirect:0,newHistoryOnly:0}})
}
check(cases.length===192,'ops')
const scan=signal(parent),ref=hash(),fresh=(n,m)=>[Array(n).fill(0),Array(m).fill(0)]
const eq=(a,b)=>a.every((x,i)=>x===b[i])
const cache=new Map()
let turns=0
for(const [b,qs]of obs){
 const id=sha(J(b))
 if(!cache.has(id))cache.set(id,describe(b))
 const t=cache.get(id),[rr,cc]=fresh(t.n,t.cols.length)
 const goldFree=[]
 for(const c of cases){[c.r,c.c]=fresh(t.n,t.cols.length);c.ys=[]}
 for(const q of qs){
   turns++
   const p=locate(t,q),{ans,pos}=scan(t,p,rr,cc)
   const improved=py?py.decide(t,p,parent,rr,cc,ans):null
   goldFree.push(ans)
   const word=J(ans)
   for(const o of cases){
      const s=o.stats,history=!eq(o.r,rr)||!eq(o.c,cc),old=!!(pos[o.old]&o.bit)
      if(old||history)s.calls++;else s.skip++
      if(history)s.history++
      if(!old&&history)s.historyOnly++
      if(history&&o.c.every((x,j)=>x===cc[j])&&o.r.every((x,j)=>(x&128)===(rr[j]&128)))s.recentOnly++
      let run=true
      if(py){
         const direct=!!(improved[o.id]&o.bit)
         check(!direct||old,'not nested')
         run=direct||history
         if(run)s.newCalls++;else s.newSkip++
         if(history&&!direct)s.newHistoryOnly++
         if(direct&&!history)s.newDirect++
      }
      const y=run?select(t,p,o.bank,o.r,o.c):ans
      if(run&&J(y)!==word){
         check(history||old,'old omission')
         s.delta++;if(history)s.propagatedDelta++;else s.sameHistoryDelta++
      }
      o.ys.push(y);push(o.r,o.c,y)
   }
   push(rr,cc,ans)
 }
 ref.update(J(goldFree)+'\n')
 for(const o of cases)o.digest.update(J(o.ys)+'\n')
}
const base=ref.digest('hex')
check(turns===12276&&cache.size===692&&base==='dc5ebf22e3fc60f5931369fc0d946fc71c7f1a8804c2773cf42d92ed910ac144','base')
const details=cases.map(o=>[o.op,o.stats,o.digest.digest('hex')])
const result={base,sessions:obs.length,turns,comparisons:turns*cases.length,details}
if(py)py.end(result);else console.log(J(result))
