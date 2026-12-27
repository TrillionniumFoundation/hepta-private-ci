const basic=(function(){

function unwrap(r) {
  if (r.isError) throw Error(JSON.stringify(r.content));
  if (r.structuredContent != null) return r.structuredContent;
  const c = r.content.filter(x => x.type === "text");
  if(c.length !== 1) throw Error("expected one text content");
  return JSON.parse(c[0].text);
}
function utf8(s) {
  const a=[];
  for(let i=0;i<s.length;i++){
    let c=s.charCodeAt(i);
    if(c>=0xd800&&c<=0xdbff){const d=s.charCodeAt(++i);if(!(d>=0xdc00&&d<=0xdfff))throw Error("unpaired surrogate");c=0x10000+((c-0xd800)<<10)+d-0xdc00;}
    else if(c>=0xdc00&&c<=0xdfff)throw Error("unpaired surrogate");
    if(c<128)a.push(c);else if(c<2048)a.push(192|(c>>6),128|(c&63));
    else if(c<65536)a.push(224|(c>>12),128|((c>>6)&63),128|(c&63));
    else a.push(240|(c>>18),128|((c>>12)&63),128|((c>>6)&63),128|(c&63));
  }
  return Uint8Array.from(a);
}
function unutf8(a) {
  let s="";
  for(let i=0;i<a.length;){
    const x=a[i++];let c,n,min;
    if(x<128){s+=String.fromCharCode(x);continue;}
    if(x>=194&&x<=223){c=x&31;n=1;min=128;}
    else if(x>=224&&x<=239){c=x&15;n=2;min=2048;}
    else if(x>=240&&x<=244){c=x&7;n=3;min=65536;}
    else throw Error("invalid UTF8 lead");
    for(let j=0;j<n;j++){if(i>=a.length||(a[i]&192)!==128)throw Error("invalid UTF8 continuation");c=(c<<6)|(a[i++]&63);}
    if(c<min||c>0x10ffff||(c>=0xd800&&c<=0xdfff))throw Error("invalid UTF8 scalar");
    if(c<65536)s+=String.fromCharCode(c);else{c-=65536;s+=String.fromCharCode(0xd800+(c>>10),0xdc00+(c&1023));}
  }
  return s;
}
function unhex(h) { if(!/^(?:[0-9a-f]{2})*$/.test(h))throw Error("hex");return Uint8Array.from(h.match(/../g)||[],x=>parseInt(x,16)); }
function b64(a) {
  const q="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";let s="";
  for(let i=0;i<a.length;i+=3){const n=(a[i]<<16)|((a[i+1]||0)<<8)|(a[i+2]||0);s+=q[(n>>>18)&63]+q[(n>>>12)&63]+(i+1<a.length?q[(n>>>6)&63]:"=")+(i+2<a.length?q[n&63]:"=");}
  return s;
}
function unb64(s) {
  const q="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  s=s.replace(/\r?\n/g,"");if(!/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s))throw Error("base64");
  const a=[];for(let i=0;i<s.length;i+=4){const n=(q.indexOf(s[i])<<18)|(q.indexOf(s[i+1])<<12)|((s[i+2]==="="?0:q.indexOf(s[i+2]))<<6)|(s[i+3]==="="?0:q.indexOf(s[i+3]));a.push((n>>>16)&255);if(s[i+2]!=="=")a.push((n>>>8)&255);if(s[i+3]!=="=")a.push(n&255);}
  if(b64(a)!==s)throw Error("noncanonical base64");return Uint8Array.from(a);
}
function sha256(input) {
  const a=typeof input==="string"?utf8(input):input;
  const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  const n=Math.ceil((a.length+9)/64)*64,p=new Uint8Array(n);p.set(a);p[a.length]=128;
  const bits=BigInt(a.length)*8n;for(let i=0;i<8;i++)p[n-1-i]=Number((bits>>BigInt(8*i))&255n);
  const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  const R=(x,n)=>(x>>>n)|(x<<(32-n)),w=new Int32Array(64);
  for(let off=0;off<n;off+=64){
    for(let i=0;i<16;i++)w[i]=(p[off+4*i]<<24)|(p[off+4*i+1]<<16)|(p[off+4*i+2]<<8)|p[off+4*i+3];
    for(let i=16;i<64;i++){const x=w[i-15],y=w[i-2];w[i]=(w[i-16]+(R(x,7)^R(x,18)^(x>>>3))+w[i-7]+(R(y,17)^R(y,19)^(y>>>10)))|0;}
    let [a,b,c,d,e,f,g,h]=H;
    for(let i=0;i<64;i++){const t1=(h+(R(e,6)^R(e,11)^R(e,25))+((e&f)^(~e&g))+K[i]+w[i])|0,t2=((R(a,2)^R(a,13)^R(a,22))+((a&b)^(a&c)^(b&c)))|0;h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0;}
    const v=[a,b,c,d,e,f,g,h];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])|0;
  }
  return H.map(x=>(x>>>0).toString(16).padStart(8,"0")).join("");
}
return {unwrap,utf8,unutf8,unhex,b64,unb64,sha256};

})();
const archive=(function(){

function gunzip(input, maxOutput) {
  const a=input;
  if(!(a instanceof Uint8Array)||a.length<18||a.length>16777216)throw Error("gzip input bound");
  if(a[0]!==31||a[1]!==139||a[2]!==8||(a[3]&224))throw Error("gzip header");
  let at=10;const flags=a[3];
  function need(n){if(at+n>a.length-8)throw Error("truncated gzip header");}
  if(flags&4){need(2);const n=a[at]|(a[at+1]<<8);at+=2;need(n);at+=n;}
  for(const f of [8,16])if(flags&f){let n=0;do{need(1);n++;if(n>65536)throw Error("gzip field bound");}while(a[at++]!==0);}
  const crcTable=new Uint32Array(256);
  for(let i=0;i<256;i++){let x=i;for(let k=0;k<8;k++)x=(x>>>1)^((x&1)?0xedb88320:0);crcTable[i]=x>>>0;}
  function crc(b,start,end){let c=0xffffffff;for(let i=start;i<end;i++)c=crcTable[(c^b[i])&255]^(c>>>8);return(c^0xffffffff)>>>0;}
  if(flags&2){need(2);if((crc(a,0,at)&65535)!==(a[at]|(a[at+1]<<8)))throw Error("gzip header CRC");at+=2;}
  let bit=at*8;const endBit=(a.length-8)*8;
  function read(n){if(bit+n>endBit)throw Error("deflate truncated");let v=0,s=0;while(n){const k=Math.min(n,8-(bit&7));v|=((a[bit>>>3]>>>(bit&7))&((1<<k)-1))<<s;bit+=k;s+=k;n-=k;}return v>>>0;}
  function tree(lengths) {
    const counts=new Int32Array(16),next=new Int32Array(16),tables=[];let max=0;
    for(const n of lengths){if(n<0||n>15)throw Error("huffman length");if(n){counts[n]++;max=Math.max(max,n);}}
    let left=1,code=0;for(let n=1;n<=15;n++){left=2*left-counts[n];if(left<0)throw Error("oversubscribed huffman");code=(code+counts[n-1])*2;next[n]=code;if(counts[n]){tables[n]=new Int32Array(1<<n);tables[n].fill(-1);}}
    for(let s=0;s<lengths.length;s++){const n=lengths[s];if(n)tables[n][next[n]++]=s;}
    return {max,tables};
  }
  function symbol(t){let c=0;for(let n=1;n<=t.max;n++){c=(c<<1)|read(1);if(t.tables[n]&&t.tables[n][c]>=0)return t.tables[n][c];}throw Error("invalid huffman symbol");}
  const out=new Uint8Array(maxOutput);let used=0;
  const lb=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
  const le=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
  const db=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
  const de=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
  let final=0,blocks=0;
  while(!final){
    if(++blocks>1048576)throw Error("deflate block bound");
    final=read(1);const type=read(2);
    if(type===0){bit=(bit+7)&~7;const n=read(16),inverse=read(16);if((n^inverse)!==65535)throw Error("stored complement");if(used+n>maxOutput)throw Error("expanded bound");for(let i=0;i<n;i++)out[used++]=read(8);continue;}
    let lt,dt;
    if(type===1){lt=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));dt=tree(Array(32).fill(5));}
    else if(type===2){
      const nl=read(5)+257,nd=read(5)+1,nc=read(4)+4;if(nl>286)throw Error("HLIT");
      const order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15];
      const cl=Array(19).fill(0);for(let i=0;i<nc;i++)cl[order[i]]=read(3);
      const ct=tree(cl),all=[];
      while(all.length<nl+nd){const s=symbol(ct);if(s<=15)all.push(s);else{let n,v=0;if(s===16){if(!all.length)throw Error("repeat without previous");n=read(2)+3;v=all[all.length-1];}else if(s===17)n=read(3)+3;else if(s===18)n=read(7)+11;else throw Error("repeat code");if(all.length+n>nl+nd)throw Error("huffman repeat overrun");for(let i=0;i<n;i++)all.push(v);}}
      if(all[256]===0)throw Error("missing end code");lt=tree(all.slice(0,nl));dt=tree(all.slice(nl));
    }else throw Error("reserved deflate block");
    for(;;){
      const s=symbol(lt);if(s===256)break;
      if(s<256){if(used>=maxOutput)throw Error("expanded bound");out[used++]=s;continue;}
      if(s<257||s>285)throw Error("reserved length");
      const n=lb[s-257]+read(le[s-257]),d=symbol(dt);if(d>29)throw Error("reserved distance");
      const distance=db[d]+read(de[d]);if(distance>used||used+n>maxOutput)throw Error("distance/output bound");
      for(let i=0;i<n;i++){out[used]=out[used-distance];used++;}
    }
  }
  if(Math.ceil(bit/8)!==a.length-8)throw Error("gzip trailing member/data");
  const u32=i=>(a[i]|(a[i+1]<<8)|(a[i+2]<<16)|(a[i+3]<<24))>>>0;
  if(u32(a.length-4)!==(used>>>0)||u32(a.length-8)!==crc(out,0,used))throw Error("gzip trailer mismatch");
  return out.slice(0,used);
}
function losslessJSON(text) {
  let i=0,out="";
  while(i<text.length){
    if(text[i]==='"'){const start=i++;let done=false;while(i<text.length){const c=text[i++];if(c==="\\"){if(i>=text.length)throw Error("truncated JSON string");i++;}else if(c==='"'){done=true;break;}}if(!done)throw Error("unterminated JSON string");out+=text.slice(start,i);}
    else if(text[i]==="-"||(text[i]>="0"&&text[i]<="9")){const m=/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/.exec(text.slice(i));if(!m)throw Error("bad JSON number");const n=m[0];if(!/[.eE]/.test(n)&&(BigInt(n)>9007199254740991n||BigInt(n)<-9007199254740991n))out+=JSON.stringify(n);else out+=n;i+=n.length;}
    else out+=text[i++];
  }
  return JSON.parse(out);
}
return {gunzip,losslessJSON};

})();
return {...basic,...archive};
