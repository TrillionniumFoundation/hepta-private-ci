'use strict'
// Typed role and relation projections. Each row uses the same 41-unit HCSN carrier.
const {materialize}=require('../openpi/child_openpi.cjs')
const {sha,arithmetic,mask}=require('./sheet_drive.cjs')
const {stem,number,ordinal,stop,words}=require('./sheet_terms.cjs')
const {action,staticRead}=require('./sheet_model.cjs')
const names={
 what:  'first_word header_phrase first_alias context_direct lone_direct type lex_alias prior_value prior_filter penalty named bias',
 owner: 'reference same_set untyped pronoun new_role where scalar clear_measure continuity count question bias',
 unit:  'literal synonym scalar typed time prior near after short ordinal label bias',
 eq:    'surface echo groups unbound prior_peer same_only affinity alias_default compared all_unique ambiguous bias',
 use:   'ellipsis pronoun ordered reference equal absent one explicit overlap other all bias',
 anchor:'single multiple digit ordinal short exact nearby weak frequent heading numeral bias',
 valid: 'selected complete typed defined not_blank numeric positive time date rank money bias',
 pair:  'two stated typed same exact prior double row peer same_role ambiguous bias'
}
const W={
 what:  [17,11,10,6,10,9,7,6,7,-11,4,-3],
 owner: [11,10,8,6,-16,-14,-10,-8,6,-9,4,-2],
 unit:  [20,10,9,12,9,8,9,7,4,-5,-3,-3],
 eq:    [17,17,8,5,20,6,12,11,6,-9,-4,-4],
 use:   [8,10,4,9,7,4,6,-8,4,-18,-8,-5],
 anchor:[0,5,-1,-4,-3,5,5,-6,-5,-6,4,-1],
 valid: [7,10,5,3,6,4,5,7,5,-8,9,-11],
 pair:  [9,8,4,-10,7,3,4,12,4,2,-8,-19]
}
function edits(w=W){
 if(JSON.stringify(Object.keys(w))!==JSON.stringify(Object.keys(W)))throw Error('roles')
 for(let k in w)if(w[k].length!==12||names[k].split(' ').length!==12||w[k].some(x=>!Number.isSafeInteger(x)||Math.abs(x)>48))throw Error('drive')
 const {all,fields,report}=materialize(w,sha),bank=Object.fromEntries(Object.entries(all).map(([k,v])=>[k,v.cells]))
 for(const [k,v]of Object.entries(arithmetic(w)))if(v.some((x,i)=>bank[k][i]!==x))throw Error('word mismatch')
 return {bank,projection:{names,weights:w,fields,report}}
}
const family=[
 'time duration length runtime minute hour second long fastest slowest speed', 'time result record mark',
 'title name named', 'date born birth year birthday age', 'annual year season yr', 'start opening begin founded debut',
 'end retire close until', 'category division group classification class type', 'ranking place placing position pos rank placed finish standing',
 'winner first gold win won winning champion championship title w', 'total sum combined overall together',
 'draw tie t d', 'lost loss lose loose l beaten defeat', 'point pts score scored goal goalcount pt',
 'nation country nationality national origin representing represented represented team state', 'team club franchise squad college school university institution',
 'venue site place stadium field park arena ground circuit track location hosted', 'city town location birthplace hometown',
 'driver player rider athlete name representative competitor participant contestant candidate person recipient skater runner golfer swimmer author',
 'album song single title soundtrack book movie film work show episode track', 'producer director creator directed',
 'band performer artist singer musician group act vocalist', 'opponent against defeated beat',
 'event race competition tournament game match round meet category', 'medal gold silver bronze medalist',
 'percent percentage rate pct proportion ratio share', 'company maker manufacturer brand make plant',
 'population resident inhabitant people citizen', 'enrollment student attendance attended crowd', 'audience attendance attendance spectator size',
 'money salary collection prize purse earning cost revenue income box dollar gross amount sale fund price total',
 'area size land', 'height high tall tallest', 'length distance long longest', 'weight heavy heaviest',
 'number no count num #', 'capacity seat seated people', 'vote popular ballot elector electoral',
 'affiliation party political member', 'code abbreviation symbol identifier id', 'type gender sex male female',
 'description note remark comment detail summary', 'air episode debut original broadcast released release premier premiere date',
 'track song single title recording record track album', 'peak chart highest rank ranked'
]
const lex=Object.create(null)
for(const line of family)for(const t of words(line)){
 lex[t]??=new Set()
 for(const v of words(line))if(v!==t)lex[t].add(v)
}
const match=(a,b)=>a.some(x=>b.some(y=>x===y||lex[x]?.has(y)))
const sees=(a,x)=>x.split(' ').some(y=>a.includes(y))
const func=new Set(words('what which of ones one is were are their and those these there other who whose please tell me show would you can list do from in on to for was the a an with by all among any had has name most highest least lowest first last second greater largest only ever total best fewest more top number as if than have how many much that did same also such over under before after when where they it its his her he she'))
const weak=new Set(words('all one ones that two year number total most first last top fewest least same none no different other time zero'))
const pred=new Set(words('that who had have having for has with without won received from lost scored over under by then than during after before earned in was were competed playing played did do won finished took reached got contain show listed'))
const firstIn=(a,x)=>a.findIndex(t=>x.has(t))
const top=(cols,f)=>{let best=-Infinity,z=cols[0];for(let c of cols){let v=f(c);if(v>best){best=v;z=c}}return z}
function describeRole(t,p){
 const {w,q}=p
 let wh=w.findIndex(x=>['who','which','what','whose','how','where','when'].includes(x))
 if(wh<0)wh=0
 let ix=q.findIndex((x,i)=>i>wh&&!func.has(w[i])&&!pred.has(w[i])&&number(w[i])===null)
 let boundary=w.findIndex((x,i)=>i>wh&&pred.has(x)&&((i>ix&&ix>0)||!['was','were','did','do'].includes(x)))
 if(boundary<0)boundary=w.length
 let text=q.slice(wh+1,boundary).filter(x=>!func.has(x)&&number(x)===null)
 let target=ix>wh&&ix<boundary?q[ix]:null
 let these=sees(w,'these those them they either ones')
 let implied=these&&(!target||sees(w.slice(wh+1,boundary),'ones one'))||sees(w,'those these which')&&wh>1&&!target
 let member=sees(w,'which who')&&these&&!p.counter
 let quantity=p.counter||sees(w,'amount percentage percent rate average sum total score many long much')
 let singular=p.back||sees(w,'that same their his her those its')||w[0]==='and'
 let kind=w[wh],goalLoc=kind==='where',goalTime=kind==='when',goalName=kind==='who'||kind==='whose'
 let proximity=p.ext?.k??p.cond?.k??-20
 let masks=t.cols.map(c=>{
  const u=p.active[c.i],h=c.h
  let percent=c.cells.some(x=>x.includes('%'))||/[%]/.test(c.title||'')||sees(h,'pct percent percentage')
  let money=c.cells.some(x=>/[$£€]/.test(x))||sees(h,'collection gross cost revenue money earning prize salary purse income budget')
  let numberWord=c.mostlyNumbers&&p.counter
  let alias=!!target&&match(h,[target]),exact=h.includes(target)
  let type=goalName&&c.person||goalTime&&c.time||goalLoc&&c.location||percent&&sees(q,'percent percentage')||money&&sees(q,'money dollar prize purse')
  let position=u.direct.filter(i=>!['year','no','total'].includes(q[i])||i>wh)
  let direct=position.some(i=>i>wh&&i<boundary)
  let phrase=direct&&u.exact&&h.length>=2
  let after=position.some(i=>i>=boundary)
  let any=q.some(x=>!stop.has(x)&&match(h,[x]))
  let near=position.some(i=>Math.abs(i-proximity)<=3)
  let related=text.some(x=>match(h,[x]))
  let extra=sees(h,'rank pos position time points score')&&quantity
  let location=c.location||sees(h,'location country nation venue site')
  return {percent,money,position,after,type,alias,any,exact,direct,numberWord,phrase,related,near,extra,location}
 })
 return {masks,wh,ix,boundary,text,target,these,implied,member,quantity,singular,goalLoc,goalTime,goalName}
}
function select(t,p,g,rr,cc,parts='all',debug=null){
 let base=staticRead(t,p,g)
 let original=action(t,p,g,rr,cc,null,base)
 let {w,q,cond,ext,back,neg,excl,other}=p
 const {rows,cols,n,label}=t
 const a=describeRole(t,p),h=a.masks
 const prior=rows.filter(i=>rr[i]&64),old=rows.filter(i=>rr[i]&128)
 const oldCols=cols.filter(c=>cc[c.i]&128)
 const partial=old.length>0&&old.length<n
 const tied=sees(w,'same equal tied tie matches matching identical shared')
 const comparison=!!(ext||cond)
 let op=cond
 if(!op)for(let i=0;i<w.length-2;i++){
   if(!['more','greater','fewer','less','lower','higher'].includes(w[i])||!['then','than'].includes(w[i+1]))continue
   const v=number(w[i+2])
   if(v!==null)op={v,op:['less','lower','fewer'].includes(w[i])?-1:1}
 }
 const hasMetric=h.some((v,i)=>(v.after||v.direct||v.near)&&cols[i].mostlyNumbers)
 const roles=h.filter(x=>x.direct).length,explicit=h.some(x=>x.type||x.direct||x.exact||x.alias&&!a.implied)
 const phraseTurn=sees(w,'ones them these those above these')&&(!a.target||a.implied)
 const hold=a.member||phraseTurn||sees(w,'others another rest')
 const byDate=sees(w,'year date earliest latest recent when born older oldest newer newest youngest before after')
 const percent=sees(w,'percent percentage pct')
 const distance=sees(w,'duration long length minute minutes seconds hours')
 const category=sees(w,'rating class category type')
 const textOnly=!p.time&&!a.quantity&&!a.goalLoc
 const unitScore=cols.map((c,i)=>{
   let x=h[i],u=p.active[i],scalar=c.mostlyNumbers
   let type=x.money&&sees(q,'money dollar')||percent&&x.percent||distance&&sees(c.h,'time duration length')||c.time&&byDate
   const f=mask(x.position.length,x.any,scalar,type,c.time&&byDate,cc[i]&128,x.near,x.after,x.position.length&&c.h.length===1,c.ord&&!x.position.length,label===i&&!scalar)
   return g.unit[f]+(u.exact?3:0)+x.position.length*2+(scalar&&x.near?4:0)+(ext&&scalar?4:0)
 })
 const unit=top(cols,c=>unitScore[c.i])
 let evidence=[]
 for(const v of p.evidence){
   const c=cols[v.c],term=w[v.i]
   if((comparison||op)&&v.num!==null&&!v.exact)continue
   if(v.len===1&&weak.has(term)&&!v.context&&!v.exactNum)continue
   const x=g.anchor[mask(v.len===1,v.len>1,v.num!==null,c.ord&&!v.context,term.length<3,
    v.exact,v.context,!v.exact&&!v.exactNum,v.rows.length>n*.6,h[v.c].position.includes(v.i),v.exactNum)]
   let s=g.cell[v.score]+x
   if(s<=0)continue
   if(comparison&&v.num!==null&&(v.num<15&&sees(w,'first second third last one top time')||op?.v===v.num))continue
   evidence.push([v,s+v.len*8+(v.exact?5:0)])
 }
 evidence.sort((a,b)=>b[1]-a[1]||a[0].i-b[0].i||a[0].c-b[0].c)
 let taken=new Set(),anchors=new Map(),found=[]
 for(let [v]of evidence){
  if(v.spans.some(i=>taken.has(i)))continue
  for(let i of v.spans)taken.add(i)
  if(!anchors.has(v.c))anchors.set(v.c,new Set())
  for(let r of v.rows)anchors.get(v.c).add(r)
  found.push(v)
 }
 let relevant=rows.filter(r=>[...anchors.values()].every(x=>x.has(r)))
 if(anchors.size&&(!relevant.length||p.either))relevant=rows.filter(r=>[...anchors.values()].some(x=>x.has(r)))
 const implicit=sees(w,'it he she his her its their')||a.singular&&!anchors.size
 const intersection=relevant.filter(i=>rr[i]&128)
 const applies=g.use[mask(a.implied,a.these,comparison,implicit,tied,!anchors.size,old.length===1,anchors.size,
  intersection.length&&!(!anchors.size),other||excl,p.open&&!a.these)]>0
 const subset=partial&&applies&&(!anchors.size||intersection.length)
 let scope=subset?old:rows
 if(excl||other)scope=prior.length>old.length&&prior.some(i=>old.includes(i))?prior:rows
 let ans=anchors.size?relevant.filter(i=>scope.includes(i)):scope.slice()
 if(!ans.length&&anchors.size)ans=relevant.slice()
 if(neg&&anchors.size&&!op&&!ext)ans=scope.filter(i=>!ans.includes(i))
 if((other||excl)&&!tied){
  if(anchors.size&&sees(w,'besides except excluding'))ans=scope.filter(i=>!ans.includes(i))
  else ans=ans.filter(i=>!old.includes(i))
 }
 let eqcol=null
 if(tied&&((anchors.size&&relevant.length)||partial)){
  let source=anchors.size?relevant:old
  let chooser=c=>{
   let i=c.i,x=h[i]
   let s=mask(x.position.length,x.direct,c.unique<n,!anchors.has(i),cc[i]&128,
    !anchors.size&&partial,x.any,x.alias,x.after,c.unique===n,c.ord)
   return g.eq[s]+(x.position.length?4:0)-(anchors.has(i)?40:0)
  }
  eqcol=top(cols,chooser)
  let keys=new Set(source.map(i=>eqcol.cells[i].trim().toLowerCase()).filter(Boolean))
  let peers=rows.filter(i=>!source.includes(i)&&keys.has(eqcol.cells[i].trim().toLowerCase()))
  if(peers.length)ans=peers
  else if(!anchors.size&&!other&&!excl)ans=old
 }
 const defined=sees(q,'listed documented listed include provided recorded available shown mention specified report recorded noted information data contain')
 if(op){
   let {op:m,v}=op
   ans=ans.filter(i=>{
     let x=unit.num[i]
     if(x===null)return false
     if(unit.time&&v>=1000&&v<2200)x=Math.floor(x)
     const flag=m===1?x>v:m===-1?x<v:m===2?x>=v:m===-2?x<=v:x===v
     return neg?!flag:flag
   })
 }else if(ext&&ans.length&&!tied){
   let dir=ext.side
   if(['best','worst'].includes(ext.t)&&unit.ord)dir*=-1
   if(['youngest','oldest'].includes(ext.t)&&sees(unit.h,'born date birth year'))dir*=-1
   const sorted=sees(w,'listed list table appears appeared mentioned row shown top bottom')
   if(['first','last'].includes(ext.t)&&sorted)ans=ans.slice(dir===1?-1:0,dir===1?undefined:1)
   else{
    let taken=ans.filter(i=>unit.num[i]!==null)
    if(taken.length&&(unit.mostlyNumbers||unit.time)){
      let v=Math.max(...taken.map(i=>dir*unit.num[i]))
      ans=taken.filter(i=>dir*unit.num[i]===v)
    }else ans=ans.slice(dir===1?-1:0,dir===1?undefined:1)
   }
 }else if(!tied&&!anchors.size){
   let c=unit,i=c.i,x=h[i]
   const present=g.valid[mask(x.after,defined,x.any,x.direct,c.nonempty.length<n,c.mostlyNumbers,p.mark,c.time,byDate,c.ord,x.money)]
   if((defined&&present>0||x.after&&c.nonempty.length<n&&present>0)&&!p.open&&c.nonempty.length<n){
    let valid=ans.filter(i=>c.cells[i].trim()&&!/^(?:[-—–?]|n\/a|unknown|none|vacant|blank|not available)$/i.test(c.cells[i].trim()))
    ans=neg?ans.filter(i=>!valid.includes(i)):valid
   }else if(p.mark&&unit.mostlyNumbers){
    let empty=sees(w,'none zero no')
    ans=ans.filter(i=>unit.num[i]!==null&&(empty?unit.num[i]===0:w.includes('negative')?unit.num[i]<0:unit.num[i]>0))
   }
 }
 if(!ans.length)ans=old.length&&!anchors.size&&!comparison?old:original.length?[...new Set(original.map(u=>u[0]))]:relevant.length?relevant:rows
 let scores=cols.map((c,i)=>{
   const u=p.active[i],x=h[i],carry=!!(cc[i]&128)
   let own=g.owner[mask(a.these,hold,!explicit,p.back,explicit&&!x.direct&&!x.type&&!a.implied,
      p.time||p.where,a.quantity&&!hold,x.after&&!x.direct,!anchors.size,p.counter,a.implied)]
   let head=mask(x.exact,x.phrase,x.alias,x.direct,roles===1&&x.direct,x.type,x.related,
     carry&&tied,carry&&a.member,(x.after&&!x.direct&&!x.type||anchors.has(i))&&!x.exact,c.person&&a.goalName)
   let s=base.scores[i]+g.what[head]
   if(carry)s+=own
   if(p.counter&&unit===c)s+=13
   if(unit===c&&hasMetric&&a.quantity&&!p.person&&!p.time&&!p.where&&(!a.target||x.alias||x.direct))s+=6
   if(a.member&&carry&&a.implied)s+=10
   if(tied&&eqcol===c&&!x.direct&&!p.counter)s-=8
   if(!c.content)s-=8
   return s
 })
 const primary=top(cols,c=>scores[c.i]),idx=primary.i
 let target=[idx],u=h[idx]
 for(let c of cols){
  let i=c.i,x=h[i],role=x.direct&&u.direct,overlap=x.position.some(i=>u.position.includes(i))
  if(idx===i)continue
  let k=mask(p.both,role,x.type,overlap,x.phrase,cc[i]&128,x.direct&&x.exact,w.includes('entire'),
    x.direct&&!anchors.has(i),x.alias,!x.direct)
  if(g.pair[k]>0&&((role&&!overlap&&p.both)||w.includes('entire')))target.push(i)
 }
 if(debug)debug.push({unit:unit.i,anchors:[...anchors.keys()],scope,ans,target,scores})
 if(parts==='row')target=[...new Set(original.map(u=>u[1]))]
 if(parts==='col')ans=[...new Set(original.map(u=>u[0]))]
 target.sort((x,y)=>x-y)
 return ans.flatMap(i=>target.map(j=>[i,j]))
}
module.exports={names,W,edits,describeRole,select}
