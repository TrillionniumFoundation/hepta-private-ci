"use strict";
function wf_sha256_bytes(input) {
 const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const b=Array.from(input), n=b.length;
 if(n>=0x20000000) throw Error("document length cap");
 b.push(128);while(b.length%64!==56)b.push(0);
 b.push(0,0,0,0,(n>>>21)&255,(n>>>13)&255,(n>>>5)&255,(n<<3)&255);
 const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
 const rr=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let o=0;o<b.length;o+=64) {
  const w=new Array(64);
  for(let i=0;i<16;i++)w[i]=(b[o+4*i]<<24)|(b[o+4*i+1]<<16)|(b[o+4*i+2]<<8)|b[o+4*i+3];
  for(let i=16;i<64;i++){const x=w[i-15],y=w[i-2]; w[i]=(w[i-16]+(rr(x,7)^rr(x,18)^(x>>>3))+w[i-7]+(rr(y,17)^rr(y,19)^(y>>>10)))|0;}
  let [a,c1,c2,d,e,f,g,hh]=h;
  for(let i=0;i<64;i++){const t1=(hh+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+K[i]+w[i])|0;const t2=((rr(a,2)^rr(a,13)^rr(a,22))+((a&c1)^(a&c2)^(c1&c2)))|0;hh=g;g=f;f=e;e=(d+t1)|0;d=c2;c2=c1;c1=a;a=(t1+t2)|0;}
  const v=[a,c1,c2,d,e,f,g,hh];for(let i=0;i<8;i++)h[i]=(h[i]+v[i])|0;
 }return h.map(x=>(x>>>0).toString(16).padStart(8,"0")).join("");
}
