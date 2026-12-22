function storedZip(entries,I){
 const crc=body=>{let c=0xffffffff;for(const x of body){c^=x;for(let k=0;k<8;k++)c=(c>>>1)^((c&1)?0xedb88320:0);}return(c^0xffffffff)>>>0;};
 const u16=(a,n)=>a.push(n&255,(n>>>8)&255),u32=(a,n)=>{u16(a,n);u16(a,n>>>16);},local=[],central=[];let offset=0;
 for(const [name,raw]of entries){const nm=Array.from(I.utf8(name)),b=Array.from(raw),c=crc(b),h=[];
  u32(h,0x04034b50);for(const n of [20,0,0,0,33])u16(h,n);for(const n of[c,b.length,b.length])u32(h,n);u16(h,nm.length);u16(h,0);
  local.push(...h,...nm,...b);
  const q=[];u32(q,0x02014b50);for(const n of[0x0314,20,0,0,0,33])u16(q,n);for(const n of[c,b.length,b.length])u32(q,n);for(const n of[nm.length,0,0,0,0])u16(q,n);u32(q,(0o100600<<16)>>>0);u32(q,offset);central.push(...q,...nm);offset=local.length;
 }
 const end=[];u32(end,0x06054b50);for(const n of[0,0,entries.length,entries.length])u16(end,n);u32(end,central.length);u32(end,local.length);u16(end,0);return new Uint8Array([...local,...central,...end]);
}