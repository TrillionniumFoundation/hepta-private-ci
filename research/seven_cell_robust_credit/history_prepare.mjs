import {readFileSync,writeFileSync} from "node:fs"
import {deepStrictEqual} from "node:assert"
import {createHash} from "node:crypto"
import {training} from "./split_frontier.mjs"
import {decide} from "./history_decision.mjs"

const makeHash=()=>createHash("sha256")
const read=k=>readFileSync(new URL(k,import.meta.url))
const lock=JSON.parse(read("history_lock.json"))
for(const [k,digest] of Object.entries(lock.source))deepStrictEqual(makeHash().update(read(k)).digest("hex"),digest)
for(const row of lock.streams){
  const input=training(makeHash,row.seed),obs=[]
  const q=decide(input,row.seed,makeHash,(d,s,f,w)=>obs.push([Number(d),Number(s),f,w]))
  deepStrictEqual(q.lock,row)
  const payload=JSON.stringify(obs)+"\n"
  writeFileSync(new URL("pairs"+row.seed+".json",import.meta.url),payload,{flag:"wx"})
  console.log(JSON.stringify({seed:row.seed,count:obs.length,digest:makeHash().update(payload).digest("hex")}))
}
