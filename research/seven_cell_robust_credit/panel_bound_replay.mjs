import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {reconcile,evidenceEnvelope,diagnose,splitReview,wordReview} from "./panel_bound.mjs"
import {checkAdvice} from "./paneladvice.mjs"
const read=name=>readFileSync(new URL(name,import.meta.url),"utf8")
const hash=text=>createHash("sha256").update(text,"utf8").digest("hex")

export function run(){
  const records={},check=(v,msg)=>{if(!v)throw Error(msg)}
  for(const [file,pin] of Object.entries(JSON.parse(read("panel_bound_pins.json")))){
    const raw=read(file)
    check(hash(raw)===pin,file)
    records[file.slice(0,-5)]=JSON.parse(raw)
  }
  const paired=reconcile(records,hash)
  const advice=checkAdvice(read("paneladvice_cells.hepta"),records,hash)
  const items=paired.items
  check(items.filter(x=>x[2]>2).every(x=>x[7]>0),"old gain")
  const base=evidenceEnvelope(items)
  const split=splitReview(items,19)
  check(String(split.cost.slice(0,16))===String(base.byCharge)&&
        String(split.profiles)===String(base.profiles),"independent split")
  const jack=diagnose(items,base.profiles)
  check(jack.pass.length===base.jack,"deletion")
  const offers=paired.kept.filter(x=>x.train)
  const policies=[1,0].flatMap(x=>[true,false].map(mode=>wordReview(items,offers,mode,x)))
  const maxHit=Math.max(...items.filter(r=>r[2]>2).map(r=>r[8]))
  const minLoss=Math.min(...items.filter(r=>r[2]>2).map(r=>r[7]))
  const pairs=items.reduce((n,r)=>n+r[4],0)
  delete split.profiles
  return {paired,advice,base,split,jack,policies,original:{maxHit,minLoss,changedHours:pairs}}
}
const out=JSON.stringify(run(),null,2)+"\n"
if(process.argv.includes("--print"))process.stdout.write(out)
else if(out!==read("panel_bound_results.json"))throw Error("results changed")
else console.log("panel_bound_results.json verified")
