function makeStoredZip(entries) {
  const concat = parts => {const n=parts.reduce((s,a)=>s+a.length,0),out=new Uint8Array(n);let p=0;for(const a of parts){out.set(a,p);p+=a.length;}return out;};
  const table=new Uint32Array(256);
  for(let n=0;n<256;n++){let c=n;for(let k=0;k<8;k++)c=(c&1)?(0xedb88320^(c>>>1)):(c>>>1);table[n]=c>>>0;}
  const crc32=data=>{let c=0xffffffff;for(const b of data)c=table[(c^b)&255]^(c>>>8);return (c^0xffffffff)>>>0;};
  const local=[],central=[],index=[];let offset=0;
  for(const item of entries){
    const name=new Uint8Array(item.name_bytes),data=new Uint8Array(item.data),crc=crc32(data);
    if(!name.length||name.length>65535||data.length>0xffffffff)throw Error("ZIP32 extent");
    const l=new Uint8Array(30),v=new DataView(l.buffer);
    v.setUint32(0,0x04034b50,true);v.setUint16(4,20,true);v.setUint16(6,0x800,true);
    v.setUint16(8,0,true);v.setUint16(10,0,true);v.setUint16(12,33,true);
    v.setUint32(14,crc,true);v.setUint32(18,data.length,true);v.setUint32(22,data.length,true);v.setUint16(26,name.length,true);
    local.push(l,name,data);
    const c=new Uint8Array(46),w=new DataView(c.buffer);
    w.setUint32(0,0x02014b50,true);w.setUint16(4,20,true);w.setUint16(6,20,true);w.setUint16(8,0x800,true);
    w.setUint16(10,0,true);w.setUint16(12,0,true);w.setUint16(14,33,true);w.setUint32(16,crc,true);
    w.setUint32(20,data.length,true);w.setUint32(24,data.length,true);w.setUint16(28,name.length,true);w.setUint32(42,offset,true);
    central.push(c,name);index.push({name:item.name,offset,data_offset:offset+30+name.length,bytes:data.length,crc32:crc});
    offset+=30+name.length+data.length;
  }
  const directory=concat(central),end=new Uint8Array(22),e=new DataView(end.buffer);
  if(entries.length>65535||offset+directory.length+22>0xffffffff)throw Error("ZIP32 total");
  e.setUint32(0,0x06054b50,true);e.setUint16(8,entries.length,true);e.setUint16(10,entries.length,true);
  e.setUint32(12,directory.length,true);e.setUint32(16,offset,true);
  return {bytes:concat([...local,directory,end]),index,central_offset:offset,central_bytes:directory.length};
}
