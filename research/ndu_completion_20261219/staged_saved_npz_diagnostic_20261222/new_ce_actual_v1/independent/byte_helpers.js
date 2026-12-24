
function decode64(s) {
 const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 const map=new Int16Array(128);map.fill(-1);for(let i=0;i<64;i++)map[alphabet.charCodeAt(i)]=i;
 if(s.length%4)throw Error("base64_length");const pad=s.endsWith("==")?2:s.endsWith("=")?1:0;
 const out=new Uint8Array(s.length/4*3-pad);let k=0;
 for(let i=0;i<s.length;i+=4){let n=0;for(let j=0;j<4;j++){const c=s.charCodeAt(i+j);const v=c===61?0:c<128?map[c]:-1;if(v<0)throw Error("base64_character");n=(n<<6)|v;}if(k<out.length)out[k++]=(n>>>16)&255;if(k<out.length)out[k++]=(n>>>8)&255;if(k<out.length)out[k++]=n&255;}return out;
}
function sha256(bytes) {
 const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
 const n=Math.ceil((bytes.length+9)/64)*64,b=new Uint8Array(n);b.set(bytes);b[bytes.length]=128;const bits=bytes.length*8;for(let i=0;i<8;i++)b[n-1-i]=Math.floor(bits/2**(8*i))&255;
 const R=(x,n)=>(x>>>n)|(x<<(32-n)),w=new Int32Array(64);
 for(let off=0;off<n;off+=64){for(let i=0;i<16;i++)w[i]=(b[off+4*i]<<24)|(b[off+4*i+1]<<16)|(b[off+4*i+2]<<8)|b[off+4*i+3];for(let i=16;i<64;i++){const x=w[i-15],y=w[i-2];w[i]=(w[i-16]+(R(x,7)^R(x,18)^(x>>>3))+w[i-7]+(R(y,17)^R(y,19)^(y>>>10)))|0;}let[a,c,d,e,f,g,h,j]=H;for(let i=0;i<64;i++){const t1=(j+(R(f,6)^R(f,11)^R(f,25))+((f&g)^((~f)&h))+K[i]+w[i])|0;const t2=((R(a,2)^R(a,13)^R(a,22))+((a&c)^(a&d)^(c&d)))|0;j=h;h=g;g=f;f=(e+t1)|0;e=d;d=c;c=a;a=(t1+t2)|0;}const z=[a,c,d,e,f,g,h,j];for(let i=0;i<8;i++)H[i]=(H[i]+z[i])|0;}return H.map(v=>(v>>>0).toString(16).padStart(8,"0")).join("");
}
function ascii(bytes) {if(bytes.some(x=>x>127))throw Error("non_ascii_requires_utf8_decoder");let s="";for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));return s;}
return {decode64,sha256,ascii};
