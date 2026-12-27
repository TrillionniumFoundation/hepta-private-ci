import {createHash} from "node:crypto"
import {readFileSync} from "node:fs"
import {inspectSource,interleavings,regress} from "./terminal_credit.mjs"
const ref=JSON.parse(readFileSync(new URL("terminal_credit.json",import.meta.url),"utf8"))
const files={}
for(const [file,hash] of Object.entries(ref.hashes)){
  const path=new URL("../../codex-rs/hepta-agentd/src/"+file,import.meta.url)
  const bytes=readFileSync(path)
  if(createHash("sha256").update(bytes).digest("hex")!==hash)throw Error(file)
  files[file]=bytes.toString("utf8")
}
if(JSON.stringify(inspectSource(files))!==JSON.stringify(ref.tests)||
   JSON.stringify(interleavings())!==JSON.stringify(ref.schedules)||
   regress(files)!==ref.rejected)throw Error("different terminal credit evidence")
console.log("credit dispatch source and finite queue model verified")
