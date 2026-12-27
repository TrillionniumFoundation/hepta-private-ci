// Standalone arithmetic and consistency checks for the archived timing panels.
function validate(read) {
    const demand = condition => {
        if (!condition) throw new Error("timing mismatch")
    }
    const same = (a, b) => {
        if (Array.isArray(a)) {
            demand(Array.isArray(b) && a.length === b.length)
            a.forEach((x, i) => same(x, b[i]))
        } else if (a && typeof a === "object") {
            demand(b && typeof b === "object" && !Array.isArray(b))
            same(Object.keys(a).sort(), Object.keys(b).sort())
            for (const [key, x] of Object.entries(a)) same(x, b[key])
        } else demand(a === b)
    }
    const digest = v => typeof v === "string" && /^[0-9a-f]{64}$/.test(v) && /[1-9a-f]/.test(v)
    const sum = values => values.reduce((a, b) => a + b, 0)
    const times = (v, n) => demand(v.length === n && v.every(t => Number.isSafeInteger(t) && t > 0))
    const caps = {"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}
    const expected = read("settle_timing_result.json")
    const history = read("settle_observed_local.json")
    const arms = ["serial", "resident", "grouped"]
    const roles = ["assignment","A","observe","rescore","confirm","C","recovery","other"]
    const phases = [2,12,20,20,2,2,2]
    const labels = ["clock_serial","clock_resident","clock_grouped","value_grouped","value_resident","value_serial"]
    const index = {default:["clock_grouped"],first:labels,reverse:[2,1,0,5,4,3].map(j => labels[j])}
    const ids = new Set()
    const limit = 4000000000
    const groups = {}
    const misses = Object.fromEntries(arms.map(k => [k, []]))
    for (const [key, order] of Object.entries(index)) {
        const rows = read("settle_time_" + key + ".json")
        same(rows.map(r => r.mode + "_" + r.variant), order)
        groups[key] = {}
        for (const [j, r] of rows.entries()) {
            const a = r.actor, b = r.judge
            const p = history.find(z => z.mode === r.mode)
            same(r.limits, caps)
            same([a.role,b.role,a.mode,b.mode], ["AC","B",r.mode,r.mode])
            same(a.receipts, read("settle_observed_ac_" + r.mode + ".json").receipts)
            same([r.counts, {...a.counts,...b.counts},a.binary,a.transcript],[p.counts,p.counts,p.binary,p.transcript])
            same([b.channel,b.manifest,b.stamps],[a.channel,a.manifest,a.stamps])
            same(a.observed,80)
            same(a.stamps.length,8)
            for (const id of a.stamps) {
                demand(digest(id) && !ids.has(id))
                ids.add(id)
            }
            demand([a.channel,a.manifest,a.source,b.source,a.fences].every(digest))
            times(a.elapsed_ns,8)
            times(a.exchange_ns,16)
            times(a.roundtrip_ns,80)
            times(b.service_ns,16)
            times([r.setup_ns,r.run_ns,r.review_ns],3)
            demand(r.after["memory.peak"]<=2147483648 && r.after["memory.swap.peak"]===0 &&
                   r.after["pids.peak"]<=256 && sum(a.elapsed_ns)<r.run_ns && r.wire_ns.length===8)
            const parts = Array(8).fill(0)
            for (const [i,t] of a.elapsed_ns.entries()) {
                const v = r.wire_ns[i]
                demand(v.length===60 && v.every(u=>Number.isSafeInteger(u) && u>=0))
                let h = 0
                for (const [k, width] of phases.entries()) {
                    const segment = sum(v.slice(h,h+width))
                    h += width
                    parts[k] += segment
                    if (k===2 || k===4) {
                        const f = 2*i+Number(k===4)
                        demand(b.service_ns[f]<=a.exchange_ns[f] && a.exchange_ns[f]<=segment)
                    }
                }
                demand(t>=sum(v))
                parts[7] += t-sum(v)
                if (key!=="default" && t>limit) {
                    const service = sum(b.service_ns.slice(2*i,2*i+2))
                    const both = sum(a.exchange_ns.slice(2*i,2*i+2))
                    misses[r.variant].push([key,r.mode,i,t,service,both,t-both])
                }
            }
            groups[key][order[j]] = {
                cpu_us:r.after.usage_usec-r.prior.usage_usec,elapsed:a.elapsed_ns,
                peak:r.after["memory.peak"],peak_ns:Math.max(...a.elapsed_ns),
                phase_ns:Object.fromEntries(roles.map((x,k)=>[x,parts[k]])),
                roundtrip_ns:sum(a.exchange_ns),run_ns:r.run_ns,service_ns:sum(b.service_ns),
                timely:a.elapsed_ns.filter(t=>t<=limit).length,total_receipts:sum(a.receipts),
                work_ns:sum(a.elapsed_ns)
            }
        }
    }
    same(groups,expected.windows)
    same(ids.size,104)
    same(expected.unique_panel_digests,104)
    const failures = {}
    for (const arm of arms) {
        const r = ["first","reverse"].flatMap(o=>["clock","value"].map(m=>groups[o][m+"_"+arm]))
        const v = r.flatMap(x=>x.elapsed).sort((a,b)=>a-b)
        const aggregate = item=>sum(r.map(item))
        const totals = ["cpu_us","roundtrip_ns","run_ns","service_ns","total_receipts","work_ns"]
        same(expected.fixed[arm], {
            complete:32,on_time:v.filter(t=>t<=limit).length,passed:v[31]<=limit,
            min_ns:v[0],median_ns:(v[15]+v[16])/2,max_ns:v[31],
            phase_ns:Object.fromEntries(roles.map(x=>[x,aggregate(row=>row.phase_ns[x])])),
            ...Object.fromEntries(totals.map(k=>[k,aggregate(row=>row[k])]))
        })
        failures[arm] = {misses:misses[arm],still_late:misses[arm].filter(v=>v[6]>limit).length}
    }
    same(failures,read("settle_timing_gap.json"))
    return {panels:ids.size, windows:13, checked_durations:ids.size*60}
}

function controls(read) {
    const edits = [
        r=>r.reverse(), r=>r.pop(), r=>r[0].limits["cpu.max"]="max", r=>r[1].after["memory.swap.peak"]++,
        r=>r[2].judge.service_ns[0]=1e11, r=>r[3].actor.receipts[4]++, r=>r[4].actor.exchange_ns[7]=1e10,
        r=>r[5].actor.transcript=r[5].actor.source, r=>r[5].counts.C[2]++, r=>r[5].wire_ns[2].pop(),
        r=>r[3].wire_ns[5][33]++, r=>r[1].judge.channel=r[1].judge.manifest,
        r=>r[0].actor.elapsed_ns[0]--, r=>r[3].actor.observed--, r=>r[2].actor.stamps[0]=r[0].actor.stamps[0],
        r=>r[4].actor.binary=r[4].actor.channel, r=>r[1].prior.usage_usec++, r=>r[2].after["pids.peak"]=257,
        r=>r[1].actor.roundtrip_ns.pop(), r=>r[3].run_ns=1
    ]
    const counts = validate(read)
    for (const fn of edits) {
        const rows = read("settle_time_reverse.json")
        fn(rows)
        try {
            validate(name => name === "settle_time_reverse.json" ? rows : read(name))
        } catch (e) {
            if (e.message === "timing mismatch") continue
            throw e
        }
        throw new Error("invalid case accepted")
    }
    return {...counts, rejected:edits.length}
}

const fs = require("node:fs")
const path = require("node:path")
const verified = controls(name => JSON.parse(fs.readFileSync(path.join(__dirname, name), "utf8")))
console.log(JSON.stringify(verified))
