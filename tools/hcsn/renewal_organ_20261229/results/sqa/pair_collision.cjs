'use strict';
const {bounds}=require('./row_clock.cjs');
const fs=require('node:fs'),crypto=require('node:crypto');
function check(v,msg){if(!v)throw Error(msg)}
function step(p,[B,A],b,e,f){
 const {Q}=p,[u,v,w,x,y]=p.mat[b],h=Q>>1;
 const F=(n,r)=>Math.min(Q,Math.max(0,Math.floor((n+h)/Q)+r));
 return [F(u*B+v*A,w+e),F(x*A,y+f)];
}
function write(p,state,s,e){return step(p,step(p,state,1-s,e,e),s,e,e)}
function trace(p,depth,word,noise){
 let state=[p.Q>>1,p.cold];
 for(let t=0;t<2*depth;t++){
  const b=((word>>(t>>1))&1)^(1-(t&1)),e=noise[2*t],f=noise[2*t+1];
  check([e,f].every(x=>[-1,0,1].includes(x)),'noise');
  state=step(p,state,b,e,f);
 }
 return state;
}
// Search heuristic only. Every delivered witness is replayed with independent B,A errors.
function find(p,d,i,j,x,y){
 function paths(word,a,reverse){
  let n=Array(4*d).fill(-1),inc=Array.from({length:2*d},(_,k)=>reverse?2*d-1-k:k);
  for(let m of [...inc,...inc]){
   let end=trace(p,d,word,n);
   if(end[1]===a)break;
   n[2*m+1]++;
  }
  let lo=trace(p,d,word,n);
  check(lo[1]===a,'target A');
  let hi=trace(p,d,word,n.map((z,k)=>k%2?z:1));
  return {n,lo:lo[0],hi:hi[0]};
 }
 for(let a=x;a<=y;a++)for(let dir of [false,true]){
   let l=paths(i,a,dir),r=paths(j,a,dir),b=Math.max(l.lo,r.lo);
   if(b>Math.min(l.hi,r.hi))continue;
   let out=[];
   for(let [word,s] of [[i,l],[j,r]]){
    const n=s.n;
    for(let k=0;k<4*d;k++){
      if(trace(p,d,word,n)[0]===b)break;
      n[2*(k>>1)]++;
    }
    let end=trace(p,d,word,n);
    check(end[0]===b&&end[1]===a,'target B,A');
    out.push({word,noise:n});
   }
   return {depth:d,state:[b,a],out};
 }
}
function collide(p,limit=13,same=8){
 let start=[p.Q>>1,p.cold],boxes=[[start,start]];
 for(let d=1;d<=limit;d++){
  boxes=[0,1].flatMap(s=>boxes.map(([a,b])=>[write(p,a,s,-1),write(p,b,s,1)]));
  if(d<same)continue;
  let order=boxes.map(([a,b],i)=>[a,b,i]).sort((u,v)=>u[0][1]-v[0][1]);
  for(let k=0;k<order.length;k++){
   let [[l,x],[h,y],i]=order[k];
   for(let t=k+1;t<order.length&&order[t][0][1]<=y;t++){
    let [[m,u],[n,v],j]=order[t];
    if(m<=h&&l<=n&&(i>>>(d-same))!==(j>>>(d-same))){
     let a=find(p,d,i,j,u,Math.min(y,v));
     if(a)return a;
    }
   }
  }
 }
 return null;
}
function audit(){
 const rows=[],missing=[],examples=[];
 for(let bits=1;bits<=17;bits++){
  let list=[],count={};
  for(let z=-64;z<=64;z++){
    const p=bounds((1<<bits)-1,z,8,1),w=collide(p);
    if(!w){missing.push({bits,z});continue}
    const {depth,state,out}=w;
    check((out[0].word>>>(depth-8))!==(out[1].word>>>(depth-8)),'distinct suffix');
    for(let x of out)check(trace(p,depth,x.word,x.noise).join()===state.join(),'bad witness');
    list.push({z,...w});
    count[w.depth]=(count[w.depth]||0)+1;
    if(bits===17&&[-64,-18,0,64].includes(z))examples.push({bits,z,...w});
  }
  rows.push({bits,count,sha256:crypto.createHash('sha256').update(JSON.stringify(list)).digest('hex')});
 }
 return {rows,missing,examples};
}
module.exports={step,write,trace,collide};
if(require.main===module)console.log(JSON.stringify(audit()));
