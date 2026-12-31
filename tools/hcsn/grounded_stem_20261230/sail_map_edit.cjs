'use strict'
// All single undirected edge deletions on already-seen maps, using sealed predictions only.
// Never treat the previous predicted destination as independently correct.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const {execute,canon}=require('./redial_bank_hia_check.cjs')
const {program,chart,transitions}=require('./sail_map.cjs')
const {project}=require('./sail_project.cjs')
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
const key=p=>p[0]+','+p[1]
function run(blind,pred){
  a.equal(sha(JSON.stringify(blind)),pred.input)
  const raw=fs.readFileSync(__dirname+'/sail_map_v9.json','utf8')
  a.equal(raw,canon(program()))
  const fn=JSON.parse(raw).functions[0]
  const cells=blind.cells,M=chart(cells)
  const {T,sink,encode}=transitions(cells,M)
  const next=(weights,s,t)=>execute(fn,[s,t,M.w,M.h,...weights])
  const coord=p=>4*M.nodes.indexOf(key(p))+p[2]
  const goal=s=>'v'+(s>>2)
  const plans=pred.methods.legal.map(({actions},i)=>{
    let u=coord(blind.routes[i].start)
    const start=u,travel=new Set()
    for(const t of actions.join('')){
      if(t==='F')travel.add(u)
      u=T[u]['FLR'.indexOf(t)]
      a(u!==sink)
    }
    return {start,travel,end:u,actions}
  })
  function clear(words,node,d){
    const p=M.index[node],j=p>>3,amount=2**(4*(p%8)+d)
    a(Math.floor(words[j]/amount)%2===1)
    words[j]-=amount
    return ()=>{a(Math.floor(words[j]/amount)%2===0);words[j]+=amount}
  }
  const tally={edges:0,isolated:0,otherBridge:0,accepted:0,partialTraps:0,reverted:0,
    verifiedTransitions:0,changedTransitions:0,pathPairs:0,unchanged:0,blocked:0,
    endpointKept:0,orientationLost:0,collapsed:0,poseKept:0,addedTurns:0,peakAffected:0}
  for(const [i,k] of M.nodes.entries())for(let d=0;d<4;d++){
    const e=cells[k].edges[d]
    if(!e)continue
    const j=M.nodes.indexOf(key(e.next))
    if(i>=j)continue
    tally.edges++
    const z=(d+2)%4,s=4*i+d,b=4*j+z
    const edited=M.words.slice(),backA=clear(edited,i,d)
    a.equal(next(edited,encode(b),0),null)
    tally.partialTraps++
    const backB=clear(edited,j,z)
    const after=T.map(r=>r.slice())
    after[s][0]=after[b][0]=sink
    const reach=new Set([0])
    for(const u of reach)for(const q of after[u])reach.add(q)
    const isolated=[i,j].some(v=>cells[M.nodes[v]].edges.filter(Boolean).length===1)
    if(isolated)tally.isolated++
    else if(reach.size!==T.length)tally.otherBridge++
    else{
      tally.accepted++
      const lookup=new Map()
      for(let u=0;u<T.length;u++){
        const row=after[u].map((v,t)=>{
          const q=next(edited,encode(u),t)
          a.deepEqual(q,[encode(v)])
          tally.verifiedTransitions++
          tally.changedTransitions+=Number(v!==T[u][t])
          return q[0]
        })
        lookup.set(encode(u),row)
      }
      const replay=(state,tokens)=>{
        let q=encode(state)
        for(const t of tokens.join(''))q=lookup.get(q)['FLR'.indexOf(t)]
        return q
      }
      // Keep the prior predicted location only. This is a stress test, not an instruction label.
      const view=Object.fromEntries(M.nodes.map((n,v)=>[n,{id:'v'+v,edges:cells[n].edges.slice()}]))
      view[k].edges[d]=null
      view[M.nodes[j]].edges[z]=null
      let affected=0
      for(const [idx,{start,travel,end,actions}] of plans.entries()){
        tally.pathPairs++
        const crosses=travel.has(s)||travel.has(b)
        const outcome=replay(start,actions)
        a.equal(crosses,outcome===512)
        if(!crosses){
          a.equal(outcome,encode(end))
          tally.unchanged++
          continue
        }
        tally.blocked++
        affected++
        const revised=project(view,blind.routes[idx].start,actions,goal(end))
        const q=replay(start,revised)
        a(q!==512&&(q>>2)===(encode(end)>>2))
        tally.endpointKept++
        tally.orientationLost+=Number(q!==encode(end))
        // Upper bound, not necessarily minimal. Turns do not consume a map edge.
        const suffix=['','R','LL','L'][(4+(encode(end)%4)-(q%4))%4]
        a.equal(replay(start,revised.concat(suffix)),encode(end))
        tally.addedTurns+=suffix.length
        tally.poseKept++
        tally.collapsed+=Number(revised.join('')==='')
      }
      tally.peakAffected=Math.max(affected,tally.peakAffected)
    }
    backB();backA()
    a.deepEqual(edited,M.words)
    tally.reverted++
  }
  a.equal(tally.accepted+tally.isolated+tally.otherBridge,tally.edges)
  a.equal(tally.changedTransitions,tally.accepted*2)
  a.equal(tally.pathPairs,tally.accepted*plans.length)
  a.equal(tally.blocked+tally.unchanged,tally.pathPairs)
  return {input:pred.input,prediction:sha(JSON.stringify(pred)+'\n'),tally}
}
module.exports={run}
if(require.main===module){
  const [input,path,expected]=process.argv.slice(2)
  const raw=fs.readFileSync(path,'utf8')
  a.equal(sha(raw),expected)
  console.log(JSON.stringify(run(JSON.parse(fs.readFileSync(input,'utf8')),JSON.parse(raw))))
}
