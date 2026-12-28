function checkSelection(read,sha) {
    const rows=read('reg124_frozen').parts.flatMap(([f])=>read(f.slice(0,-5)));
    const past=read('reg125_selection').path;
    const b=read('reg125_b').labels,c=read('reg125_c').labels;
    const cold=read('reg125_cold');
    const votes=(w,m)=>2*w.reduce((s,a,j)=>s+((m>>j)&1)*a,0)>1048576?1:0;
    const names=['old_lr','archive_lr','batch_lr','archive_trees','old_vote','batch_vote','old_rank','batch_trees'];
    const masks=Array.from({length:8},(_,i)=>read('reg125_g'+(i+1)));
    const methods=Object.keys(past[0]);
    const routes=masks.map((z,g)=>{
        const data=z.bank.masks.match(/../g).map(x=>parseInt(x,16)).slice(136);
        const table={};
        for (const k of methods) {
            let bits;
            if (k.startsWith('full_')) {
                bits=BigInt("0x"+z.bank.supervised[k]).toString(2).slice(1);
            } else {
                bits=data.map((m,i)=>{
                    if (names.includes(k)) return (m>>names.indexOf(k))&1;
                    if (k==='uniform') return +(names.filter((_,j)=>m>>j&1).length>4);
                    if (k==='parent') return 0;
                    if (k==='qwen') {
                        const r=rows[1386+Math.floor(i/840)*1200+i%840];
                        return +(r[0]!==r[2]);
                    }
                    const [w,h]=(z.models[k]||z.models.carry).weights;
                    const inner=w.map(v=>votes(v,m));
                    if (z.models[k]) return votes(h,inner[0]+2*inner[1]+4*inner[2]);
                    return inner[['slow','medium','fast'].indexOf(k)];
                }).join('');
            }
            if (bits.length!==6720||sha(bits)!==z.actions[k]) throw Error('mask '+k);
            table[k]=bits;
        }
        return table;
    });
    const scores={};
    for (const k of [...methods,'direct','frozen']) {
        let p=0,by=[],versions=[],retained=[];
        function score(t,area,ver) {
            const d=area==='b'?0:320,labels=(d?c:b)[t];
            const key=k==='direct'?'carry':k;
            const actions=ver===0?routes[0].old_lr:routes[ver-1][key];
            const offset=840*t+d,mask=actions.slice(offset,offset+labels.length);
            const answer=Array.from(mask,(m,j)=>rows[1386+t*1200+d+j][+m*2]).join('');
            const n=Array.from(answer).filter((x,j)=>labels[j]===x).length;
            return {n,pin:sha([ver,[mask,answer]])};
        }
        for(let t=0;t<8;t++) {
            if (k==='direct') p=t+1;
            else if (k!=='frozen') {
                const old=score(t,'b',p).n,now=score(t,'b',t+1).n;
                const dest=now>old?t+1:p;
                if ([p,old,now,dest].join()!=past[t][k].slice(0,4).join()) throw Error('B '+k);
                p=dest;
            }
            const item=score(t,'c',p);
            if (cold.consumed[t][k]!==item.pin||cold.versions[t][k]!==p) throw Error('C '+k);
            by.push(item.n);versions.push(p);
        }
        for(let t=0;t<7;t++) retained.push(score(t,'c',p).n);
        scores[k]={by,versions,total:by.reduce((a,b)=>a+b),final_on_past:retained,retention:retained.reduce((a,b)=>a+b)};
    }
    return scores;
}

const fs = require('node:fs');
const crypto = require('node:crypto');
const read = k => JSON.parse(fs.readFileSync(k + '.json','utf8'));
const sha = x => crypto.createHash('sha256').update(JSON.stringify(x)+'\n').digest('hex');
const got = checkSelection(read,sha), record = read('reg125_score').scores;
if (Object.keys(record).length !== 23 || Object.keys(got).length !== 23) throw Error('size');
for (const [k,row] of Object.entries(got)) {
    for (const [name,value] of Object.entries(row)) {
        if (JSON.stringify(record[k][name]) !== JSON.stringify(value)) throw Error(k + ' ' + name);
    }
}
process.stdout.write(JSON.stringify(got)+'\n');
