function review(r,seals){
 const ok=t=>{if(!t)throw Error('held consistency')}
 ok(!r.dry&&Object.keys(r.scores).sort().join(',')==='dev,pooled,test')
 const x=r.scores
 const keys=Object.keys(x.pooled.results)
 let checks=0,pairs=0
 for(let n of keys){
  for(const k of Object.keys(x.pooled.results[n].independent))for(const f of ['n','valid','joint','target','source','half','clear','collision','gold_conflict']){
   const a=['dev','test','pooled'].map(p=>x[p].results[n].independent[k]?.[f]??0)
   ok(a[0]+a[1]===a[2]);checks++
  }
  for(let f of ['worlds','actions','source_target','collision','all_steps','objects','object_hits','final_all']){
   const a=['dev','test','pooled'].map(p=>x[p].results[n].replay[f])
   ok(a[0]+a[1]===a[2]);checks++
  }
  if(n!=='edited')for(let k of ['joint','source','target','clear','half']){
   const c=['dev','test','pooled'].map(p=>{
    const d=x[p].comparisons['edited/'+n][k]
    const stats=x[p].results
    ok(d.both+d.won===stats.edited.independent.all[k]&&d.both+d.lost===stats[n].independent.all[k])
    ok(d.won-d.lost===d.delta&&d.positive+d.negative+d.equal===d.worlds)
    if(!d.negative||!d.positive)ok(d.sign_p===Math.min(1,2**(1-d.negative-d.positive)))
    return d
   })
   for(let f of ['won','lost','delta','both','positive','negative','equal'])ok(c[0][f]+c[1][f]===c[2][f])
   pairs++
  }
 }
 for(let part of ['dev','test']){
  const v=seals[part],m=x[part]
  ok(v.outputs.edited===v.outputs.linear)
  ok(v.independent*keys.length===v.checked_reversals&&v.chain_inputs===keys.length*m.results.edited.replay.actions)
  ok(m.results.edited.independent.all.joint>m.results.literal.independent.all.joint)
 }
 for(let n of ['MNIST','Random','Version2'])ok(x.pooled.results.edited.independent[n].joint>=x.pooled.results.literal.independent[n].joint)
 const gate=x.pooled.comparisons['edited/initial'].joint
 ok(gate.won>0&&gate.lost===0&&r.acceptance.passed)
 return {checks,pairs,edits:gate.won,losses:gate.lost}
}
const input=require('node:fs').readFileSync(__dirname+'/scores.json')
const h=require('node:crypto').createHash('sha256').update(input).digest('hex')
if(h!=='0e095e28f197003d65b6471be323c5a5546093ecba2b3fd81d4a4200e76fe59e')throw Error('identity')
console.log(review(JSON.parse(input.toString('utf8')),{dev:require('./dev/seal.json'),test:require('./test/seal.json')}))
