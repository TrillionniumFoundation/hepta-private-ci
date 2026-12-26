"use strict";
const {sha256,bytes64}=require("./arrays.cjs");
function openSplit(packed,state,exact=false){
 const sets=[[],[]];
 for(const b of packed){
   const buf=bytes64(b.payload),v=new DataView(buf.buffer);
   if(sha256(buf)!==b.sha||b.cols!==512||b.scale!==1||b.actions>16)throw Error("split binding");
   for(let j=0;j<b.actions;j++)for(let k=0;k<2;k++)
      sets[k].push(Array.from({length:256},(_,t)=>v.getBigInt64(8*(512*j+256*k+t),false)));
 }
 function score(rows,features){
    const q=16777216n,bytes=new Uint8Array((exact?8:4)*rows.length),wire=new DataView(bytes.buffer);
    let residual=[];
    for(let j=0;j<rows.length;j++){
      let acc=0n;
      for(let t=0;t<256;t++)acc+=rows[j][t]*features[t];
      const y=acc/q;
      if(y>8n*q||y< -8n*q)throw Error("range");
      if(exact){
        if(acc>2n**62n||acc< -(2n**62n))throw Error("I64");
        wire.setBigInt64(8*j,acc,true);
      }else wire.setInt32(4*j,Number(y),true);
      residual.push(Number(acc%q));
    }
    return {wire,residual};
 }
 function logits(x){
   const f=x.map(v=>BigInt(v<0?-Math.floor(.5-v*2**24):Math.floor(.5+v*2**24)));
   const left=score(sets[0],f.slice(0,256)),right=score(sets[1],f.slice(256));
   const result=[];
   state.calls++;state.logicalBothWays+=left.wire.byteLength+right.wire.byteLength;
   for(let i=0;i<sets[0].length;i++){
      if(exact){
         const total=left.wire.getBigInt64(i*8,true)+right.wire.getBigInt64(i*8,true);
         const expected=sets[0][i].reduce((s,w,j)=>s+w*f[j]+sets[1][i][j]*f[j+256],0n);
         if(total!==expected)throw Error("raw addition");
         state.scores++;
         result.push(Number(total/16777216n));continue;
      }
      const a=left.wire.getInt32(4*i,true)+right.wire.getInt32(4*i,true);
      const raw=a*2**24+left.residual[i]+right.residual[i];
      if(!Number.isSafeInteger(raw))throw Error("join");
      const full=Math.trunc(raw/2**24),diff=Math.abs(full-a);
      if(diff>1)throw Error("partition");
      state.maxError=Math.max(state.maxError,diff);state.scores++;
      if(diff)state.rounded++;
      result.push(a);
   }
   return result;
 }
 return {logits};
}
function play(classify,fixtures,pars,g,f,neg,exact=false){
 const state={exact,calls:0,scores:0,maxError:0,rounded:0,logicalBothWays:0,physicalTransfers:0};
 const result=classify(fixtures,pars,g,f,neg,p=>openSplit(p,state,exact));
 return {result,state};
}
module.exports={play,openSplit};
if(require.main===module){
 const fs=require("fs"),root=process.argv[2]+"/",p=["data/","generalization/data/"].map(k=>root+k);
 const [q,a,g,f]=require("./cached.cjs").inputs(...p.map(d=>Uint8Array.from(fs.readFileSync(d+"cache.npz"))),...p.map(d=>fs.readFileSync(d+"acquisition.json","utf8")));
 const neg=require("./hidden.cjs").readNeg(Uint8Array.from(fs.readFileSync(process.argv[3])));
 const fixtures=["gate","start","next0","next1","start_alt"].map(k=>require("./hepta-parity/"+k+".json"));
 console.log(JSON.stringify(play(require("./stream.cjs"),fixtures,require("./hepta-parity/preprocess.json"),g,f,neg,process.argv[4]==="exact"),null,2));
}
