// Pure integer enumeration. Run with node proof.mjs. No replay or service imports.
function verify(condition) {
    if (!condition) throw Error("finite certificate mismatch")
}

function size(mask) {
    let n = 0
    for (;mask;mask &= mask-1) n++
    return n
}

function game(n,a,b,g) {
    const all = (1<<n)-1, A = n*b+g, B = Math.max(n*a-g,0)
    const regret = (early,demand) => {
        const cost = a*size(early & ~demand) + b*size(demand & ~early) + (early===all?0:g)
        return cost - Math.min(a*(n-size(demand)),b*size(demand)+g)
    }
    let deterministic = Infinity, optimal = [], mixed = -Infinity, dual = Infinity
    for (let early=0;early<=all;early++) {
        let peak = -Infinity
        for (let demand=0;demand<=all;demand++) {
            peak = Math.max(peak,regret(early,demand))
            if (!early) {
                const penalty = A*regret(all,demand)+B*regret(0,demand)
                mixed = Math.max(penalty,mixed)
            }
        }
        const k = size(early)
        const formula = Math.max((n-k)*b + (early===all?0:g), k*a - (early===all?g:0))
        verify(peak===formula)
        if (peak < deterministic) {
            deterministic = peak
            optimal = []
        }
        if (peak===deterministic && !optimal.includes(k)) optimal.push(k)
        const test = A*regret(early,0)+B*regret(early,all)
        verify(test>=A*B)
        dual = Math.min(dual,test)
    }
    verify(mixed===dual && dual===A*B && mixed<=deterministic*(A+B))
    return {n,a,b,g,deterministic,optimal,earlyWeight:A,totalWeight:A+B,mixedNumerator:mixed}
}

function bounded(n) {
    let branches=0, mainOverflow=0, mainCount=0, allEmpty=0, worst=0
    for(let pattern=0; pattern<4**n; pattern++) {
        const counts=Array.from({length:n},(_,i)=>[0,1,8,9][(pattern>>(2*i))&3])
        const positive=counts.filter(x=>x>0)
        const smallest=positive.length?Math.min(...positive):0
        const winner=smallest?1<<counts.indexOf(smallest):0
        for(let demand=0;demand<1<<n;demand++) {
            const expected = [], delivered = []
            let scans = n, fresh = n
            for(let i=0;i<n;i++) if(demand&(1<<i)) {
                const s = counts[i]
                const rows = Array.from({length:s},(_,t)=>32*i+t)
                expected.push(...rows)
                const kept = rows.length<=8 ? rows.map(x=>x) : null
                if (s>0) fresh++
                if (kept===null) {
                    scans++
                    delivered.push(...rows)
                } else delivered.push(...kept)
            }
            verify(expected.join(",")===delivered.join(","))
            verify(n<=scans && scans<=fresh && fresh<=2*n)
            if(demand===winner) {
                verify(scans===n+Number(smallest>8))
                mainCount++
                if(scans>n) mainOverflow++
                if(!smallest) allEmpty++
            }
            worst = Math.max(worst,scans-n)
            branches++
        }
    }
    verify(worst===n && mainCount===4**n && allEmpty===1 && mainOverflow===2**n-1)
    return {branches,mainCount,mainOverflow,worst}
}

export function check() {
    let cases=0, comparisons=0, strict=0, dominant=0
    for(let n=1;n<=6;n++) for(let a=1;a<=4;a++) for(let b=1;b<=4;b++) for(let g=0;g<=6;g++) {
        const r=game(n,a,b,g)
        cases++
        comparisons+=4**n
        if (r.mixedNumerator<r.totalWeight*r.deterministic) strict++
        if (r.deterministic===0) dominant++
    }
    return {cases,comparisons,strict,dominant,example:game(4,3,2,2),
            references:[1,2,3,4].map(bounded)}
}

if (typeof process!=="undefined" && process.argv[1]?.endsWith("proof.mjs"))
    console.log(JSON.stringify(check(),null,2))
