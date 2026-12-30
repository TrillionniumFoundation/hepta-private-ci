// No side effects. Input two raw little-endian byte streams, Git P4726 then P4725.
export function compare(local,host,digest) {
if(local.length!==host.length||local.length!==8*1151028)throw Error("bad length");
const name={"local_coordinate_sha256":"bfad7775702b865516355ffc15e1cc28a1460d8020e88e79dbb8e71852971eb8","hosted_coordinate_sha256":"d69c08c7d477161f05d1790e7ef56c22e2ae939c4396992b8da277cdbdce0d87"};
let left=new DataView(local.buffer,local.byteOffset,local.byteLength),right=new DataView(host.buffer,host.byteOffset,host.byteLength),assert=b=>{if(!b)throw Error("identity")};
assert(digest(local)===name.local_coordinate_sha256&&digest(host)===name.hosted_coordinate_sha256);
let out=new Uint8Array(local.length),encoded=new DataView(out.buffer);
let cache=new Map(),mask=(1n<<52n)-1n,ones=1n<<52n;
function classify(bits,p){
 const sign=bits>>63n,base=bits&mask,k=Number((bits>>52n)&2047n),tag=sign<<BigInt(p+11);
 if(k===2047)return null;
 if(!k&&!base)return tag;
 let value=base+(k?ones:0n),exponent=(k||1)+52;
 while(value<ones){value<<=1n;exponent--}
 let discard=BigInt(53-p),before=value>>discard,rem=value-(before<<discard);
 if(discard&&((rem<<1n)>(1n<<discard)||((rem<<1n)===(1n<<discard)&&(before&1n))))before++;
 if(before===(1n<<BigInt(p))){exponent++;before>>=1n}
 if(exponent>2098)return null;
 let half=1n<<BigInt(p-1);
 return tag+(BigInt(exponent)*half)+(before-half)
}
let maxRel=0,maxErr=0,maxPair=0,different=0,subnormal=0,nonzero=0,zeroed=0,negative=0,counts=Array(54).fill(0),fraction=Object.fromEntries([24,29,40,46,47,52,53,61].map(n=>[n,{overflow:0,changed:0,new_zero:0}]));
function sample(v,i){
 let value=v.getFloat64(i,true);
 if(!value){if(v.getBigUint64(i,true)!==0n)throw Error('unexpected negative zero');return 0n;}
 if(cache.has(value))return cache.get(value)
 let bits=v.getBigUint64(i,true),word=classify(bits,39),sign=word>>50n?-1:1,exp=Number((word>>38n)&4095n)-1074,amount=Number((word&((1n<<38n)-1n))+(1n<<38n))/2**39;
 let x=sign*amount*2**exp;
 if(!x)zeroed++;
 maxErr=Math.max(maxErr,Math.abs(value-x));maxRel=Math.max(maxRel,Math.abs(value-x)/Math.abs(value));
 cache.set(value,word);return word
}
let even=x=>{let t=Math.round(x);return t-x===.5&&Math.abs(t%2)===1?t-1:t}
for(let i=0;i<local.length;i+=8){
 let x=left.getFloat64(i,true),y=right.getFloat64(i,true),a=sample(left,i),b=sample(right,i);
 assert(a===b);encoded.setBigUint64(i,a,true);
 if(x){nonzero++;subnormal+=Math.abs(x)<2**-1022}
 if(x!==y){different++;maxPair=Math.max(maxPair,Math.abs(x-y));let u=left.getBigUint64(i,true),v=right.getBigUint64(i,true);for(let p=1;p<=53;p++)counts[p]+=classify(u,p)!==classify(v,p)}
 if(!x&&!y)continue;
 for(let [n,f]of Object.entries(fraction)){let z=even(x*2**n),t=even(y*2**n);f.overflow+=Math.max(z,t)>=2**63||Math.min(z,t)<-(2**63);f.changed+=z!==t;f.new_zero+=z===0&&x!==0}
}
let result={n:local.length/8,archiveDistinct:cache.size+1,nonzero,different,maxRel,maxErr,maxPair,subnormal,zeroed,counts:counts.slice(1),fraction,shadowDigest:digest(out)};
return result;
}
