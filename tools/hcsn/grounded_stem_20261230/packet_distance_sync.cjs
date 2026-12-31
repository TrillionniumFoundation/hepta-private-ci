'use strict';
// Seven-word self-synchronizing address. No authority to execute a decoded ID.
const tags=[0,1,2,3,2,1,0];
const legal=a=>Number.isInteger(a)&&a>=1&&a<=1017;
const word=w=>Number.isInteger(w)&&w>=0&&w<=31;
function T(x){return ((x&3)<<1)^((x>>2)*3);}
function times(x,j){while(j-->0)x=T(x);return x;}
function symbol(d,k){
  let v=0;
  for(let i=0;i<4;i++)v^=times(d[i],i*k);
  return v;
}
function encode(address){
  if(!legal(address))throw new RangeError('address');
  const d=[address&7,(address>>3)&7,(address>>6)&7,address>>9];
  for(let k=0;k<3;k++)d.push(symbol(d,k));
  return d.map((x,j)=>x+8*tags[j]);
}
function decodeAt(words,start){
  let tagsWrong=0;
  for(let j=0;j<7;j++){
    const w=words[start+j];
    if(!word(w))return null;
    if((w>>3)!==tags[j]&&++tagsWrong>=2)return null;
  }
  const d=[words[start]&7,words[start+1]&7,words[start+2]&7,words[start+3]&7];
  const diff=symbol(d,0)^(words[start+4]&7);
  // With <=1 bad word the low data are intact or exactly one received
  // digit needs to be XORed with 'diff'. Always verify the full word.
  for(let k=-1;k<(diff?4:0);k++){
    if(k>=0)d[k]^=diff;
    const a=d[0]+8*d[1]+64*d[2]+512*d[3];
    if(k>=0)d[k]^=diff;
    if(!legal(a))continue;
    const c=encode(a);
    let errors=0;
    for(let j=0;j<7;j++){
      if(c[j]!==words[start+j]&&++errors>1)break;
    }
    if(errors<=1)return {address:a,changed:errors===1};
  }
  return null;
}
function decode(words){
  return Array.isArray(words)&&words.length===7?decodeAt(words,0):null;
}
function scan(words){
  if(!Array.isArray(words))throw new TypeError('array of observed words required');
  const packets=[];
  for(let i=0;i+7<=words.length;){
    const p=decodeAt(words,i);
    if(p){packets.push({start:i,...p});i+=7;}else i++;
  }
  return packets;
}
if(typeof module!=='undefined')module.exports={encode,decode,scan};
