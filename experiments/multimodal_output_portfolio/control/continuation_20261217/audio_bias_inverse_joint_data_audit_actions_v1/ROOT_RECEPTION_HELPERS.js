function utf8(s) {
  const a=[];
  for (const ch of s) {
    let c=ch.codePointAt(0);
    if(c>=0xd800&&c<=0xdfff)c=0xfffd;
    if(c<128)a.push(c);
    else if(c<2048)a.push(192|(c>>6),128|(c&63));
    else if(c<65536)a.push(224|(c>>12),128|((c>>6)&63),128|(c&63));
    else a.push(240|(c>>18),128|((c>>12)&63),128|((c>>6)&63),128|(c&63));
  }
  return Uint8Array.from(a);
}
function ascii(a) { let s="";for(let i=0;i<a.length;i+=8192)s+=String.fromCharCode(...a.slice(i,i+8192));return s; }
const B64="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
function encode64(a) {
  let s="";
  for(let i=0;i<a.length;i+=3){const n=(a[i]<<16)|((a[i+1]||0)<<8)|(a[i+2]||0);s+=B64[n>>>18]+B64[(n>>>12)&63]+(i+1<a.length?B64[(n>>>6)&63]:"=")+(i+2<a.length?B64[n&63]:"=");}
  return s;
}
function decode64(s) {
  if(typeof s!=="string"||s.length%4)throw Error("base64 size");
  const pad=s.endsWith("==")?2:s.endsWith("=")?1:0,a=new Uint8Array(s.length/4*3-pad);let j=0;
  for(let i=0;i<s.length;i+=4){let n=0;for(let k=0;k<4;k++){const c=s[i+k],v=B64.indexOf(c);if(v<0&&!(c==="="&&i+k>=s.length-pad))throw Error("base64 alphabet");n=(n<<6)|(v<0?0:v);}for(let k=16;k>=0&&j<a.length;k-=8)a[j++]=(n>>>k)&255;}
  if(encode64(a)!==s)throw Error("noncanonical base64");
  return a;
}
function sha256(input) {
  const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  const b=new Uint8Array(Math.ceil((input.length+9)/64)*64);b.set(input);b[input.length]=128;
  let bits=BigInt(input.length)*8n;for(let k=0;k<8;k++){b[b.length-1-k]=Number(bits&255n);bits>>=8n;}
  const ro=(x,n)=>(x>>>n)|(x<<(32-n)),w=new Int32Array(64);
  for(let o=0;o<b.length;o+=64){
    for(let i=0;i<16;i++){const k=o+i*4;w[i]=(b[k]<<24)|(b[k+1]<<16)|(b[k+2]<<8)|b[k+3];}
    for(let i=16;i<64;i++){const x=w[i-15],y=w[i-2];w[i]=(w[i-16]+(ro(x,7)^ro(x,18)^(x>>>3))+w[i-7]+(ro(y,17)^ro(y,19)^(y>>>10)))|0;}
    let [a,c,d,e,f,g,h,j]=H;
    for(let i=0;i<64;i++){const t1=(j+(ro(f,6)^ro(f,11)^ro(f,25))+((f&g)^(~f&h))+K[i]+w[i])|0,t2=((ro(a,2)^ro(a,13)^ro(a,22))+((a&c)^(a&d)^(c&d)))|0;j=h;h=g;g=f;f=(e+t1)|0;e=d;d=c;c=a;a=(t1+t2)|0;}
    const v=[a,c,d,e,f,g,h,j];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])|0;
  }
  return H.map(x=>(x>>>0).toString(16).padStart(8,"0")).join("");
}
