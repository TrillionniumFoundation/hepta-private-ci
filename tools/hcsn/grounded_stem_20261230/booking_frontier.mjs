import {readFileSync} from 'node:fs'
function frontier(sources) {
    function need(ok,label) { if(!ok) throw Error(label) }
    const [train,valid,test]=sources
    const stats={}; const kNames=['exact','wrong','unresolved','omitted']
    function frac(a,b) {
        need(Number.isSafeInteger(a)&&Number.isSafeInteger(b)&&b>0,'fraction')
        let l=Math.abs(a),r=b
        while(r) [l,r]=[r,l%r]
        return [a/l,b/l]
    }
    const cmp=(u,v)=>u[0]*v[1]-v[0]*u[1]
    // All ties count as admissible. Costs are nonnegative. No utility assigned to unresolved.
    function interval(arms,name) {
        let lo=[0,1],hi=null
        const x=arms[name]
        for(const y of Object.values(arms)) {
            const a=x[0]-y[0], b=x[1]-y[1] // a >= price * b
            if(!b && a<0) return null
            if(b>0) {
                const bound=frac(a,b)
                if(!hi || cmp(bound,hi)<0) hi=bound
            }
            if(b<0) {
                const bound=frac(-a,-b)
                if(cmp(bound,lo)>0) lo=bound
            }
        }
        return hi && cmp(hi,lo)<0 ? null : {lo,hi}
    }
    function table(map,name) {
        const c=map[name]
        need(c && !(c.extra||0),'unexpected extra')
        return ['ok','bad','unclear','miss'].map(k=>c[k]||0)
    }
    function entry(split,lang) {
        if(split==='train') {
            const t=train.by_language[lang].pairs
            need(!Object.keys(t).some(x=>x.includes('early')),'unexpected early')
            return ['first','strict'].map((_,j)=>kNames.map(k=>Object.keys(t)
                .reduce((sum,n)=>sum+(n.split('>')[j]===k?t[n]:0),0)))
        }
        const arms=(split==='test'?test:valid).pairs[lang].arms
        return [table(arms,'first'),table(arms,split==='test'?'previous':'primary')]
    }
    function summarize(first,strict) {
        const n=first.reduce((a,b)=>a+b,0)
        need(n===strict.reduce((a,b)=>a+b,0)&&first[2]===strict[2],'counts')
        const costs=first[0]-strict[0],saved=first[1]-strict[1]
        need(costs>0 && saved>=0 && strict[3]-first[3]===costs+saved,'suppression')
        const arms={first,strict,abstain:[0,0,0,n]}
        const prices=Object.fromEntries(Object.keys(arms).map(k=>[k,interval(arms,k)]))
        // Expected exact advantage of a mathematical mixture at equal expected wrong count.
        const contrast=frac(first[0]*strict[1]-strict[0]*first[1],first[1])
        need((contrast[0]>0)===(prices.strict===null),'geometric dual')
        return {first,strict,n,costs,saved,prices,contrast}
    }
    for(const split of ['train','valid','test']) {
        const en=entry(split,'en'),zh=entry(split,'zh')
        const both=en.map((v,j)=>v.map((n,i)=>n+zh[j][i]))
        stats[split]={en:summarize(...en),zh:summarize(...zh),pooled:summarize(...both)}
    }
    need(stats.train.pooled.n===4156 && stats.valid.pooled.n===463 && stats.test.pooled.n===821,'denominators')
    // Try every arm at all nonnegative crossings, midpoint of each open interval and a tail point.
    let probes=0
    for(const d of Object.values(stats)) for(const q of Object.values(d)) {
        const arms={first:q.first,strict:q.strict,abstain:[0,0]}
        const points=[[0,1]]
        for(const a of Object.values(arms)) for(const b of Object.values(arms))
            if(a[1]>b[1] && a[0]>=b[0]) points.push([a[0]-b[0],a[1]-b[1]])
        points.sort(cmp)
        const end=points.at(-1)
        const probe=points.concat([[end[0]+end[1],end[1]]])
        for(let j=1;j<points.length;j++) probe.push([points[j-1][0]+points[j][0],points[j-1][1]+points[j][1]])
        for(const u of probe) for(const [k,[x,y]] of Object.entries(arms)) {
            const r=q.prices[k]
            const accepted=!!(r && cmp(u,r.lo)>=0 && (!r.hi || cmp(u,r.hi)<=0))
            const wins=Object.values(arms).every(([a,b])=>x*u[1]-y*u[0]>=a*u[1]-b*u[0])
            need(accepted===wins,'crossing'); probes++
        }
    }
    return {stats,probes,unit:'one benchmark request',actions:0,upgrade:false}
}
const keys=["booking_train_pairs.json","booking_valid1_pair.json","booking_test1_pair.json"]
const sources=keys.map(k=>JSON.parse(readFileSync(new URL('./'+k,import.meta.url),'utf8')))
const result=frontier(sources)
console.log(JSON.stringify(result,null,2))
