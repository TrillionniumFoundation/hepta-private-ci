'use strict'
// Predict controls and action strings with no oracle fields. Give this process only the blind input.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const {project,encode}=require('./sail_project.cjs')
const policy=require('./sail_front.cjs'),W=require('./sail_weights.json').weights
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
function predict(blind){
  const {cells,routes}=blind
  a.deepEqual(Object.keys(blind).sort(),['cells','routes'])
  for(const x of routes){
    a.deepEqual(Object.keys(x).sort(),['start','text'])
    a(x.text.length>0&&x.text.every(t=>typeof t==='string'))
  }
  const methods={}
  for(const name of ['ground','no_map','lexical']){
    methods[name]=routes.map(({start,text})=>{
      const commands=policy.predict(cells,start,text,name)
      a.equal(commands.length,text.length)
      const actions=commands.map(code=>policy.direct(code))
      let pose=start
      for(const [j,code] of commands.entries()){
        const step=policy.execute(cells,pose,code,W)
        a.equal(step.actions,actions[j])
        pose=step.p
      }
      return {commands,actions}
    })
  }
  for(const name of ['legal','named','station','stop','legal_no_map','legal_lexical']){
    methods[name]=routes.map(({start,text},i)=>{
      const base=name.startsWith('legal_')?name.slice(6):'ground'
      const raw=methods[base][i]
      const goal=name==='named'||name==='station'?policy.goal(text):undefined
      const parts=name==='station'||name==='stop'?text.map(()=>''):raw.actions
      const actions=project(cells,start,parts,goal)
      const commands=actions.map((v,j)=>parts===raw.actions&&v===raw.actions[j]?raw.commands[j]:encode(v))
      a.deepEqual(commands.map(policy.direct),actions)
      return {commands,actions}
    })
  }
  return {input:sha(JSON.stringify(blind)),methods}
}
module.exports={predict}
if(require.main===module){
  const [src,out]=process.argv.slice(2)
  const raw=JSON.stringify(predict(JSON.parse(fs.readFileSync(src,'utf8'))))+'\n'
  fs.writeFileSync(out,raw,{flag:'wx',mode:0o600})
  console.log(sha(raw))
}
