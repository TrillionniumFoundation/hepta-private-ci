
function utf8(s){
 const a=[];for(const c of s){let v=c.codePointAt(0);if(v>=0xd800&&v<=0xdfff)v=0xfffd;
 if(v<0x80)a.push(v);else if(v<0x800)a.push(0xc0|(v>>6),0x80|(v&63));else if(v<0x10000)a.push(0xe0|(v>>12),0x80|((v>>6)&63),0x80|(v&63));else a.push(0xf0|(v>>18),0x80|((v>>12)&63),0x80|((v>>6)&63),0x80|(v&63));}
 return new Uint8Array(a);
}
function padded(a){const n=a.length,m=Math.ceil((n+9)/64)*64,b=new Uint8Array(m);b.set(a);b[n]=128;const hi=Math.floor(n/536870912),lo=(n*8)>>>0;for(let i=0;i<4;i++){b[m-8+i]=(hi>>>(24-8*i))&255;b[m-4+i]=(lo>>>(24-8*i))&255;}return b;}
function hexWords(a){return Array.from(a,v=>(v>>>0).toString(16).padStart(8,"0")).join("");}
function sha256(a){
 const b=padded(a),K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const H=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64),r=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let pos=0;pos<b.length;pos+=64){
  for(let i=0;i<16;i++){const j=pos+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3];}
  for(let i=16;i<64;i++){const u=w[i-15],v=w[i-2];w[i]=(w[i-16]+(r(u,7)^r(u,18)^(u>>>3))+w[i-7]+(r(v,17)^r(v,19)^(v>>>10)))>>>0;}
  let [a,c,d,e,f,g,h,j]=H;
  for(let i=0;i<64;i++){const t1=(j+(r(f,6)^r(f,11)^r(f,25))+((f&g)^((~f)&h))+K[i]+w[i])>>>0,t2=((r(a,2)^r(a,13)^r(a,22))+((a&c)^(a&d)^(c&d)))>>>0;j=h;h=g;g=f;f=(e+t1)>>>0;e=d;d=c;c=a;a=(t1+t2)>>>0;}
  const v=[a,c,d,e,f,g,h,j];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])>>>0;
 }
 return hexWords(H);
}
function sha1(a){
 const b=padded(a),H=new Uint32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]),w=new Uint32Array(80),rol=(x,n)=>(x<<n)|(x>>>(32-n));
 for(let pos=0;pos<b.length;pos+=64){
  for(let i=0;i<16;i++){const j=pos+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3];}
  for(let i=16;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);
  let [a,c,d,e,f]=H;
  for(let i=0;i<80;i++){let fn,k;if(i<20){fn=(c&d)|((~c)&e);k=0x5a827999;}else if(i<40){fn=c^d^e;k=0x6ed9eba1;}else if(i<60){fn=(c&d)|(c&e)|(d&e);k=0x8f1bbcdc;}else{fn=c^d^e;k=0xca62c1d6;}const t=(rol(a,5)+fn+f+k+w[i])>>>0;f=e;e=d;d=rol(c,30);c=a;a=t;}
  const v=[a,c,d,e,f];for(let i=0;i<5;i++)H[i]=(H[i]+v[i])>>>0;
 }
 return hexWords(H);
}
function pinText(s){const b=utf8(s),pre=utf8("blob "+b.length+"\0"),obj=new Uint8Array(pre.length+b.length);obj.set(pre);obj.set(b,pre.length);return{bytes:b.length,sha256:sha256(b),git_blob:sha1(obj)};}

return {utf8,sha256,sha1,pinText};