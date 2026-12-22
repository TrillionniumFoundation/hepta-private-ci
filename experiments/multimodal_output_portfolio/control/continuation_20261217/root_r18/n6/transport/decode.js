"use strict";
// Raw RFC1951 transport: fixed-Huffman and stored blocks only.
const FIXED_TRANSPORT_LIMITS=Object.freeze({inputBytes:8388608,outputBytes:8388608,blocks:65536});
function inflateFixedOrStored(input,expectedBytes,options={}) {
 if(!(input instanceof Uint8Array))throw new TypeError("input must be Uint8Array");
 if(!Number.isInteger(expectedBytes)||expectedBytes<0||expectedBytes>FIXED_TRANSPORT_LIMITS.outputBytes)throw new RangeError("original byte bound");
 if(input.length===0||input.length>FIXED_TRANSPORT_LIMITS.inputBytes)throw new RangeError("compressed byte bound");
 const maxBlocks=options.maxBlocks===undefined?FIXED_TRANSPORT_LIMITS.blocks:options.maxBlocks;
 if(!Number.isInteger(maxBlocks)||maxBlocks<1||maxBlocks>FIXED_TRANSPORT_LIMITS.blocks)throw new RangeError("block bound");
 const out=new Uint8Array(expectedBytes),totalBits=input.length*8;
 let bit=0,used=0,blocks=0,fixedBlocks=0,storedBlocks=0,final=0;
 function take(n){if(bit+n>totalBits)throw new Error("truncated DEFLATE input");let v=0;for(let i=0;i<n;i++,bit++)v|=((input[bit>>>3]>>>(bit&7))&1)<<i;return v;}
 function code(n){let v=0;for(let i=0;i<n;i++)v=(v<<1)|take(1);return v;}
 function symbol(){
  let v=code(7);if(v<=23)return 256+v;
  v=(v<<1)|take(1);if(v>=48&&v<=191)return v-48;if(v>=192&&v<=199)return 280+v-192;
  v=(v<<1)|take(1);if(v>=400&&v<=511)return 144+v-400;
  throw new Error("invalid fixed Huffman symbol");
 }
 const lb=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
 const le=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
 const db=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
 const de=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
 do{
  if(++blocks>maxBlocks)throw new Error("DEFLATE block limit");
  final=take(1);const kind=take(2);
  if(kind===2)throw new Error("dynamic Huffman block forbidden");
  if(kind===3)throw new Error("reserved DEFLATE block");
  if(kind===0){
   storedBlocks++;bit=(bit+7)&~7;const len=take(16),complement=take(16);
   if((len^complement)!==65535)throw new Error("stored LEN/NLEN mismatch");
   if(used+len>expectedBytes||bit+len*8>totalBits)throw new Error("stored block bounds");
   out.set(input.subarray(bit>>>3,(bit>>>3)+len),used);bit+=len*8;used+=len;
  }else{
   fixedBlocks++;
   for(;;){
    const s=symbol();
    if(s<256){if(used>=expectedBytes)throw new Error("literal output bound");out[used++]=s;}
    else if(s===256)break;
    else{
     if(s>285)throw new Error("reserved length symbol");
     const i=s-257,len=lb[i]+take(le[i]),ds=code(5);
     if(ds>29)throw new Error("reserved distance symbol");
     const distance=db[ds]+take(de[ds]);
     if(distance>used||distance>32768)throw new Error("distance before output");
     if(used+len>expectedBytes)throw new Error("match output bound");
     for(let j=0;j<len;j++,used++)out[used]=out[used-distance];
    }
   }
  }
 }while(!final);
 if(used!==expectedBytes)throw new Error("original byte count mismatch");
 if(Math.ceil(bit/8)!==input.length)throw new Error("trailing compressed bytes");
 return{bytes:out,blocks,fixedBlocks,storedBlocks,consumedBits:bit};
}

