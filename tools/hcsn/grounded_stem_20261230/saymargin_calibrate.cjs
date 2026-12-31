"use strict";
// Receives exactly one fixed anonymous training stream. This entry has no query argument.
const {features,line,seq,source,heads,need,workspace,distance,positions,vote,point,veto,covers,
       act,writeFront,descriptor,recover}=require("./saymargin_core.cjs");
function summarize(evidence){
    const wrong=[];
    for(const [i,row] of evidence.entries()){
        const t=point(row);
        if(positions(i)[1]!==t[0])wrong.push(t);
    }
    const {front,counts}=writeFront(wrong);
    const reports=heads.map(()=>({correct:0,wrong:0,rejected:0,negativeAllowed:0,negativeRejected:0}));
    for(const [i,row] of evidence.entries()){
        const label=positions(i)[1],all=act(row,wrong),pruned=act(row,front);
        need(line(all)===line(pruned),"frontier compression");
        for(const [k,d] of pruned.entries()){
            const name=label>=10?(d===10?"negativeRejected":"negativeAllowed"):
                       d===10?"rejected":d===label?"correct":"wrong";
            reports[k][name]++;
            if(k>=3)need(d===10||d===label,"calibration error survived");
        }
    }
    return {counts,front,reports:Object.fromEntries(heads.map((h,i)=>[h,reports[i]]))};
}
function fixed(raw,sha,decode){
    need(sha(raw)===source&&raw.length===3584954,"only fixed 168 PCM");
    const values=JSON.parse(raw);
    need(values.length===168&&new Set(values).size===168&&line(values)===raw,"shape");
    return values.map(s=>{const b=decode(s);need(b.length===16000,"bytes");return b});
}
function calibrate(raw,sha,decode,encode,progress){
    const samples=fixed(raw,sha,decode);
    const bank=samples.map(b=>{
        const f=features(b,true);need(f,"reference");
        return descriptor(f,encode);
    });
    const pack={codec:"saymargin.row.v1",templates:source,bank};
    const restored=recover(pack,decode),w=workspace(restored);
    const log={comparisons:0,cross:seq(6,()=>Array(6).fill(0))};
    const evidence=samples.map((b,i)=>{
        const [held]=positions(i);
        const f=features(b,false);need(f,"query");
        const r=vote(f,restored,w,held,log);
        if(progress)progress(i+1);
        return r;
    });
    need(log.comparisons===23520&&log.cross.every((r,i)=>r.every((v,j)=>v===(i===j?0:784))),"cross table");
    const scored=summarize(evidence);
    const weights=line({...pack,front:scored.front});
    const audit={templates:source,bank:sha(line(bank)),weight:sha(weights),bytes:weights.length,
                 folds:6,...log,...scored,evidence};
    return {weights,audit};
}
function selftest(sha){
    let refused=0;
    for(const raw of ["","[]\n","{}\n","{\"labels\":[]}\n"]){
        try{fixed(raw,sha,()=>{throw Error("decoder reached")})}
        catch(e){if(e.message==="only fixed 168 PCM")refused++}
    }
    need(refused===4,"input restriction");
    const refs=seq(168,positions);
    for(let s=0;s<6;s++)for(let j=0;j<14;j++)
        need(refs.filter(([a,b])=>a===s&&b===j).length===2,"fold size");
    const xs=[[0,0,0,0],[0,0,1,0],[0,0,1,1],[0,1,1,1],[1,1,2,3],[1,2,4,6],
              [2,5,7,9],[1,1,2,3],[2,2,5,3],[2,1,3,9],[2,1,3,7],[9,11408507,13000000,13000000]];
    let checked=0;
    for(let mask=0;mask<2**xs.length;mask++){
        const e=xs.filter((_,i)=>mask&(1<<i)),pruned=writeFront(e).front;
        for(const t of xs)if(veto(t))for(const typed of [false,true])for(const split of [false,true]){
            const loses=v=>covers(v,t,typed,split);
            need(e.some(loses)===pruned.some(loses),"inclusive pruning");
            checked++;
        }
    }
    need(act(null,xs).every(x=>x===10),"missing");
    return {refused,folds:6,checked};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    if(process.argv[2]==="--selftest")console.log(line(selftest(sha)).trimEnd());
    else{
        need(process.argv.length===2,"stdin only");
        const {weights,audit}=calibrate(fs.readFileSync(0,"latin1"),sha,
                    s=>Buffer.from(s,"base64"),b=>Buffer.from(b).toString("base64"));
        process.stdout.write(weights+line(audit));
    }
}
