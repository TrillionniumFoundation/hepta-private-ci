'use strict';
// Five protected five-bit words. A separate physical flush can be checked
// only when its observed value is available. No actions or table writes.
const word=x=>Number.isInteger(x)&&x>=0&&x<32;
const valid=a=>Number.isInteger(a)&&a>=1&&a<=1017;
function T(v){return ((v&15)<<1)^((v>>4)*5);}
function encode(address){
  if(!valid(address))throw new RangeError('address');
  const a=address&31,b=address>>5,t=T(b);
  return [a,b,a^b,a^t,a^T(t)];
}
function encodeWire(address){return [...encode(address),31];}
// Online state is one integer. The caller supplies the current position.
// -1 is sticky rejection. State 0 is a valid prefix. There is no early commit.
function take(state,index,w){
  if(!word(w)||!Number.isInteger(state)||state<0||!Number.isInteger(index))return -1;
  if(index===0)return state===0?w:-1;
  if(index===1)return state<32?state+32*w:-1;
  if(index===2)return state<1024?state+1024*w:-1;
  if(index===3){
    if(state>=32768)return -1;
    let a=state&31,b=(state>>5)&31;
    const p=a^b^(state>>10),q=a^T(b)^w;
    if(p&&q){
      if(q===p)a^=p;
      else if(q===T(p))b^=p;
      else return -1;
    }
    const address=a+32*b;
    return valid(address)?address+((p||q)?1024:0):-1;
  }
  if((index!==4&&index!==5)||state>=2048||!valid(state&1023))return -1;
  const expected=index===4?((state&31)^T(T((state>>5)&31))):31;
  if(w===expected)return state;
  return state>=1024?-1:state+1024;
}
function finish(state){
  if(!Number.isInteger(state)||state<1||state>=2048||!valid(state&1023))return null;
  return {address:state&1023,changed:state>=1024};
}
function scan(words,n){
  if(!Array.isArray(words)||words.length!==n)return null;
  let s=0;
  for(let i=0;i<n;i++)s=take(s,i,words[i]);
  return finish(s);
}
const decode=words=>scan(words,5),decodeWire=words=>scan(words,6);
const api={T,encode,encodeWire,decode,decodeWire,take};
if(typeof module!=='undefined')module.exports=api;
