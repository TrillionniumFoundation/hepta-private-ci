"use strict";
const {V,orders,by,counts,add,need,unique,mean,prob,summarize,score}=require("./token_fit.cjs");
const {sha256,utf8}=require("./arrays.cjs");
const signature=0x31465048, epoch=1;
function canonical(m,keep=orders){
  const rows=[];
  for(const [key,r] of m){
    const x=key===""?[]:key.split(",").map(Number);
    if(!keep.includes(x.length))continue;
    for(const [y,n] of r.t)rows.push([x.length,...x,y,n]);
  }
  return rows.sort((a,b)=>{for(let j=0;j<a.length;j++)if(a[j]!==b[j])return a[j]-b[j];return 0});
}
function packet(m,owner,roster,keep=orders){
  const rows=canonical(m,keep);
  const body=rows.flat(),buf=new Uint8Array(52+4*body.length),view=new DataView(buf.buffer);
  [signature,epoch,owner,V,rows.length].forEach((x,i)=>view.setUint32(i*4,x,true));
  buf.set(roster,20);
  body.forEach((x,i)=>view.setUint32(52+4*i,x,true));
  return buf;
}
function readPacket(bytes,roster,keep){
  const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.length);
  let p=0;
  function get(){const x=v.getUint32(p,true);p+=4;return x;}
  need(get()===signature&&get()===epoch,"epoch");
  const owner=get();need(owner<roster.length&&get()===V,"identity");
  const n=get();need(bytes.slice(20,52).every((x,j)=>x===roster[owner][j]),"roster");
  p=52;
  const m=new Map();
  for(let i=0;i<n;i++){
     const k=get();need(keep.includes(k),"order");
     const a=Array.from({length:k},get),y=get(),number=get();
     need(number>0&&a.concat(y).every(j=>j<V),"value");
     add(m,a.join(","),y,number);
  }
  need(p===bytes.length&&sha256(packet(m,owner,roster[owner],keep))===sha256(bytes),"canonical");
  return {owner,m};
}
function receiver(roster,commitments,keep){
  const staged=new Map();
  let current=null;
  return {accept(packet){
    const {owner,m}=readPacket(packet,roster,keep),hash=sha256(packet);
    need(commitments[owner]===hash,"content conflict");
    if(staged.has(owner))return false;
    staged.set(owner,m);
    return true;
  },publish(){
    if(staged.size!==roster.length)return false;
    const merged=new Map();
    for(const table of staged.values())for(const [x,{t}] of table)for(const [y,n]of t)add(merged,x,y,n);
    current=merged;return true;
  },read:()=>current};
}
function exercise(cal,rows,central,cfg,keep){
   const blocks=Array.from(by(cal,r=>r.project).values());
   const rosters=blocks.map(b=>Uint8Array.from(sha256(utf8(JSON.stringify([b[0].project,unique(b.map(z=>z.source)).sort(),keep]))).match(/../g),x=>parseInt(x,16)));
   const packets=blocks.map((b,i)=>packet(counts(b),i,rosters[i],keep));
   const commitments=packets.map(sha256);
   const centralMap=JSON.stringify(canonical(central,keep));
   const expected=rows.map(r=>prob(summarize(central,r.x,r.y),cfg));
   let byteCount=0,replays=0,verified=0,invalidRejected=0;
   for(let i=0;i<blocks.length;i++){
     const node=receiver(rosters,commitments,keep);
     const send=j=>{if(j!==i)byteCount+=packets[j].length;return node.accept(packets[j])};
     const late=(i+1)%9;
     for(let j=0;j<9;j++){const t=(i+8-j)%9;if(t!==late)need(send(t),"first");}
     need(!send((i+2)%9)&&!node.publish()&&node.read()===null,"retry or partial");
     replays++;
     for(const j of [4,20,packets[i].length-4]){
       const conflict=packets[i].slice();conflict[j]^=2;
       let ok=false;
       try{node.accept(conflict)}catch(e){ok=true;invalidRejected++}
       need(ok,"bad packet");
     }
     need(send(late)&&node.publish(),"missing retry");
     const m=node.read();
     need(JSON.stringify(canonical(m,keep))===centralMap,"not equal");
     rows.forEach((r,j)=>{need(Object.is(prob(summarize(m,r.x,r.y),cfg),expected[j]),"probability");verified++;});
   }
   const payload=packets.map(p=>p.length),total=payload.reduce((x,y)=>x+y,0);
   return {keep,commitments,payload,total,nineNodeAllToAll:total*8,includingOneDuplicatePerReceiver:byteCount,
      replays,verified,invalidRejected,physicalTransfers:0,appliedVersions:1};
}
module.exports={exercise,packet,readPacket,canonical,receiver};
