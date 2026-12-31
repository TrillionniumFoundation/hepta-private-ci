"use strict";
// Source reconstruction and cross-check of the original PCM, votes, commands and score receipts.
const PANEL="5f10e85659ee1cb36b17c71e104d4a70367748697372bdae62c9d2ccc7558d0a";
const INFER="e5696950fbbf5f6be2a85cb8c8f08939007673f3769fcfac40bd178fb95c13c1";
const HIA="09b9a9506d4d0fc29bc8b1d45b99e0b89ab99eb33536adca806b74fa1a83657e";
const decode=s=>typeof Buffer==="undefined"?Uint8Array.fromBase64(s):Buffer.from(s,"base64");
const encode=x=>typeof Buffer==="undefined"?x.toBase64():Buffer.from(x).toString("base64");
function check(ok,k){if(!ok)throw Error(k)}
function normalized(x){
    return Array.isArray(x)?x.map(normalized):x&&typeof x==="object"?
        Object.fromEntries(Object.keys(x).sort().map(k=>[k,normalized(x[k])])):x;
}
const pack=x=>JSON.stringify(normalized(x));
const equal=(a,b)=>pack(a)===pack(b);
const digest=(x,sha)=>sha(pack(x)+"\n");
function bundle(rows,read,git){
    const all={};
    for(const {sha:id,size} of rows){
        check(/^[a-f0-9]{40}$/.test(id)&&!Object.hasOwn(all,id),"id");
        const data=read(id);
        check(data.length===size&&git(data)===id,"blob");
        all[id]=encode(data);
    }
    return pack(all)+"\n";
}
function decimate(wav){
    const view=new DataView(wav.buffer,wav.byteOffset,wav.byteLength);
    const result=new Uint8Array(16000),output=new DataView(result.buffer);
    const at=i=>i<0||i>=16000?0:view.getInt16(2*i,true);
    // Sum symmetric pairs in the passband filter.
    for(let j=0;j<16000;j+=2){
        const pair=k=>at(j-k)+at(j+k);
        const x=128*at(j)+78*pair(1)-18*pair(3)+6*pair(5)-2*pair(7);
        output.setInt16(j,Math.min(32767,Math.max(-32768,Math.floor((x+128)/256))),true);
    }
    return result;
}
function signal(data,foreign){
    const v=new DataView(data.buffer,data.byteOffset,data.byteLength);
    const word=j=>String.fromCharCode(...data.subarray(j,j+4));
    const i16=j=>v.getUint16(j,true),i32=j=>v.getUint32(j,true);
    check(word(0)==="RIFF"&&word(8)==="WAVE"&&i32(4)===data.length-8,"container");
    let ok=false;
    for(let j=12;j+8<=data.length;){
        const n=i32(j+4),p=j+8;
        if(word(j)==="fmt ")ok=i16(p)===1&&i16(p+2)===1&&i32(p+4)===(foreign?8000:16000)&&i16(p+14)===16;
        if(word(j)==="data"){
            check(ok&&n%2===0&&p+n<=data.length&&(foreign||n===32000),"samples");
            const pcm=data.subarray(p,p+n);
            return foreign?pcm:decimate(pcm);
        }
        j=p+n+n%2;
    }
    throw Error("audio");
}
function take(raw,manifest,mode,sha,git){
    check(sha(manifest)===PANEL&&["--cal","--exam"].includes(mode),"manifest");
    const p=JSON.parse(manifest),cal=mode==="--cal",items=JSON.parse(raw);
    const selected=cal?p.calibration:p.exam;
    check(bundle(selected,id=>decode(items[id]),git)===raw,"package");
    const order=cal?selected:selected.map(v=>[sha(p.order+v.sha),v]).sort().map(t=>t[1]);
    const values=order.map(r=>encode(signal(decode(items[r.sha]),false)));
    check(values.length===(cal?168:108)&&new Set(values).size===values.length,"duplicates");
    if(cal)check(digest(values.slice(0,60),sha)==="3d14267c172ef859e537de469c7b6894814df7d34396a1711cbbf7c7ac14f8fb","prior");
    const manifestStats={source:sha(raw),bytes:raw.length,signal:digest(values,sha),length:pack(values).length+1};
    return {manifestStats,rows:order.map(r=>({split:r.kind,group:r.group,label:r.label}))};
}
function decide(scores){
    check(scores.length===14&&scores.every(x=>Number.isInteger(x)&&x>=0&&x<=2**26),"costs");
    const digits=scores.slice(0,10),[m,n]=digits.slice().sort((x,y)=>x-y);
    const d=digits.indexOf(m),u=Math.min(...scores.slice(10));
    const positive=m<=11408507&&965*n>1035*m;
    return [d,positive?d:10,positive&&965*u>1035*m?d:10];
}
function proposals(entry){
    if(entry===null)return Array(8).fill(10);
    const [s,d,short,long]=entry;
    check([s,d].every(x=>Number.isInteger(x)&&x>=0&&x<60),"indices");
    const [b3,p3,v3]=decide(short),[b6,p6,v6]=decide(long);
    return [Math.floor(s/2)%10,Math.floor(d/2)%10,b3,b6,p3,v3,p6,v6];
}
function tally(){
    return {n:0,correct:0,wrong:0,abstain:0,unknown_proposed:0,unknown_stored:0,
            strict:0,store_error:0,restore_error:0};
}
function verify(ctx,p,q,r,sha){
    const heads=["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"],splits=["digit","known","novel"];
    const {rows,manifestStats:m}=ctx;
    const stamp=digest(p,sha),offer=digest({anchor:stamp,heads,rows:p.rows},sha);
    check(p.source===INFER&&p.signal===m.signal&&r.signal===m.signal&&
          p.weights===r.weights&&p.vm.program===HIA&&p.vm.rank===648&&!p.vm.bind&&!p.vm.denied,"model");
    check(stamp===r.prediction&&stamp===q.anchor&&offer===r.proposal&&offer===q.proposal&&
          digest(q,sha)===r.receipt&&q.devices===0&&q.external_calls===0,"links");
    check(equal(p.heads,heads)&&[q.rows,p.rows,p.evidence,rows].every(x=>x.length===108),"coverage");
    const summaries={};
    let stores=0;
    for(const [head,name] of heads.entries()){
        const scores={};
        for(const k of splits)scores[k]={total:tally(),failures:[],groups:{}};
        for(let i=0;i<108;i++){
            const {split,group,label}=rows[i],out=scores[split];
            const fields=proposals(p.evidence[i]),d=fields[head],ack=q.rows[i][head];
            check(equal(p.rows[i],fields)&&q.rows[i].length===8,"candidate");
            const counters=[out.total,out.groups[group]??=tally()];
            let failure;
            for(const x of counters){
                x.n++;
                if(d===10){
                    x.abstain++;
                    if(label===null)x.strict++;else failure="rejected_digit";
                }else if(label===null){
                    x.unknown_proposed++;x.unknown_stored++;failure="unknown_allowed";
                }else if(label===d){x.correct++;x.strict++}
                else{x.wrong++;failure="wrong_slot"}
            }
            if(failure)out.failures.push([i,failure]);
            if(d===10)check(ack===null,"unrequested");
            else{
                const tx=sha(JSON.stringify(["test-memory","add",stamp,name,i,d,1]));
                const table=Array(10).fill(100),before=sha(JSON.stringify(table));
                table[d]++;
                check(equal(ack,[d,tx,sha(JSON.stringify(table)),before]),"actual receipt");
                stores++;
            }
        }
        check(equal(scores,r.heads[name]),"score table");
        summaries[name]=Object.fromEntries(splits.map(k=>{
            const a=scores[k].total;
            return [k,[a.n,a.correct,a.wrong,a.abstain,a.unknown_stored,a.strict]];
        }));
    }
    const denied={absent:864,empty:864-stores};
    for(const k of ["batch","wrong_head","index","slot","operation","quantity","external","unsupported",
                    "repeat","after_undo"])denied[k]=stores;
    check(equal(denied,q.denied)&&equal(denied,r.denied)&&q.restored===stores&&r.stored_and_reversed===stores,
          "prohibited actions");
    const passed=Object.values(summaries.veto6).every(z=>z[0]===z[5]);
    check(r.strict_pass===passed,"pass");
    const comparison=x=>[x.digit[5],-x.digit[2],-x.known[4],-x.novel[4]];
    const a=comparison(summaries.pos3),b=comparison(summaries.veto6);
    const improvement=a.some((x,i)=>x<b[i])&&a.every((x,i)=>x<=b[i]);
    check(improvement===r.veto6_improves_pos3&&r.prior===p.prior&&
          r.comparisons===p.evidence.filter(Boolean).length*168&&r.comparisons===p.comparisons,"factorial");
    for(const h of heads)for(const k of splits){
        const errors=g=>new Set(r.heads[g][k].failures.map(f=>f[0]));
        const old=errors("pos3"),next=errors(h);
        const minus=(u,v)=>Array.from(u).filter(x=>!v.has(x)).sort((a,b)=>a-b);
        check(equal(r.paired[h][k],{gained:minus(old,next),lost:minus(next,old)}),"paired");
    }
    return {manifestStats:m,stored:stores,denied,summaries,passed,improvement,
        oldWeightsReproduced:p.prior==="cb7a280967b696b0b9255dc5ddfe60d2c3d4a94ea5652970858c6ae15ac732d5",comparisons:p.comparisons};
}
function verifyRules(){
    let cases=0;
    for(let i=0;i<=4095;i++){
        const c=Math.floor(i*1035/965);
        for(const n of [c,c+1])for(const u of [c,c+1]){
            const costs=[i,n,...Array(8).fill(2**26),u,u,u,u];
            const [d,p,v]=decide(costs);
            const ok=j=>1000*(j-i)>35*(j+i);
            check(d===0&&p===(ok(n)?0:10)&&v===(ok(n)&&ok(u)?0:10),"comparison");
            cases++;
        }
    }
    check(equal(proposals(null),Array(8).fill(10)),"missing");
    for(const m of [11408507,11408508]){
        const [d,p,v]=decide([m,...Array(13).fill(2**26)]);
        check(d===0&&p===v&&v===(m===11408507?0:10),"cap");
    }
    return {cases,cap:2,missing:1};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const git=x=>crypto.createHash("sha1").update("blob "+x.length+"\0").update(x).digest("hex");
    const [mode,a,b,c]=process.argv.slice(2);
    const read=k=>fs.readFileSync(k,"utf8");
    const manifest=read(path.join(__dirname,"saycomp_panel.json"));
    check(sha(manifest)===PANEL,"manifest");
    if(mode==="--pack"){
        check(["--cal","--exam"].includes(a),"mode");
        const rows=JSON.parse(manifest)[a==="--cal"?"calibration":"exam"];
        process.stdout.write(bundle(rows,id=>fs.readFileSync(path.join(b,id)),git));
    }else if(mode==="--selftest")console.log(JSON.stringify(verifyRules()));
    else if(mode==="--blind")console.log(JSON.stringify(take(read(0),manifest,a,sha,git).manifestStats));
    else if(mode==="--check")console.log(JSON.stringify(verify(take(read(0),manifest,"--exam",sha,git),
        JSON.parse(read(a)),JSON.parse(read(b)),JSON.parse(read(c)),sha)));
    else throw Error("use --pack MODE DIR, --blind MODE, --selftest or --check PRED RECEIPT REPORT");
}
