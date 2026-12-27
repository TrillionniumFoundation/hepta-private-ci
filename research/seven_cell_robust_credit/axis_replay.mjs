import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {deepStrictEqual} from "node:assert/strict"
import {training,future} from "./split_frontier.mjs"
import {report} from "./axis_probe.mjs"

const read=name=>readFileSync(new URL(name,import.meta.url))
const json=name=>JSON.parse(read(name))
const make=()=>createHash("sha256")
const lock=json("history_lock.json")
const expected=json("axis_grid.json")
const old=json("history_results.json")
deepStrictEqual(make().update(read("split_frontier.mjs")).digest("hex"),lock.source["split_frontier.mjs"])
deepStrictEqual(expected.length,2)
for(const [k,v] of lock.streams.entries()){
  const train=training(make,v.seed)
  deepStrictEqual(train.train,v.train)
  const evals=future(make,v.seed)
  deepStrictEqual(evals.assessment,old[k].assessment)
  const actual=report({...train,...evals},old[k])
  deepStrictEqual(actual,expected[k])
  console.log(v.seed,actual.length,Math.max(...actual.map(r=>r.all.sum)),
              Math.max(...actual.flatMap(r=>r.terms.map(t=>t.sum))))
}
