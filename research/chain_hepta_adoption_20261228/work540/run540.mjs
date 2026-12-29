import {readFileSync} from "node:fs"
import {join} from "node:path"
import {createHash} from "node:crypto"
import {review,controls} from "./review540.mjs"

const root=join(process.argv[2],"research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/")
const pins=JSON.parse(readFileSync(new URL("./sources540.json",import.meta.url)))
const read=name=>{
    const b=readFileSync(join(root,name))
    const [id,length]=pins[name]
    const git=createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex")
    if (b.length!==length || id!==git) throw new Error("Git object "+name)
    return b.toString("utf8")
}
const out=review(read)
out.fixtureChecks=controls(read)
console.log(JSON.stringify(out,null,2))
