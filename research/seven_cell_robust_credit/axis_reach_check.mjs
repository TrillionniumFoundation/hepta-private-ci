import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {deepStrictEqual as equal} from "node:assert/strict"
import {training,future} from "./split_frontier.mjs"
import {choices} from "./axis_probe.mjs"
import {boundary,reach} from "./axis_reach.mjs"

const read=name=>readFileSync(new URL(name,import.meta.url))
const json=name=>JSON.parse(read(name))
const make=()=>createHash("sha256")
const lock=json("history_lock.json"),old=json("history_results.json")
equal(make().update(read("split_frontier.mjs")).digest("hex"),lock.source["split_frontier.mjs"])
const expected=json("axis_reach.json")
equal(boundary(),21)
for(const [k,v] of lock.streams.entries()){
  const observed=training(make,v.seed)
  equal(observed.train,v.train)
  const baseline=choices(observed,[10,10,0])
  const evals=future(make,v.seed)
  equal(evals.assessment,old[k].assessment)
  const items=reach({...observed,...evals},baseline)
  for(const item of items){
    const raw=Buffer.alloc(4*4096)
    item.masks.forEach((v,j)=>raw.writeUInt32LE(v,4*j))
    item.digest=make().update(raw).digest("hex")
    delete item.masks
  }
  equal(items,expected[k])
  console.log(v.seed,items.map(v=>v.sum).join(" "))
}
