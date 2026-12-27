import {createHash} from "node:crypto"
import {readFileSync} from "node:fs"
import {deepStrictEqual} from "node:assert"
import {replay,controls} from "./split_frontier.mjs"
import {vetoSweep,direct,exploreHistory} from "./veto_sweep.mjs"

const read=k=>JSON.parse(readFileSync(new URL(k,import.meta.url)))
const makeHash=()=>createHash("sha256")
const ref=read("splitrisk_cpu.json").result
const data=replay(makeHash,ref),arms=controls(data,data.raw,ref,makeHash)
const base=read("split_frontier.json")
deepStrictEqual(base.arms,arms.stats)
const ans=vetoSweep(data,base)
const result={...ans,direct:direct(data,ans),history:exploreHistory(data,arms)}
deepStrictEqual(result,read("veto_sweep.json"))
console.log(JSON.stringify({regions:result.regions,rerouted:result.direct.rerouted,
  topC:result.topC,topSafe:result.topSafe,explored:result.history.length}))
