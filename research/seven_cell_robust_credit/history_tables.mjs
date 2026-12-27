// Materialize 25-action sums only. A/B and C/R are distinct files.
import {readFileSync,writeFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {deepStrictEqual} from "node:assert"
import {training,future} from "./split_frontier.mjs"
import {join} from "node:path"
const read=k=>readFileSync(new URL(k,import.meta.url))
const makeHash=()=>createHash("sha256")
const lock=JSON.parse(read("history_lock.json"))
const results=JSON.parse(read("history_results.json"))
const dir=process.argv[2]
deepStrictEqual(makeHash().update(read("split_frontier.mjs")).digest("hex"),lock.source["split_frontier.mjs"])
function emit(path,rows){
  const b=Buffer.alloc(rows.length*4096*25*4)
  let p=0
  for(const row of rows)for(const value of row){b.writeInt32LE(value,p);p+=4}
  deepStrictEqual(p,b.length)
  writeFileSync(join(dir,path),b,{flag:"wx"})
}
for(const [i,item] of lock.streams.entries()){
  const t=training(makeHash,item.seed)
  deepStrictEqual(t.train,item.train)
  emit(item.seed+".ab",[...t.a,...t.b])
  const f=future(makeHash,item.seed)
  deepStrictEqual(f.assessment,results[i].assessment)
  emit(item.seed+".cr",[...f.c,f.r])
}
