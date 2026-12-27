// From this directory run node feedback_channels_check.mjs with Node.js 20+.
import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {deepStrictEqual,strictEqual} from "node:assert"
import {validateLimits,signatures,findMinimalFlip,setupSignals,priceLimit} from "./feedback_channels.mjs"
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
const data=JSON.parse(read("feedback_channels.json").toString("utf8"))
deepStrictEqual(findMinimalFlip(sources),data.failure)
deepStrictEqual(signatures(sources),data.coverage)
console.log(validateLimits(sources,data.studies))
if(process.argv.includes("--search")){
  for(const [kind,batch] of Object.entries(data.studies)){
    for(const [word,trial] of Object.entries(batch)){
      const bits=kind==="communication"?Math.ceil(Math.log2(new Set(word).size)):0
      const {machine,...expected}=trial
      deepStrictEqual(priceLimit(setupSignals(sources,bits),sources,word,511,bits),expected)
    }
  }
}
