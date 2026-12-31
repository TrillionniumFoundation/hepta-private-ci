'use strict';
// Read-only namespace projection of one frozen 1017 x 77 signed-byte joint readback.
// The caller chooses a namespace. No fallback from one query grammar to another.
const fs=require('node:fs'),crypto=require('node:crypto');
const K=require('./knowledge_bank.cjs'),T=require('./knowledge_typed.cjs');
const OLD='74a9a62c06412bcfee09c499f9fa50520508d59beb9e466513e2e185ab760c11';
const BOTH='e092512482e367e93e789d0ddfe8c863694fc28306e50d33d4d863012b2c0430';
const HOPS='9da17259b27a1bb5b35e9fc89a1ed97d595a64176e35d7152df578be63bb8f20';
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
function need(v,t){if(!v)throw Error(t)}
function dictionary(name,pin){
    const s=fs.readFileSync(__dirname+'/'+name,'utf8');
    need(sha(s)===pin,'dictionary');
    return s;
}
const F=dictionary('knowledge_facts.txt','c09e84814de00c78d6c193f98f51e294fa1bcbcaf0d6cc81aa99a98a1c3da348');
const E=dictionary('knowledge_typed.txt','b139856c8f266b31b9900ce34f6bf7c30a9269eccccea1cae3e90d717de88359');
const {lex,fresh,reader}=T.extend(K,F,E);
const types={area:['seat','country','area','tag'],seat:[null,'area'],country:[null,'area']};
const type=i=>fresh[i]?.kind||lex[i]?.type;
function bytes(raw){
    need((raw instanceof Int8Array||raw instanceof Uint8Array)&&
         ArrayBuffer.isView(raw)&&raw.buffer instanceof ArrayBuffer,'wire type');
    need(raw.byteLength===K.H*K.W,'wire length');
    return new Int8Array(new Uint8Array(raw.buffer,raw.byteOffset,raw.byteLength));
}
// Reproduce the pre-extension, untyped two-hop enumeration on a specified byte array.
function twoHops(raw){
    const v=bytes(raw),ids=[];
    for(let i=1;i<=K.H;i++){
        const x=K.decode(v,i,1);
        if(x>=1&&x<=K.H)ids.push(x);
    }
    const linked=ids.map(i=>[2,3,4].map(r=>K.decode(v,i,r)));
    return {count:ids.length,digest:sha(JSON.stringify([ids,linked]))};
}
function open(raw){
    const v=bytes(raw),legacy=new Int8Array(v.length);
    let slots=0,active=0,typed=0,removed=0;
    for(let i=1;i<=K.H;i++)for(let r=0;r<7;r++){
        const x=K.decode(v,i,r),p=K.offset(i,r);
        need(x>=0,'bad codeword');
        if(lex[i]?.type===K.DOMAIN[r]){
            slots++;
            need(x===0||x===K.AMB||type(x)===K.TYPE[r],'old target');
            active+=Number(x!==0);
            legacy.set(v.subarray(p,p+11),p);
        }else if(x){
            const expected=types[type(i)]?.[r];
            need(!!expected,'unassigned position');
            need(type(x)===expected,'typed target');
            typed++;
            removed+=11;
        }
    }
    // Both exact identities are required, including the ten originally empty legacy slots.
    // Changing a valid old word must never be repaired using a fact file.
    need(sha(legacy)===OLD,'legacy identity');
    need(sha(v)===BOTH,'joint identity');
    need(slots===1192&&active===1182&&typed===315,'coverage');
    const plain=K.system(F,legacy),named=reader(v);
    const old=twoHops(legacy),unfiltered=twoHops(v);
    need(old.count===187&&old.digest===HOPS,'second hops');
    const us=named.members('US').length,ca=named.members('CA').length;
    need(us===50&&ca===13,'typed membership');
    const report=Object.freeze({raw:sha(v),legacy:sha(legacy),length:v.length,
        slots,active,typed,removed,us,ca,old:Object.freeze(old),unfiltered:Object.freeze(unfiltered)});
    return Object.freeze({report,legacyBytes:()=>legacy.slice(),
        askTyped:q=>named.ask(q).slice(),predictLegacy:q=>plain.predict(q)});
}
module.exports={open,twoHops};
if(require.main===module){
    need(process.argv.length===4,'pass INPUT_TYPED_READ NEW_LEGACY_READ');
    const input=process.argv[2],dest=process.argv[3];
    const original=fs.readFileSync(input),a=open(new Uint8Array(original));
    fs.writeFileSync(dest,a.legacyBytes(),{flag:'wx'});
    need(sha(fs.readFileSync(dest))===a.report.legacy,'output changed');
    need(sha(fs.readFileSync(input))===a.report.raw,'input changed');
    console.log(JSON.stringify(a.report));
}
