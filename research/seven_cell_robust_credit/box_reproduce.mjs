import {readFileSync} from "node:fs"
import {execFileSync} from "node:child_process"
import {createHash} from "node:crypto"
import {gunzipSync} from "node:zlib"
import {deepStrictEqual,strictEqual} from "node:assert"
import {checkT8,verifyBox,boxMutations,replayBoxes} from "./box_review.mjs"

const parseTar=b=>{let h={},ascii=a=>{let s="";for(let i=0;i<a.length;i+=4096)s+=String.fromCharCode(...a.subarray(i,i+4096));return s}
for(let i=0;i<b.length-511;){let x=b.subarray(i,i+512),name=ascii(x.subarray(0,100)).split("\0")[0];if(!name)break
let sum=0;for(let n=0;n<512;n++)sum+=n>=148&&n<156?32:x[n]
if(sum!==parseInt(ascii(x.subarray(148,156)),8))throw Error("tar header")
let len=parseInt(ascii(x.subarray(124,136)),8)
if(!Number.isSafeInteger(len)||len<0||len+i+512>b.length)throw Error("size")
if([0,48].includes(x[156])){if(Object.hasOwn(h,name))throw Error("duplicate");h[name]=ascii(b.subarray(i+512,i+512+len))}
i+=512+Math.ceil(len/512)*512}
return h}
const source="45e73287911be25fc8e1f72aa9bbe87410b9f690"
const member="research/cell_system_review_20261227/t8/local/t8_primary_raw_results.tar.gz"
const raw=process.argv[2]?readFileSync(process.argv[2]):execFileSync("git",["show",source+":"+member])
const hash=s=>createHash("sha256").update(s,"latin1").digest("hex")
strictEqual(hash(raw),"374b297519cb46ce18eda6474d6b2b8708759132511eca3b01ef54b0936fd5f7")
const files=parseTar(gunzipSync(raw))
const records=checkT8(files,hash)
const training=JSON.parse(files["results/TRAINING_INPUTS.json"])
const guards=files["results/GUARD_CHECKS.jsonl"].trimEnd().split("\n").map(x=>JSON.parse(x))
const read=name=>readFileSync(new URL(name,import.meta.url),"utf8")
const hia=read("boxguard_cells.hepta")
const output={source,records,curves:replayBoxes(training,guards),hia:hash(hia),
  review:verifyBox(hia,training,guards),mutations:boxMutations(hia,training,guards)}
deepStrictEqual(output,JSON.parse(read("box_review.json")))
console.log(output.review.tests,output.review.matched,output.review.stops)
