import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {createHash} from 'node:crypto'
import * as api from '../../../tools/hcsn/byte_role_20261229/core.mjs'
function auditPanel(entries,records,api) {
 const {need,cell2,score2}=api
 const windows=[]
 const byScript={}
 const use=['locked','maturity_event','absence_event','absence_recent','absence_total','shadow_half']
 const order=15,cheap=7
 let maxDifference=0
 const raw=()=>({n:0,delta:0,full_saved:0,wrong_saved:0,adverse:0,harm:0})
 function add(o,k,d,a,b) {
   if(!o[k])o[k]=raw()
   let z=o[k]
   z.n++
   z.delta+=d
   z.full_saved+=a
   z.wrong_saved+=b
   if(d<0){z.adverse++;z.harm-=d}
 }
 function high(p,none,y,useTarget){
   for(let k=p.rows.length-1;k>=3;k--){
    const a=p.rows[k],b=none.rows[k]
    if(useTarget?(a.counts.get(y)||0)>(b?.counts.get(y)||0):a.n>(b?.n||0))return true
   }
   return false
 }
 const key=(a,b)=>a?(b?'both':'true_only'):(b?'other_only':'neither')
 const kind=y=>y>=128&&y<192?'continuation':y>=192?'lead':
    (y>=48&&y<=57?'number':y<=32?'space':(y>=65&&y<=90||y>=97&&y<=122?'ascii_letter':'punctuation'))
 function gate(flag,primary,other){return flag<0?other:primary}
 for(let idx=0;idx<entries.length;idx++){
  const {f,spans}=entries[idx]
  const g=f.group
  if(!byScript[g])byScript[g]={symbol:{},support:{},target:{},chunk:{},position:{},exposure:{}}
  const info=byScript[g]
  for(let j=0;j<spans.length;j++){
    const body=spans[j].slice(64)
    const cells=[cell2(),cell2(),cell2()]
    for(const [q,prefix] of [spans[j],spans[(j+15)%16]].entries())for(let x of prefix.slice(0,64))cells[q].consume(x)
    const prev=[[0,0],[0,0]],ledger=[0,0],ledger64=[0,0]
    const choices=use.map(()=>[0,0])
    let absent=0,min=0,adverseAt=-1,step=0
    const chunks=[0,0,0,0]
    for(let i=0;i<320;i++){
     const forecasts=cells.map(c=>{c.consume(body[i]);return c.issue()})
     const y=body[i+1]
     const scores=forecasts.map(r=>score2(r,y))
     const base=scores[2][order]
     if(i>=256) {
       const full=scores[0][order],other=scores[1][order],d=other-full
       const support=key(high(forecasts[0],forecasts[2],0,false),high(forecasts[1],forecasts[2],0,false))
       const covered=key(high(forecasts[0],forecasts[2],y,true),high(forecasts[1],forecasts[2],y,true))
       const k=(i-256)>>4
       if(d<min){min=d;adverseAt=f.starts[j]+65+i}
       chunks[k]+=d/64
       add(info.symbol,kind(y),d,base-full,base-other)
       add(info.support,support,d,base-full,base-other)
       add(info.target,covered,d,base-full,base-other)
       add(info.chunk,String(k),d,base-full,base-other)
       add(info.position,String(j>>2),d,base-full,base-other)
       add(info.exposure,key(prev[0][0]>=0,prev[1][0]>=0),d,base-full,base-other)
       absent+=base/64
       for(let w=0;w<2;w++) {
         const v=scores[w][order]
         const alt=scores[w][cheap]
         const loss=[v,gate(prev[w][1],v,alt),gate(prev[w][0],v,base),gate(ledger64[w],v,base),
                     gate(ledger[w],v,base),-Math.log((Math.exp(-v)+Math.exp(-base))/2)]
         for(let q=0;q<use.length;q++)choices[q][w]+=loss[q]/64
       }
       step++
     }
     for(let w=0;w<2;w++) {
       const v=scores[w][order]
       prev[w][0]=31*prev[w][0]/32+base-v
       prev[w][1]=31*prev[w][1]/32+scores[w][cheap]-v
       if(i<256) {
        ledger[w]+=base-v
        if(i>=192)ledger64[w]+=base-v
       }
     }
    }
    need(step===64,'final block')
    const expected=records[idx].raw[256][j]
    for(let k=0;k<3;k++)maxDifference=Math.max(maxDifference,Math.abs(expected[k][order]-(k<2?choices[0][k]:absent)))
    const start=f.starts[j]+321
    windows.push({language:f.language,group:f.group,index:j,target_start:start,other_start:f.starts[(j+15)%16],
       delta:choices[0][1]-choices[0][0],absent,min,adverseAt,chunks,ledger,ledger64,choices})
  }
 }
 need(maxDifference<1e-12,'locked drift')
 return {use,windows,byScript,maxDifference}
}
function summarize(data) {
 const mean=arr=>arr.reduce((a,b)=>a+b,0)/arr.length
 const groups=Object.keys(data.byScript).sort()
 const names=data.use
 function group(rows) {
  const gain=q=>mean(rows.map(x=>x.choices[q][1]-x.choices[q][0]))
  const diff=q=>mean(rows.map(x=>x.choices[0][0]-x.choices[q][0]))
  const transfer=q=>mean(rows.map(x=>x.choices[0][1]-x.choices[q][1]))
  const a=rows.filter(v=>v.delta<0)
  const b=rows.filter(v=>v.absent<v.choices[0][0])
  const losses=Object.fromEntries(names.map((name,q)=>[name,{
    gap:gain(q),correct_improved:diff(q),other_improved:transfer(q),
    adverse_windows:rows.filter(x=>x.choices[q][0]>x.choices[q][1]).length,
    adverse_rescued:a.filter(x=>x.choices[q][0]<=x.choices[q][1]).length
  }]))
  const test=k=>{
   const called=rows.filter(x=>x[k][0]<0)
   const explained=called.filter(x=>x.choices[0][0]>x.absent)
   const adversePredicted=rows.filter(x=>x[k][0]<x[k][1])
   return {calls:called.length,correct_worse_than_empty:explained.length,
     pair_direction_correct:rows.filter(x=>x.delta*(x[k][0]-x[k][1])>0).length,
     pair_negative_predicted:adversePredicted.length,pair_true_negative:adversePredicted.filter(x=>x.delta<0).length}
  }
  const hardest=rows.slice().sort((a,b)=>a.delta-b.delta).slice(0,3).map(v=>({
    language:v.language,index:v.index,start:v.target_start,other:v.other_start,delta:v.delta,
    min:v.min,adverseAt:v.adverseAt,alone:v.absent-v.choices[0][0],chunks:v.chunks,
    known_prefix_savings:v.ledger}))
  return {windows:rows.length,wrong_wins:a.length,empty_wins:b.length,
    pair_marginal:mean(rows.map(x=>x.delta)),true_vs_empty:mean(rows.map(x=>x.absent-x.choices[0][0])),
    wrong_vs_empty:mean(rows.map(x=>x.absent-x.choices[0][1])),
    first256:test('ledger'),recent64:test('ledger64'),losses,hardest}
 }
 const perGroup=Object.fromEntries(groups.map(g=>[g,group(data.windows.filter(x=>x.group===g))]))
 const weak=groups.filter(g=>perGroup[g].pair_marginal<0)
 function rollup(panel) {
  const keys=['symbol','support','target','chunk','position','exposure']
  const composition={}
  for(const k of keys){
   const tags=[...new Set(panel.flatMap(g=>Object.keys(data.byScript[g][k])))]
   composition[k]={}
   for(const label of tags) {
    const total=panel.reduce((n,g)=>n+(data.byScript[g][k][label]?.n||0),0)
    function contribution(field){
      return mean(panel.map(g=>(data.byScript[g][k][label]?.[field]||0)/(64*perGroup[g].windows)))
    }
    composition[k][label]={count:total,share:contribution('n'),net:contribution('delta'),harm:contribution('harm')}
   }
  }
  const branch=Object.fromEntries(names.map(name=>[name,{
   gap:mean(panel.map(g=>perGroup[g].losses[name].gap)),
   positive:panel.filter(g=>perGroup[g].losses[name].gap>0).length,
   correct_improved:mean(panel.map(g=>perGroup[g].losses[name].correct_improved)),
   other_improved:mean(panel.map(g=>perGroup[g].losses[name].other_improved))
  }]))
  return {branch,composition}
 }
 return {groups,weak,perGroup,all:group(data.windows),weak_windows:group(data.windows.filter(x=>weak.includes(x.group))),
         by_group:rollup(groups),adverse_group:rollup(weak)}
}
function positions(entries,data) {
 const results=[]
 for(const entry of entries) {
  const {f,spans}=entry
  for(let j=0;j<16;j++){
   const row=data.windows[results.length]
   const tail=spans[j].slice(321)
   const hits=[j,(j+15)%16].map(q=>{
    const prior=spans[q].slice(0,64)
    let best=0,offset=-1,other=-1
    const counts=[0,0,0]
    const coverage=[0,0,0]
    const longest=Array(64).fill(0)
    for(let i=0;i<64;i++)for(let s=0;s<64;s++) {
     let n=0
     while(i+n<64&&s+n<64&&tail[i+n]===prior[s+n])n++
     if(n>best){best=n;offset=i;other=s}
     for(let u=0;u<n;u++)longest[i+u]=Math.max(longest[i+u],u+1)
    }
    for(let a=0;a<3;a++){
     const n=[4,7,12][a]
     coverage[a]=longest.filter(z=>z>=n).length
     const at=row.adverseAt-f.starts[j]-321
     counts[a]=at>=0&&longest[at]>=n?1:0
    }
    return {length:best,target:f.starts[j]+321+offset,reference:f.starts[q]+other,coverage,at_peak:counts}
   })
   results.push({language:f.language,group:f.group,index:j,delta:row.delta,peak:row.adverseAt,hits})
  }
 }
 return results
}
function overlapSummary(results,groups) {
 const subset=results.filter(x=>groups.includes(x.group))
 const avg=arr=>arr.reduce((a,b)=>a+b,0)/arr.length
 const map={}
 for(let k=0;k<3;k++){
   const out={}
   const names=['true_only','other_only','both','neither']
   const region=r=>r.hits[0].coverage[k]?(r.hits[1].coverage[k]?'both':'true_only'):
         (r.hits[1].coverage[k]?'other_only':'neither')
   for(let key of names) {
    const filt=subset.filter(x=>region(x)===key)
    const mean=avg(groups.map(group=>{
     const active=subset.filter(x=>x.group===group)
     return avg(active.map(x=>region(x)===key?x.delta:0))
    }))
    out[key]={count:filt.length,negative:filt.filter(x=>x.delta<0).length,net:mean}
   }
   map[[4,7,12][k]]=out
 }
 const ordered=subset.slice().sort((a,b)=>a.delta-b.delta)
 return {n:subset.length,thresholds:map,worst:ordered.slice(0,5),groups:Object.fromEntries(groups.map(g=>[g,ordered.find(x=>x.group===g)]))}
}
const [archive,folder]=process.argv.slice(2)
const digest=data=>createHash('sha256').update(data).digest('hex')
const read=path=>JSON.parse(readFileSync(path,'utf8'))
const old=['scene','universal'].map(x=>read('research/hcsn_byte_'+x+'_20261229/LOCK.json'))
const source=readFileSync('research/hcsn_byte_role_20261229/LOCK.json')
api.need(digest(source)==='eb6498e7d823c4848d66fb5d3520b5c4013581eeb60cd54cfaf50daad91e6cd6','selected lock')
const lock=JSON.parse(source.toString('utf8'))
const data=readFileSync(archive)
api.need(digest(data)===lock.sha256,'zip')
const selected=api.selectFresh(data,api.extractLocked(data,old,digest),lock,digest)
const records=Array.from({length:48},(_,i)=>read(join(folder,String(i).padStart(2,'0')+'.json')))
const detail=auditPanel(selected,records,api)
const summary=summarize(detail)
const pairs=positions(selected,detail)
const overlap={all:overlapSummary(pairs,summary.groups),weak:overlapSummary(pairs,summary.weak)}
console.log(JSON.stringify({detail,summary,overlap}))
