'use strict';
// Operations are interpreted exactly, with signed rational accumulators.
const {init,plans}=require('./ap_weights.json');
const {body,ask,norm,split,check,good}=require('./sv_form.cjs');
const CAP=10n**120n;
function gcd(a,b){if(a<0n)a=-a;while(b)[a,b]=[b,a%b];return a}
function ratio(a,b){
  if(!b)return null;
  if(b<0n){a=-a;b=-b}
  const d=gcd(a,b);a/=d;b/=d;
  if(a>CAP||a< -CAP||b>CAP)return null;
  return [a,b];
}
function op(t,x,y){
  if(!x||!y)return null;
  const [a,b]=x,[c,d]=y,u=a*d,v=b*c;
  switch(t){
    case 0:return ratio(u+v,b*d);
    case 1:return ratio(u-v,b*d);
    case 2:return ratio(a*c,b*d);
    case 3:return ratio(u,v);
    case 4:return ratio(u>v?u-v:v-u,b*d);
    case 5:return ratio(u>v?u:v,u>v?v:u);
    default:throw Error('operator');
  }
}
const pack=r=>r?r[0]+'/'+r[1]:null;
const exact=(p,y)=>p!==null&&p===String(y)+'/1';
function sequence(nums,acts){
  const n=nums.length;
  check(n>=2&&acts.length===n-1,'length');
  const fold=(t,ns)=>ns.reduce((a,b)=>op(t,a,b));
  const prefix=nums.slice(0,-1),suffix=nums.slice(1),last=nums[n-1];
  let z=nums[0],i=nums[0],subtotal=[0n,1n],sign=0;
  for(let j=1;j<n;j++){
    const w=acts[j-1],v=nums[j];
    z=op(w,z,v);
    if(w<2){subtotal=op(sign,subtotal,i);sign=w;i=v}
    else i=op(w,i,v);
  }
  const left=op(2,nums[0],nums[1]),tail=fold(2,suffix);
  return [z,fold(0,nums),op(4,nums[0],fold(0,suffix)),fold(2,nums),fold(5,nums),op(sign,subtotal,i),
    op(4,fold(0,prefix),last),op(2,fold(0,prefix),last),
    fold(0,[left,...nums.slice(2)]),n===2?left:op(4,left,fold(0,nums.slice(2))),
    op(0,nums[0],tail),op(4,nums[0],tail),
    fold(2,[op(0,nums[0],nums[1]),...nums.slice(2)]),fold(2,[op(4,nums[0],nums[1]),...nums.slice(2)]),
    op(acts[0],nums[0],nums[1]),op(acts.at(-1),nums[n-2],last)].map(pack);
}
const cue=/\b(?:(add(?:s|ed|ing)?|plus|additional|more|another|bought|buy(?:s|ing)?|received?|receives?|gained?|gains?|found|gets?|got|won|earned?|earns?|collect(?:s|ed)?|increased?|increases?|grew|grows?|acquired?|gather(?:ed|s)?|deposited?)|(lost|loses?|spent|spends?|sell(?:s|ing)?|sold|gave|gives?|donated?|donates?|ate|eats?|removed?|removes?|take(?:s)?|took|used?|uses?|subtract(?:ed|s)?|minus|decreased?|decreases?|consumed?|consumes?|paid|broke|returned|stolen|discarded?|less|fewer|wasted?|fell|withdrew|withdraws?)|(times|per|each|every|apiece|multipl(?:y|ies|ied)|product|twice|doubled|tripled|rate)|(divided?|divides?|splits?|shared?|distributes?|distributed|equally|evenly|among|between|partitioned?|ratio))\b/g;
const strong=/^(?:add|plus|subtract|minus|multipl|times|divid)/;
function action(between,after,fallback){
  const part=between.split(/[.;!?]/).at(-1);
  const hit=[...part.matchAll(cue)].at(-1);
  if(hit)return [hit[1]?0:hit[2]?1:hit[3]?2:3,strong.test(hit[0])&&!hit[0].startsWith('additional')];
  if(/\b(?:equally|evenly|each gets)\b/.test(after))return [3,false];
  if(/\b(?:times|each|apiece|per)\b/.test(after))return [2,false];
  return [fallback,false];
}
function observe(t,mode='full',protect=true){
  const [B,Q]=split(t),b=norm(B),q=mode==='body'?'':norm(Q);
  const e=body(b),f=mode==='literal'?0:ask(q,e);
  const s=(b+' '+q).replace(/(?<=\d),(?=\d{3}\b)/g,'')
    .replace(/\b(?:twice|double[ds]?)\b/g,'2 times').replace(/\btriple[ds]?\b/g,'3 times')
    .replace(/\b(?:one |a )?half\b/g,'1/2').replace(/\b(?:one|a) dozen\b/g,'12')
    .replace(/(\d)\s*percent\b/g,'$1%');
  const m=[...s.matchAll(/\d+(?:\.\d+)?(?:\/\d+|%)?/g)];
  if(m.length<2||m.length>12||m.some(o=>o[0].length>22))return null;
  const nums=[],acts=[],locks=[];
  const fallback=f===1?1:f===3?3:f===2||e===2?2:e===1?1:0;
  for(const [j,a] of m.entries()){
    const [v,k]=a[0].replace('%','').split('/'),[u,w='']=v.split('.');
    const r=ratio(BigInt(u+w),10n**BigInt(w.length)*BigInt(k||'1')*(a[0].endsWith('%')?100n:1n));
    if(!r)return null;
    nums.push(r);
    if(j>0){
      const prev=m[j-1];
      const before=s.slice(prev.index+prev[0].length,a.index);
      const after=s.slice(a.index+a[0].length,m[j+1]?.index).split(/[.;!?]/)[0];
      const [code,explicit]=action(before,after,j===m.length-1?fallback:0);
      acts.push(code);locks.push(explicit);
    }
  }
  const row=Math.min(7,nums.length+2),col=init[f][init[e][0]];
  const raw=sequence(nums,acts),base=init[row][col];
  const values=protect&&locks.some(Boolean)?Array(16).fill(raw[0]):raw;
  const fb=values[base]===null?1:base;
  if(values[fb]===null)return null;
  return {nums:nums.map(pack),acts,locks,events:[e,f],row,col,values,fb};
}
const read=(x,k)=>x?(x.values[k]??x.values[x.fb]):null;
const vote=(x,w)=>x?read(x,w[x.row][x.col]):null;
check(good(init)&&plans.length===16,'table');
module.exports={init,plans,observe,read,vote,sequence,ratio,pack,exact,check,good};
