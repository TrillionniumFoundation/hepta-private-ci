function reverse(q) {
    const out = {};
    for (const n of [4,7,10]) for (const mode of ['B','free']) {
        const lookup = q.scores;
        const local = new Map();
        function step(t,p) {
            const key = t*100+p;
            if (t===8) {
                const keep = lookup[p].slice(0,7).reduce((s,v)=>s+v[1],0);
                return {total:0,count:1,ways:1,kept:keep,minimum:keep};
            }
            if (local.has(key)) return local.get(key);
            const all = [];
            for (let k=(mode==='B'?0:-1);k<n;k++) {
                let dest = k<0 ? p : (t+1)*10+k;
                if (mode==='B' && lookup[dest][t][0]<=lookup[p][t][0]) dest=p;
                const tail = step(t+1,dest);
                all.push({...tail,total:lookup[dest][t][1]+tail.total});
            }
            const score = Math.max(...all.map(v=>v.total));
            const best = all.filter(x=>x.total===score);
            const z = {total:score,count:all.reduce((a,x)=>a+x.count,0),ways:best.reduce((a,x)=>a+x.ways,0),
                kept:Math.max(...best.map(x=>x.kept)),minimum:Math.min(...best.map(x=>x.minimum))};
            local.set(key,z);
            return z;
        }
        const label = n+'_'+mode;
        const z = step(0,0);
        if (z.total!==q.limits[label].total || z.count!==q.limits[label].histories) throw Error(label);
        out[label]=z;
    }
    return out;
}

const fs = require('node:fs');
const q = JSON.parse(fs.readFileSync('reg128_ceiling.json','utf8'));
process.stdout.write(JSON.stringify(reverse(q))+'\n');
