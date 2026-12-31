'use strict';
const DATA=__PAYLOAD__;
const N=11,M=128,K=N*M,D=2560,L=38,P=7,BASE=128,F=Math.fround;
const scale=F(4096/Math.sqrt(L)),symbols="0123456789";
const width={add:5,sub:5,mul:8,role:5},offset={add:5,sub:10,mul:15,role:0};
const operation=x=>x==="add"||x==="sub"||x==="mul";
const number=x=>typeof x==="string"&&x.length>=1&&x.length<=32&&/^[0-9]+$/.test(x);
const guard=x=>{if(!x)throw Error("weight or digit constraint")};
const digits=/^(0|[1-9][0-9]{0,30})$/;
const opNames=["stop","add","diff","mul","div"];
const zh={stop:"拒答",add:"相加",diff:"非负差",mul:"相乘",div:"整除"};
__FLOW__
__SCHED__
__ALGO__
const image=Uint8Array.from(atob(DATA.raw),x=>x.charCodeAt(0));
const parentImage=new Float32Array(image.buffer);
guard(parentImage.length===23*K&&new Uint8Array(new Uint32Array([1]).buffer)[0]===1);
function program(mask){
  guard(Number.isInteger(mask)&&mask>=0&&mask<512);
  const w=parentImage.slice(), u=new Uint32Array(w.buffer);
  let known=180,transfer=-307,count=0;
  DATA.patches.forEach((p,i)=>{
    if((mask>>i)&1){
      known+=p.old;transfer+=p.fresh;
      for(const [idx,t] of p.words){guard(idx<5*K && u[idx]!==t);u[idx]=t;count++}
    }
  });
  return {known,transfer,count,w};
}
function role(w,i,j){
  guard(Number.isInteger(i)&&i>=0&&i<N&&Number.isInteger(j)&&j>=0&&j<M);
  const z=Array.from(logits(w,"role",i,j));
  guard(z.every(x=>isFinite(x)&&Math.abs(x)>.9)&&z.filter(x=>x>0).length===1);
  return {key:opNames[z.findIndex(x=>x>0)],z};
}
function task(w,i,j,a,b){
  const r=role(w,i,j);
  const reader=(op,x,y,c)=>{
    const z=logits(w,op,+x,Number(c+y));
    guard(z.every(v=>isFinite(v)&&Math.abs(v)>.9));
    return decode(z)
  };
  const cell={run:(op,x,y)=>routeColumns(reader,op,x,y)};
  const valid=digits.test(a)&&digits.test(b);
  const result=r.key==="stop"||!valid?null:useCell(cell,r.key,a,b);
  return {...r,valid,result};
}
