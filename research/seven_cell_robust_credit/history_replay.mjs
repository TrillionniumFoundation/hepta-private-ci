import {readFileSync} from "node:fs"
import {deepStrictEqual} from "node:assert"
import {createHash} from "node:crypto"
import {training,future} from "./split_frontier.mjs"
import {decide,methods} from "./history_decision.mjs"
import {measure} from "./history_measure.mjs"

const makeHash=()=>createHash("sha256")
const read=k=>readFileSync(new URL(k,import.meta.url))
const lock=JSON.parse(read("history_lock.json"))
for(const [k,digest] of Object.entries(lock.source))deepStrictEqual(makeHash().update(read(k)).digest("hex"),digest)
deepStrictEqual(methods,lock.arms)
const results=[]
for(const row of lock.streams){
  const inputs=training(makeHash,row.seed)
  const frozen=decide(inputs,row.seed,makeHash)
  deepStrictEqual(frozen.lock,row)
  const panel={...inputs,...future(makeHash,row.seed)}
  const result=measure(panel,frozen,makeHash)
  results.push(result)
}
const expected=JSON.parse(read("history_results.json"))
deepStrictEqual(results,expected)
for(const r of results)console.log(JSON.stringify({seed:r.seed,assessment:r.assessment,
  score:r.arms[0].C,declines:r.arms[0].declines,primary:r.arms[0].pass,transfer:r.transfer}))
