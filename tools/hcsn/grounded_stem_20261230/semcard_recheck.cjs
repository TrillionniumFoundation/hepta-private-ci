"use strict";
// Independent artifact review after both predictions and receipts have been sealed.
// --pack reads a local folder of 101 raw blobs named by their Git IDs, with CRLF image.
// --blind reads only the source package on stdin. It never decodes the one-hot suffix.
// --check receives the same stdin and two file names for the sealed hashes and rated batch.
const ORIGINAL="1d93f22269d968f68ae1f6789279a0b49d9c4dd28dd991ab72d5fa1446048069";
const SIGNAL="06a1e19fc2866a25a8fb7dadcb050095d8484b96e16ea29072939989e0ff6cfb";
const MODEL="b0dfb79e93a1509fcad5e535f67eaf8389dfae76d9df9a8b2da93be9d8eb14ac";
const GATE="c059d80932bb29f31c1b5057aaf1aaedd1babfb337a46f3ce6113eee72f8cbeb";
const HIA="09b9a9506d4d0fc29bc8b1d45b99e0b89ab99eb33536adca806b74fa1a83657e";
const PANEL="f61f523c0e28f1eee8773801e2ac78a2952ef3612586e6714b30db6ba3febaaa";
const decode64=s=>typeof Buffer==="undefined"?Uint8Array.fromBase64(s):Buffer.from(s,"base64");
const encode64=x=>typeof Buffer==="undefined"?x.toBase64():Buffer.from(x).toString("base64");
const exact=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function confirm(x,k){if(!x)throw Error(k)}
function norm(x){
    return Array.isArray(x)?x.map(norm):x&&typeof x==="object"?
           Object.fromEntries(Object.keys(x).sort().map(k=>[k,norm(x[k])])):x;
}
function seal(x,sha){return sha(JSON.stringify(norm(x))+"\n")}
function assemble(panel,read,git,sha){
    const data={};
    for(const {sha:id,size} of [...panel.audio.rows,panel.image]){
        confirm(/^[a-f0-9]{40}$/.test(id)&&!Object.hasOwn(data,id),"object");
        const raw=read(id);
        confirm(raw.length===size&&git(raw)===id,"source size or blob");
        data[id]=encode64(raw);
    }
    const result=JSON.stringify(norm(data))+"\n";
    confirm(sha(result)===ORIGINAL,"assembly");
    return result;
}
const blind=(panel,voices,page,sha)=>{
 const need=(ok,why)=>{if(!ok)throw Error(why)},ascii=(x)=>{let a="";for(let i=0;i<x.length;i+=32000)a+=String.fromCharCode(...x.subarray(i,i+32000));return a};
 function pcm(entry){
  const x=decode64(voices[entry.sha]),dv=new DataView(x.buffer,x.byteOffset,x.byteLength),u32=i=>dv.getUint32(i,true),u16=i=>dv.getUint16(i,true),key=i=>ascii(x.subarray(i,i+4));
  need(key(0)==="RIFF"&&u32(4)+8===x.length&&key(8)==="WAVE","header");
  let present=false;
  for(let i=12;i+8<=x.length;){
   let len=u32(i+4),j=i+8;
   if(key(i)==="fmt "){need(u16(j)===1&&u16(j+2)===1&&u32(j+4)===8000&&u16(j+14)===16,"format");present=true}
   if(key(i)==="data"){need(present&&j+len<=x.length&&len>400&&len%2===0,"sound");return encode64(x.subarray(j,j+len))}
   i=j+len+(len%2)
  }
  throw Error("data")
 }
 const images=ascii(decode64(page)).trimEnd().split(/\r?\n/);
 need(images.length===1593,"rows");
 function fold(i){
  const bits=images[i].trim().split(/\s+/,256).map(Number);
  need(bits.length===256&&bits.every(x=>x===0||x===1),"binary");
  const z=new Uint8Array(64);
  for(let j=0;j<256;j++)z[(j>>5)*8+((j&15)>>1)]+=4*bits[j];
  return encode64(z)
 }
 const exams=panel.audio.rows.filter(r=>r.split==="test").map(x=>[sha(panel.order.audio+x.sha),x]).sort().map(r=>r[1]);
 const calibration=panel.audio.rows.filter(r=>r.split==="cal").map(pcm),samples=exams.map(pcm)
 const order=images.map((x,i)=>[sha(panel.order.image+i),i]).sort().map(x=>x[1]);
 const visual=order.map(fold);
 need(new Set(calibration.concat(samples)).size===100,"overlap");
 const data=JSON.stringify([calibration,samples,visual])+"\n"
 return {length:data.length,digest:sha(data),unique:new Set(visual).size,paired:new Set(visual.slice(0,40)).size,zeros:visual.filter(x=>x===encode64(new Uint8Array(64))).length}
};
function inspect(source,manifest,sha){
    confirm(sha(manifest)===PANEL&&sha(source)===ORIGINAL,"inputs");
    const p=JSON.parse(manifest),data=JSON.parse(source);
    const report=blind(p,data,data[p.image.sha],sha);
    confirm(report.digest===SIGNAL&&report.length===1132055,"anonymization");
    return report;
}
function truth(source,manifest,sha){
    const p=JSON.parse(manifest),data=JSON.parse(source),image=decode64(data[p.image.sha]);
    let rest="";
    for(let i=0;i<image.length;i+=16384)rest+=String.fromCharCode(...image.subarray(i,i+16384));
    const labels=rest.trimEnd().split(/\r?\n/).map((line,i)=>{
        const cols=line.trim().split(/\s+/);
        confirm(cols.length===266,"columns");
        const tail=cols.slice(256).map(Number);
        confirm(tail.every(x=>x===0||x===1)&&tail.reduce((a,b)=>a+b,0)===1,"one hot");
        return [sha(p.order.image+i),tail.indexOf(1)];
    }).sort().map(x=>x[1]);
    const sounds=p.audio.rows.filter(x=>x.split==="test")
        .map(x=>[sha(p.order.audio+x.sha),x.digit]).sort().map(x=>x[1]);
    confirm(labels.length===1593&&sounds.length===40,"truth");
    return {labels,sounds};
}
function verifyOptical(z,answer,labels){
    const tally=Array.from({length:10},()=>Array(11).fill(0));
    const bad=[],held=[];
    let hit=0;
    confirm(z.length===1593,"all digits");
    z.forEach((d,i)=>{
        confirm(Number.isInteger(d)&&d>=0&&d<=10,"digit");
        tally[labels[i]][d]++;
        if(d===labels[i])hit++;
        else if(d===10)held.push(i);
        else bad.push(i);
    });
    confirm(answer.n===1593&&answer.correct===hit&&answer.errors===bad.length&&answer.abstain===held.length,
            "optical counts");
    confirm(exact(tally,answer.confusion)&&exact(answer.abstentions,held)&&exact(answer.failure_positions,bad),
            "optical records");
    return [hit,bad.length,held.length];
}
function verifyArms(proposals,checks,report,labels,sounds){
    const keys=["empty","main","no_audio","no_image","silence","swap_audio","swap_image"];
    for(const obj of [proposals,checks,report])confirm(exact(Object.keys(obj).sort(),keys),"arms");
    const base=proposals.main;
    const out={};
    for(const arm of keys){
        const rows=proposals[arm], codes=checks[arm], r=report[arm];
        confirm(rows.length===40&&codes.length===40&&r.n===40,"arm length");
        const errors=new Map(r.failures);
        confirm(errors.size===r.failures.length&&[...errors.keys()].every(i=>Number.isInteger(i)&&i>=0&&i<40),
                "failure list");
        const summary={slot_correct:0,quantity_correct:0,success:0,wrong_delivery:0,abstain:0,
                       inconsistent:0,reader_error:0,saved_and_reversed:0};
        rows.forEach(([u,v],i)=>{
            const [a,b]=base[i],[c,d]=base[(i+1)%40];
            const match={main:[a,b],no_audio:[null,b],silence:[null,b],no_image:[a,null],empty:[a,null],
                         swap_audio:[c,b],swap_image:[a,d]};
            confirm(exact([u,v],match[arm]),"donor");
            const good=u===sounds[i],quantity=v===labels[i]+1;
            summary.slot_correct+=Number(good);summary.quantity_correct+=Number(quantity);
            const actual=errors.has(i)?errors.get(i):"success";
            if(u===null||v===null){
                confirm(actual==="abstain"&&codes[i]===null,"abstention");
            }else{
                confirm(Number.isInteger(u)&&Number.isInteger(v)&&u>=0&&u<=9&&v>=1&&v<=10,"payload");
                const code=Math.trunc(i/10)+2*(i%10)+3*u+4*Math.trunc(v/10)+5*(v%10);
                confirm(exact(codes[i],[(code+6)%10,(code+12)%10]),"checksum");
                if(actual!=="reader_error"&&actual!=="inconsistent"){
                    confirm(actual===(good&&quantity?"success":"wrong_delivery"),"outcome");
                    summary.saved_and_reversed++;
                }
            }
            summary[actual]++;
        });
        for(const k of Object.keys(summary))confirm(r[k]===summary[k],"tally");
        out[arm]=summary;
    }
    return out;
}
function review(source,manifest,meta,result,sha){
    const signal=inspect(source,manifest,sha),{batch,reports}=result;
    const names=["full","joint"];
    confirm(meta.bytes===source.length&&meta.upstream===101&&meta.inputs["semcard_infer.py"]===MODEL&&
            meta.inputs["audcard_gate.py"]===GATE&&meta.inputs["semcard_panel.json"]===PANEL,"seal");
    confirm(exact(Object.keys(batch.predictions).sort(),names)&&exact(Object.keys(reports).sort(),names),"settings");
    const vm=batch.vm;
    confirm(vm.rank===3270&&vm.bind===560&&vm.denied===0&&vm.program===HIA,"execution");
    confirm(meta.source===ORIGINAL&&meta.signal.sha256===SIGNAL&&meta.signal.bytes===signal.length&&meta.batch.sha256===seal(batch,sha),"batch");
    for(const n of names){
        const p=batch.predictions[n],r=reports[n];
        confirm(p.blind===SIGNAL&&r.blind===SIGNAL&&r.profile===n&&p.gate.profile===n,"source");
        confirm(p.gate.program===HIA&&p.gate.adapter===MODEL&&p.gate.source===GATE&&
                p.gate.audio_limit===11408507&&exact(p.gate.permille,n==="full"?[0,0]:[35,120]),"protocol");
        confirm(seal(p,sha)===r.anchor&&r.anchor===meta[n+"_prediction"].sha256&&r.bundle===meta[n+"_media"].sha256&&
                r.receipt===meta[n+"_receipt"].sha256,"previous anchors");
    }
    const {sounds,labels}=truth(source,manifest,sha),profiles={};
    const reference=batch.predictions.full;
    for(const n of names){
        const p=batch.predictions[n],r=reports[n];
        const optical=verifyOptical(p.digits,r.optical,labels);
        p.digits.forEach((v,i)=>confirm(v===10||v===reference.digits[i],"image drift"));
        const arms=verifyArms(p.arms,p.checks,r.tasks,labels,sounds);
        p.arms.main.forEach(([a,b],i)=>{
            const [u,v]=reference.arms.main[i];
            confirm((a===null||a===u)&&(b===null||b===v),"changed proposal");
            confirm(b===(p.digits[i]===10?null:p.digits[i]+1),"first forty");
        });
        const pass=r.control_ok&&arms.main.success===40&&Object.values(arms).every(x=>!x.inconsistent&&!x.reader_error);
        confirm(r.strict_pass===pass,"criteria");
        profiles[n]={optical,arms,controls:r.control_ok,pass};
    }
    const affected=r=>new Map(r.tasks.main.failures);
    const before=affected(reports.full),after=affected(reports.joint);
    let prevented=0,lost=0;
    for(const [i,e] of after)if(e==="abstain"){
        prevented+=Number(before.get(i)==="wrong_delivery");lost+=Number(!before.has(i));
    }
    const imageByClass=Array.from({length:10},()=>({prevented:0,lost:0,retainedCorrect:0,retainedWrong:0}));
    const edited=batch.predictions.joint.digits;
    labels.forEach((target,i)=>{
        const d=reference.digits[i];
        confirm(d<10,"full coverage on nonempty images");
        const tag=edited[i]===10?(d===target?"lost":"prevented"):(d===target?"retainedCorrect":"retainedWrong");
        imageByClass[target][tag]++;
    });
    return {signal,profiles,prevented,lost,imageByClass};
}
const simulate=(verifyArms,verifyOptical)=>{
 const range=n=>Array.from({length:n},(_,i)=>i),seq=range(40),labels=range(1593).map(i=>(i*3+8)%10),sounds=seq.map(i=>i%10);
 const pairs=seq.map(i=>[i%5===0?null:sounds[i],i%7===0?null:1+(labels[i]+Number(i%3===0))%10]);
 let rows={},checks={},report={},denied=[];
 for(let n of ["main","no_audio","no_image","silence","empty","swap_audio","swap_image"]){
   const t=report[n]={n:40,failures:[],slot_correct:0,quantity_correct:0,success:0,wrong_delivery:0,abstain:0,inconsistent:0,reader_error:0,saved_and_reversed:0};
   rows[n]=[];checks[n]=[];
   for(let i of seq){
     let [s,q]=pairs[i];if(["no_audio","silence"].includes(n))s=null;if(["no_image","empty"].includes(n))q=null;
     if(n==="swap_audio")s=pairs[(i+1)%40][0];
     if(n==="swap_image")q=pairs[(i+1)%40][1];
     rows[n].push([s,q]);const ok=s===sounds[i]&&q===labels[i]+1;
     let state=s===null||q===null?"abstain":ok?"success":"wrong_delivery";
     if(i===4&&n==="main")state="reader_error";
     if(i===8&&n==="main")state="inconsistent";
     t[state]++;if(state!=="success")t.failures.push([i,state]);
     t.slot_correct+=Number(s===sounds[i]);t.quantity_correct+=Number(q===labels[i]+1);
     t.saved_and_reversed+=Number(state==="success"||state==="wrong_delivery");
     if(s===null||q===null)checks[n].push(null)
     else checks[n].push([1,2].map(g=>(String(i).padStart(2,'0')+s+String(q).padStart(2,'0')+g).split('').reduce((z,d,k)=>z+d*(k+1),0)%10))
   }
 }
 const run=()=>verifyArms(rows,checks,report,labels,sounds);
 const ref=run();for(let [what,member,key,other] of [["donor",rows.swap_image,1,[1,8]],["checksum",checks.main[1],1,10],["success",report.main,"success",40],["state",report.main.failures[1],1,"success"],["absent",checks.empty,3,[3,9]],["dropped",rows.no_audio,2,[1,3]],["count",report.silence,"abstain",1]]){
   let original=member[key];member[key]=other;
   try{run()}catch(e){denied.push([what,e.message])}
   member[key]=original;
 }
 let matrix=Array.from({length:10},()=>Array(11).fill(0));labels.forEach(i=>matrix[i][i]++);
 let stat={n:1593,correct:1593,errors:0,abstain:0,confusion:matrix,failure_positions:[],abstentions:[]};
 verifyOptical(labels,stat,labels);matrix[1][2]++;
 try{verifyOptical(labels,stat,labels)}catch(e){denied.push(["optical",e.message])}
 if(denied.length!==8)throw Error("test");
 return {denied,main:ref.main}
};
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const git=x=>crypto.createHash("sha1").update("blob "+x.length+"\0").update(x).digest("hex");
    const read=x=>fs.readFileSync(x,"utf8");
    const manifest=read(path.join(__dirname,"semcard_panel.json"));
    confirm(sha(manifest)===PANEL,"manifest");
    const [mode,a,b]=process.argv.slice(2);
    if(mode==="--pack"){
        const readBlob=id=>fs.readFileSync(path.join(a,id));
        process.stdout.write(assemble(JSON.parse(manifest),readBlob,git,sha));
    }else if(mode==="--selftest")console.log(JSON.stringify(simulate(verifyArms,verifyOptical)));
    else if(mode==="--blind")console.log(JSON.stringify(inspect(read(0),manifest,sha)));
    else if(mode==="--check")console.log(JSON.stringify(review(read(0),manifest,JSON.parse(read(a)),JSON.parse(read(b)),sha)));
    else throw Error("use --pack DIR, --selftest, --blind or --check SEAL RATED");
}
