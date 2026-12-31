'use strict'
const {describe,number}=require('./sheet_terms.cjs')
const {locate}=require('./sheet_parse.cjs')
const {lane,mask}=require('./sheet_drive.cjs')
function top(seq,score){
 let i=-1,m=-Infinity
 for(let z of seq){const v=score(z);if(v>m){m=v;i=z}}
 return i
}
const past=x=>x.some(k=>k&128)
function session(table,kind,bank,debug=null){
 const t=describe(table)
 const R=lane(t.n,kind),C=lane(t.cols.length,kind)
 function turn(text){
   const parsed=locate(t,text)
   const selected=action(t,parsed,bank,R.read(),C.read(),debug)
   const rs=new Set(),cs=new Set()
   for(let [x,y] of selected){rs.add(x);cs.add(y)}
   R.push(rs);C.push(cs)
   return selected
 }
 return {turn}
}
function staticRead(t,p,g){
 const {cols,rows,n,label}=t,{active,w,q,cond,ext}=p
 const metric=top(cols,c=>g.measure[active[c.i].colmask]+
   Number(c.mostlyNumbers)*2+Number(c.time&&['earliest','latest','first','last'].includes(ext?.t))*4)
 let evidence=[]
 for(const u of p.evidence){
  let v=g.cell[u.score]
  if(v<=0)continue
  if((p.ext||p.cond)&&u.num!==null&&!u.exact)continue
  if(u.len===1&&['one','ones','first','last','many','there','year','number'].includes(w[u.i])&&!u.context)continue
  evidence.push([u,v+u.len*6+Number(u.exact)*4+(u.context?3:0)])
 }
 evidence.sort((x,y)=>y[1]-x[1]||x[0].i-y[0].i||x[0].c-y[0].c)
 const used=new Set(),clauses=new Map(),chosen=[]
 for(let [u,v]of evidence){
  if(u.spans.some(i=>used.has(i)))continue
  u.spans.forEach(i=>used.add(i))
  chosen.push(u)
  if(!clauses.has(u.c))clauses.set(u.c,new Set())
  for(let x of u.rows)clauses.get(u.c).add(x)
 }
 let candidate=rows.filter(r=>[...clauses.values()].every(s=>s.has(r)))
 if(chosen.length&&(!candidate.length||p.either))candidate=rows.filter(r=>[...clauses.values()].some(s=>s.has(r)))
 if(chosen.length&&p.neg)candidate=rows.filter(r=>!candidate.includes(r))
 const measure=metric.i
 let scores=cols.map(c=>{
   const a=active[c.i]
   let base=g.ask[a.score]+3*a.headerc+2*+a.exact
   if(a.headerc&&a.direct[0]===p.first)base+=5
   if(a.headerc>1)base+=6
   if(!c.content)base-=6
   if(clauses.has(c.i)&&!a.match)base-=7
   if((p.cond||p.ext)&&measure===c.i&&!a.match)base-=3
   if(p.counter&&c.i===measure&&c.mostlyNumbers)base+=7
   if((p.where&&c.location)||(p.time&&c.time))base+=8
   if(c.i===label&&!p.time&&!p.where)base+=3
   return base
 })
 return {measure,scores,chosen,clauses,candidate}
}
function action(t,p,g,rr,cc,debug=null,base=null){
 let {rows,cols,label,n}=t
 let {measure,scores,chosen,clauses,candidate}=base||staticRead(t,p,g)
 const {plural,other,ext,cond,excl,w,active,back}=p
 const old=rows.filter(i=>rr[i]&128),prior=rows.filter(i=>rr[i]&64)
 const oldCols=cols.filter(c=>cc[c.i]&128)
 const inherited=old.length>0&&old.length<n,refer=back||p.nextReference
 const anchor=chosen.length>0
 const goal=cols.some(c=>active[c.i].match||active[c.i].similar&&active[c.i].main)||p.where||p.time||p.person
 const metric=cols[measure]
 const rowTest=!!(ext||cond||p.mark)
 const intersect=candidate.filter(i=>rr[i]&128)
 const sk=mask(back,p.nextReference&&!back,!refer&&anchor,old.length===1,
     old.length>1,anchor,rowTest,goal,excl,p.open,!rowTest&&!anchor)
 const useOld=inherited&&g.scope[sk]>0
 const rk=mask(anchor,old.length===1,!anchor,!goal,intersect.length>0,old.length===n,
    !intersect.length,prior.length===1,back||other,prior.length>0,old.length!==prior.length)
 const recover=prior.length>0&&g.replay[rk]>0
 let scope=useOld?old:recover?prior:rows
 if(other||excl){
  let group=prior.length>old.length?prior:rows
  scope=group.filter(i=>!(rr[i]&128))
 }
 let out=anchor?candidate.filter(i=>scope.includes(i)):scope.slice()
 if(!out.length&&anchor)out=candidate.slice()
 if(anchor&&w.includes('same')&&chosen.length&&candidate.length){
   let c=metric
   if(clauses.has(c.i))c=top(cols,x=>clauses.has(x.i)?-1000:g.measure[active[x.i].colmask])
   const allowed=new Set(candidate.map(i=>c.cells[i]))
   out=scope.filter(i=>allowed.has(c.cells[i])&&!candidate.includes(i))
 }
 if(cond){
  const m=cond.op,v=cond.v
  out=out.filter(i=>{
   let x=metric.num[i]
   if(x===null)return false
   if(v>=1000&&v<=2200&&metric.time)x=Math.floor(x)
   return m===1?x>v:m===-1?x<v:m===2?x>=v:m===-2?x<=v:x===v
  })
 }else if(p.mark&&!anchor&&!ext&&metric.mostlyNumbers){
  let none=w.some(x=>['zero','none','no'].includes(x))
  out=out.filter(i=>metric.num[i]!==null&&(none?metric.num[i]===0:w.includes('negative')?metric.num[i]<0:metric.num[i]>0))
 }
 if(ext&&out.length){
   let c=metric,dir=ext.side
   if(['best','worst'].includes(ext.t)&&c.ord)dir=-dir
   if(c.mostlyNumbers||c.time){
    let valid=out.filter(i=>c.num[i]!==null)
    if(valid.length){
     let v=Math.max(...valid.map(i=>dir*c.num[i]))
     out=valid.filter(i=>dir*c.num[i]===v)
    }
   }else out=out.slice(dir===1?-1:0,dir===1?undefined:1)
 }
 if(!out.length)return []
 let score=scores.slice()
 for(const c of oldCols){
   const a=active[c.i],inherited=!goal||refer
   const k=mask(a.match||a.similar,plural,!goal,other,inherited,refer,goal&&!a.match,
      p.where||p.time||p.person,!!ext,rowTest||anchor,true)
   score[c.i]+=g.answer[k]
 }
 const primary=top(cols,c=>score[c.i]),idx=primary.i
 const targets=[idx]
 for(let c of cols){
   if(c.i===idx)continue
   let a=active[c.i],b=active[idx]
   const pair=a.match&&b.match
   const same=a.direct.some(i=>b.direct.includes(i))
   const k=mask(p.both,a.exact,pair,c.content&&a.match,same,a.main,cc[c.i]&128,
     c.mostlyNumbers===primary.mostlyNumbers,w.includes('row')&&w.includes('entire'),c.h.length>3,p.either)
   if(g.wide[k]>0&&((pair&&!same&&p.both)||w.includes('entire')))targets.push(c.i)
 }
 targets.sort((x,y)=>x-y)
 if(debug)debug.push({measure,chosen:chosen.map(x=>[x.c,x.i,x.len]),old,prior,sk,rk,useOld,recover,score,targets,out})
 return out.flatMap(i=>targets.map(j=>[i,j]))
}
module.exports={session,action,staticRead}
