if (!load("ROOT_LP_PROXY_DEFECT_ARMED") || load("ROOT_LP_PROXY_DEFECT_ENTERED") || load("ROOT_LP_PROXY_DEFECT_ACTUAL_ORIGINAL")) throw new Error("single-invocation guard");
store("ROOT_LP_PROXY_DEFECT_ENTERED",{attempt_id:"ndu-lp-proxy-defect-fixed288-exact-js-v1",armed:load("ROOT_LP_PROXY_DEFECT_ARMED"),state:"ENTERED"});
// @exec: {"yield_time_ms": 30000, "max_output_tokens": 1500}
const metadataDigest = function metadataDigest(textValue) {
  const bytes=[];
  for (const ch of textValue) {const x=ch.codePointAt(0); if(x<128)bytes.push(x);else if(x<2048)bytes.push(192|(x>>6),128|(x&63));else if(x<65536)bytes.push(224|(x>>12),128|((x>>6)&63),128|(x&63));else bytes.push(240|(x>>18),128|((x>>12)&63),128|((x>>6)&63),128|(x&63));}
  function pad(a){const n=a.length;const b=a.slice();b.push(128);while(b.length%64!==56)b.push(0);const high=Math.floor(n/536870912),low=(n*8)>>>0;for(let k=3;k>=0;k--)b.push((high>>>(8*k))&255);for(let k=3;k>=0;k--)b.push((low>>>(8*k))&255);return b;}
  const hex=a=>a.map(v=>(v>>>0).toString(16).padStart(8,"0")).join("");
  const rotr=(x,n)=>(x>>>n)|(x<<(32-n));
  function sha256(a) {const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];const b=pad(a);for(let pos=0;pos<b.length;pos+=64){const w=new Array(64);for(let i=0;i<16;i++)w[i]=(b[pos+4*i]<<24)|(b[pos+4*i+1]<<16)|(b[pos+4*i+2]<<8)|b[pos+4*i+3];for(let i=16;i<64;i++){const s0=rotr(w[i-15],7)^rotr(w[i-15],18)^(w[i-15]>>>3),s1=rotr(w[i-2],17)^rotr(w[i-2],19)^(w[i-2]>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)|0;}let [aa,bb,cc,dd,ee,ff,gg,hh]=H;for(let i=0;i<64;i++){const s1=rotr(ee,6)^rotr(ee,11)^rotr(ee,25),ch=(ee&ff)^(~ee&gg),t1=(hh+s1+ch+K[i]+w[i])|0,s0=rotr(aa,2)^rotr(aa,13)^rotr(aa,22),maj=(aa&bb)^(aa&cc)^(bb&cc),t2=(s0+maj)|0;hh=gg;gg=ff;ff=ee;ee=(dd+t1)|0;dd=cc;cc=bb;bb=aa;aa=(t1+t2)|0;}[aa,bb,cc,dd,ee,ff,gg,hh].forEach((v,i)=>H[i]=(H[i]+v)|0);}return hex(H);}
  function sha1(a){const H=[0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0];const b=pad(a);const rol=(x,n)=>(x<<n)|(x>>>(32-n));for(let p=0;p<b.length;p+=64){const w=new Array(80);for(let i=0;i<16;i++)w[i]=(b[p+4*i]<<24)|(b[p+4*i+1]<<16)|(b[p+4*i+2]<<8)|b[p+4*i+3];for(let i=16;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);let [a0,b0,c0,d0,e0]=H;for(let i=0;i<80;i++){let f,k;if(i<20){f=(b0&c0)|(~b0&d0);k=0x5a827999;}else if(i<40){f=b0^c0^d0;k=0x6ed9eba1;}else if(i<60){f=(b0&c0)|(b0&d0)|(c0&d0);k=0x8f1bbcdc;}else{f=b0^c0^d0;k=0xca62c1d6;}const t=(rol(a0,5)+f+e0+k+w[i])|0;e0=d0;d0=c0;c0=rol(b0,30);b0=a0;a0=t;}[a0,b0,c0,d0,e0].forEach((v,i)=>H[i]=(H[i]+v)|0);}return hex(H);}
  const header=Array.from("blob "+bytes.length+"\0",x=>x.charCodeAt(0));
  return {bytes:bytes.length,sha256:sha256(bytes),git_blob:sha1(header.concat(bytes))};
};
const source = load("ROOT_LP_PROXY_DEFECT_SOURCE");
const expectedSource = {"bytes":29892,"sha256":"e4e451e175158454a848821e903097dbb5b9f143bae503ea9bdcaf69618c6651","git_blob":"ba0437d5a36d3b5ccbcf39d67508607ba3aa6cd4"};
if (typeof source !== "string") throw new Error("Frozen JS source text absent");
const gotSource = metadataDigest(source);
if (!["bytes","sha256","git_blob"].every(k=>gotSource[k]===expectedSource[k])) throw new Error("Frozen JS source identity differs");
const specText = load("ROOT_LP_PROXY_DEFECT_SPEC_TEXT");
const specPin = load("ROOT_LP_PROXY_DEFECT_SPEC_PIN");
if (typeof specText !== "string" || !specPin) throw new Error("Concrete SPEC absent");
const gotSpec = metadataDigest(specText);
if (!["bytes","sha256","git_blob"].every(k=>gotSpec[k]===specPin[k])) throw new Error("Concrete SPEC identity differs");
const texts = load("ROOT_LP_PROXY_DEFECT_COMPLETE_REPORT_TEXTS");
const run = Function("return (" + source + ")")();
const actual = run({source_text:source,spec_text:specText,spec_pin:specPin,texts});
store("ROOT_LP_PROXY_DEFECT_ACTUAL_ORIGINAL",actual);
text(actual.normal ? {normal:true,result_pin:actual.result_pin,work:actual.result.work,wall_ms:actual.result.wall_ms,original_summary:actual.result.original_summary} : {normal:false,failure_pin:actual.failure_pin,error:actual.failure.error,progress:actual.failure.progress,work:actual.failure.work});
