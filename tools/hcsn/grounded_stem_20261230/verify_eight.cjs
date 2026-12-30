"use strict";
// Check the fixed increment ending at 98dcc524, without executing any imported model.
function audit(read,hash) {
    const check=(v,what)=>{if(!v)throw new Error(what)};
    function scan(file) {
        const seen=new Set();
        const body=read(file);
        check(typeof body==="string" && body.endsWith("\n"),file);
        for(const raw of body.slice(0,-1).split("\n")){
            const m=/^([a-f0-9]{64})  ([A-Za-z0-9_][A-Za-z0-9_.-]*)$/.exec(raw);
            check(m && !seen.has(m[2]),"bad or repeated entry in "+file);
            seen.add(m[2]);
            const s=read(m[2]);
            check(typeof s==="string" && hash(s)===m[1],"bad bytes in "+m[2]);
        }
        return Array.from(seen);
    }
    const top=scan("eight.sha256");
    const manifests=top.filter(f=>f.endsWith(".sha256"));
    const refs=manifests.flatMap(scan), others=new Set(refs.filter(f=>!top.includes(f)));
    check(top.length===142 && manifests.length===17 && refs.length===123 &&
          new Set(refs).size===110 && others.size===13,"scope");
    const get=k=>JSON.parse(read(k+".json"));
    const p=get("receipt_physical"), c=get("compact_bound_results");
    check(p.shape[0]===1017 && p.shape[1]===971 && p.steps===6 &&
          p.act.count===129 && p.protected_raw_per_step===1017*(960+7) &&
          p.coordinates.length===140 && p.edited.unassigned_drift.count===11760,"optical");
    check(c.nnz.reduce((a,b)=>a+b,0)===p.coordinates.length &&
          c.cold.decoded===1017*11 && c.cold.all_lookup_certified &&
          c.warm.id===159 && c.warm.sparse.quarter && !c.warm.sparse.lookup &&
          c.padded.with_empirical_pico<250000000000,"conditional bound");
    const t=get("booking_train_pairs"),v=t.pooled;
    check(Object.values(v).reduce((a,b)=>a+b)===46297 &&
          v["exact>omitted"]===214 && v["wrong>omitted"]===9 &&
          214*v["wrong>wrong"]>9*v["exact>exact"],"training frontier");
    const pulse=Object.values(get("pulse_shift_counts").observations)
        .flatMap(x=>Object.entries(x.conditions)).filter(([k])=>k!=="plain");
    const passes=pulse.filter(([,a])=>a[2].join(",")==="10,0,2,0");
    check(pulse.length===15 && passes.length===8 && passes.every(([k])=>!k.includes("white")) &&
          pulse.reduce((s,[,a])=>s+a[1][3],0)===14 && pulse.every(([,a])=>a[2][3]===0),"audio");
    const lab=get("belief_precision_lab").diagonal;
    const sum=(k,f)=>lab.reduce((v,x)=>v+x.arms[k][f],0);
    check(lab.length===6 && lab.every(x=>x.arms.greedy.status==="uncertified" &&
            x.arms.ramp.n===513 && x.arms.fixed28.n===513) &&
          sum("fixed28","total")-sum("ramp","total")===302,"precision");
    return {listed:top.length,manifests:manifests.length,refs:refs.length,
        uniqueReferences:new Set(refs).size,earlierReferencedFiles:others.size,
        passedShiftConditions:passes.length,rampTrials:sum("ramp","probes")};
}
if (require.main===module) {
    const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
    console.log(JSON.stringify(audit(k=>fs.readFileSync(path.join(__dirname,k),"utf8"),
        s=>crypto.createHash("sha256").update(s,"utf8").digest("hex"))));
}
module.exports=audit;
