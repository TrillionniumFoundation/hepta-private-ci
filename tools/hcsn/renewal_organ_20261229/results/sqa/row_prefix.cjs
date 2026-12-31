'use strict';
// Read a bounded prefix under the unmodified dynamics. Duration is visible.
const {bounds,collide}=require('./row_clock.cjs');
const {write}=require('./pair_collision.cjs');
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
const apply=(p,r,s)=>[write(p,r[0],s,-1),write(p,r[1],s,1)];
function hull(p,n){
 const start=[p.Q>>1,p.cold],h=[[start,start]];
 for(let i=0;i<n;i++){
   const x=apply(p,h[i],0),y=apply(p,h[i],1);
   h.push([0,1].map(j=>[0,1].map(k=>(j?Math.max:Math.min)(x[j][k],y[j][k]))));
 }
 return h;
}
function decode(p,n,B,A){
 const h=hull(p,n),stack=[[0,0]];
 let word=null,nodes=0;
 while(stack.length){
   const [len,w]=stack.pop();
   let r=h[n-len];nodes++;
   // w is in reverse chronological order when read high bit first.
   for(let j=0;j<len;j++)r=apply(p,r,(w>>j)&1);
   if(B<r[0][0]||B>r[1][0]||A<r[0][1]||A>r[1][1])continue;
   if(len<n)stack.push([len+1,2*w],[len+1,2*w+1]);
   else{
     const v=n>=8?w>>>(n-8):w<<(8-n);
     if(word!==null&&v!==word)return {word:null,nodes};
     word=v;
   }
 }
 return {word,nodes};
}
function prove(p,n){
 const start=[p.Q>>1,p.cold];
 let rows=[[start,start]],out=[];
 for(let t=0;t<=n;t++){
   let min=Infinity,peak=0;
   const suffix=i=>t<8?i<<(8-t):i>>>(t-8);
   for(let i=0;i<rows.length;i++){
     const [l,u]=rows[i];
     for(let j=0;j<i;j++){
       if(suffix(i)===suffix(j))continue;
       const [a,b]=rows[j];
       const dist=Math.max(l[0]-b[0],a[0]-u[0],l[1]-b[1],a[1]-u[1]);
       min=Math.min(min,dist);
     }
     for(let B of [l[0],u[0]])for(let A of [l[1],u[1]]){
       const {word,nodes}=decode(p,t,B,A);
       check(word===suffix(i),'rectangle corner');
       peak=Math.max(peak,nodes);
     }
   }
   check(min>0,'mixed labels in a rectangle');
   out.push({t,gap:t?min:null,corner_peak_nodes:peak});
   if(t<n)rows=[0,1].flatMap(s=>rows.map(r=>apply(p,r,s)));
 }
 return out;
}
function main(){
 const joint=[];
 for(const [bits,z,n]of [[15,-50,8],[16,-50,9],[17,-64,11]]){
   const p=bounds((1<<bits)-1,z,8,1);
   joint.push({bits,z,n,levels:prove(p,n)});
 }
 // For scalar A-only prove insufficiency through explicit intersections
 // of reachable intervals under two monotone steps with unit noise.
 const a11=[];
 for(let z=-64;z<=64;z++){
   const p=bounds(131071,z,8,1),c=collide(p,11);
   check(c&&c.d<=11,'A collision');
   a11.push(c.d);
 }
 return {joint,scalar_clocks_colliding:a11.length};
}
module.exports={hull,decode,prove};
if(require.main===module)console.log(JSON.stringify(main()));
