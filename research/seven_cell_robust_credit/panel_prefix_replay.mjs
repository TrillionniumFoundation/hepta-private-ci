import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {batchChoice,minimax,prefixMeter,verifyGate} from "./panel_prefix.mjs"
import {reconcile} from "./panel_bound.mjs"

const read=n=>readFileSync(new URL(n,import.meta.url),"utf8")
const hash=s=>createHash("sha256").update(s,"utf8").digest("hex")
const d={}
for(const [key,digest] of Object.entries(JSON.parse(read("panel_bound_pins.json")))){
  const raw=read(key)
  if(hash(raw)!==digest)throw Error(key)
  d[key.slice(0,-5)]=JSON.parse(raw)
}
const paired=reconcile(d,hash),src=read("panelprefix_cells.hepta")
const y={bound:minimax(paired),gate:verifyGate(src),
  timing:[3,4].flatMap(n=>["single","double"].map(arm=>prefixMeter(d,paired,arm,n))),
  analysis:batchChoice(paired)}
const s=JSON.stringify(y,null,2)+"\n"
if(process.argv.includes("--print"))process.stdout.write(s)
else if(s!==read("panel_prefix.json"))throw Error("result changed")
else console.log("panel prefix checks passed")