function base64ToBytesBounded(text,maxBytes=FIXED_TRANSPORT_LIMITS.inputBytes){
 if(typeof text!=="string"||!Number.isInteger(maxBytes)||maxBytes<0||maxBytes>FIXED_TRANSPORT_LIMITS.inputBytes)throw new TypeError("base64 input bound");
 if((text.length&3)!==0||text.length>4*Math.ceil(maxBytes/3)||!/^[A-Za-z0-9+/]*={0,2}$/.test(text))throw new Error("invalid base64 encoding");
 const pad=text.endsWith("==")?2:text.endsWith("=")?1:0,size=text.length/4*3-pad;
 if(size>maxBytes||size<0)throw new Error("base64 decoded bound");
 const map=new Int16Array(128);map.fill(-1);const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 for(let i=0;i<64;i++)map[alphabet.charCodeAt(i)]=i;
 const out=new Uint8Array(size);let p=0;
 for(let i=0;i<text.length;i+=4){
  const c0=map[text.charCodeAt(i)],c1=map[text.charCodeAt(i+1)],c2=text[i+2]==="="?0:map[text.charCodeAt(i+2)],c3=text[i+3]==="="?0:map[text.charCodeAt(i+3)];
  if(c0<0||c1<0||c2<0||c3<0)throw new Error("base64 alphabet");
  if(i+4===text.length&&((pad===2&&(c1&15)!==0)||(pad===1&&(c2&3)!==0)))throw new Error("noncanonical base64 padding");
  const v=(c0<<18)|(c1<<12)|(c2<<6)|c3;
  if(p<size)out[p++]=(v>>>16)&255;if(p<size)out[p++]=(v>>>8)&255;if(p<size)out[p++]=v&255;
 }
 return out;
}
function bytesToBase64Bounded(bytes){
 if(!(bytes instanceof Uint8Array)||bytes.length>FIXED_TRANSPORT_LIMITS.outputBytes)throw new TypeError("base64 byte bound");
 const a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",parts=[];let part="";
 for(let i=0;i<bytes.length;i+=3){
  const n=bytes.length-i,v=(bytes[i]<<16)|((n>1?bytes[i+1]:0)<<8)|(n>2?bytes[i+2]:0);
  part+=a[(v>>>18)&63]+a[(v>>>12)&63]+(n>1?a[(v>>>6)&63]:"=")+(n>2?a[v&63]:"=");
  if(part.length>=16384){parts.push(part);part="";}
 }
 if(part)parts.push(part);return parts.join("");
}
function pinBinaryBytes(bytes,integrity){
 if(!(bytes instanceof Uint8Array)||bytes.length>FIXED_TRANSPORT_LIMITS.outputBytes)throw new TypeError("identity byte bound");
 const prefix=integrity.utf8("blob "+bytes.length+"\0"),object=new Uint8Array(prefix.length+bytes.length);
 object.set(prefix);object.set(bytes,prefix.length);
 return{bytes:bytes.length,sha256:integrity.sha256(bytes),git_blob:integrity.sha1(object)};
}
function receiveFixedTransport(compressed,record,originalExpected,integrity){
 if(!record||!originalExpected||record.codec!=="raw-deflate-fixed-or-stored-v1"||record.source_name!==originalExpected.name)throw new Error("frozen source identity");
 const o=record.original,t=record.transport;
 if(!o||!t||o.bytes!==originalExpected.bytes||o.sha256!==originalExpected.sha256)throw new Error("original manifest mismatch");
 if(!(compressed instanceof Uint8Array)||compressed.length>FIXED_TRANSPORT_LIMITS.inputBytes||compressed.length!==t.bytes||t.bytes>o.bytes||integrity.sha256(compressed)!==t.sha256)throw new Error("whole compressed identity");
 const decoded=inflateFixedOrStored(compressed,o.bytes),pins=pinBinaryBytes(decoded.bytes,integrity);
 if(pins.sha256!==originalExpected.sha256||pins.git_blob!==o.git_blob)throw new Error("whole original identity");
 const cpins=pinBinaryBytes(compressed,integrity);
 if(cpins.git_blob!==t.git_blob)throw new Error("compressed Git identity");
 return{...decoded,pins,compressedPins:cpins};
}
