function(a){
const d=new DataView(a.buffer,a.byteOffset,a.byteLength),u16=o=>d.getUint16(o,true),u32=o=>d.getUint32(o,true),B=Function(load("ROOT_B64_HELPERS")+";return {fromUtf8};")();
let end=-1;for(let i=a.length-22;i>=Math.max(0,a.length-65557);i--){if(u32(i)===0x06054b50&&i+22+u16(i+20)===a.length){end=i;break;}}
if(end<0||u16(end+4)!==0||u16(end+6)!==0||u16(end+8)!==u16(end+10))throw Error("ordinary ZIP central directory");
let p=u32(end+16);if(p+u32(end+12)!==end)throw Error("central directory length");const rows=[];
for(let i=0;i<u16(end+10);i++){if(u32(p)!==0x02014b50)throw Error("central header");const nl=u16(p+28),el=u16(p+30),cl=u16(p+32),lo=u32(p+42),size=u32(p+24),compressed=u32(p+20),method=u16(p+10),name=B.fromUtf8(a.slice(p+46,p+46+nl));if(u32(lo)!==0x04034b50)throw Error("local header");const start=lo+30+u16(lo+26)+u16(lo+28);if(start+compressed>u32(end+16))throw Error("local bound");rows.push({name,size,compressed,method,data:a.slice(start,start+compressed)});p+=46+nl+el+cl;}
if(p!==end||new Set(rows.map(x=>x.name)).size!==rows.length)throw Error("complete unique central directory");return rows;
}
