function bytes64(s) {
  let alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  let t=s.replace(/\s+/g,"").replace(/=+$/,""),arr=new Uint8Array(t.length*3>>2),w=0,n=0,j=0;
  for(let ch of t){let u=alphabet.indexOf(ch);if(u<0)throw Error("base64");w=(w<<6)|u;n+=6;if(n>=8){n-=8;arr[j++]=(w>>>n)&255}}
  return arr;
}
function fromRaw(data,limit) {
  let out=new Uint8Array(limit),j=0,p=0;
  function bits(n){let a=0;for(let k=0;k<n;k++,p++){if(p>=data.length*8)throw Error("truncated");a|=((data[p>>3]>>(p&7))&1)<<k;}return a;}
  function huff(lens){
    let n=Math.max(...lens),maps=Array.from({length:n+1},()=>new Map()),v=0;
    for(let d=1;d<=n;d++){v*=2;for(let i=0;i<lens.length;i++)if(lens[i]===d)maps[d].set(v++,i);if(v>2**d)throw Error("codes");}
    return ()=>{let v=0;for(let d=1;d<=n;d++){v=2*v+bits(1);if(maps[d].has(v))return maps[d].get(v);}throw Error("bad code");};
  }
  let final=0;
  do{
    final=bits(1);let kind=bits(2),lit,dist;
    if(kind===0){p=(p+7)&~7;let size=bits(16);if((size^bits(16))!==65535)throw Error("stored");while(size--)out[j++]=bits(8);continue;}
    if(kind===1){lit=huff(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));dist=huff(Array(32).fill(5));}
    else if(kind===2){
      let a=bits(5)+257,b=bits(5)+1,c=bits(4)+4,order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],cl=Array(19).fill(0);
      for(let i=0;i<c;i++)cl[order[i]]=bits(3);
      let d=huff(cl),x=[];
      while(x.length<a+b){let t=d();if(t<16)x.push(t);else{let n=t===16?bits(2)+3:t===17?bits(3)+3:bits(7)+11;x.push(...Array(n).fill(t===16?x.at(-1):0));}}
      if(x.length!==a+b)throw Error("bad count");lit=huff(x.slice(0,a));dist=huff(x.slice(a));
    }else throw Error("reserved");
    while(true){
      let t=lit();if(t===256)break;
      if(t<256)out[j++]=t;
      else{
        let l=t-257,u=Math.max(0,(l>>2)-1),a=l===28?258:l<8?3+l:3+((4+(l&3))<<u)+bits(u);
        let d=dist(),v=Math.max(0,(d>>1)-1),b=d<4?d+1:1+((2+(d&1))<<v)+bits(v);
        if(t>285||d>=30||b>j||j+a>limit)throw Error("copy range");
        for(let z=0;z<a;z++,j++)out[j]=out[j-b];
      }
      if(j>limit)throw Error("size");
    }
  }while(!final)
  if(j!==limit)throw Error("short");return out;
}
function unzip(arr) {
 const v=new DataView(arr.buffer,arr.byteOffset,arr.byteLength),u=i=>v.getUint32(i,true),w=i=>v.getUint16(i,true);
 let p=arr.length-22;if(u(p)!==0x06054b50)throw Error("eocd");
 let i=u(p+16),z={};
 for(let j=0;j<w(p+10);j++){
   if(u(i)!==0x02014b50)throw Error("index");
   let n=w(i+28),name=String.fromCharCode(...arr.subarray(i+46,i+46+n)),l=u(i+42),m=w(i+10),start=l+30+w(l+26)+w(l+28),cb=u(i+20),nb=u(i+24);
   if(u(l)!==0x04034b50||nb>1e7||start+cb>arr.length||z[name])throw Error("local");
   const compressed=arr.subarray(start,start+cb);
   const bytes=m===8?fromRaw(compressed,nb):m===0?compressed:null;
   if(!bytes||bytes.length!==nb)throw Error("bad block");
   let check=-1;for(let b of bytes){check^=b;for(let k=0;k<8;k++)check=(check>>>1)^((check&1)?0xedb88320:0);}
   if((~check>>>0)!==u(i+16))throw Error("crc");
   z[name]=bytes;i+=46+n+w(i+30)+w(i+32);
 }
 return z;
}
function parseTokens(arr) {
 const buf=unzip(arr)["tokens.npy"],n=10+buf[8]+256*buf[9],header=String.fromCharCode(...buf.slice(0,n));
 const f=header.match(/'shape': \((\d+), 24, 17\)/);
 if(!f||!header.includes("'<i4'")||!header.includes("'fortran_order': False")||buf.length!==n+Number(f[1])*24*17*4)throw Error(header);
 const data=buf.slice(n),v=new DataView(data.buffer,data.byteOffset,data.byteLength);
 const rows=Array.from({length:Number(f[1])},(_,i)=>Array.from({length:24},(_,j)=>Array.from({length:17},(_,k)=>v.getInt32(4*(408*i+17*j+k),true))));
 return {rows,data};
}
function sha256(bytes){
 const primes=[];
 for(let i=2;primes.length<64;i++)if(primes.every(v=>i%v))primes.push(i);
 const frac=x=>Math.floor((x-Math.floor(x))*2**32);
 let K=primes.map(p=>frac(Math.cbrt(p))),h=primes.slice(0,8).map(p=>frac(Math.sqrt(p)));
 let u=new Uint8Array(64*Math.ceil((bytes.length+9)/64));u.set(bytes);u[bytes.length]=128;
 const view=new DataView(u.buffer);view.setUint32(u.length-4,8*bytes.length);
 const R=(x,n)=>x>>>n|x<<32-n;
 for(let off=0;off<u.length;off+=64){
   let w=new Uint32Array(64);for(let i=0;i<16;i++)w[i]=view.getUint32(off+4*i);
   for(let i=16;i<64;i++){let a=w[i-15],b=w[i-2];w[i]=w[i-16]+(R(a,7)^R(a,18)^a>>>3)+w[i-7]+(R(b,17)^R(b,19)^b>>>10);}
   let [a,b,c,d,e,f,g,t]=h;
   for(let i=0;i<64;i++){
     let s=t+(R(e,6)^R(e,11)^R(e,25))+((e&f)^(~e&g))+K[i]+w[i];
     let q=(R(a,2)^R(a,13)^R(a,22))+((a&b)^(a&c)^(b&c));
     t=g;g=f;f=e;e=(d+s)>>>0;d=c;c=b;b=a;a=(s+q)>>>0;
   }
   h=h.map((x,i)=>(x+[a,b,c,d,e,f,g,t][i])>>>0);
 }
 return h.map(n=>n.toString(16).padStart(8,"0")).join("");
}
function encode64(b) {
  const tab="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  let out="";
  for(let i=0;i<b.length;i+=3){
    const v=b[i]<<16|(b[i+1]||0)<<8|(b[i+2]||0);
    out+=tab[v>>>18]+tab[(v>>12)&63]+(i+1<b.length?tab[(v>>6)&63]:"=")+(i+2<b.length?tab[v&63]:"=");
  }
  return out;
}
function utf8(s){
  const bytes=encodeURIComponent(s).replace(/%([0-9a-fA-F]{2})/g,(_,v)=>String.fromCharCode(parseInt(v,16)));
  return Uint8Array.from(bytes,c=>c.charCodeAt(0));
}
module.exports={bytes64,sha256,unzip,parseTokens,encode64,utf8};
