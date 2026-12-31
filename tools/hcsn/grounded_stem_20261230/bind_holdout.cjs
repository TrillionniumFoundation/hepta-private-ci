"use strict";
// The post-freeze commit ID is the only input to this deterministic held-out generator.
const c=require("node:crypto"),a=require("node:assert/strict");
function make(seed){
  a.match(seed,/^[a-f0-9]{40}$/);
  let t=0;
  const draw=n=>c.createHash("sha256").update("last-role-bind-v1/"+seed+"/"+(t++)).digest().readUInt32LE(0)%n;
  const sign=()=>draw(2)?1:-1, amp=()=>.5+draw(32769)/65536;
  const rows=[];
  function append(group,events){
    a.ok(events.length<=1024);rows.push({group,events});
  }
  const wait=n=>Array.from({length:n},()=>[0,0]);
  const pulse=(j,v)=>j?[0,v]:[v,0];
  for(let i=0;i<128;i++){
    const j=i%2,s=i%8,gap=[0,1,511,512,draw(513),draw(513),512,draw(513)][s];
    const delay=[63,0,draw(64),63,draw(64),63,0,draw(64)][s];
    const h=wait(draw(12));
    for(let p=0,n=1+draw(15);p<n;p++){
      h.push(pulse(j,sign()*amp()),...wait(draw(12)));
    }
    const x=i%3===0?.5:amp(),y=i%5===0?.5:amp();
    for(const u of [-x,x])for(const v of [-y,y]){
      const list=[...h,pulse(j,u),...wait(gap),pulse(1-j,v),...wait(delay)];
      append("binary",list);
    }
    if(i%4===0)append("missing",h);
    if(i%4===1)append("late",[...h,pulse(j,x),pulse(1-j,-y),...wait(64+draw(232))]);
    if(i%4===2)append("gap",[...h,pulse(j,x),...wait(513+draw(100)),pulse(1-j,y)]);
    if(i%4===3)append("scope",i%8===3?[...h,[x,-y]]:[...h,pulse(1-j,y),pulse(j,-x)]);
  }
  // Including 16 controls involving low amplitude, and the zero-length stream.
  for(let k=0;k<16;k++)append("small",[[sign()*amp(),0],[0,sign()*(.5-(1+draw(8191))/65536)]]);
  append("missing",[]);
  return rows;
}
module.exports={make};
if(require.main===module){
  const rows=make(process.argv[2]);
  for(const row of rows)console.log(JSON.stringify(row));
}
