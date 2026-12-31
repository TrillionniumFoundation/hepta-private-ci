'use strict'
const {session}=require('./sheet_model.cjs'),{sha,weights,planes,arithmetic}=require('./sheet_drive.cjs')
const fs=require('node:fs'),path=require('node:path'),J=JSON.stringify
function read(p,h){
 let x=fs.readFileSync(p)
 if(sha(x)!==h)throw Error('TRAIN digest')
 return x.toString('utf8').trimEnd().split('\n').map(s=>JSON.parse(s))
}
let [train,dst]=process.argv.slice(2)
fs.mkdirSync(dst,{mode:0o700})
const obs=read(path.join(train,'input.jsonl'),'79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2')
const gold=read(path.join(train,'key.jsonl'),'ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28')
const model=planes()
fs.writeFileSync(path.join(dst,'initial_weights.json'),J(model.projection)+'\n')
function evalOne(kind){
 let t=[],s={sequences:0,all:0,questions:0,right:0,row:0,col:0,empty:0,first:0,after:0,regain:0,late:0,full:0}
 let bank=kind==='linear'?arithmetic():model.bank
 for(let i=0;i<obs.length;i++){
  const [b,qs]=obs[i],v=session(b,kind,bank)
  let y=qs.map(q=>v.turn(q));t.push(J(y))
  let complete=true,seen=false
  const ax=(x,k)=>J([...new Set(x.map(r=>r[k]))].sort((x,y)=>x-y))
  for(let j=0;j<qs.length;j++){
    let u=y[j],a=gold[i][j],hit=J(u)===J(a)
    s.questions++;s.right+=hit;s.row+=ax(u,0)===ax(a,0);s.col+=ax(u,1)===ax(a,1)
    s.empty+=!u.length;s.first+=j===0&&hit;s.after+=j>0&&hit
    if(!complete&&hit)seen=true
    if(!hit)complete=false
    if(j>1){s.late++;s.full+=hit}
  }
  s.regain+=seen;s.sequences++;s.all+=complete
 }
 let content=t.join('\n')+'\n'
 fs.writeFileSync(path.join(dst,kind+'.jsonl'),content)
 return {...s,output:sha(content)}
}
let summary={}
for(let k of ['initial','static','previous','linear']){
 summary[k]=evalOne(k);console.log(k,summary[k])
}
if(summary.initial.output!==summary.linear.output)throw Error('nonidentical')
fs.writeFileSync(path.join(dst,'baseline.json'),J(summary,null,1)+'\n')
