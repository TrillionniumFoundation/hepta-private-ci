import {createHash} from "node:crypto"
import {readFileSync} from "node:fs"

function evaluate() {
    const S = 8192
    const result = Array.from({length:4},()=>[0,0,0])
    const slices = []
    for (let y=0; y<=6*S; ++y) {
        const z = Math.max(0,Math.min(2*S,y-2*S))
        const k = Math.floor(S*(S+5*Math.min(S,z))/(2*S+5*z))
        const x = y-3*S
        const up = S-5*Math.max(x-S,0)
        const stop = -5*S*Math.max(x,0)
        const down = -S-5*Math.max(x+S,0)
        let left = 0
        let right = 0
        for (let p=0; p<=S; ++p) {
            const a = (S-p)*up + p*down > stop
            const b = p*up + (S-p)*down > stop
            if (a !== (S-p>k) || b !== (p>k) || (a && b)) throw Error("boundary")
            if (a) ++left
            if (b) ++right
        }
        if (left!==right || left!==S-k) throw Error("symmetry")
        for (let mask=0; mask<4; ++mask) {
            const l = (mask&1)?left:0
            const r = (mask&2)?right:0
            result[mask][0] += S+1-l-r
            result[mask][1] += l
            result[mask][2] += r
        }
        if ((y+1)%2048===0 || y===6*S) slices.push([y,result.map(r=>r.slice())])
    }
    return {scale:S,probability_offset_pairs:(S+1)*(6*S+1),mask_decisions:4*(S+1)*(6*S+1),
            by_mask:result,cumulative:slices,backend:"JavaScript integer arithmetic on point scores and thresholds"}
}

const read = name=>readFileSync(new URL(name,import.meta.url),"utf8")
const recorded = JSON.parse(read("terminal_observed.json"))
const hash = s=>createHash("sha256").update(s).digest("hex")
const wire = s=>s.replace(/^hia-asm.v1 hepta.hia.program.v8 .+/,
    "hia-asm.v1 hepta.hia.program.v8 selfhost_elf").replace(/\n+/g,"\n")
if (hash(wire(read("terminal.hepta")))!==JSON.parse(read("terminal1.json")).hia.compiler_wire_sha256) {
    throw Error("base compiler input")
}
const restored = read("terminal_fast.hepta")
if (hash(restored)!==recorded.hia_source_sha256 || hash(wire(restored))!==recorded.compiler_wire_sha256) {
    throw Error("optimized compiler input")
}
const out = evaluate()
if (out.mask_decisions!==recorded.native_grid.total ||
    JSON.stringify(out.by_mask)!==JSON.stringify(recorded.native_grid.by_mask)) {
    throw Error("different aggregates")
}
console.log(JSON.stringify(out,null,2))
