'use strict'
// Original renewal kinetics from results/blocks/streaming/time_stream.cjs.
// The last eight decisions are decoded from A only. B is propagated for cross-checks.
function must(x,s){if(!x)throw Error(s)}
function coefficients(d=0.525){
 return [-32,32].map(pre=>{
  const x=.825-pre,y=Math.max(0,x),z=Math.exp(-y),u=-Math.expm1(-y)
  const call=u*u*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+(640/3711)*(y*Math.exp(-4*y)-u)
  const put=(1+3*y)*Math.exp(-3*y),hit=x>=0?(.625+.5*y)*z*z:1-.375*Math.exp(2*x)
  const f=.5+hit,r=.5/f,b=.75,t=Math.exp(-b*d),w=Math.exp(-f*d)
  const level=(3*Math.min(1,Math.max(0,call))+9*put+4*r*hit)/16
  const g=.1875*hit*(t-w)/(f-b)
  return [t,g,(1-t)*level-g*r,w,(1-w)*r]
 })
}
function bank(q,d=.525){return coefficients(d).map(row=>row.map(x=>Math.floor(q*x+.5)))}
function step(q,[B,A],[u,v,w,x,y],drift=0){
 const F=t=>Math.min(q,Math.max(0,Math.floor(t/q+.5)+drift))
 return [F(u*B+v*A+w*q),F(x*A+y*q)]
}

function coeff(Q,z){
 const dt=.05+.95/(1+Math.exp(-z/64))
 return bank(Q,dt)
}
function bounds(Q,z,depth,r){
 const mat=coeff(Q,z)
 function once(a,b,noise){
  let m=mat[b]
  return Math.min(Q,Math.max(0,Math.floor((m[3]*a+Math.floor(Q/2))/Q)+m[4]+noise))
 }
 function pass(a,b,e){return once(once(a,1-b,e),b,e)}
 let cold=Q
 while(true){
   let u=pass(cold,0,0)
   if(u===cold)break
   cold=u
 }
 let L=cold,H=cold
 for(;;){
  let l=Math.min(L,pass(L,0,-r),pass(L,1,-r)),h=Math.max(H,pass(H,0,r),pass(H,1,r))
  if(l===L&&h===H)break
  L=l;H=h
 }
 let rows=[[L,H]],gaps=[]
 for(let j=0;j<depth;j++){
   rows=[0,1].flatMap(b=>rows.map(([l,h])=>[pass(l,b,-r),pass(h,b,r)]))
   gaps.push(Math.min(...rows.slice(1).map((u,i)=>rows[i][0]-u[1])))
 }
 let cuts=rows.slice(1).map((u,i)=>Math.floor((rows[i][0]+u[1])/2))
 let margin=gaps.at(-1)
 return {Q,z,depth,r,mat,cold,L,H,gaps,rows,cuts,margin}
}
function pick(q,d,r){
 let results=[]
 for(let z=-64;z<=64;z++)results.push(bounds(q,z,d,r))
 results.sort((a,b)=>b.margin-a.margin||Math.abs(a.z)-Math.abs(b.z)||a.z-b.z)
 return results[0]
}
function collide(p,dmax=17){
 const {Q,z,depth,r,cold,mat}=p,half=Q>>1
 function pass(a,b,e){
  for(let j of [1-b,b]){
   const row=mat[j]
   a=Math.max(0,Math.min(Q,Math.floor((row[3]*a+half)/Q)+row[4]+e))
  }
  return a
 }
 let list=[[cold,cold,0]]
 for(let d=1;d<=dmax;d++){
   let w=1<<(d-1)
   list=[0,1].flatMap(b=>list.map(([l,h,c])=>[pass(l,b,-r),pass(h,b,r),c+b*w]))
   if(d<depth)continue
   const v=list.slice().sort((a,b)=>a[0]-b[0])
   let top=null
   for(let row of v){
     if(top&&row[0]<=top[1]&&(row[2]>>>(d-depth))!==(top[2]>>>(d-depth)))return {d,z,x:row[0],v:[top,row]}
     if(!top||row[1]>top[1])top=row
   }
 }
 return null
}
function decoder(p){
 const {Q,z,r,L,H,mat,depth}=p
 const half=Q>>1
 function one(a,b){let g=mat[b];return Math.min(Q,Math.floor((g[3]*a+half)/Q)+g[4]+r)}
 const ceiling=one(one(H,0),1)
 function inverse(a,b){
   let g=mat[b]
   return Math.max(0,Math.floor(((a-g[4]-r)*Q-half+g[3]-1)/g[3]))
 }
 function decode(input){
  let x=input,n=0
  for(let j=0;j<depth;j++){
   let bit=+(x<=ceiling)
   n=2*n+bit
   x=Math.max(L,inverse(inverse(x,bit),1-bit))
  }
  return n
 }
 return {decode,ceiling}
}
function write(p,x,s,e=0,f=0){
 return step(p.Q,step(p.Q,x,p.mat[1-s],e),p.mat[s],f)
}
module.exports={pick,bounds,step,coeff,collide,decoder,write}
