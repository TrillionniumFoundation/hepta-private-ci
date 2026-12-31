// Local deterministic audit of posterior preservation under partial HCSN editing.
// Run with node history_rls_quota_chain.cjs DIRECTORY_CONTAINING_THE_THREE_TARS
"use strict";
const refs={"137":["basis-parent-137.tar","1890c242a54b4f96446828edbe8d947e2af9ebed",6205440,"012de46ecaf47d330e32b44ad8792b8189777cf58d2cd93c3156d0f9396ddb35"],"311":["basis-parent-311.tar","170630c661eab3bfa3781576a47c93c59017aec0",6205440,"341d3596e6c02d79909438912031ffa5c6ef27c6ee4234453ca64d6e7e6e16b0"],"557":["basis-parent-557.tar","c1b6a7549bce70b17ae8d2ff8c8093f6f25e6a94",6205440,"43a2a786bd26291f092e43a12e60341ae2eede5c59f9a5b3aecfb1c8d210aa74"]};
const {sha1,sha256}=(()=>{
const byteString=s=>Uint8Array.from(s,c=>{if(c.charCodeAt(0)>127)throw Error("ASCII");return c.charCodeAt(0)})
const hex=z=>[...z].map(v=>(v>>>0).toString(16).padStart(8,"0")).join("")
function pad(b,git=false){
 if(typeof b==='string')b=byteString(b)
 const p=byteString(git?"blob "+b.length+"\0":""),n=b.length+p.length
 if(n>=1<<28)throw Error("length")
 const x=new Uint8Array((n+72)&~63);x.set(p);x.set(b,p.length);x[n]=128
 let d=new DataView(x.buffer);d.setUint32(x.length-4,n*8);return d
}
const lr=(v,n)=>(v<<n)|(v>>>(32-n)),rr=(v,n)=>(v>>>n)|(v<<(32-n))
function sha1(x,git=false){
 let z=new Uint32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]),w=new Uint32Array(80),u=pad(x,git)
 for(let i=0;i<u.byteLength;i+=64){
  let [a,b,c,d,e]=z
  for(let j=0;j<80;j++){
   w[j]=j<16?u.getUint32(i+4*j):lr(w[j-3]^w[j-8]^w[j-14]^w[j-16],1)
   let f=j<20?((b&c)|(~b&d))+0x5a827999:j<40?(b^c^d)+0x6ed9eba1:j<60?((b&c)|(b&d)|(c&d))+0x8f1bbcdc:(b^c^d)+0xca62c1d6
   let t=(lr(a,5)+f+e+w[j])|0;e=d;d=c;c=lr(b,30);b=a;a=t
  }
  z[0]+=a;z[1]+=b;z[2]+=c;z[3]+=d;z[4]+=e
 }
 return hex(z)
}
const K=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2])
function sha256(x){
 const z=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64),u=pad(x)
 for(let i=0;i<u.byteLength;i+=64){
  let [a,b,c,d,e,f,g,h]=z
  for(let j=0;j<64;j++){
   if(j<16)w[j]=u.getUint32(i+4*j)
   else{let v=w[j-15],p=w[j-2];w[j]=w[j-16]+(rr(v,7)^rr(v,18)^(v>>>3))+w[j-7]+(rr(p,17)^rr(p,19)^(p>>>10))}
   let t=h+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+K[j]+w[j]
   let q=(rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c))
   h=g;g=f;f=e;e=(d+t)|0;d=c;c=b;b=a;a=(t+q)|0
  }
  z[0]+=a;z[1]+=b;z[2]+=c;z[3]+=d;z[4]+=e;z[5]+=f;z[6]+=g;z[7]+=h
 }
 return hex(z)
}
return {sha1,sha256,byteString}
})();
const {check,tar,npz}=(()=>{
const check=(v,reason="shape")=>{if(!v)throw Error(reason)},chars=b=>String.fromCharCode(...b),view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength),U32=(d,i)=>d.getUint32(i,true),U16=(d,i)=>d.getUint16(i,true)
let crc=new Uint32Array(256);for(let i=0;i<256;i++){let c=i;for(let j=0;j<8;j++)c=(c>>>1)^((c&1)?0xedb88320:0);crc[i]=c}
let checksum=b=>{let c=-1;for(let i=0;i<b.length;i++)c=crc[(c^b[i])&255]^(c>>>8);return (~c)>>>0}
function inflate(x,n){
 check(n>=0&&n<8*1024*1024)
 const y=new Uint8Array(n),lens=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258],dists=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577]
 let i=0,o=0
 function peek(k){let j=i>>>3;return ((x[j]|(x[j+1]<<8)|(x[j+2]<<16))>>>(i&7))&((1<<k)-1)}
 function get(k){let v=peek(k);i+=k;check(i<=x.length*8,'eof');return v}
 function table(ls){
  const m=Math.max(...ls);check(m<=15);let ans=new Uint32Array(1<<m),z=0
  for(let j=1;j<=m;j++){
   z*=2
   for(let k=0;k<ls.length;k++)if(ls[k]===j){
    check(z<(1<<j),'prefix')
    let r=0;for(let b=0;b<j;b++)r=r*2+((z>>>b)&1)
    for(let h=r;h<ans.length;h+=1<<j)ans[h]=(k<<5)|j
    z++
   }
  }
  return ()=>{let w=ans[peek(m)];i+=w&31;check(w>0&&i<=x.length*8,'symbol');return w>>>5}
 }
 let stop=0
 while(!stop){
  stop=get(1);let type=get(2)
  if(type===0){i=(i+7)&~7;let len=get(16);check(get(16)===65535-len);check(o+len<=n);for(let j=0;j<len;j++)y[o++]=get(8);continue}
  let lit,dist
  if(type===1){lit=table(Array.from({length:288},(_,j)=>j<144?8:j<256?9:j<280?7:8));dist=table(Array(32).fill(5))}
  else{
   check(type===2);let hl=get(5)+257,hd=get(5)+1,hc=get(4)+4,order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],c=Array(19).fill(0)
   for(let j=0;j<hc;j++)c[order[j]]=get(3)
   let run=table(c),a=[]
   while(a.length<hl+hd){let sym=run();if(sym<16){a.push(sym);continue}check(sym!==16||a.length>0);let cnt=sym===16?3+get(2):sym===17?3+get(3):11+get(7);while(cnt--)a.push(sym===16?a.at(-1):0)}
   check(a.length===hl+hd&&a[256]>0);lit=table(a.slice(0,hl));dist=table(a.slice(hl))
  }
  while(true){
   const v=lit();if(v===256)break;if(v<256){check(o<n);y[o++]=v;continue}
   const a=v-257;check(a<=28);let len=lens[a]+get(a===28?0:Math.max(0,(a>>2)-1));let d=dist();check(d<30);let back=dists[d]+get(Math.max(0,(d>>1)-1));check(o>=back&&o+len<=n)
   while(len--){y[o]=y[o-back];o++}
  }
 }
 check(o===n&&((i+7)>>3)===x.length,'end')
 return y
}
function npz(b){
 const d=view(b),e=b.length-22;check(e>=0&&U32(d,e)===0x06054b50)
 let z=U16(d,e+10),ptr=U32(d,e+16),ret={},total=0
 check(z<=32&&ptr+U32(d,e+12)===e)
 for(let j=0;j<z;j++){
  check(U32(d,ptr)===0x02014b50)
  let method=U16(d,ptr+10),h=U32(d,ptr+16),n=U32(d,ptr+20),m=U32(d,ptr+24),k=U16(d,ptr+28),a=U32(d,ptr+42),name=chars(b.slice(ptr+46,ptr+46+k))
  ptr+=46+k+U16(d,ptr+30)+U16(d,ptr+32)
  total+=m;check(total<=16*1024*1024&&/^[a-zA-Z0-9_]+[.]npy$/.test(name)&&U32(d,a)===0x04034b50&&U16(d,a+6)===0&&U16(d,a+8)===method&&[0,8].includes(method))
  let head=a+30+U16(d,a+26)+U16(d,a+28);check(head+n<=b.length&&m<8*1024*1024)
  const y=method===8?inflate(b.subarray(head,head+n),m):b.slice(head,head+n)
  check(y.length===m&&checksum(y)===h,"crc")
  const key=name.slice(0,-4);check(!(key in ret));let g=view(y)
  check(chars(y.slice(1,6))==="NUMPY"&&y[0]===147&&y[6]===1&&y[7]===0)
  let base=10+U16(g,8);check(base<4096&&base<=m);let hdr=chars(y.slice(10,base))
  let t=hdr.match(/'descr': '(<[ifU][0-9]+)'/),s=hdr.match(/'shape': \(([0-9 ,]+)\)/);check(t&&s&&hdr.includes("'fortran_order': False"))
  const shape=s[1].split(',').map(w=>w.trim()).filter(Boolean).map(Number),count=shape.reduce((a,b)=>a*b,1)
  check(Number.isSafeInteger(count)&&count>=0&&shape.length<=2)
  let data
  if(t[1]==="<f4")data=new Float32Array(y.buffer,base)
  else if(t[1]==="<f8")data=new Float64Array(y.buffer,base)
  else if(t[1]==="<i8")data=Int32Array.from(new BigInt64Array(y.buffer,base),v=>{check(v>=0n&&v<72n);return Number(v)})
  else{check(t[1]==="<U15"&&m-base===count*60);ret[key]={shape,data:y.slice(base)};continue}
  check(data.length===count&&data.every(Number.isFinite))
  ret[key]={shape,data}
 }
 check(ptr===e)
 return ret
}
function tar(b){
 let z={},i=0
 while(i+512<=b.length&&b[i]){
  let block=b.subarray(i,i+512),field=(j,k)=>chars(block.subarray(j,j+k)).split("\0")[0]
  let n=parseInt(field(124,12),8);check(n>=0&&n<=8*1024*1024&&i+512+n<=b.length)
  let sum=0;for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:block[j]
  check(sum===parseInt(field(148,8),8))
  let name=field(0,100).split("/").at(-1)
  if(["basis.npz","held.npz"].includes(name)){
   check((block[156]===48||block[156]===0)&&!(name in z));z[name]=b.subarray(i+512,i+512+n)
  }
  i+=512+Math.ceil(n/512)*512
 }
 check(i<=b.length&&b.subarray(i).every(v=>!v));return z
}
return {check,tar,npz}
})();
const expected={"137":["7dc6bb8f660de2642b101ba8b8d611e19761539d11d1c2e133dcab041850693d","403c8477afe24ead85c58fb08a02bc7adff8187674f840b9c71a51a05d799e48","7f8cb0b91cfb9b3cecd889cd849e0560b4b08a4f4fb67b64652d75598188bda5","f6acff7718d5fd8fe84f15bfa6a74ba5dbcb4e229c81b7e1b07a61d2abbcec96","36cebe798e80d1fbabaabdc61d7f551f5fd317b917394c8eaff29e25ad3730c8","4c1d2fff3f455e51a11b74427d1edb7c1b0b2284661b8f05af0d2cba2c8ab1e1"],"311":["1806421e82e10777a936bec2c60f0f1392eca8d2564f1bfb05dfda8a959b4c7d","bf5efe4769419beaa806299ee4c3e9c0e8d42d23bc15e3af5d7fcd67746bd97b","2c326c7ef9e4201afce745f90ff00287c16d1ddcc0986a3866a58944b25925d6","03569ba78f7e663da8c9526a0140ceca024cfbd82e2b17a300ba2d8f6b184d3b","9d61e61756a38eff33757b14c8e983e716878c2906b3d7cb2991e8ee99c39796","2589f34ab1d4d4b7c07d22a28720e711f302298c0a80398d5efdf946a96a07d8"],"557":["3a96643ca2271c9427a7b13c74fbd985aaab5ea4a5feb6c3c6903498b73a2de1","21069a7e79dbe59db54f03775d9d8a564c9405b318c22f873eecf37d0930b0a2","b116e8783740a5c5d663589abfbbf2d6a3dc88920f19058f2ec6f6148fbfbd66","93d40e17d81fd4d9bf3cc48de7d2448f1e17506e460cb1388712d9d1b0eb5a3e","ed3676088a69281eb06a638cc70a9d3252762c37cb12c9c201263a20518bfb10","1912b65d80d1a65d3eada882cf40859e8cfbdecf0d598b5e38b1289811ca52ee"]}
const algorithm=(basis,seed,lambda=1e-4)=>{
const d=basis(seed),T=d.text.data,W=d.W0.data,K=d.train.data
const zero=n=>new Float64Array(n)
function check(b,s="invalid"){if(!b)throw Error(s)}
function tr(a,n){
 let m=a.length/n,y=zero(a.length);for(let i=0;i<m;i++)for(let j=0;j<n;j++)y[j*m+i]=a[i*n+j];return y
}
function mm(a,b,k){
 let m=a.length/k,n=b.length/k,c=zero(m*n);check(Number.isInteger(m)&&Number.isInteger(n))
 for(let i=0;i<m;i++)for(let h=0;h<k;h++){let w=a[k*i+h];if(w!==0)for(let j=0;j<n;j++)c[i*n+j]+=w*b[h*n+j]}
 return c
}
function solve(C,Y,n){
 let L=C.slice(),X=Y.slice(),m=Y.length/n
 for(let i=0;i<n;i++)for(let j=0;j<=i;j++){
  let t=C[i*n+j];for(let k=0;k<j;k++)t-=L[i*n+k]*L[j*n+k]
  if(i===j){check(t>0,"nonpositive");L[i*n+j]=Math.sqrt(t)}
  else L[i*n+j]=t/L[j*n+j]
 }
 for(let i=0;i<n;i++)for(let j=0;j<m;j++){
  let t=Y[i*m+j];for(let k=0;k<i;k++)t-=L[i*n+k]*X[k*m+j];X[i*m+j]=t/L[i*n+i]
 }
 for(let i=n-1;i>=0;i--)for(let j=0;j<m;j++){
  let t=X[i*m+j];for(let k=i+1;k<n;k++)t-=L[k*n+i]*X[k*m+j];X[i*m+j]=t/L[i*n+i]
 }
 return X
}
function matnorm(a,n){
 let v=zero(a.length/n)
 for(let i=0;i<v.length;i++){let c=0;for(let j=0;j<n;j++)c+=a[i*n+j]**2;v[i]=c}
 return v
}
function maxabs(A){let m=0;for(let v of A)m=Math.max(m,Math.abs(v));return m}
function rotate(i,s,r=1){return i<(s+1)*6?i+(i%6+r+6)%6-i%6:i}
function evalscore(z,y,one=-1){
 let out=[]
 for(let s=0;s<6;s++){
  if(one>=0&&one!==s){out.push(null);continue}
  let count=[0,0,0,0],corr=[0,0,0,0],nll=[0,0,0,0]
  for(let i=0;i<y.length;i++){
   let a=y[i],t=rotate(a,s,1),g=Math.floor(a/6),q=g===s?0:g<s?1:g>=6?2:3
   let ub=-Infinity,p=-1
   for(let j=0;j<72;j++){let v=z[i*72+j];if(v>ub){ub=v;p=j}}
   let u=0;for(let j=0;j<72;j++)u+=Math.exp(z[i*72+j]-ub)
   count[q]++;corr[q]+=+(p===t);nll[q]+=Math.log(u)+ub-z[i*72+t]
  }
  out.push(count.map((n,j)=>[n,corr[j],n?nll[j]/n:0]))
 }
 return out
}
function compare(parent,edited,s){
 let v=edited.map(([n,c,t],g)=>[parent[g][2]-t,(c-parent[g][1])/(n||1)])
 let pass= v[0][0]>=.1&&(!s||v[1][0]>=.05)&&v[2][0]>=-.1&&v[2][1]>=-.02
 return {pass,delta:v}
}
const A=mm(tr(K,96),K,4984)
let trace=0;for(let i=0;i<96;i++)trace+=A[i*97]
for(let i=0;i<96;i++)A[i*97]+=lambda*trace/96
const P0=solve(A,tr(T,96),96),G=mm(T,P0,96),TW=mm(T,W,96),TT=mm(TW,tr(TW,256),256)
function projection(tau){
 let C=G.slice(),trace=0;for(let i=0;i<72;i++)trace+=G[i*73]
 for(let i=0;i<72;i++)C[i*73]+=tau*trace/72
 return tr(solve(C,tr(P0,72),72),96)
}
function weights(stage,P,alpha=1){
 let n=zero(72*256)
 for(let i=0;i<6*(stage+1);i++)for(let j=0;j<256;j++)n[i*256+j]=alpha*(TW[256*rotate(i,stage,-1)+j]-TW[i*256+j])
 let delta=mm(P,n,72)
 return Float32Array.from(W,(v,i)=>v+delta[i])
}
return {projection,weights,mm,tr,W,T,d,matnorm}
}
const interpreter=source=>{
 check(sha256(source)==="da701ae3a8b3d1a598ce1ba652e870382646149632e57702a8c9af0f9d220216","HIA source")
 const lines=source.split("\n"),index=new Map(),ops=[]
 const kinds=["const","int.add.checked","int.sub.checked","int.mul.checked","int.div.checked","compare.lt","compare.eq","bool.and","bool.or","select"]
 let output,branch
 function reg(name){check(index.has(name),"register");return index.get(name)}
 for(let line of lines){
  if(/^block invalid\(/.test(line))break
  let m=line.match(/^block (start|compute)\((.*)\)$/)
  if(m){
   const a=m[2].split(",").map(n=>n.split(":")[0])
   check(a.length===145,"ABI")
   // Both blocks receive the same stage, parent and proposal slots.
   if(m[1]==="start")branch=a
   a.forEach((s,j)=>index.set(s,j));continue
  }
  m=line.match(/^  branch (\w+) compute\((.*)\) invalid\(\)$/)
  if(m){check(branch.join(",")===m[2]);ops.push([10,reg(m[1])]);continue}
  m=line.match(/^  ret\((.*)\)$/)
  if(m){output=m[1].split(",").map(reg);break}
  m=line.match(/^  (v\d+):(?:bool|i64) = ([.a-z]+)\((.*)\)(?: (.*))?$/)
  if(!m){check(!line.startsWith("  "),"grammar");continue}
  const k=kinds.indexOf(m[2]);check(k>=0,"opcode")
  const args=k===0?[BigInt(JSON.parse(m[4]).value)]:m[3].split(",").map(reg)
  index.set(m[1],145+ops.length);ops.push([k,...args])
 }
 check(output.length===74)
 return (s,p,q)=>{
  const z=[s,...p,...q].map(BigInt)
  for(let j=0;j<ops.length;j++){
    const [k,a,b,c]=ops[j]
    let w
    switch(k){
      case 0:w=a;break
      case 1:w=z[a]+z[b];break
      case 2:w=z[a]-z[b];break
      case 3:w=z[a]*z[b];break
      case 4:w=z[a]/z[b];break
      case 5:w=z[a]<z[b];break
      case 6:w=z[a]===z[b];break
      case 7:w=z[a]&&z[b];break
      case 8:w=z[a]||z[b];break
      case 9:w=z[a]?z[b]:z[c];break
      case 10:if(!z[a])return [-1,...Array(73).fill(0)];continue
    }
    if(k>=1&&k<=4)check(BigInt.asIntN(64,w)===w,"overflow")
    z[145+j]=w
  }
  return output.map(i=>{let x=Number(z[i]);check(Number.isSafeInteger(x));return x})
 }
}
const quota=1<<24
const total=xs=>xs.reduce((a,b)=>a+b,0)
function distribute(raw,S){
 const sum=total(raw),k=raw.length
 check(raw.every(v=>v>0)&&S>=k&&Number.isSafeInteger(S))
 if(sum===S&&raw.every(Number.isSafeInteger))return raw.slice()
 const u=raw.map(v=>v*(S-k)/sum)
 const base=u.map(v=>1+Math.floor(v)),rem=S-total(base)
 check(rem>=0&&rem<=k)
 const order=Array.from(base.keys()).sort((a,b)=>((u[b]-base[b])-(u[a]-base[a]))||a-b)
 for(let j=0;j<rem;j++)base[order[j]]++
 check(total(base)===S&&base.every(v=>v>=1))
 return base
}
function oracle(s,p,q){
 const k=6*(s+1),a=p.indexOf(Math.max(...p)),b=q.indexOf(Math.max(...q))
 check(p.length===72&&q.length===72&&total(q)===quota&&total(p)===quota)
 let chi=0
 for(let i=0;i<72;i++){
   let d=p[i]-q[i]
   function ub(b){
    let cost=Math.floor((d*d+b-1)/b)
    check(Number.isSafeInteger(cost)&&cost*b>=d*d&&(cost-1)*b<d*d)
    return cost
   }
   chi+=Math.min(ub(q[i]),p[i]<=q[i]?ub(p[i]+q[i]):ub(4*q[i])+ub(2*(p[i]+q[i])))
 }
 const ok=(a<k||a===b)&&p.slice(k).every((v,j)=>v===q[k+j])&&chi<=Math.floor(quota/200)
 return [Number(ok),chi,...(ok?q:p)]
}
function select(s,p,raw,vm){
 const k=6*(s+1),goal=raw.slice(0,k),prefix=p.slice(0,k),suffix=p.slice(k),S=total(prefix),A=distribute(goal,S)
 const full=A.concat(suffix),rawGate=oracle(s,p,full)
 let n=1024,q=full
 if(!rawGate[0]){
   let lo=0,hi=1024
   q=p
   for(let step=0;step<10;step++){
    const mid=(lo+hi)>>1
    const alt=distribute(prefix.map((v,j)=>v*(1024-mid)+A[j]*mid),S).concat(suffix)
    if(oracle(s,p,alt)[0]){lo=mid;q=alt}else hi=mid
   }
   n=lo
 }
 const report=oracle(s,p,q),response=vm(s,p,q)
 check(report[0]===1&&response.length===74&&report.every((v,i)=>response[i]===v),"HIA guard")
 return {n,q:response.slice(2),chi:response[1]}
}
function chain(s,p,candidate,prev,vm,stats){
 const k=6*(s+1),a=oracle(s,prev,candidate),b=oracle(s,candidate,prev)
 stats.needForward+=1-a[0];stats.needReverse+=1-b[0]
 let q=candidate,t=1024
 if(!a[0]||!b[0]){
   let low=0,high=1024
   q=prev
   const S=total(prev.slice(0,k))
   check(candidate.slice(k).every((x,j)=>x===prev[k+j]))
   for(let round=0;round<10;round++){
    const mid=(low+high)>>1
    const z=prev.slice(0,k).map((x,j)=>x*(1024-mid)+candidate[j]*mid)
    const counts=z.map(v=>Math.floor(v/1024))
    const rem=S-total(counts)
    const order=Array.from(z.keys()).sort((i,j)=>(z[j]%1024-z[i]%1024)||i-j)
    check(rem>=0&&rem<k)
    for(let j=0;j<rem;j++)counts[order[j]]++
    const alt=counts.concat(prev.slice(k))
    if(oracle(s,p,alt)[0]&&oracle(s,prev,alt)[0]&&oracle(s,alt,prev)[0]){
     low=mid;q=alt
    }else high=mid
   }
   t=low
 }
 function certify(x,y){
   const got=vm(s,x,y),expected=oracle(s,x,y)
   check(got[0]===1&&got.every((v,i)=>v===expected[i]),"transition")
   return got[1]
 }
 const chi=q===candidate?oracle(s,p,q)[1]:certify(p,q)
 const forward=certify(prev,q),backward=certify(q,prev)
 stats.forwardBound=Math.max(stats.forwardBound,forward)
 stats.reverseBound=Math.max(stats.reverseBound,backward)
 stats.transitionMoves+=Number(q.some((x,j)=>x!==prev[j]))
 return {n:t,q,chi}
}
const evaluate=(basis,seed,algorithm,vm,part="dev")=>{
 const {projection,weights,mm,tr,W,T,d,matnorm}=algorithm(basis,seed)
 function check(x,s="check"){if(!x)throw Error(s)}
 const P=projection(.1)
 const X=d[part].data,y=d[part+"_y"].data,N=y.length
 const sum=v=>v.reduce((a,b)=>a+b,0),arg=v=>v.indexOf(Math.max(...v))
 function probs(A){
  const x=mm(X,A,96),t=mm(T,A,96),xx=matnorm(x,256),tt=matnorm(t,256),h=mm(x,tr(t,256),256)
  return Array.from({length:N},(_,i)=>{
   const e=Array.from({length:72},(_,j)=>Math.exp(12*h[i*72+j]/Math.sqrt(xx[i]*tt[j])))
   let z=sum(e);return e.map(v=>v/z)
  })
 }
 function project(p,r,k){
   const a=p.slice(0,k),s=sum(a),U=arg(p)>=k?Math.max(...a):s
   let free=Array.from(a.keys()),mass=s,q=p.slice()
   for(let count=0;count<=k;count++){
    let z=free.reduce((u,j)=>u+r[j],0)
    if(free.length===0){check(Math.abs(mass)<1e-12);break}
    let hit=free.filter(j=>r[j]*mass>U*z)
    if(!hit.length){for(let j of free)q[j]=r[j]*mass/z;break}
    for(let j of hit){q[j]=U;mass-=U}
    free=free.filter(j=>!hit.includes(j))
   }
   check(q.every(v=>v>0)&&Math.abs(sum(q)-1)<1e-11)
   if(arg(p)>=k)check(arg(q)===arg(p),"winner")
   return q
 }
 const KL=(p,q)=>p.reduce((v,u,i)=>v+u*Math.log(u/q[i]),0)
 let parent=probs(W),stages=[]
 const original=parent.map(v=>distribute(v,quota))
 let state=original.slice(),stack=[]
 const digestState=rows=>sha256(new Uint8Array(Uint32Array.from(rows.flat()).buffer))
 for(let s=0;s<6;s++){
   let k=6*(s+1),edit=weights(s,P,.375)
   check(sha256(new Uint8Array(edit.buffer))===expected[seed][s],"weight identity")
   let r=probs(edit)
   stack.push({seed,s,prior:state.map(v=>v.slice()),digest:digestState(state)})
   let v={s,needForward:0,needReverse:0,forwardBound:0,reverseBound:0,forwardKL:0,reverseKL:0,transitionMoves:0,n:[0,0,0,0],base:[0,0,0,0],hit:[0,0,0,0],delta:[0,0,0,0],protectedChanges:0,oldInactiveChanges:0,
          acceptedFull:0,acceptedReduced:0,zeroStep:0,moved:0,worstChi:0,maxKL:0,meanKL:0,protectedKL:0}
   
   for(let i=0;i<N;i++){
    const p=distribute(parent[i],quota),proposal=project(parent[i],r[i],k)
    const candidate=select(s,p,proposal,vm).q
    const prior=state[i]
    const {n,q,chi}=chain(s,p,candidate,prior,vm,v)
    v.forwardKL=Math.max(v.forwardKL,KL(prior,q)/quota)
    v.reverseKL=Math.max(v.reverseKL,KL(q,prior)/quota)
    state[i]=q
    const a=arg(p),b=arg(q)
    const t=y[i],g=Math.floor(t/6),target=t<k?6*g+(t+1)%6:t,c=g===s?0:g<s?1:g>=6?2:3
    const kl=KL(p,q)/quota
    check(kl<=chi/quota+1e-14&&chi/quota<=.005&&p.slice(k).every((x,j)=>x===q[k+j]))
    v.n[c]++;v.hit[c]+=Number(b===target);v.base[c]+=Number(a===target)
    v.delta[c]+=Math.log(q[target]/p[target]);v.meanKL+=kl/N
    v.maxKL=Math.max(kl,v.maxKL);v.worstChi=Math.max(chi,v.worstChi)
    if(t>=36){v.protectedChanges+=Number(a!==b);v.protectedKL+=kl}
    if(a>=k)v.oldInactiveChanges+=Number(a!==b)
    if(n===1024)v.acceptedFull++;else if(n>0)v.acceptedReduced++;else v.zeroStep++
    v.moved+=Number(q.some((x,j)=>x!==p[j]))
    
   }
   v.delta=v.delta.map((x,j)=>x/(v.n[j]||1));v.protectedKL/=v.n[2]
   v.pass=v.delta[0]>=.1&&(!s||v.delta[1]>=.05)&&v.delta[2]>=-.1&&(v.hit[2]-v.base[2])/v.n[2]>=-.02
   check(v.forwardKL<=v.forwardBound/quota+1e-14&&v.reverseKL<=v.reverseBound/quota+1e-14)
   const digest=digestState(state)
   stages.push({v,digest,prior:stack[s].digest})
 }
 const rollback=[]
 while(stack.length){
   const saved=stack.pop()
   check(saved.s===stack.length&&saved.seed===seed&&digestState(state)===stages[saved.s].digest)
   check(digestState(saved.prior)===saved.digest)
   for(let i=0;i<N;i++)check(oracle(saved.s,state[i],saved.prior[i])[0]===1)
   state=saved.prior
   rollback.push(digestState(state))
 }
 check(digestState(state)===digestState(original))
 return {seed,part,stages,rollback,restored:true}
}
function prove(seed,data,vm){
 const part="dev"
 const [,oid,n,digest]=refs[seed]
 check(data.length===n&&sha1(data,true)===oid&&sha256(data)===digest,"parent")
 check(new Uint8Array(new Uint16Array([1]).buffer)[0]===1,"endianness")
 const files=tar(data),src=npz(files["basis.npz"])
 check(src.train.shape+""==="4984,96"&&src.W0.shape+""==="96,256"&&
       src.train_y.shape+""==="4984"&&src.train.data instanceof Float32Array&&
       src.W0.data instanceof Float32Array&&src.train_y.data instanceof Int32Array,"train")
 check(src.text.shape+""==="72,96"&&src.text.data instanceof Float32Array,"text")
 check(part==="dev"||part==="held","partition")

 const rows=part==="held"?1311:1147
 check(src[part].shape+""===rows+",96"&&src[part+"_y"].shape+""===rows+"","shape")
 check(src[part].data instanceof Float32Array&&src[part+"_y"].data instanceof Int32Array,"dtype")
 return evaluate(()=>src,seed,algorithm,vm)
}
const replay=(getBytes,source)=>{
 const vm=interpreter(source)
 return Object.keys(refs).map(seed=>prove(Number(seed),getBytes(...refs[seed]),vm))
}
if(typeof module!=="undefined"&&require.main===module){
 const dir=process.argv[2],fs=require("node:fs"),path=require("node:path")
 check(dir&&process.argv.length===3,"directory")
 const hia=fs.readFileSync(path.join(__dirname,"history_rls_quota_secant.hepta"),"utf8")
 const results=replay((name,oid,n)=>{
   const p=path.join(dir,name),st=fs.lstatSync(p)
   check(st.isFile()&&st.size===n,"parent")
   return new Uint8Array(fs.readFileSync(p))
 },hia)
 console.log(JSON.stringify(results))
}
