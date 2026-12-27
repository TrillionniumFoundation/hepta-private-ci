// Export only the observable A/B histories and the committed policy outputs.
import {createHash} from "node:crypto"
import {deepStrictEqual as equal} from "node:assert/strict"
import {readFileSync} from "node:fs"
import {training} from "./split_frontier.mjs"
import {paths,seeds} from "./range_history.mjs"

const make=()=>createHash("sha256")
const read=n=>readFileSync(new URL(n,import.meta.url))
const pinned=JSON.parse(read("range_lock.json"))
for(const [n,h] of Object.entries(pinned.source))equal(make().update(read(n+".mjs")).digest("hex"),h)
const raw=[]
for(const [row,seed] of seeds.entries()){
  const key=pinned.rows[row]
  equal(seed,key.seed)
  const x=training(make,seed)
  equal(x.train,key.train)
  const r=paths(x,make)
  equal(r.commit.sha256,key.sha256)
  for(const data of [x.a,x.b,x.raw])for(const m of data){
    const buf=Buffer.alloc(m.length*4)
    m.forEach((v,i)=>buf.writeInt32LE(v,i*4))
    raw.push(buf)
  }
  for(const v of [...r.paths[0],...r.swaps])raw.push(Buffer.from(v))
}
process.stdout.write(Buffer.concat(raw))
