"use strict";
// Arithmetic controls and a paired consumer of post-seal reports. No source signals.
const settings={full:[0,0],audio:[35,0],image:[0,120],joint:[35,120],strict:[70,240]};
const source="3b8b4013442dfecff4a539b38c1ad66b10e5278c230412ab877fe5bd4873f982";
const first="8eea8a7cead7dfeea783c3771f71e7b615b8e6f6989c959328dcf023ba5ca591";
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function check(ok,why){if(!ok)throw Error(why)}
function canonical(x){
    return Array.isArray(x)?x.map(canonical):x&&typeof x==="object"?
           Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
}
function seal(x,sha){return sha(JSON.stringify(canonical(x))+"\n")}
function assay(i,a,q){
    if(a===null||q===null)return null;
    const z=Math.floor(i/10)+2*(i%10)+3*a+4*Math.floor(q/10)+5*(q%10);
    return [(z+6)%10,(z+12)%10];
}
function controls(sha){
    const answers=[];let partial=0,boundary=0;
    for(let i=0;i<40;i++)for(let s=0;s<11;s++)for(let v=0;v<11;v++){
        const a=s===10?null:s,q=v===10?null:v+1,checks=assay(i,a,q);
        if(!checks){partial++;continue}
        const code=String(i).padStart(2,"0")+s+String(q).padStart(2,"0");
        for(let g=1;g<=2;g++){
            const digits=Array.from(code+g,Number);
            check(digits.reduce((x,y,j)=>x+(j+1)*y,0)%10===checks[g-1],"code");
            answers.push(code+g+checks[g-1]);
        }
    }
    const thresholds=[35,70,120,240];
    for(const t of thresholds)for(let a=0;a<=4095;a++){
        const audio=t<100;
        const edge=audio?Math.floor((1000+t)*a/(1000-t))+1:Math.max(a+1,Math.ceil(a*1000/(1000-t)));
        for(const b of [edge-1,edge]){
            const ok=b>a&&(audio?1000*(b-a)>t*(b+a):1000*(b-a)>=t*b);
            check(ok===(b===edge),"rounding");boundary++;
        }
    }
    check(new Set(answers).size===8000&&partial===840,"routing");
    return {boundaries:boundary,omitted:partial,encoded:answers.length,hash:seal(answers,sha)};
}
function review(batch,reports,sha){
    const names=Object.keys(settings);
    check(eq(Object.keys(batch.predictions).sort(),names.slice().sort())&&batch.signal===source&&batch.parent===first,"batch");
    check(batch.vm.rank===410&&batch.vm.bind===1400&&batch.vm.denied===0,"VM");
    const parent=batch.predictions.full,full=parent.arms.main;
    check(seal({arms:parent.arms,pins:parent.pins,blind:parent.blind},sha)===first,"original");
    const summary={},states={},keep={};
    for(const name of names){
        const p=batch.predictions[name],r=reports[name],main=r.tasks.main,responses=p.arms.main;
        check(p.blind===source&&r.blind===source&&p.gate.profile===name&&eq(p.gate.permille,settings[name]),"config");
        check(p.gate.program===batch.vm.program&&r.anchor===seal(p,sha),"report pin");
        check(main.n===40&&responses.length===40,"size");
        for(const k of Object.keys(p.arms)){
            const items=p.arms[k],codes=p.checks[k];
            check(items.length===40&&codes.length===40,"arm size");
            items.forEach(([d,q],i)=>check(eq(assay(i,d,q),codes[i]),"checksum"));
        }
        states[name]=Array(40).fill("success");
        for(const [i,s] of main.failures){
            check(Number.isInteger(i)&&i>=0&&i<40&&states[name][i]==="success","failure index");
            states[name][i]=s;
        }
        const accepted=keep[name]=[],stats={count:40,delivered:0,correct:0,errors:0,abstain:0,readerFailures:0,
            prevented:0,lost:0,control:r.control_ok};
        for(let i=0;i<40;i++){
            const observed=states[name][i],old=states.full[i];
            const action=responses[i];
            for(const j of [0,1])check(action[j]===null||action[j]===full[i][j],"changed identity");
            if(action.includes(null)){
                check(observed==="abstain","missing");
                stats.abstain++;
                stats.prevented+=Number(old==="wrong_delivery");
                stats.lost+=Number(old==="success");
            }else{
                accepted.push(i);
                if(["success","wrong_delivery"].includes(observed)){
                    check(old===observed||!["success","wrong_delivery"].includes(old),"score drift");
                    stats.delivered++;stats.correct+=Number(observed==="success");stats.errors+=Number(observed==="wrong_delivery");
                }else stats.readerFailures++;
            }
        }
        check(stats.delivered===main.saved_and_reversed&&stats.correct===main.success&&stats.errors===main.wrong_delivery
              &&stats.abstain===main.abstain&&accepted.length===batch.counts[name].ready,"tallies");
        summary[name]=stats;
    }
    check(eq(keep.joint,keep.audio.filter(i=>keep.image.includes(i)))&&keep.strict.every(i=>keep.joint.includes(i)),"edits");
    return {summary,postHoc:true,externalPromotion:false};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    if(process.argv[2]==="--selftest")console.log(JSON.stringify(controls(sha)));
    else{
        const {batch,reports}=JSON.parse(fs.readFileSync(0,"utf8"));
        console.log(JSON.stringify(review(batch,reports,sha)));
    }
}
