import {readFileSync} from "node:fs"
import {join} from "node:path"
import {createHash} from "node:crypto"

function audit(manifest,read,hash) {
    const check = (ok,why) => { if (!ok) throw Error(why) }
    const list = Object.keys(manifest)
    let total = 0
    for (const file of list) {
        const raw = read(file)
        const {hex,bytes} = hash(raw,true)
        check(hex===manifest[file],"Git blob mismatch")
        total += bytes
    }
    const item = name => {
        const matches = list.filter(p=>p.endsWith("/"+name))
        check(matches.length===1,"not unique")
        return read(matches[0])
    }
    const parse = name=>JSON.parse(item(name))
    const equal = (a,b)=>JSON.stringify(a)===JSON.stringify(b)
    const r = parse("qualification_q1/RESULT.json")
    check(r.case_count===32 && r.cases.length===32 && r.cases.every(c=>c.passed===true),"cases")
    check(new Set(r.cases.map(c=>c.case)).size===32,"duplicate cases")
    for (const field of ["new_worlds","new_Actor_calls","new_native_calls","new_fits"]) {
        check(r[field]===0,"scope")
    }
    const resultHash = hash(item("qualification_q1/RESULT.json")).hex
    check(item("RESULTS.zh.md").includes(resultHash),"reported hash")
    const edited = r.cases.filter(c=>c.receipt)
    check(edited.length===2,"directions")
    const [a,b] = edited.map(c=>c.receipt)
    for (const c of edited) {
        const v = c.receipt
        const [n,d] = v.actual_squared_difference.split("/").map(BigInt)
        const [u,w] = v.registered_radius_squared.split("/").map(BigInt)
        check(n>0n && d>0n && u>0n && w>0n && n*w<=u*d,"radius")
        check(c.changed_words===147 && v.changed_words===147 && v.protected_words===4177 &&
            v.before_network.bytes===4324*8 && v.returned_network.bytes===4324*8 &&
            v.model_quality_evaluated===false && v.model_revision_published===false &&
            equal(v.candidate_checkpoint,c.candidate),"receipt")
    }
    check(equal(a.before_network,b.returned_network) && equal(a.returned_network,b.before_network)
        && a.actual_squared_difference===b.actual_squared_difference
        && a.protected_fields.sha256!==b.protected_fields.sha256 && a.profile_id!==b.profile_id &&
        a.before_checkpoint.sha256!==b.candidate_checkpoint.sha256 &&
        a.candidate_checkpoint.sha256!==b.before_checkpoint.sha256,"network vs container")
    const old = parse("PROTOCOL.json")
    const newer = parse("PROTOCOL_STORAGE_R2.json")
    const fail = parse("PRELAUNCH_FAILURE_R1.json")
    const changed = [...new Set([...Object.keys(old),...Object.keys(newer)])]
        .filter(k=>!equal(old[k],newer[k])).sort()
    check(equal(changed,["local_execution_identity","storage_execution_addendum"]),"protocol drift")
    check(fail.protocol_sha256===hash(item("PROTOCOL.json")).hex && fail.exit_code===1 &&
        fail.scientific_children_spawned===0 && fail.Actor_calls===0 && fail.graph_reconstructions===0
        && fail.fits===0 && !fail.run_root_exists && !fail.retry_performed,"prelaunch")
    const keys = old.world_records.map(x=>x.cohort+"-"+x.index).sort()
    const blocks = old.worker_blocks.flatMap(({cohort,start,stop})=>
        Array.from({length:stop-start},(_,i)=>cohort+"-"+(i+start))).sort()
    check(keys.length===48 && new Set(keys).size===48 && equal(blocks,keys),"world index coverage")
    const files = Object.keys(old.sources)
    const local = files.filter(p=>!p.startsWith("inherited/"))
    for (const p of local) {
        const d = hash(item(p))
        check(d.hex===old.sources[p].sha256 && d.bytes===old.sources[p].bytes,"source pin")
    }
    return {objects:list.length,bytes:total,registered:{cases:r.case_count,
        expectedRejections:r.cases.filter(s=>s.expected_rejection).length,hash:resultHash,
        editedPerDirection:147,protected:4177,equalOppositeNetworks:true,equalOppositeContainers:false},
        diagnostic:{oldWorlds:keys.length,blocks:old.worker_blocks.length,changedFields:changed,
        sameSourcePins:files.length,sourceBlobsChecked:local.length,firstLaunchExit:fail.exit_code,
        dispatched:fail.scientific_children_spawned},newModelRun:false}
}

function hash(s,git=false) {
    const data = Buffer.from(s)
    const h = createHash(git?"sha1":"sha256")
    if (git) h.update("blob "+data.length+"\0")
    return {hex:h.update(data).digest("hex"),bytes:data.length}
}

const root = process.argv[2]
const manifest = JSON.parse(readFileSync(new URL("main_files19.json",import.meta.url)))
console.log(JSON.stringify(audit(manifest,name=>readFileSync(join(root,name),"utf8"),hash),null,2))
