function makeJ1ImageInputDecoder(integrity){
"use strict";
const need=(v,s)=>{if(!v)throw Error(s);};
function decodeBase64(text,expectedBytes){
 need(typeof text==="string"&&Number.isSafeInteger(expectedBytes)&&expectedBytes>=0,"bounded base64 input");
 const clean=text.replace(/[\r\n]/g,"");
 need(clean.length===4*Math.ceil(expectedBytes/3)&&/^[A-Za-z0-9+/]*={0,2}$/.test(clean),"canonical base64 alphabet/size");
 need((clean.match(/=+$/)||[""])[0].length===(3-expectedBytes%3)%3,"exact base64 padding");
 const alpha="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",out=new Uint8Array(expectedBytes);let at=0;
 for(let i=0;i<clean.length;i+=4){
  const c=clean.slice(i,i+4),a=alpha.indexOf(c[0]),b=alpha.indexOf(c[1]),d=c[2]==="="?0:alpha.indexOf(c[2]),e=c[3]==="="?0:alpha.indexOf(c[3]);
  need(a>=0&&b>=0&&d>=0&&e>=0&&(i+4===clean.length||!c.includes("=")),"base64 group");
  if(at<out.length)out[at++]=(a<<2)|(b>>4);
  if(at<out.length)out[at++]=((b&15)<<4)|(d>>2);
  if(at<out.length)out[at++]=((d&3)<<6)|e;
  if(c[2]==="=")need(c[3]==="="&&(b&15)===0,"base64 final two pad bits");
  else if(c[3]==="=")need((d&3)===0,"base64 final pad bits");
 }
 need(at===expectedBytes,"complete base64 decode");return out;
}
function pinBytes(raw){
 const h=integrity.utf8("blob "+raw.length+"\0"),all=new Uint8Array(h.length+raw.length);all.set(h);all.set(raw,h.length);
 return{bytes:raw.length,sha256:integrity.sha256(raw),git_blob:integrity.sha1(all)};
}
const table=Array.from({length:256},(_,i)=>{let x=i;for(let j=0;j<8;j++)x=(x>>>1)^((x&1)?0xedb88320:0);return x>>>0;});
function crc32(a){let c=0xffffffff;for(const b of a)c=(c>>>8)^table[(c^b)&255];return(c^0xffffffff)>>>0;}
const u32le=(a,i)=>(a[i]|a[i+1]<<8|a[i+2]<<16|a[i+3]<<24)>>>0;
const u32be=(a,i)=>(a[i]<<24|a[i+1]<<16|a[i+2]<<8|a[i+3])>>>0;
function inflate(raw,cap){
 need(raw instanceof Uint8Array&&raw.length>0&&cap<=3*1024*1024,"bounded deflate");
 const out=new Uint8Array(cap);let bit=0,n=0,blocks=0;
 function bits(k){need(k>=0&&k<=16&&bit+k<=raw.length*8,"deflate bit bounds");let v=0;for(let j=0;j<k;j++,bit++)v|=((raw[bit>>3]>>(bit&7))&1)<<j;return v;}
 function build(lengths){
  need(lengths.every(x=>Number.isInteger(x)&&x>=0&&x<=15),"Huffman lengths");
  const count=Array(16).fill(0);for(const l of lengths)count[l]++;
  let left=1,max=0;for(let l=1;l<=15;l++){left=left*2-count[l];need(left>=0,"oversubscribed Huffman tree");if(count[l])max=l;}
  const next=Array(16).fill(0),maps=Array.from({length:16},()=>new Map());let code=0;
  for(let l=1;l<=15;l++){code=(code+(l===1?0:count[l-1]))<<1;next[l]=code;}
  for(let s=0;s<lengths.length;s++){const l=lengths[s];if(!l)continue;const v=next[l]++;let rev=0;for(let j=0;j<l;j++)rev=(rev<<1)|((v>>j)&1);maps[l].set(rev,s);}
  return{max,maps};
 }
 function symbol(t){let c=0;for(let l=1;l<=t.max;l++){c|=bits(1)<<(l-1);if(t.maps[l].has(c))return t.maps[l].get(c);}throw Error("invalid Huffman symbol");}
 const lb=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
 const le=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
 const db=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
 const de=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
 let last=false;
 while(!last){
  need(++blocks<=100000,"bounded deflate block count");last=bits(1)===1;const kind=bits(2);
  if(kind===0){
   bit=(bit+7)&~7;const len=bits(16),complement=bits(16);need((len^complement)===65535&&n+len<=cap,"stored block bound");
   for(let j=0;j<len;j++)out[n++]=bits(8);continue;
  }
  need(kind===1||kind===2,"defined deflate block type");let lit,dist;
  if(kind===1){lit=build(Array.from({length:288},(_,j)=>j<144?8:j<256?9:j<280?7:8));dist=build(Array(32).fill(5));}
  else{
   const nl=bits(5)+257,nd=bits(5)+1,nc=bits(4)+4,order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],cl=Array(19).fill(0);
   need(nl<=286&&nd<=32,"dynamic dimensions");for(let j=0;j<nc;j++)cl[order[j]]=bits(3);
   const ct=build(cl),lens=[];
   while(lens.length<nl+nd){
    const s=symbol(ct);
    if(s<=15)lens.push(s);
    else{
     let count,value;if(s===16){need(lens.length>0,"repeat requires prior code");count=bits(2)+3;value=lens[lens.length-1];}
     else if(s===17){count=bits(3)+3;value=0;}
     else{need(s===18,"code length symbol");count=bits(7)+11;value=0;}
     need(lens.length+count<=nl+nd,"code-length repeat bound");for(let j=0;j<count;j++)lens.push(value);
    }
   }
   need(lens[256]>0,"literal tree has end symbol");lit=build(lens.slice(0,nl));dist=build(lens.slice(nl));
  }
  while(true){
   const s=symbol(lit);if(s===256)break;
   if(s<256){need(n<cap,"literal output cap");out[n++]=s;continue;}
   need(s>=257&&s<=285,"legal length symbol");const length=lb[s-257]+bits(le[s-257]),d=symbol(dist);
   need(d<30,"legal distance symbol");const distance=db[d]+bits(de[d]);
   need(distance<=n&&distance<=32768&&n+length<=cap,"bounded legal back reference");
   for(let j=0;j<length;j++){out[n]=out[n-distance];n++;}
  }
 }
 need(Math.ceil(bit/8)===raw.length,"single complete deflate stream");return out.slice(0,n);
}
function gunzip(raw,cap){
 need(raw.length>=18&&raw[0]===31&&raw[1]===139&&raw[2]===8&&raw[3]===0,"fixed gzip header without optional fields");
 const body=inflate(raw.subarray(10,raw.length-8),cap);
 need(u32le(raw,raw.length-8)===crc32(body)&&u32le(raw,raw.length-4)===body.length,"whole gzip CRC and size");
 return body;
}

