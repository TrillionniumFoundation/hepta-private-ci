'use strict'
// Causal feature extractor. One visible utterance and one table, no sequence lookahead.
const {words,set,stop,stem,tok,number,related,ordinal}=require('./sheet_terms.cjs')
const {mask}=require('./sheet_drive.cjs')
const contains=(a,b)=>a.some(x=>b.has(x))
const comparisons={
  greater:1,more:1,higher:1,over:1,above:1,exceed:1,after:1,later:1,larger:1,older:1,longer:1,taller:1,
  less:-1,lower:-1,fewer:-1,under:-1,below:-1,before:-1,shorter:-1,earlier:-1,smaller:-1,younger:-1,
  equal:0,exactly:0
}
const maximum=set('highest most maximum largest longest biggest greatest latest heaviest tallest oldest last newest recent better best newer oldest faster longest larger longer higher more')
const minimum=set('lowest least minimum fewest smallest shortest lightest youngest earliest first worst less smaller shorter lower less fewer')
const excluded=set('except besides other excluding different another remaining else')
const generic=set('a an of on to in for all list show tell give can you could us please one ones is was are were have has had also i the how many much there total and what who which these those this names')
const verbs=set('did does do play took had has have got won lost show scored contain contains contained over under from above below earned made receive received held took played recorded placed occur produced played with whose their among having by that where when if for during include includes included')
const ref=set('these those their them they this its he she his her it above')
const chronology=set('time date year earlier later earliest latest newest recent first last before after')
const contig=(x,y,i)=>i>=0&&i+y.length<=x.length&&y.every((t,j)=>x[i+j]===t)
const at=(x,y)=>x.findIndex((t,i)=>t===y[0]&&contig(x,y,i))
function measure(w){
 for(let i=0;i<w.length;i++){
  if(w[i]==='at'&&['least','most'].includes(w[i+1])&&number(w[i+2])!==null)return {k:i,n:i+2,v:number(w[i+2]),op:w[i+1]==='least'?2:-2}
  if(!Object.hasOwn(comparisons,w[i]))continue
  let j=i+1
  while(['than','to','a','the','year','of','$'].includes(w[j]))j++
  if(number(w[j])!==null)return {k:i,n:j,v:number(w[j]),op:comparisons[w[i]]}
 }
 return null
}
function superlative(w,cond){
 for(let i=0;i<w.length;i++){
  if(cond&&i>=cond.k&&i<=cond.n)continue
  let t=w[i]
  if(ordinal.includes(t)&&!['first','last'].includes(t))continue
  if(t==='first'&&['name','names','round','match','team','column','game','half','number'].includes(w[i+1]))continue
  if(t==='last'&&['name','names','column','year'].includes(w[i+1]))continue
  let side=maximum.has(t)?1:minimum.has(t)?-1:0
  if(side)return {k:i,t,side}
 }
 return null
}
function locate(table,raw){
 const {rows,cols,n,label}=table,w=tok(raw),q=w.map(stem),cond=measure(w),ext=superlative(w,cond)
 const excl=contains(w,excluded),neg=w.some(x=>['not','never','without','didnt','wasnt','no'].includes(x))
 const back=contains(w,ref),plural=w.some(x=>['were','are','all','names','list'].includes(x))
 const time=w.includes('when'),where=w.includes('where'),person=w.includes('who')||w.includes('whom')
 const counter=w[0]==='how'&&['many','much'].includes(w[1])
 let start=w.findIndex(t=>['who','whom','what','which','where','when','how'].includes(t))
 start=Math.max(0,start)
 let first=w.findIndex((t,i)=>i>=start&&!generic.has(t)&&!verbs.has(t)&&!ref.has(t))
 if(first<0)first=w.length
 let boundary=w.findIndex((t,i)=>i>first&&(verbs.has(t)||t==='is'||t==='are'||t==='was'||t==='were'||t==='of'||t==='than'))
 if(boundary===-1)boundary=w.length
 const prefix=[...q.keys()].filter(i=>i>=start&&i<boundary&&(!generic.has(w[i])||q[i]==='name'||q[i]==='total'))
 const opindex=ext?.k??cond?.k??-3
 const nextReference=back||/^(and|of|from|among|out|then|now|how about|what about)\b/i.test(raw)
 const other=w.some(t=>['other','remaining','else','instead','another','rest'].includes(t))
 const active=cols.map(c=>{
  let direct=q.map((x,j)=>c.h.includes(x)&&!['of','to','by','on','in','the','and','a','s','an','for'].includes(x)?j:-1).filter(i=>i>=0)
  let alias=q.map((x,j)=>c.h.some(h=>related(h,x))?j:-1).filter(i=>i>=0)
  let match=direct.some(i=>prefix.includes(i)),similar=alias.some(i=>prefix.includes(i))
  let exact=c.h.length>0&&at(q,c.h)>=0
  let main=direct.includes(first)||alias.includes(first)
  let flag=direct.some(i=>i>0&&w[i-1]==='of'&&i<first+3)
  let after=direct.some(i=>i>=boundary)
  const early=person&&c.person,temporal=time&&c.time,place=where&&c.location
  let score=mask(match,similar,main,exact&&match,early,place,temporal,c.i===label,
     after&&!match,c.ord&&!match&&!similar,flag||c.person&&!early)
  let prox=direct.some(i=>Math.abs(i-opindex)<=2)
  let colmask=mask(direct.length,alias.length,c.mostlyNumbers,(time||contains(w,chronology))&&c.time,
    counter&&c.mostlyNumbers,c.i===label,prox,c.ord&&!!ext,after,c.location&&where,exact&&prox)
  let headerc=direct.filter(i=>prefix.includes(i)).length
  return {match,similar,exact,main,after,direct,alias,score,colmask,headerc}
 })
 const evidence=[]
 for(const c of cols){
  const rawmatches=new Map()
  for(const r of rows){
   const tokens=c.key[r]
   for(let i=0;i<q.length;i++){
    if(stop.has(q[i])&&!['no','one','name','name'].includes(q[i]))continue
    if(cond&&cond.k<=i&&i<=cond.n)continue
    if(['one','first','last','most','least','two'].includes(w[i])&&back)continue
    let len=0
    for(let j=0;j<tokens.length;j++)if(q[i]===tokens[j]){
      let l=1;while(i+l<q.length&&q[i+l]===tokens[j+l])l++
      len=Math.max(len,l)
    }
    const num=number(w[i]),exactNum=num!==null&&c.num[r]===num
    if(!len&&exactNum)len=1
    if(!len)continue
    let exact=len===tokens.length&&contig(q,tokens,i)
    if(!exact&&len===1&&q[i].length<3&&!exactNum)continue
    let key=i*100000+len*10+(exact?1:exactNum?2:0)
    if(!rawmatches.has(key))rawmatches.set(key,{i,len,exact,num,exactNum,rows:[]})
    rawmatches.get(key).rows.push(r)
   }
  }
  for(let u of rawmatches.values()){
   let {i,len,exact,num,exactNum}=u
   const a=active[c.i],multi=len>1,text=num===null,year=num>=1000&&num<=2300
   const context=a.direct.some(j=>Math.abs(j-i)<=3)||a.alias.some(j=>Math.abs(j-i)<=2)
   const common=generic.has(w[i])||stop.has(w[i])||a.direct.includes(i)||['first','last','year','season','time','same'].includes(w[i])
   let met=num!==null&&!year&&(c.ord&&!context||['one','two'].includes(w[i])||a.direct.includes(i))
   const score=mask(exact,exactNum||exact,multi,text,year,context,u.rows.length>n*.6,common&&!multi,
     met,!exact&&!exactNum&&!multi,!text&&!context&&!year&&!exact)
   const spans=Array.from({length:len},(_,j)=>i+j)
   evidence.push({...u,c:c.i,score,spans,context})
  }
 }
 const mark=w.some(x=>['any','zero','none','no','positive','negative','nonzero'].includes(x))
 const simple=plural&&w.includes('all')&&!cond&&!ext
 return {w,q,active,evidence,cond,ext,plural,other,excl,neg,back,counter,where,person,time,mark,
   nextReference,simple,boundary,first,open:w.includes('all'),both:w.includes('and')||w.includes('both'),either:w.includes('or')}
}
module.exports={locate,measure,superlative}
