import {readFileSync} from "node:fs"
import {execFileSync} from "node:child_process"
import {createHash} from "node:crypto"
import {creditModel,rejectChanges,sourceCheck} from "./credit_model.mjs"
const data=JSON.parse(readFileSync(new URL("credit_model.json",import.meta.url),"utf8"))
const root="codex-rs/hepta-learning-ledger/src/"
const sha=s=>createHash("sha256").update(s,"utf8").digest("hex")
function read(pins,op){
  const out={}
  for(const [name,digest] of Object.entries(pins)){
    const s=op(root+name)
    if(sha(s)!==digest)throw Error(name)
    out[name]=s
  }
  return out
}
const base=read(data.before,p=>execFileSync("git",["show",data.original+":"+p],{encoding:"utf8"}))
const files=read(data.after,p=>readFileSync(new URL("../../"+p,import.meta.url),"utf8"))
const actual={shape:sourceCheck(base,files),rejected:rejectChanges(base,files),model:creditModel()}
for(const k of Object.keys(actual)){
  if(JSON.stringify(data[k])!==JSON.stringify(actual[k]))throw Error(k)
}
console.log("historical credit source and finite model verified")
