import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {execFileSync} from "node:child_process"
import {assemble,negative} from "./admission_merge.mjs"
const read=k=>JSON.parse(readFileSync(new URL(k,import.meta.url),"utf8"))
const meta=read("admission_inputs.json")
const hash=s=>createHash("sha256").update(s,"latin1").digest("hex")
const repo=execFileSync("git",["rev-parse","--show-toplevel"],{encoding:"utf8"}).trim()
function object(ref,k){
  return execFileSync("git",["show",ref+":"+k],{maxBuffer:2000000}).toString("latin1")
}
function frozen(ref,items){
  const found={}
  for(const [f,v] of Object.entries(items)){
    if(v===null){
      if(execFileSync("git",["-C",repo,"ls-tree",ref,"--",f]).length)throw Error("occupied "+f)
      found[f]=null
    }else found[f]=object(ref,f)
  }
  return found
}
const original=frozen(meta.base,meta.pristine),branch=frozen(meta.branch,meta.research)
const p=Object.fromEntries(Object.entries(meta.lookup).map(([k,path])=>
  [k,object(meta.review,"research/cell_system_review_20261227/validation/"+path)]))
const v=assemble(meta,original,branch,p,hash)
v.result.rejected=negative(meta,original,branch,p,hash)
if(JSON.stringify(v.result)!==JSON.stringify(read("admission_result.json")))throw Error("unexpected output")
const arg=process.argv[2]
if(arg==="--research")process.stdout.write(Buffer.from(v.research,"latin1"))
else if(arg==="--after-v4")process.stdout.write(Buffer.from(v.base,"latin1"))
else if(arg)throw Error("use --research or --after-v4")
else console.log("candidate reconstruction verified")
