"use strict";
// Custody only. Never include this directory on the model path.
const PANEL="5981a3428ae443026be90e05f0d403d94e22e4b0935ab06bfddf58284e5523ab";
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
function isolate(raw,panel,sha,git){
    check(sha(panel)===PANEL,"manifest");
    const p=JSON.parse(panel),objects=JSON.parse(raw);
    check(p.exam.length===216&&bundle(p.exam,id=>decode(objects[id]),git)===raw,"originals");
    const rows=p.exam.map(t=>[sha(p.order+t.sha),t]).sort().map(t=>t[1]);
    const pcm=rows.map(t=>encode(signal(decode(objects[t.sha]),false)));
    check(pcm.length===216&&new Set(pcm).size===216,"unique");
    return pack(pcm)+"\n";
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const git=x=>crypto.createHash("sha1").update("blob "+x.length+"\0").update(x).digest("hex");
    const panel=fs.readFileSync(path.join(__dirname,"saymargin_panel.json"),"utf8");
    check(sha(panel)===PANEL,"panel");
    if(process.argv[2]==="--pack"&&process.argv.length===4){
        process.stdout.write(bundle(JSON.parse(panel).exam,id=>fs.readFileSync(path.join(process.argv[3],id)),git));
    }else if(process.argv[2]==="--strip"&&process.argv.length===3){
        process.stdout.write(isolate(fs.readFileSync(0,"latin1"),panel,sha,git));
    }else throw Error("--pack DIR or --strip");
}
