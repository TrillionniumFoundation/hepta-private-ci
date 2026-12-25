
function inflateGzip(input, expectedSize) {
  const a=Uint8Array.from(input); const need=(c,m)=>{if(!c)throw new Error(m);};
  need(a.length>=18&&a[0]===31&&a[1]===139&&a[2]===8&&a[3]===0,"fixed_single_gzip_header");
  const le=(at)=>((a[at]|(a[at+1]<<8)|(a[at+2]<<16)|(a[at+3]<<24))>>>0);
  const size=le(a.length-4), wantCRC=le(a.length-8);
  need(size===expectedSize&&size<=33554432,"declared_raw_size");
  const out=new Uint8Array(size);let bit=80,o=0,blocks=0,syms=0;
  const take=(n)=>{need(bit+n<=(a.length-8)*8,"deflate_input_boundary");let v=0;for(let j=0;j<n;j++,bit++)v|=((a[bit>>>3]>>>(bit&7))&1)<<j;return v;};
  const tree=(lens)=>{const counts=Array(16).fill(0),next=Array(16).fill(0),maps=Array.from({length:16},()=>new Map());let max=0,code=0;
    for(const l of lens){need(Number.isInteger(l)&&l>=0&&l<=15,"huffman_length");if(l){counts[l]++;max=Math.max(max,l);}}
    for(let l=1;l<=15;l++){code=(code+counts[l-1])<<1;next[l]=code;need(code+counts[l]<=(1<<l),"huffman_oversubscribed");}
    for(let s=0;s<lens.length;s++){const l=lens[s];if(l)maps[l].set(next[l]++,s);}
    return {maps,max};
  };
  const decode=(t)=>{let c=0;for(let l=1;l<=t.max;l++){c=(c<<1)|take(1);if(t.maps[l].has(c)){syms++;return t.maps[l].get(c);}}throw new Error("invalid_huffman_symbol");};
  const lb=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
  const lx=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
  const db=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
  const dx=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
  let final=0;
  while(!final){need(++blocks<=8192,"deflate_block_cap");final=take(1);const type=take(2);
    if(type===0){bit=(bit+7)&~7;const n=take(16),inv=take(16);need((n^65535)===inv&&o+n<=size,"stored_length");for(let j=0;j<n;j++)out[o++]=take(8);continue;}
    need(type!==3,"reserved_block");let lt,dt;
    if(type===1){lt=tree(Array.from({length:288},(_,i)=>i<=143?8:i<=255?9:i<=279?7:8));dt=tree(Array(32).fill(5));}
    else {const nl=take(5)+257,nd=take(5)+1,nc=take(4)+4;need(nl<=286&&nd<=32,"dynamic_counts");
      const order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],cl=Array(19).fill(0);
      for(let j=0;j<nc;j++)cl[order[j]]=take(3);const ct=tree(cl),lens=[];
      while(lens.length<nl+nd){const s=decode(ct);if(s<=15)lens.push(s);else{let n,v;if(s===16){need(lens.length>0,"repeat_previous");n=take(2)+3;v=lens.at(-1);}else if(s===17){n=take(3)+3;v=0;}else{need(s===18,"code_length_symbol");n=take(7)+11;v=0;}need(lens.length+n<=nl+nd,"repeat_overflow");for(let j=0;j<n;j++)lens.push(v);}}
      need(lens[256]>0,"end_symbol");lt=tree(lens.slice(0,nl));dt=tree(lens.slice(nl));}
    while(true){const s=decode(lt);if(s<256){need(o<size,"literal_output_boundary");out[o++]=s;continue;}if(s===256)break;need(s>=257&&s<=285,"length_symbol");
      const len=lb[s-257]+take(lx[s-257]),di=decode(dt);need(di<30,"distance_symbol");const dist=db[di]+take(dx[di]);need(dist>0&&dist<=o&&o+len<=size,"backreference_boundary");for(let j=0;j<len;j++,o++)out[o]=out[o-dist];}
  }
  need(o===size&&Math.ceil(bit/8)===a.length-8,"single_member_exact_consumption");
  const table=new Uint32Array(256);for(let i=0;i<256;i++){let c=i;for(let j=0;j<8;j++)c=(c>>>1)^((c&1)?0xedb88320:0);table[i]=c>>>0;}
  let crc=0xffffffff;for(const b of out)crc=(crc>>>8)^table[(crc^b)&255];crc=(crc^0xffffffff)>>>0;need(crc===wantCRC,"gzip_crc32");
  return {bytes:out,stats:{compressed_bytes:a.length,raw_bytes:size,crc32:crc.toString(16).padStart(8,"0"),blocks,huffman_symbols:syms}};
}