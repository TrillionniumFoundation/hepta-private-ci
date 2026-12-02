const auditZipNpy = (() => {
 const fail=s=>{throw Error(s);};
 const need=(v,s)=>{if(!v)fail(s);};
 const text=b=>{let s="";for(const v of b)s+=String.fromCharCode(v);return s;};
 const eq=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
 const crcTable=Array.from({length:256},(_,i)=>{let c=i;for(let k=0;k<8;k++)c=(c&1)?(0xedb88320^(c>>>1)):(c>>>1);return c>>>0;});
 const crc=b=>{let c=0xffffffff;for(const v of b)c=crcTable[(c^v)&255]^(c>>>8);return(c^0xffffffff)>>>0;};
 function inflate(data,size){
  need(Number.isInteger(size)&&size>=0&&size<=2097152,"bounded inflation size");
  let p=0,bits=0,n=0,o=0;const out=new Uint8Array(size);
  const get=k=>{while(n<k){need(p<data.length,"deflate truncated");bits=(bits|(data[p++]<<n))>>>0;n+=8;}const x=bits&((1<<k)-1);bits>>>=k;n-=k;return x;};
  function tree(lens){
   const count=Array(16).fill(0),next=Array(16).fill(0),tables=Array.from({length:16},()=>new Map());let max=0;
   for(const len of lens){need(Number.isInteger(len)&&len>=0&&len<=15,"Huffman length");if(len){count[len]++;max=Math.max(max,len);}}
   need(max>0,"empty Huffman tree");let code=0,left=1;
   for(let len=1;len<=15;len++){left=2*left-count[len];need(left>=0,"oversubscribed Huffman");code=(code+count[len-1])*2;next[len]=code;}
   lens.forEach((len,symbol)=>{if(len){let v=next[len]++,rev=0;for(let k=0;k<len;k++){rev=(rev<<1)|(v&1);v>>>=1;}need(!tables[len].has(rev),"duplicate Huffman");tables[len].set(rev,symbol);}});
   return ()=>{let v=0;for(let len=1;len<=max;len++){v|=get(1)<<(len-1);if(tables[len].has(v))return tables[len].get(v);}fail("invalid Huffman code");};
  }
  const lengthBase=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
  const lengthExtra=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
  const distBase=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
  const distExtra=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
  let final=0;
  do{
   final=get(1);const type=get(2);
   if(type===0){bits>>>=n%8;n-=n%8;const len=get(16),inv=get(16);need((len^inv)===65535&&o+len<=size,"stored block length");for(let k=0;k<len;k++)out[o++]=get(8);continue;}
   need(type!==3,"reserved deflate block");let lit,dist;
   if(type===1){lit=tree(Array.from({length:288},(_,s)=>s<=143?8:s<=255?9:s<=279?7:8));dist=tree(Array(32).fill(5));}
   else{
    const hlit=get(5)+257,hdist=get(5)+1,hclen=get(4)+4;
    need(hlit<=286&&hdist<=32,"dynamic Huffman cardinality");
    const order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],cl=Array(19).fill(0);
    for(let k=0;k<hclen;k++)cl[order[k]]=get(3);
    const clen=tree(cl),lens=[];
    while(lens.length<hlit+hdist){const symbol=clen();if(symbol<=15)lens.push(symbol);else{
     let count,value=0;if(symbol===16){need(lens.length>0,"repeat without predecessor");count=get(2)+3;value=lens[lens.length-1];}
     else if(symbol===17)count=get(3)+3;else if(symbol===18)count=get(7)+11;else fail("invalid code-length symbol");
     need(lens.length+count<=hlit+hdist,"code-length repeat overflow");for(let k=0;k<count;k++)lens.push(value);
    }}
    need(lens[256]>0,"missing end symbol");lit=tree(lens.slice(0,hlit));dist=tree(lens.slice(hlit));
   }
   while(true){const symbol=lit();if(symbol<256){need(o<size,"inflation output overflow");out[o++]=symbol;}
    else if(symbol===256)break;else{
     const li=symbol-257;need(li>=0&&li<29,"reserved length code");const len=lengthBase[li]+get(lengthExtra[li]),di=dist();need(di<30,"reserved distance");const distance=distBase[di]+get(distExtra[di]);
     need(distance>0&&distance<=o&&o+len<=size,"invalid back reference");
     for(let k=0;k<len;k++){out[o]=out[o-distance];o++;}
    }}
  }while(!final);
  need(o===size&&p===data.length&&n<8,"deflate terminal extent");return out;
 }
 function view(b){return new DataView(b.buffer,b.byteOffset,b.byteLength);}
 function eocd(b,base=0){
  const d=view(b);let end=-1;
  for(let i=b.length-22;i>=Math.max(0,b.length-65557);i--)if(d.getUint32(i,true)===0x06054b50&&i+22+d.getUint16(i+20,true)===b.length){end=i;break;}
  need(end>=0,"ZIP EOCD");need(d.getUint16(end+4,true)===0&&d.getUint16(end+6,true)===0,"multipart ZIP");
  const n=d.getUint16(end+10,true);need(n===d.getUint16(end+8,true)&&n<=512,"ZIP entry bound");
  const size=d.getUint32(end+12,true),offset=d.getUint32(end+16,true);
  need(offset+size===base+end,"ZIP central extent");return{count:n,size,offset,end:base+end};
 }
 function directory(b,base=0){
  const e=eocd(b,base),d=view(b);let p=e.offset-base;need(p>=0,"central directory outside supplied bytes");const entries=[];
  for(let i=0;i<e.count;i++){need(p+46<=b.length&&d.getUint32(p,true)===0x02014b50,"central header");
   const nl=d.getUint16(p+28,true),el=d.getUint16(p+30,true),cl=d.getUint16(p+32,true);
   need(p+46+nl+el+cl<=b.length,"central member bounds");const flags=d.getUint16(p+8,true);
   need((flags&1)===0,"encrypted ZIP");const method=d.getUint16(p+10,true);need(method===0||method===8,"unsupported ZIP compression");
   const item={name:text(b.slice(p+46,p+46+nl)),flags,method,crc:d.getUint32(p+16,true),compressed:d.getUint32(p+20,true),size:d.getUint32(p+24,true),local:d.getUint32(p+42,true)};
   need(item.compressed!==0xffffffff&&item.size!==0xffffffff&&item.local!==0xffffffff,"ZIP64 central unsupported");entries.push(item);p+=46+nl+el+cl;
  }
  need(base+p===e.offset+e.size&&new Set(entries.map(x=>x.name)).size===entries.length,"central count/duplicates");return{...e,entries};
 }
 function member(b,item,base=0){
  const p=item.local-base,d=view(b);need(p>=0&&p+30<=b.length&&d.getUint32(p,true)===0x04034b50,"local header");
  const nl=d.getUint16(p+26,true),el=d.getUint16(p+28,true),start=p+30+nl+el;
  need(text(b.slice(p+30,p+30+nl))===item.name&&d.getUint16(p+8,true)===item.method,"local/central member identity");
  need(start+item.compressed<=b.length,"member data extent");const compressed=b.slice(start,start+item.compressed);
  const raw=item.method===0?compressed:inflate(compressed,item.size);need(raw.length===item.size&&crc(raw)===item.crc,"member CRC/size");return raw;
 }
 function npy(raw){
  need(raw.length>=10&&raw[0]===147&&text(raw.slice(1,6))==="NUMPY","NPY magic");const v=raw[6];need(v===1||v===2,"NPY version");
  const d=view(raw),hlen=v===1?d.getUint16(8,true):d.getUint32(8,true),start=(v===1?10:12)+hlen;
  need(start<=raw.length,"NPY header bound");const header=text(raw.slice(v===1?10:12,start)),dtype=/'descr':\s*'([^']+)'/.exec(header)?.[1],shapeStr=/'shape':\s*\(([^)]*)\)/.exec(header)?.[1];
  need(dtype&&shapeStr!==undefined&&/'fortran_order':\s*False/.test(header),"bounded C-order NPY header");
  const shape=shapeStr.split(",").map(s=>s.trim()).filter(Boolean).map(s=>{need(/^\d+$/.test(s),"NPY dimension");return Number(s);});
  const n=shape.reduce((a,b)=>a*b,1),m=/^([<|])([biuUf])(\d+)$/.exec(dtype);need(m,"NPY primitive dtype");const width=Number(m[3])*(m[2]==="U"?4:1);
  need(Number.isSafeInteger(n)&&raw.length-start===n*width,"NPY payload shape extent");
  return{dtype,shape,data:raw.slice(start),n,width};
 }
 function npz(raw){const dir=directory(raw),out={};for(const item of dir.entries){need(item.name.endsWith(".npy"),"NPZ only NPY members");out[item.name.slice(0,-4)]=npy(member(raw,item));}return{arrays:out,entries:dir.entries};}
 function numbers(a){
  const d=view(a.data),out=[];for(let i=0;i<a.n;i++){if(a.dtype==="|b1"){need(a.data[i]===0||a.data[i]===1,"canonical bool byte");out.push(a.data[i]===1);}else if(a.dtype==="<i8"){const v=d.getBigInt64(i*8,true);need(v>=BigInt(Number.MIN_SAFE_INTEGER)&&v<=BigInt(Number.MAX_SAFE_INTEGER),"safe int64");out.push(Number(v));}else fail("unsupported numerical extraction");}return out;
 }
 return{inflate,crc,eocd,directory,member,npy,npz,numbers,text,eq};
})();
export default auditZipNpy;
