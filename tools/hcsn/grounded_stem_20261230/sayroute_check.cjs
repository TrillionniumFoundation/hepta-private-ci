"use strict";
// Source reconstruction and cross-check of the original PCM, votes, commands and score receipts.
const PANEL="68b22abc9596d4f9c4a77283fb65e5e93088a5967fe7aa5709edb9577c165942";
const INFER="351938014d38737513ea8e1786ad44f4b661c1eaa7f4de896813230b01838901";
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
function bundle(panel,read,git){
    const all={};
    for(const {sha:id,size} of panel.rows){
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
function sources(raw,manifest,sha,git){
    check(sha(manifest)===PANEL,"panel");
    const p=JSON.parse(manifest),items=JSON.parse(raw);
    check(bundle(p,id=>decode(items[id]),git)===raw,"package");
    const cal=[],test=[],seen=new Set();
    for(const r of p.rows){
        const b=encode(signal(decode(items[r.sha]),r.split==="foreign"));
        check(!seen.has(b),"duplicate");
        seen.add(b);
        if(r.split==="cal")cal.push(b);
        else test.push([sha(p.order+r.sha),b,r]);
    }
    for(let k=0;k<10;k++)test.push([sha(p.order+"quiet/"+k),encode(new Uint8Array(16000)),
                                   {split:"quiet",group:11,label:null}]);
    test.sort((a,b)=>a[0]<b[0]?-1:1);
    check(test.length===164&&cal.length===60,"sizes");
    const manifestStats={source:sha(raw),sourceBytes:raw.length,calibration:digest(cal,sha),
                         signal:digest(test.map(x=>x[1]),sha),distinct:seen.size};
    return {manifestStats,rows:test.map(x=>x[2])};
}
function proposals(evidence){
    if(evidence===null)return [10,10,10,10,10];
    const [s,d,c]=evidence;
    check([s,d].every(x=>Number.isInteger(x)&&x>=0&&x<60)&&c.length===10&&
          c.every(x=>Number.isInteger(x)&&x>=0&&x<=2**26),"evidence");
    const order=c.map((v,i)=>[v,i]).sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
    const [[m,k],[n]]=order;
    return [0,Math.floor(s/2)%10,Math.floor(d/2)%10,k,
            m<=11408507&&965*n>1035*m?k:10];
}
function tally(){
    return {n:0,correct:0,wrong:0,abstain:0,unknown_proposed:0,unknown_stored:0,
            strict:0,store_error:0,restore_error:0};
}
function verify(ctx,p,q,r,sha){
    const heads=["constant","static","nearest","balanced","gate"],splits=["same","new","foreign","other","quiet"];
    const {rows,manifestStats:m}=ctx;
    const stamp=digest(p,sha),offer=digest({anchor:stamp,heads,rows:p.rows},sha);
    check(p.source===INFER&&p.signal===m.signal&&r.signal===m.signal&&r.calibration===m.calibration&&
          p.weights===r.weights&&p.vm.program===HIA&&p.vm.rank===328&&!p.vm.bind&&!p.vm.denied,"model");
    check(stamp===r.prediction&&stamp===q.anchor&&offer===r.proposal&&offer===q.proposal&&
          digest(q,sha)===r.receipt&&q.devices===0&&q.external_calls===0,"links");
    check(equal(p.heads,heads)&&[q.rows,p.rows,p.evidence,rows].every(x=>x.length===164),"coverage");
    const summaries={};
    let stores=0;
    for(const [head,name] of heads.entries()){
        const scores={};
        for(const k of splits)scores[k]={total:tally(),failures:[],groups:{}};
        for(let i=0;i<164;i++){
            const {split,group,label}=rows[i],out=scores[split];
            const fields=proposals(p.evidence[i]),d=fields[head],ack=q.rows[i][head];
            check(equal(p.rows[i],fields)&&q.rows[i].length===5,"candidate");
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
    const denied={absent:820,empty:820-stores};
    for(const k of ["batch","wrong_head","index","slot","operation","quantity","external","unsupported",
                    "repeat","after_undo"])denied[k]=stores;
    check(equal(denied,q.denied)&&equal(denied,r.denied)&&q.restored===stores&&r.stored_and_reversed===stores,
          "prohibited actions");
    const passed=Object.values(summaries.gate).every(z=>z[0]===z[5]);
    check(r.strict_pass===passed,"pass");
    return {manifestStats:m,stored:stores,denied,summaries,passed};
}
function controls(sha){
    const x=new Uint8Array(32000),v=new DataView(x.buffer);
    for(let i=0;i<16000;i++)v.setInt16(2*i,(i*3253+731)%65536-32768,true);
    const result=decimate(x),b=new DataView(result.buffer);
    const weights=[-2,0,6,0,-18,0,78,128,78,0,-18,0,6,0,-2];
    for(let j=0;j<8000;j++){
        let z=128;
        weights.forEach((c,k)=>{const i=2*j+k-7;if(i>=0&&i<16000)z+=c*v.getInt16(2*i,true)});
        check(Math.max(-32768,Math.min(32767,z>>8))===b.getInt16(j*2,true),"filter");
    }
    let comparisons=0;
    for(let m of [...Array.from({length:4096},(_,i)=>i),11408507,11408508]){
        const start=Math.floor(1035*m/965)+1;
        for(let n of [start-1,start]){
            const cost=Array(10).fill(1<<26);cost[1]=m;cost[3]=n;
            const row=proposals([59,20,cost]);
            check(equal(row,[0,9,0,1,n===start&&m<=11408507?1:10]),"gate");
            comparisons++;
        }
    }
    return {filtered:8000,controls:comparisons,pcm:sha(result)};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const git=x=>crypto.createHash("sha1").update("blob "+x.length+"\0").update(x).digest("hex");
    const [mode,a,b,c]=process.argv.slice(2);
    const read=k=>fs.readFileSync(k,"utf8");
    const manifest=read(path.join(__dirname,"sayroute_panel.json"));
    check(sha(manifest)===PANEL,"manifest");
    if(mode==="--pack")process.stdout.write(bundle(JSON.parse(manifest),id=>fs.readFileSync(path.join(a,id)),git));
    else if(mode==="--selftest")console.log(JSON.stringify(controls(sha)));
    else if(mode==="--blind")console.log(JSON.stringify(sources(read(0),manifest,sha,git).manifestStats));
    else if(mode==="--check")console.log(JSON.stringify(verify(sources(read(0),manifest,sha,git),
        JSON.parse(read(a)),JSON.parse(read(b)),JSON.parse(read(c)),sha)));
    else throw Error("use --pack DIR, --blind, --selftest or --check PRED RECEIPT REPORT");
}
