function referenceHeadBinaryCodec() {
  "use strict";
  const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  function decode(raw){
    if(typeof raw!=="string")throw Error("base64 type");
    const s=raw.replace(/[\r\n]/g,"");
    if(s.length%4!==0||!/^[A-Za-z0-9+/]*={0,2}$/.test(s))throw Error("base64 grammar");
    const pad=s.endsWith("==")?2:s.endsWith("=")?1:0;
    const out=new Uint8Array(s.length/4*3-pad);let k=0;
    for(let i=0;i<s.length;i+=4){
      const a=alphabet.indexOf(s[i]),b=alphabet.indexOf(s[i+1]),c=s[i+2]==="="?0:alphabet.indexOf(s[i+2]),d=s[i+3]==="="?0:alphabet.indexOf(s[i+3]);
      if(a<0||b<0||c<0||d<0)throw Error("base64 alphabet");
      const x=(a<<18)|(b<<12)|(c<<6)|d;
      if(k<out.length)out[k++]=(x>>>16)&255;
      if(k<out.length)out[k++]=(x>>>8)&255;
      if(k<out.length)out[k++]=x&255;
    }
    if((pad===2&&(alphabet.indexOf(s[s.length-3])&15)!==0)||(pad===1&&(alphabet.indexOf(s[s.length-2])&3)!==0))throw Error("base64 unused bits");
    return out;
  }
  function encode(a){let s="";for(let i=0;i<a.length;i+=3){const x=(a[i]<<16)|((a[i+1]||0)<<8)|(a[i+2]||0);s+=alphabet[(x>>>18)&63]+alphabet[(x>>>12)&63]+(i+1<a.length?alphabet[(x>>>6)&63]:"=")+(i+2<a.length?alphabet[x&63]:"=");}return s;}
  function pin(a,I){const head=I.utf8("blob "+a.length+"\0"),whole=new Uint8Array(head.length+a.length);whole.set(head);whole.set(a,head.length);return {bytes:a.length,sha256:I.sha256(a),git_blob:I.sha1(whole)};}
  function words(a){if(a.length%4)throw Error("unaligned words");const d=new DataView(a.buffer,a.byteOffset,a.byteLength),v=[];for(let i=0;i<a.length;i+=4)v.push(d.getUint32(i,true));return v;}
  function bytes(v){const a=new Uint8Array(v.length*4),d=new DataView(a.buffer);for(let i=0;i<v.length;i++)d.setUint32(i*4,v[i],true);return a;}
  return {decode,encode,pin,words,bytes};
}