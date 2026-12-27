import {readFileSync} from "node:fs"
import {deepStrictEqual} from "node:assert"
import {createHash} from "node:crypto"
import {training,future} from "./split_frontier.mjs"
import {decide,methods} from "./history_decision.mjs"
import {diagnose,validate,stratified} from "./weight_groups.mjs"

const makeHash=()=>createHash("sha256")
const read=k=>readFileSync(new URL(k,import.meta.url))
const lock=JSON.parse(read("history_lock.json"))
for(const [k,digest] of Object.entries(lock.source))deepStrictEqual(makeHash().update(read(k)).digest("hex"),digest)
deepStrictEqual(methods,lock.arms)
const baseline=JSON.parse(read("history_results.json"))
const results={tests:validate(),cohorts:[]}
for(const [index,row] of lock.streams.entries()){
  const inputs=training(makeHash,row.seed)
  const frozen=decide(inputs,row.seed,makeHash)
  deepStrictEqual(frozen.lock,row)
  const panel={...inputs,...future(makeHash,row.seed)}
  const ref=baseline[index]
  deepStrictEqual([panel.train,panel.assessment,row.seed],[ref.train,ref.assessment,ref.seed])
  const cohort=diagnose(panel,frozen)
  for(const [j,entry] of cohort.real.entries()){
    const v=cohort.integer[entry.g-3].rows[entry.k],original=ref.contrasts[j]
    deepStrictEqual([entry.g,entry.k?"new":"old",v.selected,v.net],
      [original.generation,original.parent,original.changed,original.T])
  }
  cohort.classes=stratified(panel,frozen,cohort)
  results.cohorts.push(cohort)
}
deepStrictEqual(results,JSON.parse(read("weight_groups.json")))
const all=results.cohorts.flatMap(v=>v.real)
console.log(JSON.stringify({tests:results.tests,regions:all.reduce((a,x)=>a+x.regions,0),
  groups:results.cohorts.flatMap(c=>c.classes.map(d=>d.entries.map(e=>e.bestBeyondReset))),
  bestBeyondReset:all.map(v=>v.bestBeyondReset),observedBeyondReset:all.map(v=>v.observedBeyondReset)}))
