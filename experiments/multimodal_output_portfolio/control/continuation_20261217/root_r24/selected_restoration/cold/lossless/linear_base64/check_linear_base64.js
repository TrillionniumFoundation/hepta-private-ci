function checkJ2LinearBase64(input,I) {
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
need(I.pinText(input.oldZlib).git_blob==="851e2eafd68210b5b8551c72819fc09da1de7668","old whole wrapper");
need(I.pinText(input.newZlib).git_blob==="7d8fa84c79ae71ece3411608737778ba93cfece0","new whole wrapper");
need(I.pinText(input.oldReceiver).git_blob==="73f691785658f771688cbfeeb478c57506b99549","old whole receiver");
need(I.pinText(input.newReceiver).git_blob==="48fef7373ca5a2ac5f02a3291a4ab46c2e66cde9","new whole receiver");
need(input.newReceiver.replace("7d8fa84c79ae71ece3411608737778ba93cfece0","851e2eafd68210b5b8551c72819fc09da1de7668")===input.oldReceiver,"receiver only fixed source pin changes");
const d=JSON.parse(input.delta);
need(input.oldZlib.split(d.before).length===2&&input.oldZlib.replace(d.before,d.after)===input.newZlib&&
 input.newZlib.replace(d.after,d.before)===input.oldZlib,"whole reversible one-function source delta");
function extract(s){const start=s.indexOf(" function unbase64("),end=s.indexOf("\n need(Number.isInteger(limit)",start);
 need(start>=0&&end>start,"fixed wrapper extraction");return new Function('const need=(v,m)=>{if(!v)throw Error(m);};const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";'+s.slice(start,end)+';return unbase64;')();}
const old=extract(input.oldZlib),decode=extract(input.newZlib),encode=new Function("return ("+input.encoder+");")();
let shortCases=0;const chars=["A","B","/","+","=","\n","$","\u00ff"];
for(let n=0;n<4096;n++){let s="",v=n;for(let j=0;j<4;j++){s+=chars[v%8];v=Math.floor(v/8);}
 let a,b;try{a={ok:true,raw:Array.from(old(s,10))};}catch{a={ok:false};}try{b={ok:true,raw:Array.from(decode(s,10))};}catch{b={ok:false};}
 need(same(a,b),"old/new complete short grammar equivalence");shortCases++;}
for(const s of ["","A","AA","AAA","A===","====","AA==AAAA","AAAA=AAA","AA A","AAA\r","AAA\n","TQ==","TWE=","TWFu","TR==","TWF="]){
 let a,b;try{a={ok:true,raw:Array.from(old(s,16))};}catch{a={ok:false};}try{b={ok:true,raw:Array.from(decode(s,16))};}catch{b={ok:false};}
 need(same(a,b),"explicit padding/lowbits/length case");shortCases++;}
for(let n=0;n<256;n++){const raw=new Uint8Array([n]),t=encode(raw);need(same(Array.from(decode(t,1)),[n]),"all256 one-byte canonical values");}
const large=[];
for(const tail of ["","TQ==","TWE="]){
 const encoded="TWFu".repeat(1338270)+tail,bytes=4014810+(tail===""?0:tail==="TQ=="?1:2),got=decode(encoded,bytes);
 need(got.length===bytes&&got.every((v,j)=>v===[77,97,110][j%3]),"whole multiMiB canonical decode all padding lengths");
 let rejected=false;try{decode(encoded,bytes-1);}catch(e){rejected=e.message==="base64 cap";}need(rejected,"large cap rejects before output allocation");
 large.push({encoded_bytes:encoded.length,decoded_bytes:got.length,sha256:I.sha256(got)});
}
const N=4014811,raw=new Uint8Array(N);for(let i=0;i<N;i++)raw[i]=i%251;
const count=Math.ceil(N/65535),z=new Uint8Array(2+N+5*count+4);z.set([120,218]);let at=2,pos=0;
while(pos<N){const n=Math.min(65535,N-pos);z[at++]=pos+n===N?1:0;z[at++]=n&255;z[at++]=n>>>8;const inv=65535^n;z[at++]=inv&255;z[at++]=inv>>>8;z.set(raw.subarray(pos,pos+n),at);at+=n;pos+=n;}
let aa=1,bb=0;for(const v of raw){aa=(aa+v)%65521;bb=(bb+aa)%65521;}new DataView(z.buffer).setUint32(at,((bb<<16)|aa)>>>0,false);
const encoded=encode(z),full=eval("("+input.newZlib+")")(encoded,N,I);
need(full.raw.length===N&&full.raw.every((v,i)=>v===raw[i])&&full.compressed.length===z.length&&full.compressed.every((v,i)=>v===z[i]),"full multiMiB zlib body and exact bytes");
need(full.blocks===count&&full.payload_sha256===I.sha256(raw)&&full.compressed_sha256===I.sha256(z),"complete DEFLATE/Adler/whole hash unchanged");
return{schema:"hepta.j2.linear-base64-transport.source-regression.v1",passed:true,
 inputs:Object.fromEntries(Object.entries(input).map(([k,s])=>[k,I.pinText(s)])),checks,short_cases:shortCases,
 all256_one_byte_cases:true,large_base64:large,synthetic_large_zlib:{compressed_bytes:z.length,base64_bytes:encoded.length,raw_bytes:N,blocks:count,adler32:full.adler32,raw_sha256:full.payload_sha256},
 unchanged_DEFLATE_and_Adler_bodies:true,unchanged_receiver_except_fixed_decoder_pin:true,
 source_scope:"Only iterative canonical base64 framing validation and preallocation cap. Original scientific input/result bytes, all math/gates, native sources and requests are untouched.",
 H_calls:0,new_model_calls:0,refs_changed:0,synthetic_regression_not_actual_scientific_result:true};
}