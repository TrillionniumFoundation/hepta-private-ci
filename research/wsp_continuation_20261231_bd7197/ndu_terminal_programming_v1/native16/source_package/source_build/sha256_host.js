function b64bytes(s){
 const abc="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 if(typeof s!=="string"||s.length%4||!/^[A-Za-z0-9+/]*={0,2}$/.test(s))throw Error("BASE64");
 const n=s.length/4*3-(s.endsWith("==")?2:s.endsWith("=")?1:0),o=new Uint8Array(n);let j=0;
 for(let i=0;i<s.length;i+=4){const a=abc.indexOf(s[i]),b=abc.indexOf(s[i+1]),c=s[i+2]==="="?0:abc.indexOf(s[i+2]),d=s[i+3]==="="?0:abc.indexOf(s[i+3]);const v=a<<18|b<<12|c<<6|d;for(const t of [16,8,0])if(j<n)o[j++]=v>>>t&255;}return o;
}
function utf8bytes(s){const a=[];for(const c of s){const n=c.codePointAt(0);if(n<128)a.push(n);else if(n<2048)a.push(192|n>>>6,128|n&63);else if(n<65536){if(n>=55296&&n<=57343)throw Error("SURROGATE");a.push(224|n>>>12,128|n>>>6&63,128|n&63);}else a.push(240|n>>>18,128|n>>>12&63,128|n>>>6&63,128|n&63);}return new Uint8Array(a);}
function utf8text(a){return decodeURIComponent(Array.from(a,b=>"%"+b.toString(16).padStart(2,"0")).join(""));}
function sha256(a){
 const k=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
 const n=Math.ceil((a.length+9)/64)*64,data=new Uint8Array(n),v=new DataView(data.buffer);data.set(a);data[a.length]=128;
 v.setUint32(n-8,Math.floor(a.length/536870912),false);v.setUint32(n-4,a.length*8>>>0,false);
 const rr=(x,n)=>(x>>>n)|(x<<(32-n)),w=new Uint32Array(64);
 for(let off=0;off<n;off+=64){for(let i=0;i<16;i++)w[i]=v.getUint32(off+4*i,false);
  for(let i=16;i<64;i++){const x=w[i-15],y=w[i-2];w[i]=((rr(x,7)^rr(x,18)^(x>>>3))+w[i-16]+(rr(y,17)^rr(y,19)^(y>>>10))+w[i-7])>>>0;}
  let [a,b,c,d,e,f,g,z]=h;
  for(let i=0;i<64;i++){const t1=(z+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+k[i]+w[i])>>>0,t2=((rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c)))>>>0;z=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;}
  const r=[a,b,c,d,e,f,g,z];for(let i=0;i<8;i++)h[i]=(h[i]+r[i])>>>0;
 }return h.map(x=>x.toString(16).padStart(8,"0")).join("");
}
return {b64bytes,utf8bytes,utf8text,sha256};