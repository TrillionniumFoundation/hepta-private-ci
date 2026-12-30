"use strict";
// Offline development replay only. Inputs are the first four frozen dialogue files.
function rows(P,src,tm=true){
    return JSON.parse(src).map(d=>P.project(d[tm?"utterances":"turns"].map(t=>[
        t.speaker==="USER"?"U":t.speaker===(tm?"ASSISTANT":"SYSTEM")?"S":"?",
        t[tm?"text":"utterance"]])));
}
function initial(M){
    const events=[0,1,2,3,4,5,6,7].flatMap(c=>[0,1,3].map(k=>({c,past:c,x:+(k>0),y:+(k>=3)})));
    let fails=0,max=0,example;
    for(const a of events)for(const b of events){
        const x=M.close(M.blank(),[a,b]).state,y=M.close(M.blank(),[b,a]).state;
        if(JSON.stringify(x)!==JSON.stringify(y)){
            fails++;
            const d=Math.max(...x.cost.map((v,i)=>Math.abs(v-y.cost[i])));
            if(!example)example={a,b,d};
            max=Math.max(max,d);
        }
    }
    return {fails,max,example};
}
function replay(P,read,hash,first,old,newer,lab,test){
    const next=newer(P,first.patch);
    const result={firstOrder:initial(old(P,first.patch)),tests:test(P,next,lab),dev:{}};
    for(const [name,ids] of Object.entries({music:["music"],woz:["woz1","woz2"]})){
        const input=ids.flatMap(k=>{
            const s=read(k);
            if(hash(s)!==first.inputs[k].sha256)throw Error("source "+k);
            return rows(P,s,k==="music");
        });
        const a=lab(next,input);
        if(a.metrics.transfer.some((r,h)=>Math.abs(r.nll-first[name].m.edit[h].nll)>1e-10))throw Error("baseline");
        result.dev[name]=a;
    }
    return result;
}
if(typeof module!=="undefined")module.exports={rows,initial,replay};
if(typeof require!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const read=k=>fs.readFileSync(path.join(process.argv[2],k+".json"),"utf8");
    const hash=x=>crypto.createHash("sha256").update(x).digest("hex");
    console.log(JSON.stringify(replay(require("./lifetime_model.cjs")(),read,hash,require("./lifetime_results.json"),
        require("./lifetime_order0.cjs"),require("./lifetime_mix.cjs"),require("./lifetime_lab.cjs"),require("./lifetime_examples.cjs"))));
}
