function makeJ2ColdMediaCodec(I){
"use strict";
 const checks=[],filePins=[];
 const need=(ok,name)=>{checks.push({name,passed:!!ok});if(!ok)throw Error(name);};
 const eq=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
 const dec64=function(raw){
 if(typeof raw!=="string"||/[^A-Za-z0-9+/=\r\n]/.test(raw))throw Error("base64 alphabet");
 const s=raw.replace(/[\r\n]/g,""),alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 if(s.length%4||! /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s))throw Error("base64 framing");
 const out=[];for(let i=0;i<s.length;i+=4){const a=alphabet.indexOf(s[i]),b=alphabet.indexOf(s[i+1]),c=s[i+2]==="="?0:alphabet.indexOf(s[i+2]),d=s[i+3]==="="?0:alphabet.indexOf(s[i+3]);if((s[i+2]==="="&&(b&15))||(s[i+3]==="="&&s[i+2]!=="="&&(c&3)))throw Error("base64 pad bits");const v=(a<<18)|(b<<12)|(c<<6)|d;out.push((v>>>16)&255);if(s[i+2]!=="=")out.push((v>>>8)&255);if(s[i+3]!=="=")out.push(v&255);}return new Uint8Array(out);
};
 const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
 const F=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("positive rational denominator");const g=gcd(n,d);return[n/g,d/g];};
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),div=(a,b)=>F(a[0],a[1]*BigInt(b)),lt=(a,b)=>a[0]*b[1]<b[0]*a[1];
 const pair=a=>a.map(String),point=a=>Number(a[0])/Number(a[1]);
 function q32(a){const sign=a[0]<0n?-1n:1n,n=(a[0]<0n?-a[0]:a[0])*(1n<<32n);let v=n/a[1];const r=n%a[1];if(r*2n>a[1]||(r*2n===a[1]&&v%2n===1n))v++;return sign*v;}
 const U16=(a,i)=>a[i]+256*a[i+1],U32=(a,i)=>(a[i]+256*a[i+1]+65536*a[i+2]+16777216*a[i+3])>>>0,BE32=(a,i)=>U32([a[i+3],a[i+2],a[i+1],a[i]],0);
 const ascii=a=>String.fromCharCode(...a),bytes=s=>Array.from(s,c=>c.charCodeAt(0)),le16=n=>[n&255,(n>>>8)&255],le32=n=>[n&255,(n>>>8)&255,(n>>>16)&255,(n>>>24)&255];
 function chunk(tag,body){return bytes(tag).concat(le32(body.length),body,body.length%2?[0]:[]);}
 function crc32(a){let c=0xffffffff;for(const v of a){c^=v;for(let j=0;j<8;j++)c=(c>>>1)^((c&1)?0xedb88320:0);}return(c^0xffffffff)>>>0;}
 function adler32(a){let x=1,y=0;for(const v of a){x=(x+v)%65521;y=(y+x)%65521;}return(y*65536+x)>>>0;}
 function storedZlib(a,label){
  need(a.length>=11&&a[0]===0x78&&a[1]===0x01&&(a[0]*256+a[1])%31===0,label+" canonical level0 zlib header");
  let at=2,final=false,out=[];
  while(!final){need(at+5<=a.length-4,label+" complete stored header");const h=a[at++];need(h===0||h===1,label+" stored block type/padding");final=h===1;const n=U16(a,at),anti=U16(a,at+2);at+=4;need((n^anti)===65535&&at+n<=a.length-4&&out.length+n<=3104,label+" bounded complete stored block");out.push(...a.slice(at,at+n));at+=n;}
  need(at===a.length-4&&out.length===3104&&adler32(out)===BE32(a,at),label+" whole zlib stream and Adler32");return out;
 }
 function riff(a,label){let at=0,out=[];while(at<a.length){need(at+8<=a.length&&out.length<8,label+" RIFF framing");const n=U32(a,at+4),end=at+8+n;need(end+n%2<=a.length&&(! (n%2)||a[end]===0),label+" RIFF bound/pad");out.push([ascii(a.slice(at,at+4)),a.slice(at+8,end)]);at=end+n%2;}need(at===a.length,label+" whole RIFF");return out;}
 const avih=[250000,12288,0,16,4,0,1,3072,32,32,0,0,0,0].flatMap(le32);
 const strh=bytes("vidsDIB ").concat(le32(0),le16(0),le16(0),[0,1,4,0,4,3072,0xffffffff,0].flatMap(le32),[0,0,32,32].flatMap(le16));
 const strf=[40,32,32].flatMap(le32).concat(le16(1),le16(24),[0,3072,0,0,0,0].flatMap(le32));
 const aviHeader=chunk("LIST",bytes("hdrl").concat(chunk("avih",avih),chunk("LIST",bytes("strl").concat(chunk("strh",strh),chunk("strf",strf)))));
 const aviIndex=Array.from({length:4},(_,i)=>bytes("00db").concat([16,4+i*3080,3072].flatMap(le32))).flat();
 const wavFormat=le16(1).concat(le16(1),le32(16000),le32(32000),le16(2),le16(16));
 function strictUTF8(a,label){
  let i=0;
  while(i<a.length){
   const b=a[i++];if(b<=0x7f)continue;
   let n,lo=0x80,hi=0xbf;
   if(b>=0xc2&&b<=0xdf)n=1;
   else if(b>=0xe0&&b<=0xef){n=2;if(b===0xe0)lo=0xa0;if(b===0xed)hi=0x9f;}
   else if(b>=0xf0&&b<=0xf4){n=3;if(b===0xf0)lo=0x90;if(b===0xf4)hi=0x8f;}
   else throw Error(label+" invalid UTF8 leading byte");
   need(i+n<=a.length&&a[i]>=lo&&a[i]<=hi,label+" complete canonical UTF8 scalar");
   i++;for(let k=1;k<n;k++,i++)need(a[i]>=0x80&&a[i]<=0xbf,label+" canonical UTF8 continuation");
  }
  return true;
 }
 function decode(mode,a,label){
  need(Number.isInteger(mode)&&mode>=0&&mode<4&&a instanceof Uint8Array,label+" actual bounded byte buffer/modality");
  need(a.length<=32768,label+" original codec payload cap");
  if(mode===0){need(a.length<=63,label+" bounded original text");strictUTF8(a,label);return Array.from(a);}
  if(mode===1){
   need(eq(Array.from(a.slice(0,8)),[137,80,78,71,13,10,26,10]),label+" PNG signature");let at=8,parts=[];
   while(at<a.length){need(at+12<=a.length&&parts.length<3,label+" PNG chunk framing");const n=BE32(a,at);need(at+12+n<=a.length,label+" PNG chunk bound");const tag=a.slice(at+4,at+8),body=a.slice(at+8,at+8+n);need(crc32(Array.from(tag).concat(Array.from(body)))===BE32(a,at+8+n),label+" actual PNG CRC");parts.push([ascii(tag),Array.from(body)]);at+=12+n;}
   need(at===a.length&&parts.map(x=>x[0]).join(",")==="IHDR,IDAT,IEND"&&eq(parts[0][1],[0,0,0,32,0,0,0,32,8,2,0,0,0])&&parts[2][1].length===0,label+" exact PNG header and whole file");
   const rows=storedZlib(parts[1][1],label);need(Array.from({length:32},(_,y)=>rows[97*y]).every(x=>x===0),label+" PNG filter zero");
   return Array.from({length:32},(_,y)=>rows.slice(97*y+1,97*y+97)).flat();
  }
  need(ascii(a.slice(0,4))==="RIFF"&&a.length>=12&&U32(a,4)+8===a.length,label+" RIFF outer");
  const parts=riff(Array.from(a.slice(12)),label);
  if(mode===2){need(ascii(a.slice(8,12))==="WAVE"&&parts.map(x=>x[0]).join(",")==="fmt ,data"&&eq(parts[0][1],wavFormat)&&parts[1][1].length===32000,label+" exact WAV PCM16 mono16k");return Array.from({length:16000},(_,i)=>{const w=U16(parts[1][1],2*i);return w>=32768?w-65536:w;});}
  need(mode===3&&ascii(a.slice(8,12))==="AVI "&&parts.map(x=>x[0]).join(",")==="LIST,LIST,idx1"&&eq(chunk(parts[0][0],parts[0][1]),aviHeader)&&ascii(parts[1][1].slice(0,4))==="movi"&&eq(parts[2][1],aviIndex),label+" exact AVI header/index");
  const frames=riff(parts[1][1].slice(4),label+" frames");need(frames.length===4&&frames.every(([t,b])=>t==="00db"&&b.length===3072),label+" complete four DIB frames");
  const rgb=[];for(const [,b] of frames)for(let y=0;y<32;y++)for(let x=0;x<32;x++)for(const c of [2,1,0])rgb.push(b[(31-y)*96+3*x+c]);return rgb;
 }
 function edit(a,b){let prev=Array.from({length:b.length+1},(_,i)=>i);for(let i=0;i<a.length;i++){const row=[i+1];for(let j=0;j<b.length;j++)row.push(Math.min(row[j]+1,prev[j+1]+1,prev[j]+(a[i]!==b[j])));prev=row;}return prev[b.length];}
 function quality(mode,a,b){if(mode===0){const distance=edit(a,b);return {q:sub(F(1n),F(distance,Math.max(1,a.length,b.length))),edit_distance:distance};}let ss=0n;need(a.length===b.length&&a.length===[64,3072,16000,12288][mode],"quality fixed decoded size "+mode);for(let i=0;i<a.length;i++){const d=BigInt(a[i]-b[i]);ss+=d*d;}const span=mode===2?65535n:255n,den=BigInt(a.length)*span*span;return{q:sub(F(1n),F(ss,den)),squared_error_sum:ss.toString(),squared_error_denominator:den.toString()};}

 function pinBytes(a){const h=I.utf8("blob "+a.length+"\0"),b=new Uint8Array(h.length+a.length);b.set(h);b.set(a,h.length);return{bytes:a.length,sha256:I.sha256(a),git_blob:I.sha1(b)};}
 function publicDigest(parts){
  let total=0;for(const p of parts)total+=8+p.length;
  const data=new Uint8Array(total);let at=0;
  for(const p of parts){need(p instanceof Uint8Array&&p.length<=65536,"literal bounded public component");let n=p.length;for(let j=7;j>=0;j--){data[at+j]=n&255;n=Math.floor(n/256);}data.set(p,at+8);at+=8+p.length;}
  return I.sha256(data);
 }
 function parseTar(raw){
  need(raw instanceof Uint8Array&&raw.length<=3145728&&raw.length%512===0,"whole bounded original tar");
  const files={};let at=0;
  function oct(a,label){const s=ascii(a).replace(/[\0 ]+$/g,"").replace(/^ +/g,"");need(/^[0-7]+$/.test(s),label+" octal field");const n=parseInt(s,8);need(Number.isSafeInteger(n)&&n>=0,label+" finite tar integer");return n;}
  function name(a){const first=a.indexOf(0),p=first<0?a:a.slice(0,first);need(p.every(v=>v<128),"ASCII fixed archive path");return ascii(p);}
  while(at+512<=raw.length){
   const h=raw.slice(at,at+512);
   if(h.every(x=>x===0)){need(raw.length-at>=1024&&raw.slice(at).every(x=>x===0),"complete original tar zero terminator");at=raw.length;break;}
   need(Object.keys(files).length<145&&ascii(h.slice(257,265))==="ustar\u000000"&&h[156]===48,"original regular USTAR file");
   let sum=0;for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:h[j];
   need(sum===oct(h.slice(148,156),"checksum"),"whole original tar header checksum");
   const prefix=name(h.slice(345,500)),base=name(h.slice(0,100)),path=prefix?prefix+"/"+base:base;
   need(/^[A-Za-z0-9_.\/-]+$/.test(path)&&!path.startsWith("/")&&path.split("/").every(x=>x!==""&&x!=="."&&x!=="..")&&!(path in files),"unique original ordinary archive path");
   const size=oct(h.slice(124,136),"size"),start=at+512,end=start+size,next=start+Math.ceil(size/512)*512;
   need(size<=65536&&next<=raw.length&&raw.slice(end,next).every(x=>x===0),"complete bounded original file and zero pad");
   files[path]=raw.slice(start,end);at=next;
  }
  need(at===raw.length&&Object.keys(files).length===145,"whole145-file original archive");
  const manifest=files["BANK_MANIFEST.json"];
  need(manifest&&manifest.length===61803&&I.sha256(manifest)==="909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c"&&manifest.every(x=>x<128),"whole original bank manifest");
  const bank=JSON.parse(ascii(manifest)),expected=new Set(["BANK_MANIFEST.json"]);
  need(bank.schema==="epic16-neural-media-bank-v1"&&bank.packets.length===16,"fixed actual sixteen packet bank");
  for(const packet of bank.packets){
   need(packet.inputs.length===packet.targets.length&&packet.inputs.length===4,"all original modal files");
   for(const row of [...packet.inputs,...packet.targets,packet.embedding]){
    const value=files[row.name];need(value&&value.length===row.bytes&&I.sha256(value)===row.sha256&&!expected.has(row.name),"whole unique original bank member");
    expected.add(row.name);
   }
  }
  need(expected.size===145&&Object.keys(files).every(x=>expected.has(x)),"no unbound original archive member");
  return{bank,files};
 }
 return{decode,quality,strictUTF8,publicDigest,parseTar,pinBytes,F,pair,point,eq,U16,U32,ascii,checks:()=>checks.length};
}
