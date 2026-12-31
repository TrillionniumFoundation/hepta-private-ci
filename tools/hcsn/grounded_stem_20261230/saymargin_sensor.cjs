"use strict";
// No source names, training metadata, test classes, user identities, or external side effects.
const {features,line,seq,need,workspace,vote,recover}=require("./saymargin_core.cjs");
const arms=["clean","half","noise20"];
function versions(buf){
    need(buf.length===16000,"frame count");
    const input=new DataView(buf.buffer,buf.byteOffset,buf.byteLength);
    const half=new Uint8Array(16000),noise20=new Uint8Array(16000);
    const p=new DataView(half.buffer),q=new DataView(noise20.buffer);
    const v=new Int32Array(8000),at=i=>input.getInt16(2*i,true);
    let state=20261231,energy=0,random=0,actual=0,clipped=0;
    for(let i=0;i<8000;i++){
        const x=at(i);
        state=(Math.imul(1664525,state)+1013904223)>>>0;
        v[i]=(state>>>16)-32768;
        random+=v[i]*v[i];energy+=x*x;
        p.setInt16(i*2,Math.trunc(x/2),true);
    }
    const gain=Math.sqrt(energy/random)/10;
    for(let i=0;i<8000;i++){
        const x=at(i),t=Math.floor(x+gain*v[i]+.5),y=Math.max(-32768,Math.min(32767,t));
        q.setInt16(2*i,y,true);
        actual+=(y-x)**2;clipped+=Number(t!==y);
    }
    return {clean:buf,half,noise20,energy,actual,clipped};
}
function guard(raw,stamp,sha){
    need(sha(raw)===stamp,"hash");
    const p=JSON.parse(raw);
    need(line(p)===raw,"canonical");
    return p;
}
function sense(weights,samples,weight,signal,table,sha,decode){
    const pack=guard(weights,weight,sha),front=pack.front;
    need(sha(line(front))===table,"front");
    const bank=recover(pack,decode),space=workspace(bank),queries=guard(samples,signal,sha);
    need(queries.length===216&&new Set(queries).size===216,"inputs");
    const scores=Object.fromEntries(arms.map(a=>[a,[]]));
    const noise=[],log={comparisons:0};
    for(const raw of queries){
        const x=versions(decode(raw));
        noise.push([x.energy,x.actual,x.clipped]);
        for(const arm of arms)scores[arm].push(vote(features(x[arm],false),bank,space,-1,log));
    }
    const silence=vote(features(new Uint8Array(16000),false),bank,space,-1,log);
    const active=arms.map(a=>scores[a].filter(Boolean).length);
    need(log.comparisons===168*active.reduce((x,y)=>x+y)&&silence===null,"matching");
    return {weight,signal,table,front,active,comparisons:log.comparisons,silence,noise,scores};
}
function checks(sha){
    const silence=new Uint8Array(16000),view=new DataView(silence.buffer);
    for(const v of arms)need(!features(versions(silence)[v],false),"silent");
    const levels=[-32768,-32767,-2,-1,0,1,2,32767];
    for(let i=0;i<8000;i++)view.setInt16(i*2,levels[i%8],true);
    const t=versions(silence),r=new DataView(t.half.buffer);
    for(let i=0;i<8000;i++)need(r.getInt16(i*2,true)===Math.trunc(levels[i%8]/2),"gain");
    need(t.clipped>0&&t.actual>0&&t.energy>0,"noise");
    return {half:sha(t.half),noise20:sha(t.noise20),energy:t.energy,actual:t.actual,clipped:t.clipped};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    if(process.argv[2]==="--selftest")process.stdout.write(line(checks(sha)));
    else{
        need(process.argv.length===5,"use WEIGHT_SHA SIGNAL_SHA TABLE_SHA");
        const raw=fs.readFileSync(0,"latin1"),i=raw.indexOf("\n")+1;
        need(i>0&&i<=5000000&&raw.length-i===4609226,"input size");
        const result=sense(raw.slice(0,i),raw.slice(i),...process.argv.slice(2),sha,x=>Buffer.from(x,"base64"));
        process.stdout.write(line(result));
    }
}
