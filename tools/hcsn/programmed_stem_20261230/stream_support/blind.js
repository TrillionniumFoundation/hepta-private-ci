'use strict'
// This arm receives a count of opportunities per panel and nothing about their true labels.
// Gates persist across files, no experts, no parent history, no incremental oracle.
const {Machine,Q}=require('./stages.js')
const {project,PAIR,top}=require('./project.js')
const m=require('../stream_allowance/cash.js')()
function blind(n){
 if(!Number.isInteger(n)||n<0)throw Error('count')
 const p=m.simplex(Array(6).fill(1/6)),target=project(p,PAIR).x
 const model=new Machine(),trace=[]
 let gain=0,changed=0,saturation=0,both=0,old=p
 for(let i=0;i<n;i++){
  const t=model.current()
  const u=model.promote(t,0,2,true)
  const x=model.read(0,p,2,true)
  if(x[0]!==x[1]||p[0]!==p[1]||p[0]>x[0]||top(p)!==top(x)||x[0]<old[0])throw Error('unsupported prior')
  gain+=Math.log(x[0]/p[0])
  changed+=+(u!==t)
  saturation+=+(x[0]===target[0])
  both+=+(x[0]>old[0])
  old=x
  if(i<21)trace.push([new DataView(model.image().buffer).getUint32(0,true),x[0]])
 }
 for(let i=0;i<changed;i++)model.undo(model.current())
 if(model.image().some(v=>v))throw Error('rollback')
 return {eligible:n,p,target,no_new_labels:true,stages:changed,strict_transitions:both,at_limit:saturation,
   conditional_gain:gain,immediate_rule_gain:n*Math.log(target[0]/p[0]),top_changes:0,trace}
}
module.exports=blind
if(require.main===module){
 const data=require('./PANELS.json')
 const z=Object.fromEntries(Object.entries(data).map(([key,v])=>[key,blind(v.coverage[2])]))
 console.log(JSON.stringify(z,(k,v)=>typeof v==='number'&&!Number.isInteger(v)?Number(v.toFixed(9)):v,1))
}