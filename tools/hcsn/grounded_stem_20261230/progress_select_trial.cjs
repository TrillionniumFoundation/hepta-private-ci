"use strict";
function evaluate(P,L,ops,groups,offset,mode){
    const check=(v,m)=>{if(!v)throw Error(m)};
    const counted=g=>L.build(g.map(P.project));
    const initial=counted(groups.slice(0,1024));
    const base=L.table(initial),original=L.measure(base,initial);
    const log=[];
    let state=initial;
    const seen=new Set(groups.slice(0,offset).map(g=>JSON.stringify(g)));
    for(let j=0;j<3;j++){
        const from=offset+512*j;
        const train=counted(groups.slice(from-512,from-256));
        const valid=counted(groups.slice(from-256,from));
        const old=JSON.stringify(state);
        const choice=ops.select(initial,state,train,valid,mode==="rollback"?"root":mode);
        check(old===JSON.stringify(state),"parent mutation");
        const q=L.table(choice.candidate),p=L.table(state);
        check(JSON.stringify(choice.scores)===JSON.stringify(L.measure(q,valid)),"masked forecast");
        const window=groups.slice(from,from+512);
        check(window.length===512,"short");
        const unseen=window.filter(g=>{
            const key=JSON.stringify(g);
            if(seen.has(key))return false;
            seen.add(key);return true;
        });
        const test=counted(window),distinct=counted(unseen);
        const full=L.table(L.merge(state,L.merge(train,valid,2),1));
        function score(obs){
            const current=L.measure(p,obs),anchor=L.measure(base,obs),after=L.measure(q,obs);
            const unconditional=L.measure(full,obs);
            return {current,anchor,after,unconditional,gate:ops.wins(after,current)&&ops.wins(after,anchor)};
        }
        const a=score(test),b=score(distinct);
        const retention=ops.keep(L.measure(q,initial),original);
        const {candidate,...decision}=choice;
        const pass=a.gate&&b.gate&&retention;
        const reversal=a.after.some((r,h)=>r.nll>a.current[h].nll||r.brier>a.current[h].brier);
        log.push({from,decision,excluded:window.length-unseen.length,a,b,retention,pass,reversal});
        if(mode!=="rollback"||pass)state=candidate;
    }
    return log;
}

function experiment(P,L,ops,parse,raw,hash,prior) {
    const prefix=parse(raw,3584);
    if(hash(prefix.used)!==prior.used)throw Error("old boundary");
    const z=parse(raw,5120);
    const modes={};
    for(const m of ["rollback","root"])modes[m]=evaluate(P,L,ops,z.groups,3584,m);
    if(JSON.stringify(modes.rollback[0])!==JSON.stringify(modes.root[0]))throw Error("first candidate");
    return {sha256:hash(z.used),bytes:unescape(encodeURIComponent(z.used)).length,records:z.records,
        samples:z.groups.length,modes,qualifies:modes.rollback.every(r=>r.pass),productionActions:0};
}
if(typeof module!=="undefined")module.exports={evaluate,experiment};
if(typeof require!=="undefined"&&require.main===module) {
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const key=process.argv[3],raw=fs.readFileSync(path.join(process.argv[2],key+".tsv"),"utf8");
    const P=require("./lifetime_model.cjs")();
    const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch);
    const ops=require("./progress_select.cjs")(L);
    const parse=require("./dogo_eval.cjs").parse,hash=s=>crypto.createHash("sha256").update(s,"utf8").digest("hex");
    const prior=key==="software"?require("./progress_software.json"):require("./progress_first.json")[key];
    if(process.argv[4]==="dev"){
        const groups=parse(raw,3584).groups,out={};
        for(const m of ["root","half","basic"])out[m]=evaluate(P,L,ops,groups,2048,m);
        console.log(JSON.stringify(out));
    }else console.log(JSON.stringify(experiment(P,L,ops,parse,raw,hash,prior)));
}