function ascii(raw){need(raw.every(x=>x<128),"ASCII framing");let out="";for(let i=0;i<raw.length;i+=8192)out+=String.fromCharCode(...raw.subarray(i,i+8192));return out;}
function field(raw,start,size){const v=raw.subarray(start,start+size),at=v.indexOf(0);return ascii(at<0?v:v.subarray(0,at));}
function octal(raw,start,size){const s=field(raw,start,size).trim();need(/^[0-7]*$/.test(s),"ordinary octal tar field");const n=s?parseInt(s,8):0;need(Number.isSafeInteger(n)&&n>=0,"bounded octal");return n;}
function untar(raw){
 need(raw.length%512===0&&raw.length<=3*1024*1024,"bounded whole tar");const files=new Map();let at=0,total=0,ended=false;
 while(at+512<=raw.length){
  const h=raw.subarray(at,at+512);if(h.every(v=>v===0)){need(raw.subarray(at).every(v=>v===0)&&raw.length-at>=1024,"complete tar terminator");ended=true;break;}
  const checksum=octal(h,148,8);let sum=0;for(let j=0;j<512;j++)sum+=(j>=148&&j<156)?32:h[j];need(sum===checksum,"tar header checksum");
  const short=field(h,0,100),prefix=field(h,345,155),name=prefix?prefix+"/"+short:short,size=octal(h,124,12),kind=h[156];
  need((kind===0||kind===48)&&name.length>0&&!name.startsWith("/")&&name.split("/").every(p=>p!==""&&p!=="."&&p!=="..")&&!files.has(name),"ordinary unique original file");
  need(size<=65536&&files.size<145&&at+512+size<=raw.length,"whole original tar member bound");
  files.set(name,raw.slice(at+512,at+512+size));total+=size;at+=512+Math.ceil(size/512)*512;
 }
 need(ended&&files.size===145&&total===1789527,"all145 original bytes");return files;
}
function zlibInflate(raw,cap){
 need(raw.length>=6&&(raw[0]&15)===8&&(raw[0]>>4)<=7&&((raw[0]<<8)+raw[1])%31===0&&!(raw[1]&32),"bounded ordinary zlib header");
 const out=inflate(raw.subarray(2,raw.length-4),cap);let a=1,b=0;
 for(const v of out){a=(a+v)%65521;b=(b+a)%65521;}
 need(u32be(raw,raw.length-4)===((b<<16)|a)>>>0,"whole zlib Adler32");return out;
}
function image(raw){
 const signature=[137,80,78,71,13,10,26,10];need(raw.length<=32768&&signature.every((b,j)=>raw[j]===b),"actual PNG signature/cap");
 let at=8;const parts=[];
 while(at<raw.length){
  need(at+12<=raw.length&&parts.length<3,"PNG full framing");const n=u32be(raw,at);
  need(at+12+n<=raw.length,"PNG body bound");
  const type=ascii(raw.subarray(at+4,at+8)),body=raw.subarray(at+8,at+8+n);
  need(crc32(raw.subarray(at+4,at+8+n))===u32be(raw,at+8+n),"PNG whole chunk CRC");
  parts.push({type,body});at+=12+n;
 }
 const header=[0,0,0,32,0,0,0,32,8,2,0,0,0];
 need(parts.length===3&&parts.map(x=>x.type).join(",")==="IHDR,IDAT,IEND"&&parts[0].body.length===13&&header.every((v,j)=>parts[0].body[j]===v)&&parts[2].body.length===0,"exact canonical RGB32 header/chunks");
 const scan=zlibInflate(parts[1].body,3105);need(scan.length===3104,"exact RGB row bytes");
 const rgb=new Uint8Array(3072);
 for(let y=0;y<32;y++){need(scan[y*97]===0,"canonical zero row filter");rgb.set(scan.subarray(y*97+1,y*97+97),y*96);}
 return rgb;
}
return {decodeBase64,pinBytes,crc32,inflate,gunzip,untar,ascii,image};
}
