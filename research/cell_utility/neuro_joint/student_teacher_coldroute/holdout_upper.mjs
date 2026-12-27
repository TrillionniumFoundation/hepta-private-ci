// Score-independent gross and cold paid ceilings from action counts alone.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {deepStrictEqual as equal} from 'node:assert'
const file = new URL('./holdout_actions.json', import.meta.url)
const raw = readFileSync(file)
const src = JSON.parse(raw)
const result={source:createHash('sha256').update(raw).digest('hex'), cases:{}}
for (const [name,x] of Object.entries(src.cases)) {
  const [rate,scale,units] = name==='mobile12'?[5,356,'bytes']:
        name==='service'?[37,95,'rows']:[0,1,'rows']
  const arms = {}
  for (let mask=1; mask<8; mask++) {
    const fee=x[mask].fees['strict/Z+past']
    const {alerts,loaded,persistent,reads,bindings,writes}=fee
    equal([persistent,bindings,writes],[0,0,0])
    const amount=units==='rows'?reads:loaded+persistent
    const gross=4*alerts
    const ticks=scale*gross-rate*amount
    const optimistic_reuses=gross===0?null:Math.floor(amount*rate/(scale*gross))+1
    arms[mask]={alerts,amount,gross,ticks,optimistic_reuses}
  }
  const best=Math.max(...Object.values(arms).map(r=>r.ticks))
  result.cases[name]={rate,scale,units,arms,best,excludes_positive:best<=0}
}
equal(result.cases.mms,result.cases.mms12)
process.stdout.write(JSON.stringify(result)+'\n')
