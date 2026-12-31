'use strict';
const {bounds,collide}=require('./row_clock.cjs');
const {step}=require('./pair_collision.cjs');
function cap(bits){
 let Q=(1<<bits)-1,max=0,aMax=0,first;
 for(let z=-64;z<=64;z++){
   let p=bounds(Q,z,8,1),values=[];
   for(let s of [0,1])for(let n of [0,Q]){
      let [b,a]=step(p,[n,n],1-s,0,0),[u,v,w,x,y]=p.mat[s];
      // Before the final disturbance and clamping.
      values.push([Math.floor((u*b+v*a+(Q>>1))/Q)+w,Math.floor((x*a+(Q>>1))/Q)+y]);
   }
   let axes=[0,1].map(k=>{let v=values.map(x=>x[k]);let lo=Math.min(...v),hi=Math.max(...v);
     return {lo,hi,count:Math.ceil((hi-lo+1)/3)}});
   const c=axes[0].count*axes[1].count;
   if(c>max){max=c;first={z,axes}}
   aMax=Math.max(aMax,axes[1].count);
 }
 return {bits,max,aMax,first};
}
if(require.main===module){
 let rows=Array.from({length:11},(_,j)=>cap(j+1));
 if(rows.some(x=>x.bits<=6&&x.max>=256 || x.bits<=10&&x.aMax>=256))throw Error('cap');
 let p=bounds(127,-64,8,1);
 console.log(JSON.stringify({rows,cold:p.cold,mat:p.mat}));
}
