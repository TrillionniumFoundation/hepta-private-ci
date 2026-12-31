'use strict'
// Independent spot audit of accepted choices, near misses and rejection witnesses.
// Direct select in a new session, with no reuse of old decisions.
const fs=require('node:fs'),P=require('node:path'),J=JSON.stringify
const {train,change,diff}=require('./sheet_edit.cjs')
const {variants}=require('./sheet_panel.cjs')
const {arithmetic,sha}=require('./sheet_drive.cjs')
const {select}=require('./sheet_types.cjs')
const {W}=require('./sheet_types.cjs')
const ok=(x,k)=>{if(!x)throw Error(k)}
function direct(rows,gold,bank){
 const hit=[],replies=[]
 for(let [i,{t,q}]of rows.entries()){
   let r=t.rows.map(()=>0),c=t.cols.map(()=>0),bits=0,tail=[]
   for(let [j,p]of q.entries()){
    let y=select(t,p,bank,r,c)
    if(J(y)===gold[i][j])bits|=1<<j
    r=r.map(x=>x>>1);c=c.map(x=>x>>1)
    for(let [u,v]of y){r[u]|=128;c[v]|=128}
    tail.push(y)
   }
   hit.push(bits);replies.push(J(tail))
 }
 return {hit,hash:sha(replies.join('\n')+'\n')}
}
function run(base,dst){
 const {rows,gold}=train(base),ctrl=variants().spec.linear[0]
 const get=(n,h)=>{
  let b=fs.readFileSync(P.join(dst,n+'.json'))
  if(h)ok(sha(b)===h,'digest')
  return JSON.parse(b)
 }
 let report=get('receipt'),state=change(W,'what',4,-4),log=[]
 const check=w=>direct(rows,gold,{...ctrl,...arithmetic(w)})
 const step=(v,o)=>change(v,o.k,o.i,o.d)
 for(let g of report.hist){
  const single=get('single'+g.gen,g.single),pairs=get('cross'+g.gen,g.pairs)
  const parent=check(state)
  ok(pairs.length===g.count,'count')
  let sampled=[]
  for(let code of [0,1,2]){
    let candidates=pairs.map((v,i)=>[i,v]).filter(([,v])=>v[2]===code)
    let nonempty=candidates.filter(([,v])=>!code&&v[3].some(z=>z[0]>0))
    for(let group of [candidates,nonempty]){
     group.sort((a,b)=>sha(J(a)).localeCompare(sha(J(b))))
     for(let [i]of group.slice(0,4))sampled.push(i)
    }
  }
  for(let [i,v]of pairs.entries())if(!v[2]&&v[4].every(Boolean))sampled.push(i)
  let all=[]
  for(let i of new Set(sampled)){
    let [a,b,code,data]=pairs[i],o=check(step(step(state,single[a]),single[b]))
    const z=diff(rows,parent.hit,o.hit)
    ok(!!code===z.some(x=>x.turn_loss>0),'loss')
    if(!code)ok(J(data)===J(z.map(x=>[x.turn_gain,x.all_gain,x.late_gain,x.positive])),'metrics')
    if(i===g.pick?.order)ok(o.hash===g.output,'winner')
    all.push([i,code,o.hash])
  }
  if(g.pick)state=step(step(state,single[g.pick.a]),single[g.pick.b])
  log.push({generation:g.gen,all})
 }
 console.log(J(log))
}
if(require.main===module)run(...process.argv.slice(2))
