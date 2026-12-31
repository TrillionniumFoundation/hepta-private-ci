'use strict'
const fs=require('node:fs'),a=require('node:assert/strict'),crypto=require('node:crypto')
const read=n=>fs.readFileSync(__dirname+'/'+n)
const json=n=>JSON.parse(read(n))
const sha=n=>crypto.createHash('sha256').update(read(n)).digest('hex')
const out=[]
for(const map of ['l','grid']){
  const prefix='sail_'+map+'_', seal=json(prefix+'seal.json')
  const scores=json(prefix+'results.json'), js=json(prefix+'results_replay.json')
  const ms=json(map==='l'?'sail_map_l.json':prefix+'results_map.json')
  const op=json('sail_physical_'+map+'.json'), topo=json('sail_physical_map_'+map+'.json')
  const node=json('sail_physical_node.json')[map]
  a.deepEqual(scores.source,seal.source)
  a.equal(node[0],0)
  a.deepEqual(JSON.parse(node[1]),js)
  a.equal(node[2],sha(prefix+'results.json'))
  a.equal(node[3],crypto.createHash('sha256').update(JSON.stringify(json('sail_controls.json').synthetic)+'\n').digest('hex'))
  for (const item of [op,topo]){
    a.equal(item.seal,sha(prefix+'seal.json'))
    a.equal(item.actual_operations,0)
    a.equal(item.base,'fffdccae9f39f74f4de9a141ee5f59add458846deb0aaa1262e039e0bde358bf')
    a.equal(item.protected,'5cb7a3a27278c475451900e74165a2423d44f776224f644e58ed58d8bf9b0901')
    a.equal(item.requests,2382)
    a(item.max_error>=0 && item.max_error<.25)
    for (const key of ['input','prediction']) a.equal(item.replay[key],seal[key])
  }
  for (const key of ['input','prediction']){
    a.equal(scores[key],seal[key])
    a.equal(js[key],seal[key])
    a.equal(ms[key],seal[key])
  }
  const A=scores.methods.legal.all,B=scores.methods.legal_no_map.all
  a(A.nonemptyExact>B.nonemptyExact && A.errors<=B.errors)
  a.equal(A.n,seal.source.routes)
  a.equal(A.validRoute,A.n)
  for(const key of ['routes','lines','actions','symbols','replay'])a.equal(op.replay[key],js[key])
  a.equal(js.routes,A.n)
  a.equal(js.actions,A.emitted)
  const log=op.replay.hia
  a.equal(log.program,js.hiaSubset.program)
  a.equal(log.denied,0)
  a.equal(log.good,js.hiaSubset.queries)
  a.equal(op.replay.weights,sha('sail_weights.json'))
  const t=topo.replay
  for(const key of ['dimensions','replay','transitionCount','transitionDigest','holeControls']) a.deepEqual(t[key],ms[key])
  a.equal(t.replay.legal.blocked,0)
  a.equal(t.replay.legal.steps,A.emitted)
  a.equal(t.log.program,ms.program)
  a.equal(t.log.good,t.transitionCount+t.replay.legal.steps+t.replay.ground.steps)
  a.equal(t.log.denied,t.holeControls)
  a.equal(t.log.bounds,t.holeControls)
  a.equal(topo.controls.digest,ms.controls.digest)
  a.equal(topo.controls.shared,ms.controls.total)
  a.notEqual(op.child,topo.child)
  out.push({map,correct:A.nonemptyExact,control:B.nonemptyExact,n:A.n,wrong:A.n-A.exact,op:log.good,mapGood:t.log.good,mapBad:t.holeControls})
}
a.equal(json('sail_physical_l.json').child,json('sail_physical_grid.json').child)
a.notEqual(json('sail_physical_map_l.json').child,json('sail_physical_map_grid.json').child)
console.log(JSON.stringify(out))
