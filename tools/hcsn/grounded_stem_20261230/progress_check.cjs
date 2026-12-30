"use strict";
function check(L,raw,dogo,first,hash){
    const need=(x,msg)=>{if(!x)throw Error(msg)};
    const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
    const names=["reset","half","carry"];
    const out=Object.fromEntries(names.map(k=>[k,{gain:0,retained:0,commit:0,changes:0,nll:0,brier:0,ece:0,streak:0}]));
    let events=0,excluded=0,removed=0;
    const rows={};
    for(const k of Object.keys(dogo).sort()){
        const r=raw[k];
        need(r.dialogs===3584&&r.outcomes.length===3&&r.productionWrites===0,"scope");
        const start=dogo[k].train.state.position;
        let last=first.domains[k].by;
        const states=names.map(()=>start),run=names.map(()=>0);
        rows[k]=[];
        for(let phase=0;phase<3;phase++){
            const z=r.outcomes[phase];
            need(z.phase===phase+1&&z.from===2048+512*phase&&z.to===z.from+512,"window");
            const sum=a=>a.reduce((s,v)=>s+v[0],0);
            events+=sum(z.actual);excluded+=z.excluded;removed+=sum(z.actual)-sum(z.unique);
            const test=v=>[L.measure(L.table(v),z.actual),L.measure(L.table(v),z.unique)];
            const [baseline,allnew]=test(start);
            need(eq(baseline,z.original)&&eq(allnew,z.independent),"baseline");
            const decisions=[];
            for(let i=0;i<3;i++){
                const s=states[i],a=z.arms[names[i]],c=out[names[i]];
                const v=s.map((r,j)=>r.map((e,t)=>last[j][t]+(i===0?0:i===1?(e>>1):e)));
                const digits=L.vector(v);
                const old=L.vector(s);
                need(hash(JSON.stringify(digits))===a.physicalDigits&&
                    digits.filter((v,j)=>v!==old[j]).length===a.changed,"delta");
                const [prev,prevNew]=test(s),[next,nextNew]=test(v);
                need(eq(next,a.after)&&eq(nextNew,a.afterNew)&&eq(prev,a.before)&&eq(prevNew,a.beforeNew),"ledger");
                const quality=[[next,prev],[next,baseline],[nextNew,prevNew],[nextNew,allnew]].every(([x,y])=>
                    x.every((t,h)=>t.brier<y[h].brier&&t.nll<y[h].nll&&t.ece<=y[h].ece));
                const anchor=L.measure(L.table(start),start);
                const retain=L.measure(L.table(v),start).every((t,h)=>t.brier-anchor[h].brier<=.001);
                need(a.gate===quality&&a.retained===retain&&a.commit===(quality&&retain),"decision");
                c.gain+=+quality;c.retained+=+retain;c.commit+=+a.commit;c.changes+=a.changed;
                run[i]=a.commit?run[i]+1:0;c.streak=Math.max(c.streak,run[i]);
                for(let h=0;h<2;h++){
                    c.nll+=+(next[h].nll<prev[h].nll);c.brier+=+(next[h].brier<prev[h].brier);
                    c.ece+=+(next[h].ece<=prev[h].ece);
                }
                states[i]=v;
                decisions.push(a.commit?"pass":quality?"retention":retain?"quality":"both");
            }
            rows[k].push(decisions);
            last=z.actual;
        }
        need(r.qualifies===(run[1]===3),"overall");
    }
    return {events,excluded,removed,out,rows,eligible:out.half.commit===15};
}
if(typeof module!=="undefined")module.exports=check;
if(typeof require!=="undefined"&&require.main===module){
    const crypto=require("node:crypto"),hash=v=>crypto.createHash("sha256").update(v).digest("hex");
    const P=require("./lifetime_model.cjs")(),L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch);
    console.log(JSON.stringify(check(L,require("./progress_first.json"),require("./dogo_first.json"),
        require("./dogo_scores.json"),hash)));
}
