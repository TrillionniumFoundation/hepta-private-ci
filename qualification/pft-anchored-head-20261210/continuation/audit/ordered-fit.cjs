"use strict";
// Two logical column owners. Each partial dot resumes in original F64 order.
// This exercise measures serialized payload bytes, not on-wire latency.
function fit(data, symmetric, cholesky, sha256){
  const {a,first,heads}=data;
  const all=a.h.map((_,i)=>i),guard=all.slice(61),later=all.filter(i=>!first.includes(i));
  const wires=[];
  function send(direction,kind,rows){
    const b=new Uint8Array(8*rows.flat().length),dv=new DataView(b.buffer);
    let p=0;
    for(const x of rows.flat()){
      if(!Number.isFinite(x))throw Error("non-finite payload");
      dv.setFloat64(p,x,false);p+=8;
    }
    wires.push({direction,kind,n:p/8,bytes:p,sha:sha256(b)});
    p=0;
    return rows.map(r=>r.map(()=>dv.getFloat64((p+=8)-8,false)));
  }
  function dots(tag,X,Y,mode){
    const pairs=X[0].map((_,i)=>mode==="diag"?[i]:
      Array.from({length:mode==="tril"?i+1:Y[0].length},(_,j)=>j));
    const carry=(s,x,y)=>{
      for(let j=0;j<256;j++)s+=x[j]*y[j];
      return s;
    };
    const left=send("LR",tag,pairs.map((row,i)=>row.map(j=>carry(0,X[0][i],Y[0][j]))));
    return pairs.map((row,i)=>row.map((j,k)=>carry(left[i][k],X[1][i],Y[1][j])));
  }
  const ridge=(rows,lambda)=>rows.map((r,i)=>r.map((v,j)=>v+(i===j?lambda:0)));
  const backwards=(kind,rows)=>send("RL",kind,rows);
  const solve=(G,Y)=>{const f=cholesky(G);return Y.map(y=>Array.from(f(y)));};
  function run(name,index,ref,project=[]){
    const ids=index.concat(project),n=index.length,anchor=project.length>0;
    const samples=[0,1].map(s=>ids.map(i=>a.h[i].slice(256*s,256*(s+1))));
    const labels=index.map(i=>i>=61?-1:name==="gate"?1:a.lab[i]);
    const classes=Array.from(new Set(labels)).sort((a,b)=>a-b);
    if(JSON.stringify(classes)!==JSON.stringify(ref.labels))throw Error("labels");
    const Y=classes.map(y=>labels.map(v=>Number(y===v)));
    const mu=samples.map(H=>H[0].map((_,j)=>H.slice(0,n).reduce((s,h)=>s+h[j],0)/n));
    if(mu.flat().some((v,i)=>v!==ref.mu[i]))throw Error("center");
    const C=samples.map((H,s)=>H.map(x=>x.map((v,j)=>v-mu[s][j])));
    const r2=dots("squares",C,C,"diag").map(r=>r[0]);
    function scales(v){
      const rms=Math.sqrt(v.slice(0,n).reduce((s,x)=>s+x,0)/n);
      return v.map((x,j)=>anchor&&j<n?rms:Math.sqrt(x));
    }
    const right=scales(r2);
    let left;
    if(symmetric)left=scales(backwards("complete squares",[r2])[0]);
    else if(anchor){
      const r=backwards("RMS and norms",[[right[0],...right.slice(n)]])[0];
      left=Array(n).fill(r[0]).concat(r.slice(1));
    }else left=backwards("norms",[right])[0];
    const T=C.map((H,s)=>H.map((x,i)=>x.map(v=>v/(s?right:left)[i])));
    const Z=T.map(H=>H.slice(0,n)),V=T.map(H=>H.slice(n));
    let P=Z;
    if(anchor){
      const VV=ridge(dots("VV lower",V,V,"tril"),1e-6);
      const ZV=dots("ZV",Z,V,"all"),ur=solve(VV,ZV);
      const ul=symmetric?solve(backwards("complete VV",VV),backwards("complete ZV",ZV)):
        backwards("projection coefficients",ur);
      P=Z.map((H,s)=>H.map((x,i)=>x.map((v,j)=>
        v-V[s].reduce((t,h,k)=>t+h[j]*(s?ur:ul)[i][k],0))));
    }
    // PZ can be slightly asymmetric in F64. The original Cholesky reads the lower half.
    const K=ridge(dots("PZ lower",P,Z,"tril"),1/256);
    const br=solve(K,Y);
    const bl=symmetric||anchor?solve(backwards("complete K",K),Y):backwards("beta",br);
    const halves=P.map((H,s)=>(s?br:bl).map(b=>H[0].map((_,j)=>
      Math.fround(H.reduce((z,x,i)=>z+x[j]*b[i],0)))));
    const W=halves[0].map((r,i)=>r.concat(halves[1][i]));
    const bytes=new Uint8Array(4*W.length*512),dv=new DataView(bytes.buffer);
    let unequal=0;
    W.forEach((w,i)=>w.forEach((v,j)=>{
      dv.setFloat32(4*(i*512+j),v,true);
      const q=Math.sign(v)*Math.floor(Math.abs(v)*2**24+.5);
      if(q!==ref.W[i][j])unequal++;
    }));
    if(unequal)throw Error("different Q24 weights");
    return {name,count:W.length*512,f32le:sha256(bytes),unequal};
  }
  const outputs=[run("gate",all,heads[0]),run("start",first,heads[1],guard),run("next",later,heads[2])];
  const payload=d=>wires.filter(w=>w.direction===d).reduce((s,w)=>s+w.bytes,0);
  const chunks=Uint8Array.from(wires.flatMap(w=>w.sha.match(/../g).map(t=>parseInt(t,16))));
  return {symmetric,outputs,LR:payload("LR"),RL:payload("RL"),aggregate:sha256(chunks),wires};
}
function compare(data,cholesky,sha256){
  return [false,true].map(s=>fit(data,s,cholesky,sha256));
}
module.exports={compare};
if(require.main===module){
  const data=require("./read.cjs").load(process.argv[2]);
  const {cholesky}=require("../cached.cjs"),{sha256}=require("../arrays.cjs");
  console.log(JSON.stringify(compare(data,cholesky,sha256),null,2));
}
