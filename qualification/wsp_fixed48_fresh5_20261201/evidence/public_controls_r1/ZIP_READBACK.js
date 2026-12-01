
function u16(a,p){return a[p]|(a[p+1]<<8)}
function u32(a,p){return (a[p]|a[p+1]<<8|a[p+2]<<16|a[p+3]<<24)>>>0}
function crc32(a){let c=0xffffffff;for(const b of a){c^=b;for(let k=0;k<8;k++)c=(c>>>1)^((c&1)?0xedb88320:0);}return (c^0xffffffff)>>>0}
function inflateRaw(a,expected){
 let pos=0,buf=0,nb=0,out=new Uint8Array(expected),op=0;
 function bits(n){while(nb<n){if(pos>=a.length)throw Error("deflate end");buf|=a[pos++]<<nb;nb+=8;}const v=buf&((1<<n)-1);buf>>>=n;nb-=n;return v}
 function tree(lens){const count=new Array(16).fill(0),next=new Array(16).fill(0),tab=Array.from({length:16},()=>new Map());for(const l of lens){if(l>15)throw Error("huffman length");count[l]++;}let c=0;count[0]=0;for(let l=1;l<=15;l++){c=(c+count[l-1])<<1;next[l]=c;if(c+count[l]>(1<<l))throw Error("huffman oversubscribed");}for(let i=0;i<lens.length;i++){const l=lens[i];if(!l)continue;let v=next[l]++,r=0;for(let k=0;k<l;k++){r=(r<<1)|(v&1);v>>>=1;}tab[l].set(r,i);}return tab}
 function sym(t){let c=0;for(let l=1;l<=15;l++){c|=bits(1)<<(l-1);if(t[l].has(c))return t[l].get(c);}throw Error("huffman symbol")}
 const lb=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258],
 le=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0],
 db=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577],
 de=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
 let final;
 do{
  final=bits(1);const type=bits(2);
  if(type===0){const skip=nb%8;if(skip)bits(skip);const len=bits(16),nl=bits(16);if((len^nl)!==65535)throw Error("stored length");for(let k=0;k<len;k++){if(op>=expected)throw Error("inflate cap");out[op++]=bits(8);}continue;}
  if(type===3)throw Error("reserved block");
  let lit,dist;
  if(type===1){lit=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));dist=tree(new Array(32).fill(5));}
  else{
   const nl=bits(5)+257,nd=bits(5)+1,nc=bits(4)+4,cl=new Array(19).fill(0),order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15];for(let i=0;i<nc;i++)cl[order[i]]=bits(3);const ct=tree(cl),lens=[];
   while(lens.length<nl+nd){const s=sym(ct);if(s<=15)lens.push(s);else{let n,v;if(s===16){if(!lens.length)throw Error("repeat first");n=bits(2)+3;v=lens[lens.length-1];}else if(s===17){n=bits(3)+3;v=0;}else if(s===18){n=bits(7)+11;v=0;}else throw Error("code length symbol");if(lens.length+n>nl+nd)throw Error("repeat overflow");for(let i=0;i<n;i++)lens.push(v);}}
   if(lens[256]===0)throw Error("missing end marker");lit=tree(lens.slice(0,nl));dist=tree(lens.slice(nl));
  }
  for(;;){const s=sym(lit);if(s===256)break;if(s<256){if(op>=expected)throw Error("inflate cap");out[op++]=s;}else{const j=s-257;if(j<0||j>=lb.length)throw Error("length symbol");const n=lb[j]+bits(le[j]),d=sym(dist);if(d>=db.length)throw Error("distance symbol");const back=db[d]+bits(de[d]);if(back>op||op+n>expected)throw Error("distance/cap");for(let k=0;k<n;k++){out[op]=out[op-back];op++;}}}
 }while(!final);
 if(op!==expected||pos!==a.length)throw Error("inflate whole");
 return out;
}
function zipEntries(a){
 let end=-1;for(let p=a.length-22;p>=Math.max(0,a.length-65557);p--)if(u32(a,p)===0x06054b50&&p+22+u16(a,p+20)===a.length){end=p;break;}
 if(end<0||u16(a,end+4)!==0||u16(a,end+6)!==0||u16(a,end+8)!==u16(a,end+10))throw Error("ZIP end/disk");
 const n=u16(a,end+10),size=u32(a,end+12),start=u32(a,end+16);if(start+size!==end)throw Error("ZIP central bounds");
 let p=start;const out={},ranges=[];
 for(let i=0;i<n;i++){
  if(u32(a,p)!==0x02014b50)throw Error("ZIP central");
  const flags=u16(a,p+8),method=u16(a,p+10),crc=u32(a,p+16),comp=u32(a,p+20),len=u32(a,p+24),nn=u16(a,p+28),extra=u16(a,p+30),comment=u16(a,p+32),local=u32(a,p+42);
  const name=String.fromCharCode(...a.slice(p+46,p+46+nn));
  if(name in out||name.startsWith("/")||name.includes("\\")||name.split("/").includes("..")||flags&1)throw Error("ZIP path/flag");
  if(u32(a,local)!==0x04034b50||u16(a,local+8)!==method||u16(a,local+6)!==flags)throw Error("ZIP local");
  const ln=u16(a,local+26),lx=u16(a,local+28),data=local+30+ln+lx;
  if(String.fromCharCode(...a.slice(local+30,local+30+ln))!==name||data+comp>start)throw Error("ZIP local path/bounds");
  if(!(flags&8)&&(u32(a,local+14)!==crc||u32(a,local+18)!==comp||u32(a,local+22)!==len))throw Error("ZIP local sizes");
  ranges.push([local,data+comp]);const packed=a.slice(data,data+comp);
  let body;if(method===0){if(comp!==len)throw Error("stored ZIP len");body=packed;}else if(method===8)body=inflateRaw(packed,len);else throw Error("ZIP method");
  if(crc32(body)!==crc)throw Error("ZIP CRC "+name);
  if(name.endsWith("/")){if(len!==0)throw Error("ZIP directory");}else out[name]=body;
  p+=46+nn+extra+comment;
 }
 if(p!==end)throw Error("ZIP directory exact");
 ranges.sort((a,b)=>a[0]-b[0]);for(let i=1;i<ranges.length;i++)if(ranges[i][0]<ranges[i-1][1])throw Error("ZIP overlap");
 return out;
}
