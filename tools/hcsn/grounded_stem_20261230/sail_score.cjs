'use strict'
// Independent replay of action strings. No parser, inferred map weights or HIA input required.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
const family=['ground','no_map','lexical','legal','named','station','stop','legal_no_map','legal_lexical']
const key=p=>p.slice(0,2).join(',')
const equal=(x,y)=>x.every((v,i)=>v===y[i])
function step(cells,p,t){
  if(t==='F'){
    const edge=cells[key(p)].edges[p[2]]
    return edge?[...edge.next,p[2]]:null
  }
  a(t==='L'||t==='R')
  return [p[0],p[1],(p[2]+(t==='L'?3:1))%4]
}
function lev(left,right){
  let prev=Array.from({length:right.length+1},(_,i)=>i)
  for(let i=1;i<=left.length;i++){
    const next=[i]
    for(let j=1;j<=right.length;j++)next.push(Math.min(prev[j]+1,next[j-1]+1,
          prev[j-1]+Number(left[i-1]!==right[j-1])))
    prev=next
  }
  return prev.at(-1)
}
function total(){return {n:0,nonempty:0,exact:0,exactByLine:0,position:0,pose:0,validRoute:0,
  prefix:0,errors:0,maxLength:0,emitted:0,target:0,lines:0,exactLines:0,nonemptyLines:0,
  nonemptyExact:0,exactMoving:0,correctEmpty:0,early:0}}
function tally(m,cells,r,labels,outputs){
  const got=outputs.join(''),gold=labels.map(x=>x.action).join('')
  const last=labels.at(-1).poses.at(-1)
  let p=r.start,i=0
  while(i<Math.min(got.length,gold.length)&&got[i]===gold[i])i++
  for(const op of got){
    p=step(cells,p,op)
    if(!p)break
  }
  m.n++
  m.nonempty+=Number(Boolean(got.length))
  m.exact+=Number(got===gold)
  m.nonemptyExact+=Number(got===gold&&gold.length>0)
  m.exactByLine+=Number(outputs.every((v,j)=>v===labels[j].action))
  m.position+=Number(p!==null&&key(p)===key(last))
  m.pose+=Number(p!==null&&equal(last,p))
  m.validRoute+=Number(p!==null)
  m.prefix+=i
  m.errors+=lev(got,gold)
  m.maxLength+=Math.max(got.length,gold.length)
  m.emitted+=got.length
  m.target+=gold.length
  m.early+=Number(!got.length&&gold.length>0)
  for(const [j,v] of outputs.entries()){
    const g=labels[j].action
    m.lines++
    m.exactLines+=Number(v===g)
    m.nonemptyLines+=Number(g.length>0)
    m.exactMoving+=Number(g.length>0&&v===g)
    m.correctEmpty+=Number(!g.length&&v===g)
  }
}
function score(blind,ref,pred){
  const digest=sha(JSON.stringify(blind)),{cells,routes}=blind
  a.equal(digest,ref.input)
  a.equal(digest,pred.input)
  a.equal(ref.labels.length,routes.length)
  a.deepEqual(Object.keys(pred.methods).sort(),family.slice().sort())
  const audit={gaps:0,stepMismatch:0,discontinuousRoutes:0,
        emptyActions:0,maxLines:0,maxSteps:0,all:total()}
  const methods={},replay=[]
  let directSymbols=0
  for(const k of family){
    a.equal(pred.methods[k].length,routes.length)
    methods[k]={all:total(),multi:total(),long:total(),consistent:total(),counts:Array(8).fill(0)}
  }
  const seen=new Set(),inputClass=new Map()
  const paired={}
  for(const id of ['legal/ground','legal/no_map','legal/lexical','named/legal','legal/station','legal/legal_no_map','legal/legal_lexical']){
    paired[id]={changed:0,wins:0,losses:0,closer:0,farther:0}
  }
  for(const [i,r] of routes.entries()){
    const labels=ref.labels[i]
    a.equal(labels.length,r.text.length)
    let last=r.start,coherent=true
    for(const {poses,action} of labels){
      a.equal(poses.length,action.length+1)
      if(!equal(poses[0],last)){audit.gaps++;coherent=false}
      for(const [j,t] of action.split('').entries()){
        const next=step(cells,poses[j],t)
        if(!next||!equal(next,poses[j+1])){audit.stepMismatch++;coherent=false}
      }
      last=poses.at(-1)
    }
    const words=labels.map(x=>x.action),goal=words.join('')
    if(!coherent)audit.discontinuousRoutes++
    if(goal.length===0)audit.emptyActions++
    audit.maxLines=Math.max(audit.maxLines,labels.length)
    audit.maxSteps=Math.max(audit.maxSteps,goal.length)
    tally(audit.all,cells,r,labels,words)
    const seenKey=JSON.stringify(r)
    seen.add(seenKey)
    if(!inputClass.has(seenKey))inputClass.set(seenKey,new Map())
    const u=inputClass.get(seenKey)
    u.set(goal,(u.get(goal)||0)+1)
    const answer={}
    for(const k of family){
      const {commands,actions}=pred.methods[k][i],m=methods[k]
      a(actions.length===labels.length&&commands.length===labels.length)
      for(const [j,seq] of commands.entries()){
        a(seq.length&&seq.at(-1)===7)
        a(typeof actions[j]==='string'&&/^[FLR]*$/.test(actions[j]))
        for(const v of seq){a(Number.isInteger(v)&&v>=0&&v<=7);m.counts[v]++}
      }
      tally(m.all,cells,r,labels,actions)
      if(labels.length>=2)tally(m.multi,cells,r,labels,actions)
      if(goal.length>=8)tally(m.long,cells,r,labels,actions)
      if(coherent)tally(m.consistent,cells,r,labels,actions)
      answer[k]=actions.join('')
      if(k==='legal'){
        let p=r.start
        for(const t of answer[k])p=step(cells,p,t)
        a(p!==null)
        replay.push([actions,p])
        directSymbols+=commands.flat().length
      }
    }
    for(const [id,t] of Object.entries(paired)){
      const [k,b]=id.split('/').map(f=>answer[f])
      t.wins+=Number(k===goal&&b!==goal)
      t.losses+=Number(k!==goal&&b===goal)
      t.changed+=Number(k!==b)
      const diff=lev(k,goal)-lev(b,goal)
      t.closer+=Number(diff<0)
      t.farther+=Number(diff>0)
    }
    if(coherent&&answer.ground===goal)a.equal(answer.legal,goal)
  }
  audit.distinctInputs=seen.size
  audit.bestPerInput=[...inputClass.values()].reduce((s,u)=>s+Math.max(...u.values()),0)
  const m=methods.legal.all,b=methods.legal_no_map.all
  const trial=m.nonemptyExact>b.nonemptyExact&&m.errors<=b.errors&&m.validRoute===m.n
  return {pendingHIA:trial,source:ref.source,input:digest,prediction:sha(JSON.stringify(pred)+'\n'),
      audit,methods,paired,replay:sha(JSON.stringify(replay)),symbols:directSymbols}
}
module.exports={score}
if(require.main===module){
  const [blind,ref,pred,expected]=process.argv.slice(2)
  const data=fs.readFileSync(pred,'utf8')
  a.equal(sha(data),expected)
  const result=score(...[blind,ref].map(n=>JSON.parse(fs.readFileSync(n,'utf8'))),JSON.parse(data))
  a.equal(result.prediction,expected)
  console.log(JSON.stringify(result))
}
