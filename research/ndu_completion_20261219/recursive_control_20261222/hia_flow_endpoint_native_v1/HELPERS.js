
function utf8(s){
 const a=[];for(let i=0;i<s.length;i++){let c=s.charCodeAt(i);
 if(c>=0xd800&&c<=0xdbff){const d=s.charCodeAt(i+1);if(d>=0xdc00&&d<=0xdfff){c=0x10000+((c-0xd800)<<10)+d-0xdc00;i++;}else c=0xfffd;}
 else if(c>=0xdc00&&c<=0xdfff)c=0xfffd;
 if(c<128)a.push(c);else if(c<2048)a.push(192|(c>>6),128|(c&63));else if(c<65536)a.push(224|(c>>12),128|((c>>6)&63),128|(c&63));else a.push(240|(c>>18),128|((c>>12)&63),128|((c>>6)&63),128|(c&63));}
 return Uint8Array.from(a);
}
function unutf8(a){let out="";for(let i=0;i<a.length;){const b=a[i++];let c,n;
 if(b<128){c=b;n=0;}else if(b>=194&&b<=223){c=b&31;n=1;}else if(b>=224&&b<=239){c=b&15;n=2;}else if(b>=240&&b<=244){c=b&7;n=3;}else throw Error("invalid UTF8 leading");
 if(i+n>a.length)throw Error("short UTF8");for(let j=0;j<n;j++){const v=a[i++];if((v&192)!==128)throw Error("invalid UTF8 continuation");c=(c<<6)|(v&63);}
 if((n===1&&c<128)||(n===2&&c<2048)||(n===3&&c<65536)||c>0x10ffff||(c>=0xd800&&c<=0xdfff))throw Error("noncanonical UTF8");
 out+=String.fromCodePoint(c);}return out;
}
function unhex(s){if(!/^(?:[0-9a-fA-F]{2})*$/.test(s))throw Error("hex");return Uint8Array.from(s.match(/../g)||[],x=>parseInt(x,16));}
const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
function b64(a){let s="";for(let i=0;i<a.length;i+=3){const n=(a[i]<<16)|((a[i+1]||0)<<8)|(a[i+2]||0);s+=alphabet[n>>>18]+alphabet[(n>>>12)&63]+(i+1<a.length?alphabet[(n>>>6)&63]:"=")+(i+2<a.length?alphabet[n&63]:"=");}return s;}
function unb64(s){if(s.length%4||!/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s))throw Error("base64");const a=[];for(let i=0;i<s.length;i+=4){const p=[...s.slice(i,i+4)].map(c=>c==="="?0:alphabet.indexOf(c)),v=(p[0]<<18)|(p[1]<<12)|(p[2]<<6)|p[3];a.push((v>>>16)&255);if(s[i+2]!=="=")a.push((v>>>8)&255);if(s[i+3]!=="=")a.push(v&255);}const out=Uint8Array.from(a);if(b64(out)!==s)throw Error("noncanonical base64");return out;}
function sha256(value){
 const bytes=typeof value==="string"?utf8(value):value;
 const k=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const a=new Uint8Array(Math.ceil((bytes.length+9)/64)*64);a.set(bytes);a[bytes.length]=128;let length=BigInt(bytes.length)*8n;for(let i=0;i<8;i++){a[a.length-1-i]=Number(length&255n);length>>=8n;}
 const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],w=new Uint32Array(64),R=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let o=0;o<a.length;o+=64){for(let i=0;i<16;i++){const j=o+i*4;w[i]=((a[j]<<24)|(a[j+1]<<16)|(a[j+2]<<8)|a[j+3])>>>0;}for(let i=16;i<64;i++){const x=w[i-15],y=w[i-2],s0=R(x,7)^R(x,18)^(x>>>3),s1=R(y,17)^R(y,19)^(y>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;}
 let [A,B,C,D,E,F,G,J]=H;for(let i=0;i<64;i++){const t1=(J+(R(E,6)^R(E,11)^R(E,25))+((E&F)^((~E)&G))+k[i]+w[i])>>>0,t2=((R(A,2)^R(A,13)^R(A,22))+((A&B)^(A&C)^(B&C)))>>>0;J=G;G=F;F=E;E=(D+t1)>>>0;D=C;C=B;B=A;A=(t1+t2)>>>0;}
 const v=[A,B,C,D,E,F,G,J];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])>>>0;
 }return H.map(x=>x.toString(16).padStart(8,"0")).join("");
}
function losslessJSON(s){let out="",i=0;while(i<s.length){if(s[i]==='"'){let j=i+1;for(;j<s.length;j++){if(s[j]==="\\"){j++;continue;}if(s[j]==='"'){j++;break;}}out+=s.slice(i,j);i=j;}
 else if(s[i]==="-"||(s[i]>="0"&&s[i]<="9")){const m=s.slice(i).match(/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/);if(!m)throw Error("JSON number");const v=m[0];out+=/^-?[0-9]+$/.test(v)&&!Number.isSafeInteger(Number(v))?JSON.stringify(v):v;i+=v.length;}else out+=s[i++];}return JSON.parse(out);}
function unwrap(r){if(r.isError)throw Error(JSON.stringify(r));if(r.structuredContent)return r.structuredContent;const t=(r.content||[]).filter(x=>x.type==="text").map(x=>x.text).join("\n");return losslessJSON(t);}
function same(a,b){return JSON.stringify(a)===JSON.stringify(b);}
function exactJSON(x){return JSON.stringify(x,(_,v)=>typeof v==="bigint"?v.toString():v);}
return {utf8,unutf8,unhex,b64,unb64,sha256,losslessJSON,unwrap,same,exactJSON};

