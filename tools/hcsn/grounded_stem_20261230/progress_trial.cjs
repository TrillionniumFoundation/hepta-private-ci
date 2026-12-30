"use strict";
function trial(P,L,parse,raw,hash,train,first) {
    const need=(v,m)=>{if(!v)throw Error(m)};
    const old=parse(raw,2048);
    need(hash(old.used)===train.prefix,"prefix");
    const data=parse(raw,3584);
    const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
    const seen=new Set(data.groups.slice(0,2048).map(g=>JSON.stringify(g)));
    const a=L.verify(train.train.state.position);
    const b=L.verify(first.by);
    const aggregate=(lo,hi)=>L.build(data.groups.slice(lo,hi).map(P.project));
    need(eq(a,aggregate(0,1024))&&eq(b,aggregate(1024,2048)),"warm statistics");
    const baseline=L.table(a);
    let last=b,bank={reset:a,half:a,carry:a};
    const outcomes=[];
    for(let phase=0;phase<3;phase++){
        const lo=2048+512*phase;
        const fixed=L.measure(baseline,a);
        const frozen=JSON.stringify(bank);
        const candidates={};
        for(const [i,k] of ["reset","half","carry"].entries()){
            const p=bank[k],z=L.edit(p,last,i);
            candidates[k]={changed:z.changed,next:z.w,query:L.table(z.w),parent:L.table(p)};
        }
        need(JSON.stringify(bank)===frozen,"parent mutation");
        const window=data.groups.slice(lo,lo+512);
        const fresh=window.filter(g=>{
            const k=JSON.stringify(g);
            if(seen.has(k))return false;
            seen.add(k);return true;
        });
        const actual=L.build(window.map(P.project)),unique=L.build(fresh.map(P.project));
        const original=L.measure(baseline,actual),independent=L.measure(baseline,unique);
        const arms={};
        for(const [k,z] of Object.entries(candidates)){
            const before=L.measure(z.parent,actual),after=L.measure(z.query,actual),
                afterNew=L.measure(z.query,unique),beforeNew=L.measure(z.parent,unique);
            const better=(v,w)=>v.every((x,h)=>x.nll<w[h].nll&&x.brier<w[h].brier&&x.ece<=w[h].ece);
            const gate=better(after,before)&&better(after,original)&&better(afterNew,beforeNew)&&better(afterNew,independent);
            const protectedScore=L.measure(z.query,a);
            const retained=protectedScore.every((x,h)=>x.brier-fixed[h].brier<=.001);
            arms[k]={changed:z.changed,after,before,afterNew,beforeNew,gate,protectedScore,retained,
                commit:gate&&retained,physicalDigits:hash(JSON.stringify(L.vector(z.next)))};
            bank[k]=z.next; // Isolated research descendants, irrespective of eligibility.
        }
        last=actual;
        outcomes.push({phase:phase+1,from:lo,to:lo+512,excluded:window.length-fresh.length,
            actual,unique,original,independent,fixed,arms});
    }
    const qualifies=outcomes.every(x=>x.arms.half.commit);
    return {used:hash(data.used),bytes:unescape(encodeURIComponent(data.used)).length,
        records:data.records,dialogs:data.groups.length,outcomes,qualifies,productionWrites:0};
}
if(typeof module!=="undefined")module.exports=trial;
if(typeof require!=="undefined"&&require.main===module) {
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const k=process.argv[3],read=fs.readFileSync(path.join(process.argv[2],k+".tsv"),"utf8");
    const P=require("./lifetime_model.cjs")();
    const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch);
    const hash=s=>crypto.createHash("sha256").update(s,"utf8").digest("hex");
    const parse=require("./dogo_eval.cjs").parse;
    const warm=k==="software"?require("./dogo_software.json"):require("./dogo_first.json")[k];
    const seen=k==="software"?{by:L.build(parse(read).groups.slice(1024).map(P.project))}:require("./dogo_scores.json").domains[k];
    console.log(JSON.stringify(trial(P,L,parse,read,hash,warm,seen)));
}
