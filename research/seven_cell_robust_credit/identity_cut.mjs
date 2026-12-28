// Exact, label-independent retention check. Run with node identity_cut.mjs lineage_access.json.
import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"

function identity(data) {
    const need = flag => { if (!flag) throw new Error("identity certificate") }
    const paths = [[383,442,198],[363,408,35],[363,418,40]]
    const grid = []
    function tuples(row,sum) {
        if (row.length === 5) grid.push([...row,sum])
        else for (let x=0;x<=sum;x++) tuples([...row,x],sum-x)
    }
    tuples([],6)
    const index = new Map(grid.map((w,j)=>[String(w),j]))
    const reset = index.get("1,1,1,1,1,1")
    const parent = index.get("6,0,0,0,0,0")
    const left = grid.map(w=>index.get(String([...w.slice(1),w[0]])))
    need(grid.length === 462 && index.size === 462 && reset === 286 && parent === 461)
    const penalty = grid.map(v=>grid.map(w=>1048576*w.reduce((s,x,i)=>s+(v[i]-x)**2,0)))
    function determinant(m) {
        if (!m.length) return 1n
        return m[0].reduce((s,x,i)=>s+(i%2 ? -x : x)*determinant(
            m.slice(1).map(row=>row.filter((_,j)=>j!==i))),0n)
    }
    function gram(t) {
        const d = grid[0].map(()=>Array(6).fill(0))
        let k=6
        for (let i=0;i<6;i++) for (let j=i+1;j<6;j++) d[i][j]=d[j][i]=t[k++]
        const g = d.slice(0,5).map(r=>r.slice(0,5).map((x,j)=>BigInt(r[5]+d[j][5]-x)))
        const exact = determinant(g)
        need(exact>0n)
        return String(exact)
    }
    function loss(t) {
        need(t.length===21 && t.every(v=>Number.isSafeInteger(v) && v>=0 && v<=504*1048576))
        return grid.map(w=>{
            let l=0,k=6
            for (let i=0;i<6;i++) {
                l+=6*w[i]*t[i]
                for(let j=i+1;j<6;j++) l-=w[i]*w[j]*t[k++]
            }
            need(Number.isSafeInteger(l) && l>=0 && l<=504*37748736)
            return l
        })
    }
    const dataBySite = data.sites.map(s=>data.table[s].map(row=>{
        const t=loss(row.train),v=loss(row.valid),c=loss(row.future)
        function use(p) {
            let j=0
            for(let k=1;k<t.length;k++) if(t[k]+p[k]<t[j]+p[j]) j=k
            return v[j]<v[parent] ? j : parent
        }
        const w=penalty.map(use)
        const f=w.map(j=>c[j])
        const pure=c[use(grid.map(()=>0))]
        return {w,f,pure,det:gram(row.train)}
    }))
    need(dataBySite.length===3 && dataBySite.every(r=>r.length===4))
    const stations=dataBySite.map(rows=>{
        const all=new Map()
        let count=0
        for(let j=0;j<grid.length;j++) {
            if(rows[0].w[j]!==rows[0].w[reset]) continue
            count++
            const w=String(rows.map(r=>r.w[j]))
            const m=rows.slice(1).flatMap(r=>[r.f[reset]-r.f[j],r.pure-r.f[j]])
            need(!all.has(w)||String(m)===String(all.get(w)))
            all.set(w,m)
        }
        return {choices:[...all.values()],count,gram:rows.map(r=>r.det)}
    })
    function pair(a,b) {
        let worst=Infinity
        for (let j=0;j<a.length;j++) worst=Math.min(worst,a[j]+b[j])
        return worst
    }
    let total=0,eligible=0,upper=-Infinity,ties=0
    for(const a of stations[0].choices)
        for(const b of stations[1].choices)
            for(const c of stations[2].choices) {
                total++
                const m=Math.min(pair(a,b),pair(a,c),pair(b,c))
                if (m>0) eligible++
                if (m>upper) { upper=m; ties=0 }
                if (m===upper) ties++
            }
    let previous=[reset,reset,reset]
    const witness=[]
    for(let g=1;g<4;g++) {
        const centers=paths[g-1]
        const result=dataBySite.map((rows,i)=>{
            const old=previous[i],j=centers[i],r=rows[g]
            for(let h=0;h<g;h++) need(rows[h].w[old]===rows[h].w[j])
            const margin=[r.f[old],r.f[reset],r.pure,r.f[left[j]]].map(y=>y-r.f[j])
            return {weight:r.w[j],margin}
        })
        const margins=result[0].margin.map((_,k)=>{
            const v=result.map(x=>x.margin[k])
            return v[0]+v[1]+v[2]-Math.max(...v)
        })
        witness.push({centers,weights:result.map(x=>x.weight),margins})
        previous=centers
    }
    need(upper>0 && upper===Math.min(...witness.flatMap(x=>x.margins)))
    return {sites:data.sites,injective:stations.map(s=>s.gram),remaining:stations.map(s=>s.count),
            distinct:stations.map(s=>s.choices.length),total,eligible,upper,ties,witness}
}

const raw=readFileSync(process.argv[2])
if(createHash("sha256").update(raw).digest("hex")!=="23baea1fd2b951e0d40d218ce340fd459e0f2cdfb6f142effaa88d321bc3f3b1") {
    throw new Error("input changed")
}
process.stdout.write(JSON.stringify(identity(JSON.parse(raw.toString("utf8"))))+"\n")
