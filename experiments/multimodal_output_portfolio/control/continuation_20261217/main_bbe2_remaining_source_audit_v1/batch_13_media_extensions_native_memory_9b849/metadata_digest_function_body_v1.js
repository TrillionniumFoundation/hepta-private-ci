// Metadata-only UTF-8 and standard digest computation for immutable artifact identity.
// No project import, AST, subprocess, network, scientific evaluation or ref mutation.
function utf8(s) {
  const a=[];
  for (const ch of s) { let c=ch.codePointAt(0); if(c>=0xd800&&c<=0xdfff)c=0xfffd;
    if(c<0x80)a.push(c); else if(c<0x800)a.push(0xc0|(c>>>6),0x80|(c&63));
    else if(c<0x10000)a.push(0xe0|(c>>>12),0x80|((c>>>6)&63),0x80|(c&63));
    else a.push(0xf0|(c>>>18),0x80|((c>>>12)&63),0x80|((c>>>6)&63),0x80|(c&63));
  }
  return Uint8Array.from(a);
}
function padded(a) {
  const b=new Uint8Array(Math.ceil((a.length+9)/64)*64); b.set(a); b[a.length]=128;
  const n=a.length*8, hi=Math.floor(n/4294967296),lo=n>>>0;
  for(let i=0;i<4;i++){b[b.length-8+i]=(hi>>>(24-8*i))&255;b[b.length-4+i]=(lo>>>(24-8*i))&255;}
  return b;
}
function words(a,o,w,n) { for(let i=0;i<n;i++)w[i]=((a[o+4*i]<<24)|(a[o+4*i+1]<<16)|(a[o+4*i+2]<<8)|a[o+4*i+3])>>>0; }
function hex(h) { return Array.from(h,x=>(x>>>0).toString(16).padStart(8,"0")).join(""); }
function rol(x,n){return (x<<n)|(x>>>(32-n));}
function ror(x,n){return (x>>>n)|(x<<(32-n));}
function sha1(bytes) {
  const data=padded(bytes),h=new Uint32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]),w=new Uint32Array(80);
  for(let o=0;o<data.length;o+=64){words(data,o,w,16);for(let t=16;t<80;t++)w[t]=rol(w[t-3]^w[t-8]^w[t-14]^w[t-16],1);
    let[a,b,c,d,e]=h;
    for(let t=0;t<80;t++){let f,k;
      if(t<20){f=(b&c)|(~b&d);k=0x5a827999;}else if(t<40){f=b^c^d;k=0x6ed9eba1;}
      else if(t<60){f=(b&c)|(b&d)|(c&d);k=0x8f1bbcdc;}else{f=b^c^d;k=0xca62c1d6;}
      const v=(rol(a,5)+f+e+k+w[t])>>>0;e=d;d=c;c=rol(b,30)>>>0;b=a;a=v;
    }
    h[0]=(h[0]+a)>>>0;h[1]=(h[1]+b)>>>0;h[2]=(h[2]+c)>>>0;h[3]=(h[3]+d)>>>0;h[4]=(h[4]+e)>>>0;
  } return hex(h);
}
function sha256(bytes) {
  const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
  0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
  0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
  0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  const data=padded(bytes),h=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64);
  for(let o=0;o<data.length;o+=64){words(data,o,w,16);for(let t=16;t<64;t++){const x=w[t-15],y=w[t-2],s0=ror(x,7)^ror(x,18)^(x>>>3),s1=ror(y,17)^ror(y,19)^(y>>>10);w[t]=(w[t-16]+s0+w[t-7]+s1)>>>0;}
    let[a,b,c,d,e,f,g,hh]=h;
    for(let t=0;t<64;t++){const s1=ror(e,6)^ror(e,11)^ror(e,25),ch=(e&f)^(~e&g),t1=(hh+s1+ch+K[t]+w[t])>>>0,s0=ror(a,2)^ror(a,13)^ror(a,22),maj=(a&b)^(a&c)^(b&c),t2=(s0+maj)>>>0;
      hh=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;
    }
    const v=[a,b,c,d,e,f,g,hh];for(let i=0;i<8;i++)h[i]=(h[i]+v[i])>>>0;
  }return hex(h);
}
function pin(content){const b=utf8(content),header=utf8("blob "+b.length+"\0"),whole=new Uint8Array(header.length+b.length);whole.set(header);whole.set(b,header.length);return {bytes:b.length,sha256:sha256(b),git_blob:sha1(whole)};}
return {utf8,sha1,sha256,pin};
