function conditioned(q, floor, ref) {
    const out = {};
    const rows=q.scores, retained=id=>rows[id].slice(0,7).reduce((s,v)=>s+v[1],0);
    for (const mode of ['B','free']) {
        let states=new Map([['0/0/0',1]]);
        const result={all:0,retained:0,both:0,above:0,best:-1,winners:0,byFinal:{}};
        for (let t=0;t<8;t++) {
            const memo=new Map();
            for (const [key,count] of states) {
                const [p,x,a]=key.split('/').map(Number);
                for (let k=(mode==='B'?0:-1);k<10;k++) {
                    let v=k<0?p:10*(t+1)+k;
                    if (mode==='B' && rows[v][t][0]<=rows[p][t][0]) v=p;
                    const adopted=a+Number(v!==p);
                    const s=x+rows[v][t][1];
                    if (t<7) {
                        const ky=[v,s,adopted].join('/');
                        memo.set(ky,(memo.get(ky)||0)+count);
                    } else {
                        result.all+=count;
                        if (retained(v)<Math.max(x,floor)) continue;
                        result.retained+=count;
                        if (adopted===0 || adopted===8) continue;
                        result.both+=count;
                        if (s>ref) result.above+=count;
                        if (s>result.best) { result.best=s;result.winners=0; }
                        if (s===result.best) result.winners+=count;
                        result.byFinal[v]=Math.max(result.byFinal[v]||0,s);
                    }
                }
            }
            states=memo;
        }
        if (result.all!==q.limits['10_'+mode].histories) throw Error('lost path');
        out[mode]=result;
    }
    return out;
}

const fs = require('node:fs');
const read = k => JSON.parse(fs.readFileSync(k+'.json','utf8'));
const a = read('reg125_score').scores;
const floor = Math.max(a.reset_both.retention, a.reset_rate.retention);
const ref = a.full_trees.total;
process.stdout.write(JSON.stringify(conditioned(read('reg128_ceiling'),floor,ref))+'\n');
