"use strict";
function parse(s,limit=2048) {
    const records=[];let started=0,last=null,cut=null;let vals=[],v="",quoted=false,tail=false;
    const push=()=>{vals.push(v);v="";tail=false};
    const done=()=>{push();if(vals.length===5) {
            if(records.length>0 && vals[0]!==last){last=vals[0];started++}
            if(started>limit)cut=true;
            else records.push(vals);
        }
        else if(vals.length>1||vals[0]!=="")throw Error("field count "+vals.length+" at record "+records.length);
        vals=[]};
    let end=0;for(let j=0;j<s.length;j++) {
        const c=s[j];
        if(quoted) {
            if(c!=='"')v+=c;
            else if(s[j+1]==='"'){v+='"';j++}
            else {quoted=false;tail=true}
            continue;
        }
        if(c===",")push();
        else if(c==="\n"||c==="\r"){done();if(c==="\r"&&s[j+1]==="\n")j++;if(cut)break;end=j+1}
        else if(c==='"'&&v===""&&!tail)quoted=true;
        else if(tail)throw Error("after quote "+records.length);
        else v+=c;
    }
    if(quoted)throw Error("partial record");
    if(!cut)throw Error("incomplete prefix");
    if(records.shift().join("|")!=="conversationId|turnNumber|utteranceId|utterance|authorRole")throw Error("header");
    const groups=new Map(),uids=new Set();
    let duplicateUtteranceIds=0,previous=null;
    for(const [id,n,uid,t,speaker] of records){
        if(!id||!uid||!["agent","customer"].includes(speaker))throw Error("record schema");
        if(uids.has(uid))duplicateUtteranceIds++;
        uids.add(uid);
        if(previous!==id&&groups.has(id))throw Error("discontiguous ID");
        if(!groups.has(id))groups.set(id,[]);
        const turns=groups.get(id);
        if(String(turns.length)!==n)throw Error("nonconsecutive turn "+groups.size+" / "+turns.length);
        turns.push([speaker==="agent"?"S":"U",t]);
        previous=id;
    }
    if(groups.size!==limit)throw Error("count");
    return {groups:[...groups.values()],ids:[...groups.keys()],used:s.slice(0,end),
        records:records.length,duplicateUtteranceIds};
}
function hold(P,M,lab,hash,src){
    const requireValue=(v,m)=>{if(!v)throw Error(m)};
    const rnd=x=>Number(x.toFixed(12));
    const data=parse(src);
    const order=data.groups.map(t=>hash(JSON.stringify(t)));
    const before=new Set(order.slice(0,1024));
    const overlap=order.slice(1024).filter(x=>before.has(x)).length;
    const groups=data.groups.map(t=>P.project(t));
    const train=lab(M,groups.slice(0,1024));
    const locked=M.check(train.state), start=JSON.stringify(locked);
    const names=M.names;
    const blank=()=>({n:0,y:0,nll:0,brier:0,miss:0,bins:Array(10).fill(0),ctx:Array(8).fill(0)});
    const scores=names.map(()=>[blank(),blank()]);
    const macro=names.map(()=>0), diffs=[];
    let count=0,empty=0;
    for(const group of groups.slice(1024)){
        if(!group.length){empty++;continue}
        const losses=names.map(()=>0);
        for(const {c,past,x,y} of group){
            count++;
            const pred=M.forecast(locked,c,past);
            for(let h=0;h<2;h++){
                const t=h?y:x;
                for(let j=0;j<names.length;j++){
                    const a=scores[j][h],p=pred[h][j];
                    const loss=-Math.log(t?p:1-p);
                    a.n++;a.y+=t;a.nll+=loss;a.brier+=(p-t)**2;
                    a.miss+=Number((p>=.5)!==Boolean(t));
                    a.bins[Math.floor(10*p)]+=p-t;a.ctx[c]+=p-t;
                    losses[j]+=loss/(2*group.length);
                }
            }
        }
        losses.forEach((x,i)=>macro[i]+=x);
        diffs.push(losses.at(-1)-losses[names.indexOf("position")]);
    }
    requireValue(count>0&&JSON.stringify(locked)===start,"hold writes");
    const average=a=>a.reduce((s,x)=>s+Math.abs(x),0);
    const result=a=>({n:a.n,y:a.y,nll:rnd(a.nll/a.n),brier:rnd(a.brier/a.n),
        error:rnd(a.miss/a.n),ece:rnd(average(a.bins)/a.n),context:rnd(average(a.ctx)/a.n)});
    const metrics=Object.fromEntries(names.map((n,i)=>[n,scores[i].map(result)]));
    const total=Object.fromEntries(names.map((n,i)=>[n,rnd(macro[i]/diffs.length)]));
    let seed=170119;
    const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296};
    const draws=Array.from({length:2048},()=>{
        let s=0;for(let j=0;j<diffs.length;j++)s+=diffs[Math.floor(diffs.length*random())];
        return s/diffs.length;
    }).sort((x,y)=>x-y);
    const interval=[rnd(draws[51]),rnd(draws[1996])];
    const qualification=name=>[0,1].every(h=>["prior","transfer","global"].every(k=>{
        const a=metrics[name][h], b=metrics[k][h];
        return a.nll<b.nll && a.brier<b.brier && a.ece<=b.ece;
    }));
    return {prefix:hash(data.used),bytes:unescape(encodeURIComponent(data.used)).length,
        conversations:data.groups.length,records:data.records,duplicateUtteranceIds:data.duplicateUtteranceIds,
        overlap,distinct:new Set(order).size,nonempty:diffs.length,empty,train,events:count,
        metrics,macro:total,interval,positionGate:!overlap&&qualification("position"),
        mixedQuality:!overlap&&qualification("mix"),mixedGate:!overlap&&qualification("mix")&&interval[1]<0};
}
if(typeof module!=="undefined")module.exports={parse,hold};
if(typeof require!=="undefined"&&require.main===module){
    const fs=require("node:fs"),crypto=require("node:crypto");
    const P=require("./lifetime_model.cjs")(),M=require("./lifetime_mix.cjs")(P,require("./lifetime_results.json").patch);
    const hash=x=>crypto.createHash("sha256").update(x).digest("hex");
    console.log(JSON.stringify(hold(P,M,require("./lifetime_lab.cjs"),hash,fs.readFileSync(process.argv[2],"utf8"))));
}
