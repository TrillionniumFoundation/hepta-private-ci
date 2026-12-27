// From this directory run node feedback_reproduce.mjs with Node.js 20+.
import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {deepStrictEqual,strictEqual} from "node:assert"
import {historyReview} from "./feedback_history.mjs"
const hashes=[
  "c6bbcef280774a8a7ee472fd8add4b3d3b5eba6990fae4d6ba760b8a0d8d205b",
  "c3f8e26c7aa2d7e3b6abb70af5cfe952f21510f10f158cdfe69ea533f041c536",
  "5c55339583211df5ba2ce6df8b47c717765b09797461bb68768c4b85e29e73c0",
  "77c430ea0e9e737b1f309f508eec9084475d6208d7c8cee84330cace1a36293a",
  "df7003258d495c6cc90fe14cf11240e8293987231e426467ef3771b455820d4a"
]
const read=name=>readFileSync(new URL(name,import.meta.url))
const sources=hashes.map((sha,i)=>{
  const body=read("season_score_"+i+".json")
  strictEqual(createHash("sha256").update(body).digest("hex"),sha)
  return JSON.parse(body.toString("utf8"))
})
const actual=historyReview(sources)
deepStrictEqual(actual,JSON.parse(read("feedback_obstructions.json").toString("utf8")))
console.log(actual.modes.map(m=>({mode:m.mode,panels:m.panels,
  cuts:m.proofs.length,properSubsetWitnesses:m.witnesses.length})))
