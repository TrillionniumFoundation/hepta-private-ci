"use strict";
const {packet,receiver,canonical}=require("./peers.cjs");
const {counts,by,unique,samples,need}=require("./token_fit.cjs");
const {utf8,sha256,parseTokens}=require("./arrays.cjs");
const seq=n=>Array.from({length:n},(_,i)=>i),point=i=>seq(6).map(p=>(i+1)**p%257);
function inverse(nodes){
  const rows=nodes.map((i,j)=>point(i).concat(seq(6).map(k=>+(k===j))));
  for(let i=0;i<6;i++){
    let j=i;
    while(j<6&&!rows[j][i])j++;
    need(j<6,"rank");
    [rows[i],rows[j]]=[rows[j],rows[i]];
    let x=1;while(x*rows[i][i]%257!==1)x++;
    rows[i]=rows[i].map(v=>v*x%257);
    for(let k=0;k<6;k++)if(k!==i){
       const factor=rows[k][i];
       rows[k]=rows[k].map((v,t)=>(v+257*257-factor*rows[i][t])%257);
    }
  }
  return rows.map(r=>r.slice(6));
}
function blocks(bytes,origin){
 const chunks=Math.ceil(bytes.length/6);
 return seq(9).map(peer=>{
   const p=point(peer),out=new Uint8Array(8+Math.ceil(9*chunks/8));
   out[0]=1;out[1]=origin;out[2]=peer;out[3]=6;
   new DataView(out.buffer).setUint32(4,bytes.length,true);
   for(let j=0;j<chunks;j++){
     let t=0;
     for(let k=0;k<6;k++)t+=p[k]*(bytes[j*6+k]||0);
     const u=(t%257)<<(j%8);
     const i=8+Math.floor(j*9/8);
     out[i]|=u&255;out[i+1]|=u>>>8;
   }
   return out;
 });
}
function recover(parts,origin){
 need(parts.length>=6,"no quorum");
 const used=parts.slice(0,6),peers=used.map(x=>x[2]);
 need(new Set(peers).size===6&&peers.every(i=>i<9),"duplicate");
 const rows=inverse(peers),len=b=>new DataView(b.buffer,b.byteOffset,b.byteLength).getUint32(4,true);
 const n=len(used[0]),chunks=Math.ceil(n/6);
 need(used.every(b=>b[0]===1&&b[1]===origin&&b[3]===6&&len(b)===n&&b.length===8+Math.ceil(9*chunks/8)),"identity");
 const out=new Uint8Array(n),t=new Uint16Array(6);
 for(let j=0;j<chunks;j++){
   const i=8+Math.floor(j*9/8);
   for(let a=0;a<6;a++){
     const b=used[a],x=((b[i]|(b[i+1]<<8))>>>(j%8))&511;
     need(x<257,"field");t[a]=x;
   }
   for(let k=0;k<6;k++){
      let s=0;
      for(let a=0;a<6;a++)s+=rows[k][a]*t[a];
      const x=s%257;
      need(x<=255&&(6*j+k<n||x===0),"padding");
      if(j*6+k<n)out[j*6+k]=x;
   }
 }
 return out;
}
function run(bytes,metaJson,expected){
 need(sha256(bytes)==="f27cc3a3b79886004f03ec8ae3ea62f092b171ab8d80e9a9f52ccd6c9172eef7","calibration");
 need(sha256(utf8(metaJson))==="bf647260cf0501624fa0e14b57ecf59f791f1d8b2d1fb3dd2b3ed1ea0942e13a","metadata");
 const cal=samples(parseTokens(bytes).rows,JSON.parse(metaJson).cal),keep=[0,1];
 const local=Array.from(by(cal,r=>r.project).values());
 const rosters=local.map(b=>Uint8Array.from(sha256(utf8(JSON.stringify([b[0].project,unique(b.map(z=>z.source)).sort(),keep]))).match(/../g),x=>parseInt(x,16)));
 const messages=local.map((b,i)=>packet(counts(b),i,rosters[i],keep));
 const commits=messages.map(sha256);
 need(expected.commitments.join()===commits.join(),"prior experiment");
 const encoded=messages.map(blocks);
 const lengths=encoded.map(row=>row[0].length),total=lengths.reduce((a,b)=>a+b,0);
 const groups=seq(512).map(v=>seq(9).filter(i=>(v>>>i)&1));
 let ok=0,decoded=0,tooFew=0,flips=0;
 let last;
 for(const live of groups){
   if(live.length===6){
     last=messages.map((v,i)=>{
        const recovered=recover(live.map(k=>encoded[i][k]),i);
        need(v.length===recovered.length&&v.every((x,j)=>x===recovered[j]),"comparison");
        decoded+=v.length;
        return recovered;
     });
     ok++;
   }
   if(live.length===5){
     let fail=false;
     try{recover(live.map(k=>encoded[0][k]),0)}catch(e){fail=true}
     need(fail,"partial recovery");
     tooFew++;
   }
 }
 for(let i=0;i<9;i++){
   const r=encoded[i].slice(0,6).map(b=>b.slice());r[0][8]^=1;
   let fail=false;
   try{const b=recover(r,i);need(sha256(b)===commits[i],"bad data");}catch(e){fail=true;}
   need(fail,"corrupt");flips++;
 }
 const reader=receiver(rosters,commits,keep);
 last.slice(1).forEach(msg=>reader.accept(msg));
 need(!reader.publish()&&reader.read()===null,"absent source");
 reader.accept(last[0]);need(reader.publish(),"restored");
 need(JSON.stringify(canonical(reader.read(),keep))===JSON.stringify(canonical(counts(cal),keep)),"count mismatch");
 return {dataBytes:messages.reduce((s,b)=>s+b.length,0),encodedLengthsPerNode:lengths,storedPerNode:total,
  storedAll:total*9,remoteInitialData:total*8,retrieveSixAll:total*6,ok,decoded,tooFew,flips,missingOriginRejected:true,
  restoredCountsEqual:true,physicalTransfers:0};
}
module.exports={blocks,recover,run};
if(require.main===module){
 const fs=require("fs"),p=process.argv[2]+"/";
 console.log(JSON.stringify(run(Uint8Array.from(fs.readFileSync(p+"cal_tokens.npz")),fs.readFileSync(p+"metadata.json","utf8"),require("./token_results.json").deployment),null,2));
}
