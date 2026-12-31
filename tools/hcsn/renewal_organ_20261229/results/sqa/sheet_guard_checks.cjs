'use strict'
const {train,trial,change}=require('./sheet_edit.cjs')
const {W}=require('./sheet_types.cjs'),{arithmetic,sha}=require('./sheet_drive.cjs')
const {index,replay}=require('./sheet_guard.cjs'),{variants}=require('./sheet_panel.cjs')
const J=JSON.stringify
const src=train(process.argv[2]),g6=variants().spec.linear[0]
const subset=src.rows.map((x,i)=>({i,u:sha(J(src.obs[i]))})).sort((a,b)=>a.u<b.u?-1:a.u>b.u?1:a.i-b.i).slice(0,144)
const rows=subset.map(({i})=>src.rows[i]),gold=subset.map(({i})=>src.gold[i])
let checks=[]
for(let w of [W,change(W,'anchor',1,4)]){
 const g={...g6,...arithmetic(w)},base=index(rows,g,gold)
 let n=0,calls=0,skip=0,history=0,changed=0
 for(let k of Object.keys(w))for(let i=0;i<12;i++)for(let d of [-4,4]){
   let op={k,i,d},v=trial(g,k,i,d)
   let x=replay(rows,v,gold,base,op,true),y=replay(rows,v,gold,base,op,true,true)
   if(x.raw!==y.raw||J(x.hit)!==J(y.hit))throw Error(J(op))
   n++;calls+=x.stats.calls;history+=x.stats.history;skip+=x.stats.skip;changed+=+(x.raw!==base.raw)
 }
 checks.push({n,changed,calls,history,skip})
}
console.log(J(checks))
