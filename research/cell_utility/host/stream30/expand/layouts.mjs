// Independent aggregate-only count. Does not open a trajectory.
function check(value) {
    if (!value) throw Error("layout discrepancy")
}

function choose(n,k) {
    if (k<0 || n<k) return 0n
    let result = 1n
    for (let i=1; i<=k; i++) result = result*BigInt(n-i+1)/BigInt(i)
    return result
}

function count(n,b,m,p) {
    const width = n-b+m, singles = b-m
    check(m===0 ? width===0 : width>=2*m)
    let state = new Map([["0,0,0",1n]])
    for (let j=0;j<m;j++) {
        const stage=new Map()
        for (const [key, ways] of state) {
            const [used,filled,hit]=key.split(",").map(Number)
            for (let d=2;d<=width-used-2*(m-j-1);d++) {
                for (let q=0;q<=Math.min(d,p-filled);q++) {
                    let updated=[used+d,filled+q,hit+Number(q>0)].join(",")
                    stage.set(updated,(stage.get(updated)??0n)+ways*choose(d,q))
                }
            }
        }
        state=stage
    }
    let output=Array(b+1).fill(0n)
    for (const [key, ways] of state) {
        const [used,filled,hit]=key.split(",").map(Number)
        let rest=p-filled
        if (used!==width || rest<0 || rest>singles) continue
        output[hit+rest]+=ways*choose(b,m)*choose(singles,rest)
    }
    const total=output.reduce((x,y)=>x+y,0n)
    check(total===choose(b,m)*(m?choose(n-b-1,m-1):1n)*choose(n,p))
    return output
}

function positiveBatches(widths,occupancy) {
    let cursor=0,h=0
    for (const w of widths) {
        h+=Number(occupancy.slice(cursor,cursor+w).some(Boolean))
        cursor+=w
    }
    check(cursor===occupancy.length)
    return h
}

function tiny() {
    let visited=0,cells=0
    for(let n=1;n<=8;n++) {
        let exhaustive=new Map()
        for(let breaks=0;breaks<(1<<(n-1));breaks++) {
            let widths=[1]
            for(let j=0;j<n-1;j++) {
                if ((breaks>>j)&1) widths.push(1)
                else widths[widths.length-1]++
            }
            for(let mask=0;mask<(1<<n);mask++) {
                const occupied=Array.from({length:n},(_,i)=>(mask>>i)&1)
                const b=widths.length, m=widths.filter(d=>d>1).length
                const p=occupied.filter(Boolean).length, k=[b,m,p].join(",")
                if (!exhaustive.has(k)) exhaustive.set(k,Array(b+1).fill(0n))
                exhaustive.get(k)[positiveBatches(widths,occupied)]++
                visited++
            }
        }
        for(const [key, bins] of exhaustive) {
            check(count(n,...key.split(",").map(Number)).every((v,i)=>v===bins[i]))
            cells++
        }
    }
    return {visited,cells}
}

function sampler(seed) {
    let z=seed>>>0
    function below(cap) {
        const limit=Math.floor(2**32/cap)*cap
        do z=(Math.imul(1664525,z)+1013904223)>>>0
        while(z>=limit)
        return Math.floor(z/(limit/cap))
    }
    return (n,k)=>{
        const pool=Array.from({length:n},(_,i)=>i)
        for(let j=0;j<k;j++) {
            const index=j+below(n-j),old=pool[j]
            pool[j]=pool[index]
            pool[index]=old
        }
        return pool.slice(0,k).sort((a,b)=>a-b)
    }
}

function compare(raw,seed) {
    const {n,batches:b,parallel:m,n_empty:e}=raw
    const p=n-e, bins=count(n,b,m,p)
    const total=bins.reduce((a,v)=>a+v,0n)
    let examples=Array(b+1).fill(0)
    const pick=sampler(seed), draws=10000
    for(let trial=0;trial<draws;trial++) {
        const indices=pick(b,m), cuts=pick(n-b-1,m-1).map(x=>x+1)
        const occupied=Array(n).fill(false)
        for(let i of pick(n,p)) occupied[i]=true
        let widths=Array(b).fill(1), last=0
        cuts.push(n-b)
        for(let j=0;j<m;j++) {
            widths[indices[j]]+=cuts[j]-last
            last=cuts[j]
        }
        check(widths.filter(x=>x>1).length===m)
        const hits=positiveBatches(widths,occupied)
        check(bins[hits]>0n)
        examples[hits]++
    }
    const lower=bins.findIndex(x=>x>0n), upper=bins.findLastIndex(x=>x>0n)
    const expected=Number(bins.reduce((s,v,i)=>s+v*BigInt(i),0n))/Number(total)
    const mean=examples.reduce((s,v,i)=>s+v*i,0)/draws
    return {n,b,m,p,lower,upper,total:String(total),seed,draws,
            expected:+expected.toFixed(6),mean,
            layouts:bins.slice(lower,upper+1).map(String),sample:examples.slice(lower,upper+1)}
}

export function verify(doc) {
    return {tiny:tiny(),first:compare(doc.first17.bounds,9408),
            repeat:compare(doc.repeat17.bounds,74056)}
}

if (typeof process!=="undefined" && process.argv[1]?.endsWith("layouts.mjs")) {
    const {readFileSync} = await import("node:fs")
    const data = JSON.parse(readFileSync(new URL("../reuse/counts.json",import.meta.url),"utf8"))
    console.log(JSON.stringify(verify(data),null,2))
}
