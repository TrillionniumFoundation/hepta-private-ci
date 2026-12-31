"use strict";
// After seal only. This process can read designated labels but has no authority to send actions.
const names=["winner","pos","veto","sharedMin","typedMin","sharedSplit","typedSplit"];
const arms=["clean","half","noise20"];
const need=(ok,why)=>{if(!ok)throw Error(why)};
const equal=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
const normalize=x=>Array.isArray(x)?x.map(normalize):x&&typeof x==="object"?
     Object.fromEntries(Object.keys(x).sort().map(k=>[k,normalize(x[k])])):x;
const line=x=>JSON.stringify(normalize(x))+"\n";
function decode(costs,front){
    if(costs===null)return Array(7).fill(10);
    need(costs.length===14&&costs.every(v=>Number.isInteger(v)&&0<=v&&v<=2**26),"vector");
    const digits=costs.slice(0,10),[m,n]=digits.slice().sort((x,y)=>x-y),d=digits.indexOf(m);
    const u=Math.min(...costs.slice(10));
    const passes=j=>1000*(j-m)>35*(j+m);
    const positive=m<=11408507&&passes(n),negative=positive&&passes(u);
    const compare=(a,b)=>{
        const den=BigInt(Math.max(1,a+b));
        return [BigInt(b-a),den];
    };
    const worse=(x,y)=>x[0]*y[1]<=y[0]*x[1];
    const lost=[false,false,false,false];
    for(const [tag,p,q,v] of front){
        if(p>m)continue;
        const check=(i,j)=>worse(compare(m,i),compare(p,j));
        const short=check(Math.min(n,u),Math.min(q,v)),both=check(n,q)&&check(u,v);
        const changed=[short,d===tag&&short,both,d===tag&&both];
        for(let i=0;i<4;i++)lost[i]||=changed[i];
    }
    const final=lost.map(y=>negative&&!y?d:10);
    need((final[0]===10||final.every(x=>x===d))&&(final[3]===d||final.every(x=>x===10)),"gate order");
    return [d,positive?d:10,negative?d:10,...final];
}
function classes(rows,answers){
    const count=indices=>{
        const groups=[0,0,0,0,0,0,0];
        for(const i of indices){
            const {kind,label}=rows[i],v=answers[i];
            if(kind==="digit")groups[v===10?2:v===label?0:1]++;
            else groups[(kind==="known"?3:5)+Number(v===10)]++;
        }
        return groups;
    };
    const indices=rows.map((_,i)=>i),total=count(indices);
    const groups=Array.from({length:12},(_,j)=>count(indices.filter(i=>rows[i].group===j+18)));
    const failures={wrong:[],abstain:[],known:[],novel:[]};
    for(const i of indices){
        const {kind,label}=rows[i],v=answers[i];
        if(kind==="digit"&&label!==v)failures[v===10?"abstain":"wrong"].push(i);
        if(kind!=="digit"&&v!==10)failures[kind].push(i);
    }
    const [t,x,r,k,y,u,z]=total;
    need(t+x+r===120&&k+y===48&&u+z===48,"coverage");
    need(groups.every(([a,b,c,d,e,f,g])=>a+b+c===10&&d+e===4&&f+g===4),"groups");
    return {total,groups,failures,coverage:[t+x,120],falseKnown:[k,48],falseNovel:[u,48]};
}
function pairs(rows,a,b){
    const result={changed:0,newCorrect:0,lostCorrect:0,wrongStopped:0,wrongAdded:0,
                  knownStopped:0,knownAdded:0,novelStopped:0,novelAdded:0};
    for(const [i,{kind,label}] of rows.entries()){
        if(a[i]===b[i])continue;
        result.changed++;
        if(kind==="digit"){
            result.newCorrect+=Number(b[i]===label);
            result.lostCorrect+=Number(a[i]===label);
            const bad=v=>v!==10&&v!==label;
            result.wrongStopped+=Number(bad(a[i])&&!bad(b[i]));
            result.wrongAdded+=Number(bad(b[i])&&!bad(a[i]));
        }else{
            result[kind+"Stopped"]+=Number(a[i]!==10&&b[i]===10);
            result[kind+"Added"]+=Number(a[i]===10&&b[i]!==10);
        }
    }
    return result;
}
function review(panel,rawCal,rawSound,rawPred,sha){
    need(sha(panel)==="5981a3428ae443026be90e05f0d403d94e22e4b0935ab06bfddf58284e5523ab","manifest");
    need(sha(rawCal)==="d63abb9759c76cc66c9cc88a4a6b6b3c7bf55a9f8a9158e508684b3cd0a275ec","calibration");
    const [p,cal,s,c]=[panel,rawCal,rawSound,rawPred].map(x=>JSON.parse(x));
    const rows=p.exam.map(v=>[sha(p.order+v.sha),v]).sort().map(t=>t[1]);
    need(line(s)===rawSound&&line(c)===rawPred&&sha(rawSound)===c.acoustic,"chain");
    need(equal(c.heads,names)&&c.weight===s.weight&&s.weight===cal.weight&&equal(cal.front,s.front)&&
         s.table===c.table&&sha(line(s.front))===c.table,"table");
    need(s.silence===null&&equal(c.quiet,Array(7).fill(10)),"silence");
    const scores={},inputs={},versusVeto={},versusClean={},stats=[];
    let passed=0;
    for(const key of arms){
        const costs=s.scores[key],proposals=c.arms[key];
        need(costs.length===216&&proposals.length===216,"size");
        const active=costs.filter(Boolean).length;
        stats.push(active);
        const values=Object.fromEntries(names.map((k,j)=>[k,proposals.map(x=>x[j])]));
        for(const [i,entry] of costs.entries()){
            need(equal(decode(entry,s.front),proposals[i]),"HIA result");
            passed+=Number(proposals[i][2]!==10);
        }
        inputs[key]=values;
        scores[key]={};versusVeto[key]={};versusClean[key]={};
        for(const [j,name] of names.entries()){
            scores[key][name]=classes(rows,values[name]);
            versusVeto[key][name]=pairs(rows,values.veto,values[name]);
            versusClean[key][name]=pairs(rows,inputs.clean[name],values[name]);
            if(j>=3)need(values[name].every((d,i)=>d===10||values.veto[i]===d),"no new actions");
        }
    }
    need(equal(stats,s.active)&&stats.reduce((u,v)=>u+v)*168===s.comparisons,"cost");
    need(c.vm.rank===1947&&c.vm.front===passed*s.front.length&&c.vm.denied===0&&
         c.vm.source===c.vm.program,"program");
    need(s.noise.length===216&&s.noise.every(r=>r.length===3&&r.every(n=>Number.isSafeInteger(n)&&n>=0)),"noise");
    const totals=s.noise.reduce((x,y)=>x.map((v,j)=>v+y[j]),[0,0,0]);
    const [energy,actual,clipped]=totals;
    const measured=energy&&actual?10*Math.log10(energy/actual):null;
    const perfect=arms.every(k=>{
        const [t,w,r,h,,n]=scores[k].typedSplit.total;
        return t===120&&w+r+h+n===0;
    });
    const metric=a=>[a[0],-a[1],-a[3],-a[5]];
    const a=metric(scores.clean.veto.total),b=metric(scores.clean.typedSplit.total);
    const weak=b.every((x,j)=>x>=a[j])&&b.some((x,j)=>x>a[j]);
    return {weights:s.weight,table:c.table,signal:s.signal,acoustic:c.acoustic,prediction:sha(rawPred),
            active:stats,comparisons:s.comparisons,noise:{energy,actual,clipped,measured},
            strict:perfect,weak,scores,versusVeto,versusClean};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const read=file=>fs.readFileSync(file,"latin1");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    need(process.argv.length===7,"use AUDIT SOUND PREDICTION SOUND_SHA PREDICTION_SHA");
    const [audit,sound,pred]=process.argv.slice(2,5).map(read);
    need(sha(sound)===process.argv[5]&&sha(pred)===process.argv[6],"sealed pair");
    process.stdout.write(line(review(read(path.join(__dirname,"saymargin_panel.json")),audit,sound,pred,sha)));
}
