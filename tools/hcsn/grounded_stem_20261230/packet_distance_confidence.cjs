'use strict';
// Integer interval input in units of 1e-7. No floating threshold comparison.
const {encode}=require('./packet_distance_sync.cjs');
const MU=210201,LEVEL=100000,tags=[0,1,2,3,2,1,0];
const small=x=>Number.isInteger(x)&&Math.abs(x)<=1e9;
const word=x=>Number.isInteger(x)&&x>=0&&x<32;
function observe(scores,budget){
  if(!Array.isArray(scores)||scores.length!==5||!Array.isArray(budget)||budget.length!==5)return null;
  let value=0,mask=0;
  for(let i=0;i<5;i++){
    const y=scores[i],b=budget[i];
    if(!small(b)||b<0)return null;
    if(y===null)continue; // A known missing bit in an otherwise timed readout.
    if(!small(y)||Math.abs(y)+b<MU)return null;
    if(Math.abs(y)>Math.max(LEVEL,b-MU)){
      mask|=1<<i;
      if(y>0)value|=1<<i;
    }
  }
  return {value,mask};
}
function history(y,b){
  if(!small(y)||!small(b)||b<0)return null;
  const cold=y-b<=-2470000,ready=y+b>=2930000;
  return cold===ready?null:cold&&y<=0?'cold':ready&&y>0?'ready':null;
}
function alignments(n) {
 const patterns={};
 function rec(pos,cost,path){
   if(path.length===n){const k=path.join(",");if(!(k in patterns)||patterns[k].cost>cost)patterns[k]={cost,path};return;}
   rec(pos+1,cost,path.concat(pos));
   if(cost<2){
     rec(pos+1,cost+1,path);
     rec(pos,cost+1,path.concat(-1));
   }
 }
 for(let st=0;st<n;st++)rec(st,0,[]);
 return Object.values(patterns);
}

const paths=alignments(7).map(({cost,path})=>{
  const A=[0,0,0],label=path.map((x,j)=>{
    if(x<0)return 0;
    if(x%7===j)A[Math.floor(x/7)]|=1<<j;
    return (tags[x%7]^tags[j])<<3;
  });
  const aligned=A.find(v=>v.toString(2).replaceAll('0','').length>=4)||0;
  return {cost,label,aligned};
});
const equations=Array.from({length:7},()=>[0,0,0]);
for(let j=0;j<10;j++)encode(1<<j).forEach((s,i)=>{
  for(let b=0;b<3;b++)if(s>>b&1)equations[i][b]|=1<<j;
});
// Project the binary linear code onto all 128 sets of aligned words.
// Every nonzero 10-bit difference occurs between two permitted addresses.
const support=[];
for(let a=1;a<1024;a++){
  const bits=new Uint8Array(7);
  for(let j=0;j<10;j++)if((a>>j)&1){
    const code=encode(1<<j);
    for(let i=0;i<7;i++)bits[i]^=code[i]&7;
  }
  support.push(bits);
}
function distances(M){
  const d=new Uint8Array(128);d.fill(8);
  for(const v of support){
    let zero=0;
    for(let j=0;j<7;j++)if(!(v[j]&M[j]))zero|=1<<j;
    d[zero]=0;
  }
  for(let a=127;a;a--)if(d[a]===0)for(let b=1;b<=64;b<<=1)if(a&b)d[a-b]=0;
  for(let a=1;a<128;a++)if(d[a])for(let b=1;b<=64;b<<=1)if(a&b)d[a]=Math.min(d[a],1+d[a-b]);
  return d;
}
function seven(v){return Array.isArray(v)&&v.length===7&&Array.from(v).every(word);}
function checkPolicy(M,edits=2,aligned=false){
  if(!seven(M)||![0,1,2].includes(edits)||typeof aligned!=='boolean')throw Error('mask or profile');
  const d=distances(M);
  let radius=Math.min(1,edits,d[127]-1-edits);
  if(!aligned)for(const p of paths){
    if(radius<0||p.cost>edits)continue;
    let m=0;
    for(let i=0;i<7;i++)if(p.label[i]&M[i])m++;
    radius=Math.min(radius,d[p.aligned]+m-1-(edits-p.cost));
  }
  return {projected:d[127],radius:Math.max(-1,radius)};
}
// Solve retained binary equations after omitting a possible bad word.
// 10 unknown address bits and a single right-hand bit in each row.
function solve(M,Y,omit){
  const pivots=new Uint16Array(10);
  for(let j=0;j<7;j++){
    if(j===omit)continue;
    if((((tags[j]<<3)^Y[j])&M[j]&24)!==0)return 0;
    for(let b=0;b<3;b++){
      if(!((M[j]>>b)&1))continue;
      let row=equations[j][b]|(((Y[j]>>b)&1)<<10);
      for(let i=0;i<10;i++)if((row>>i)&1){
        if(pivots[i])row^=pivots[i];
        else{pivots[i]=row;row=0;break;}
      }
      if(row)return 0;
    }
  }
  let id=0;
  for(let i=9;i>=0;i--){
    if(!pivots[i])return 0;
    let v=pivots[i]>>10,z=id&pivots[i];
    while(z){v^=1;z&=z-1;}
    id|=v<<i;
  }
  return id>=1&&id<=1017?id:0;
}
function compile(mask,edits=2,aligned=false){
  const policy=checkPolicy(mask,edits,aligned),M=mask.slice(),u=policy.radius;
  function decode(Y){
    if(u<0||!seven(Y))return null;
    for(let j=-1;j<(u?7:0);j++){
      const address=solve(M,Y,j);
      if(!address)continue;
      let differences=0;
      const c=encode(address);
      for(let i=0;i<7;i++)if((c[i]^Y[i])&M[i])differences++;
      if(differences<=u)return {address,differences};
    }
    return null;
  }
  return {...policy,decode};
}
function scan(readings,edits=2){
  if(!Array.isArray(readings)||![0,1,2].includes(edits))throw Error('stream');
  if(Array.from(readings).some(x=>!x||!word(x.mask)||!word(x.value)))throw Error('invalid observation');
  const output=[],cache=new Map();
  for(let j=0;j+7<=readings.length;){
    const row=readings.slice(j,j+7);
    const m=row.map(x=>x.mask),key=m.join(',');
    if(!cache.has(key)){
      if(cache.size===8)cache.delete(cache.keys().next().value);
      cache.set(key,compile(m,edits,false));
    }
    const decoder=cache.get(key),r=decoder.decode(row.map(x=>x.value));
    if(r){output.push({start:j,...r});j+=7;}
    else j++;
  }
  return output;
}
module.exports={observe,history,checkPolicy,compile,scan};
