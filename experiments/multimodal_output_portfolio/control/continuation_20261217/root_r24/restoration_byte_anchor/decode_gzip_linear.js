function decodePinnedGzipBase64(text,limit,integrity){
 const need=(v,m)=>{if(!v)throw Error(m);};
 const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 function unbase64(t,cap){
  need(typeof t==="string"&&t.length%4===0,"canonical base64 alphabet/padding");
  const pad=t.endsWith("==")?2:t.endsWith("=")?1:0,n=t.length/4*3-pad;need(n>=0&&n<=cap,"base64 cap");
  const contentEnd=t.length-pad;
  for(let i=0;i<contentEnd;i++)need(alphabet.indexOf(t[i])>=0,"canonical base64 alphabet/padding");
  for(let i=contentEnd;i<t.length;i++)need(t[i]==="=","canonical base64 alphabet/padding");
  const out=new Uint8Array(n);let j=0;
  for(let i=0;i<t.length;i+=4){const a=alphabet.indexOf(t[i]),b=alphabet.indexOf(t[i+1]),c=t[i+2]==="="?0:alphabet.indexOf(t[i+2]),d=t[i+3]==="="?0:alphabet.indexOf(t[i+3]);const word=(a<<18)|(b<<12)|(c<<6)|d;out[j++]=(word>>>16)&255;if(j<n)out[j++]=(word>>>8)&255;if(j<n)out[j++]=word&255;if(i+4===t.length)need((pad!==2||(b&15)===0)&&(pad!==1||(c&3)===0),"canonical pad bits");}return out;
 }
 const data=unbase64(text,2<<20);need(data.length>=18&&data[0]===31&&data[1]===139&&data[2]===8&&data[3]===0,"fixed single gzip header without optional fields");
 let pos=10,buf=0,bits=0,used=0,blocks=0;const end=data.length-8,out=new Uint8Array(limit);
 function read(n){while(bits<n){need(pos<end,"bounded deflate input");buf|=data[pos++]<<bits;bits+=8;}const v=buf&((1<<n)-1);buf>>>=n;bits-=n;return v;}
 function tree(lengths){
  const count=Array(16).fill(0),next=Array(16).fill(0),maps=Array.from({length:16},()=>new Map());for(const n of lengths){need(Number.isInteger(n)&&n>=0&&n<=15,"code length");if(n)count[n]++;}
  let code=0;for(let n=1;n<=15;n++){code=(code+count[n-1])<<1;need(code+count[n]<=1<<n,"nonoversubscribed Huffman tree");next[n]=code;}
  lengths.forEach((n,s)=>{if(n)maps[n].set(next[n]++,s);});return maps;
 }
 function symbol(t){let code=0;for(let n=1;n<=15;n++){code=(code<<1)|read(1);if(t[n].has(code))return t[n].get(code);}throw Error("invalid bounded Huffman symbol");}
 function put(value){need(used<limit,"inflate output cap");out[used++]=value;}
 const order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15];
 const lengthBase=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
 const lengthExtra=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
 const distBase=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
 const distExtra=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
 let final=false;
 while(!final){
  need(++blocks<=(1<<20),"block count bound");final=!!read(1);const kind=read(2);
  if(kind===0){read(bits%8);const n=read(16),inv=read(16);need((n^inv)===65535,"stored block length complement");for(let i=0;i<n;i++)put(read(8));continue;}
  need(kind===1||kind===2,"reserved deflate block");
  let lit,dist;
  if(kind===1){lit=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));dist=tree(Array(32).fill(5));}
  else{
   const nl=read(5)+257,nd=read(5)+1,nc=read(4)+4;need(nl<=286,"registered literal tree size");const codeLengths=Array(19).fill(0);
   for(let i=0;i<nc;i++)codeLengths[order[i]]=read(3);const ct=tree(codeLengths),ls=[];
   while(ls.length<nl+nd){const s=symbol(ct);if(s<=15)ls.push(s);else{need(s>=16&&s<=18&&(s!==16||ls.length>0),"repeat length symbol");const n=s===16?read(2)+3:s===17?read(3)+3:read(7)+11,v=s===16?ls.at(-1):0;need(ls.length+n<=nl+nd,"bounded repeated code lengths");for(let i=0;i<n;i++)ls.push(v);}}
   need(ls[256]>0,"end-of-block code");lit=tree(ls.slice(0,nl));dist=tree(ls.slice(nl));
  }
  while(true){const s=symbol(lit);if(s<256){put(s);continue;}if(s===256)break;need(s>=257&&s<=285,"valid length symbol");const n=lengthBase[s-257]+read(lengthExtra[s-257]),d=symbol(dist);need(d<30,"valid distance symbol");const distance=distBase[d]+read(distExtra[d]);need(distance>0&&distance<=used,"backreference remains within output");need(used+n<=limit,"copy output cap");for(let i=0;i<n;i++)put(out[used-distance]);}
 }
 need(pos===end&&bits<8,"complete one-stream deflate with no unused trailing bytes");
 const result=out.slice(0,used);
 let crc=0xffffffff;for(const value of result){crc^=value;for(let i=0;i<8;i++)crc=(crc&1)?(0xedb88320^(crc>>>1)):(crc>>>1);}
 crc=(crc^0xffffffff)>>>0;
 const view=new DataView(data.buffer,data.byteOffset,data.byteLength);
 need(view.getUint32(end,true)===crc,"whole decoded gzip CRC32");
 need(view.getUint32(end+4,true)===result.length,"whole decoded gzip ISIZE");
 return {raw:result,compressed:data,compressed_sha256:integrity.sha256(data),payload_sha256:integrity.sha256(result),blocks,crc32:crc,unbase64};
}