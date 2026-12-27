import {createHash} from "node:crypto"
import {readFileSync} from "node:fs"
import {deepStrictEqual} from "node:assert"
import {fullReplay} from "./split_frontier.mjs"

const makeHash=()=>createHash("sha256")
function read(name,expected){
  const bytes=readFileSync(new URL(name,import.meta.url))
  if(expected&&makeHash().update(bytes).digest("hex")!==expected)throw Error(name)
  return JSON.parse(bytes)
}
const ref=read("splitrisk_cpu.json","21ab7ba33899884e582c642f57e6bad6317fd50a3e11f274ad512d69973c502a")
const supp=read("splitrisk_support.json","fc8d5b46b254ecf475927698fbeede8deb2a440ee839810071f410e611803f3f")
const {summary,examples}=fullReplay(makeHash,ref.result,supp)
deepStrictEqual(examples,read("split_frontier_paths.json"))
deepStrictEqual(summary,read("split_frontier.json"))
console.log(JSON.stringify({streams:summary.streams,minimum:summary.analysis.minimum,
  basic:summary.basic.exposed,screened:summary.screened.exposed,vertices:summary.guard.vertices}))
