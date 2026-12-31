'use strict';
const {check,good}=require('./sv_form.cjs');
const {weights}=require('./bp_weights.json');
const ids=Array.from({length:16},(_,i)=>i);
function design(){
  const w=weights.slice(0,4).map(t=>t.slice());
  const row=f=>ids.map(i=>f(i>>2,i&3));
  w.push(row((h,d)=>[0,2,1,1][(d-h+4)%4]));
  w.push(row((x,g)=>x===g?4:x<g?0:2));
  w.push(row((y,g)=>y===g?4:y<g?1:3));
  w.push(row((h,a)=>(h+[0,3,1,0][a])%4));
  check(good(w),'bank');return w;
}
const read=(w,r,a,b)=>w[r][w[b][w[a][0]]];
function step(x,y,h,gx,gy,w,vertical=false){
  check([x,y,h,gx,gy].every(i=>Number.isInteger(i)&&i>=0&&i<4),'state');
  const dx=read(w,5,x,gx),dy=read(w,6,y,gy);
  const d=vertical?(dy!==4?dy:dx):(dx!==4?dx:dy);
  const a=d===4?3:read(w,4,h,d);
  return [a,read(w,7,h,a)];
}
module.exports={design,step,read};
if(require.main===module)process.stdout.write(JSON.stringify({motor:design()})+'\n');
