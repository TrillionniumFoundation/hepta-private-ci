import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const central=a=>{let dv=new DataView(a.buffer,a.byteOffset,a.byteLength),u=i=>dv.getUint16(i,true),U=i=>dv.getUint32(i,true),j=a.length-22;
if(U(j)!==0x06054b50||u(j+20)!==0||u(j+4)+u(j+6)!==0||u(j+8)!=u(j+10)||u(j+8)>500)throw Error("eocd");let t=U(j+16),total=0,list=[];
let end=t+U(j+12);if(end!==j&&!(end==j-76&&U(end)===0x06064b50&&U(j-20)===0x07064b50))throw Error('extent');
for(let k=0;k<u(j+8);k++){
 if(U(t)!==0x02014b50||u(t+8)&1)throw Error('central');
 let q=U(t+42),m=u(t+10),crc=U(t+16),size=U(t+24),length=U(t+20),n=u(t+28),p=t+46,off=q+30+u(q+26)+u(q+28),name=String.fromCharCode(...a.subarray(p,p+n));
 if(U(q)!==0x04034b50||u(q+8)!==m||u(q+6)&1||off+length>U(j+16)||String.fromCharCode(...a.subarray(q+30,q+30+u(q+26)))!==name||[0,8].indexOf(m)<0||name.includes('..')||name.startsWith('/'))throw Error('local');
 total+=size;if(total>26000000)throw Error('aggregate');
 list.push({name,m,crc,size,length,off});t=p+n+u(t+30)+u(t+32);
}
if(t!==end||new Set(list.map(x=>x.name)).size!==list.length)throw Error('invalid');
return list},inflate=(raw,len,checksum)=>{let n=raw.length,pos=0;if(len<0||len>40000000)throw Error('length');let out=new Uint8Array(len),j=0,bit=pos*8;
const take=k=>{let b=bit>>3,y=(raw[b]|raw[b+1]<<8|raw[b+2]<<16)>>(bit&7);bit+=k;return y&((1<<k)-1)};
const huff=ls=>{let mx=Math.max(...ls),a=new Int32Array(1<<mx),cum=0;for(let i=1;i<=mx;i++){cum*=2;for(let q=0;q<ls.length;q++)if(ls[q]==i){let r=cum++,w=0;for(let l=0;l<i;l++){w=w*2+(r&1);r>>=1}for(let k=w;k<a.length;k+=1<<i)a[k]=q*16+i}}
return ()=>{let i=a[take(mx)];if(!i)throw Error("bad code");bit+=i%16-mx;return i>>4}}
let last=0;while(!last){last=take(1);let typ=take(2);if(!typ){bit=(bit+7)&~7;let z=take(16),v=take(16);if(z+v!==65535)throw Error("bad block");while(z-->0)out[j++]=take(8);continue}
let lit,dis;if(typ===1){lit=huff(Array.from({length:288},(_,k)=>k<144?8:k<256?9:k<280?7:8));dis=huff(Array(32).fill(5))}else if(typ===2){let a=257+take(5),b=1+take(5),c=4+take(4),ls=Array(19).fill(0),seq=[];for(let i=0;i<c;i++)ls[[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15][i]]=take(3);let nxt=huff(ls);while(seq.length<a+b){let f=nxt();if(f<16)seq.push(f);else{let val=f==16?seq.at(-1):0,n=f==16?3+take(2):f==17?3+take(3):11+take(7);while(n-->0)seq.push(val)}}lit=huff(seq.slice(0,a));dis=huff(seq.slice(a))}else throw Error("type")
for(;;){if(j>len||bit>=n*8)throw Error("overrun");let x=lit();if(x<256)out[j++]=x;else if(x===256)break;else{let l=x-257,more=(l>>2)-1;let r=l<8?l+3:l===28?258:3+((4+(l%4))<<more)+take(more),d=dis(),de=(d>>1)-1;let step=d<4?1+d:1+((2+(d&1))<<de)+take(de);if(step>j)throw Error("bad offset");while(r-->0){out[j]=out[j-step];j++}}}}
if(j!==len)throw Error("length");let crc=-1;let table=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});for(let b of out)crc=(crc>>>8)^table[(crc^b)&255];if((~crc)>>>0!==checksum)throw Error('checksum');return out},utf=b=>{let a=[];for(let i=0;i<b.length;i+=12000)a.push(String.fromCharCode(...b.slice(i,i+12000)));return a.join('').replace(/[\x80-\xff]+/g,l=>decodeURIComponent([...l].map(x=>'%'+x.charCodeAt(0).toString(16)).join('')))};
function parseNPY(v){
 if(v[0]!==147||String.fromCharCode(...v.slice(1,6))!=='NUMPY'||v[6]!==1||v[7]!==0)throw Error('npy');
 let len=v[8]+256*v[9];if(len>1024)throw Error("header");
 let raw=String.fromCharCode(...v.slice(10,10+len)),h=/^\{'descr': '(<f4|<f8|<i8|<i4|<u2|\|i1|<i2|<u4|<U\d+|\|b1|\|u1)', 'fortran_order': (False|True), 'shape': \(([\d ,]*)\), \}\s*$/.exec(raw);
 if(!h)throw Error("numeric structure");
 let dims=h[3].split(',').map(z=>z.trim()).filter(Boolean).map(Number);
 let n=dims.reduce((a,b)=>a*b,1),k=h[1],step=k.startsWith('<U')?Number(k.slice(2))*4:Number(k.slice(2));
 if(10+len+n*step!==v.length)throw Error('payload');
 let data=v.slice(10+len),arr=null;
 if(k=='<f4')arr=new Float32Array(data.buffer);
 if(k=='<f8')arr=new Float64Array(data.buffer);
 if(k=='<i2')arr=new Int16Array(data.buffer);
 if(k=='|i1')arr=new Int8Array(data.buffer);
 if(k=='<u2')arr=new Uint16Array(data.buffer);
 if(k=='<i4')arr=new Int32Array(data.buffer);
 if(k=='<u4')arr=new Uint32Array(data.buffer);
 if(k=='<i8')arr=Float64Array.from(new BigInt64Array(data.buffer),x=>Number(x));
 if(k=='|u1'||k=='|b1')arr=data;
 if(arr&&arr.some(v=>!Number.isFinite(v)))throw Error('nonfinite')
 if(h[2]==='True'&&arr&&dims.length>=2){if(dims.length!==2)throw Error("Fortran dimensions");let [m,n]=dims,copy=arr.slice();for(let i=0;i<m;i++)for(let j=0;j<n;j++)arr[i*n+j]=copy[j*m+i]}
 return {arr,dims,data,k};
}
function unpack(b){
 const table=central(b),result=Object.create(null);
 let words=0;
 for(let t of table){
  let view=b.subarray(t.off,t.off+t.length),raw;
  if(t.m===8)raw=inflate(view,t.size,t.crc);
  else{
   raw=view.slice();
   let crc=-1;for(let a of raw)crc=crc>>>8^CRC[(crc^a)&255];
   if((~crc)>>>0!==t.crc||raw.length!==t.size)throw Error("CRC");
  }
  if(!/^[a-z0-9_./-]+\.npy$/i.test(t.name))throw Error('not an array');
  let x=parseNPY(raw);result[t.name.slice(0,-4)]=x;words+=x.arr?.length??0;
 }
 return {tensors:result,words};
}
const CRC=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});
function digestLarge(data){
 const H=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
 const K=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
 0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
 0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
 0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
 0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
 0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
 0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
 0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
 if(data.length>48000000)throw Error('digest limit');
 const wire=new Uint8Array((data.length+72)&~63),dv=new DataView(wire.buffer),r=(x,b)=>(x>>>b)|(x<<(32-b)),W=new Uint32Array(64);
 wire.set(data);wire[data.length]=128;dv.setUint32(wire.length-4,data.length*8);
 for(let pos=0;pos<wire.length;pos+=64){
   for(let i=0;i<16;i++)W[i]=dv.getUint32(pos+4*i);
   for(let i=16;i<64;i++){let x=W[i-15],y=W[i-2];W[i]=(r(x,7)^r(x,18)^(x>>>3))+W[i-16]+(r(y,17)^r(y,19)^(y>>>10))+W[i-7]}
   let [a,b,c,d,e,f,g,h]=H;
   for(let i=0;i<64;i++){
     const t1=(h+(r(e,6)^r(e,11)^r(e,25))+((e&f)^(~e&g))+K[i]+W[i])|0;
     const t2=((r(a,2)^r(a,13)^r(a,22))+((a&b)^(b&c)^(a&c)))|0;
     h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0;
   }
   H[0]+=a;H[1]+=b;H[2]+=c;H[3]+=d;H[4]+=e;H[5]+=f;H[6]+=g;H[7]+=h;
 }
 return Array.from(H,v=>v.toString(16).padStart(8,'0')).join('');
}

const avg=a=>a.reduce((s,z)=>s+z,0)/a.length;
function gzip(raw){
 need(raw.length>18&&raw[0]===31&&raw[1]===139&&raw[2]===8,'gzip');
 let flag=raw[3],m=10;
 if(flag&4)m+=2+raw[m]+256*raw[m+1];
 if(flag&8)while(m<raw.length&&raw[m++]);
 if(flag&16)while(m<raw.length&&raw[m++]);
 if(flag&2)m+=2;
 need(!(flag&224)&&m<raw.length-8,'header');
 const dv=new DataView(raw.buffer),n=raw.length;
 return inflate(raw.subarray(m,n-8),dv.getUint32(n-4,true),dv.getUint32(n-8,true))
}
function tar(bytes){
 let i=0,files=Object.create(null);
 while(i+512<=bytes.length&&bytes[i]){
    const get=(k,n)=>String.fromCharCode(...bytes.subarray(i+k,i+k+n)).split('\0')[0];
    let key=get(0,100),kind=get(156,1),sum=0;
    const number=s=>{let t=s.trim();need(/^[0-7]+$/.test(t),'integer');return parseInt(t,8)};
    const length=number(get(124,12));for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
    need(number(get(148,8))===sum&&length<=3000000&&i+512+length<=bytes.length,'header');
    need(kind==='x'||kind==='0'||kind==='','tar member type');
    if(kind!=='x'){
       need(!Object.hasOwn(files,key)&&/^[A-Za-z0-9_./-]+\.(?:json|npz)$/.test(key)&&!key.startsWith('/')&&!key.includes('..'),'name');
       let b=bytes.slice(i+512,i+512+length);
       files[key]={hash:digest(b),size:length,data:key.endsWith('.json')?JSON.parse(utf(b)):unpack(b).tensors}
    }
    i+=512*(1+Math.ceil(length/512))
 }
 need(bytes.subarray(i).every(a=>!a),'trailing');return files
}
function readRecords(map,read){
 const r={},h={};
 for(let [k,oid]of Object.entries(map))if(k[0]==='R'){
    const x=checked(read(oid),oid);r[k.slice(1)]=JSON.parse(utf(x));h[k.slice(1)]=digest(x)
 }
 return {r,h}
}
function archive(map,read,m,start,n,size,nFiles){
 const raw=new Uint8Array(size);
 need((m.length||m.bytes)===size&&m.parts.length===n,'archive header');
 let pos=0;
 for(let [i,u]of m.parts.entries()){
    let oid=map['P'+(start+i)],b=checked(read(oid),oid);
    need((u.bytes||u.size)===b.length&&digest(b)===u.sha256,'archive part');
    raw.set(b,pos);pos+=b.length
 }
 need(pos===size&&digestLarge(raw)===m.sha256,'archive checksum');
 let z=gzip(raw),all=tar(z);need(Object.keys(all).length===nFiles,'entries');
 if(m.files){
   need(Object.keys(m.files).length===nFiles,'member count');
   for(let [key,v]of Object.entries(m.files))need(all[key].hash===v,'member')
 }
 return {all,plain:z.length}
}
function field(map,read,m,start){
 const z=new Uint8Array(m.archive_bytes);let pos=0;
 for(let i=0;i<31;i++){
   const oid=map['P'+(start+i)],b=checked(read(oid),oid);
   need(m.parts[i]==='states.tgz.part'+String(i).padStart(3,'0'),'part');
   z.set(b,pos);pos+=b.length
 }
 need(pos===z.length&&digest(z)===m.archive_sha256,'archive');
 const bytes=gzip(z),files={};
 let i=0;
 while(i+512<=bytes.length&&bytes[i]){
   const get=(k,n)=>String.fromCharCode(...bytes.subarray(i+k,i+k+n)).split('\0')[0];
   let key=get(0,100),kind=get(156,1),sum=0,length=parseInt(get(124,12),8);
   for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
   need(parseInt(get(148,8),8)===sum&&length>=0&&length<1000000&&i+512+length<=bytes.length,'header');
   need(['','x','0','5'].includes(kind),'kind');
   if(!kind||kind==='0'){
      need(Object.hasOwn(m.members_sha256,key)&&!Object.hasOwn(files,key),'file name');
      let b=bytes.slice(i+512,i+512+length);
      need(digest(b)===m.members_sha256[key],'member hash');
      files[key]=b
   }
   i+=512*(1+Math.ceil(length/512))
 }
 need(Object.keys(files).length===48&&bytes.subarray(i).every(a=>!a),'tail');return files
}
const partInflate=(raw,len,partial)=>{let n=raw.length,pos=0;if(len<0||len>40000000)throw Error('length');let out=new Uint8Array(len),j=0,bit=pos*8;
const take=k=>{let b=bit>>3,y=(raw[b]|raw[b+1]<<8|raw[b+2]<<16)>>(bit&7);bit+=k;return y&((1<<k)-1)};
const huff=ls=>{let mx=Math.max(...ls),a=new Int32Array(1<<mx),cum=0;for(let i=1;i<=mx;i++){cum*=2;for(let q=0;q<ls.length;q++)if(ls[q]==i){let r=cum++,w=0;for(let l=0;l<i;l++){w=w*2+(r&1);r>>=1}for(let k=w;k<a.length;k+=1<<i)a[k]=q*16+i}}
return ()=>{let i=a[take(mx)];if(!i)throw Error("bad code");bit+=i%16-mx;return i>>4}}
let last=0;while(!last){if(partial&&j>=620000)return out.subarray(0,j);if(bit>=n*8||j>=len)throw Error("end");last=take(1);let typ=take(2);if(!typ){bit=(bit+7)&~7;let z=take(16),v=take(16);if(z+v!==65535)throw Error("bad block");if(j+z>len||bit+8*z>n*8)throw Error("overshoot");while(z-->0)out[j++]=take(8);continue}
let lit,dis;if(typ===1){lit=huff(Array.from({length:288},(_,k)=>k<144?8:k<256?9:k<280?7:8));dis=huff(Array(32).fill(5))}else if(typ===2){let a=257+take(5),b=1+take(5),c=4+take(4),ls=Array(19).fill(0),seq=[];for(let i=0;i<c;i++)ls[[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15][i]]=take(3);let nxt=huff(ls);while(seq.length<a+b){let f=nxt();if(f<16)seq.push(f);else{let val=f==16?seq.at(-1):0,n=f==16?3+take(2):f==17?3+take(3):11+take(7);while(n-->0)seq.push(val)}}lit=huff(seq.slice(0,a));dis=huff(seq.slice(a))}else throw Error("type")
for(;;){if(j>len||bit>=n*8)throw Error("overrun");let x=lit();if(x<256)out[j++]=x;else if(x===256)break;else{let l=x-257,more=(l>>2)-1;let r=l<8?l+3:l===28?258:3+((4+(l%4))<<more)+take(more),d=dis(),de=(d>>1)-1;let step=d<4?1+d:1+((2+(d&1))<<de)+take(de);if(step>j)throw Error("bad offset");while(r-->0){out[j]=out[j-step];j++}}}}
need(!partial&&Math.ceil(bit/8)===n&&j<=len,'suffix end');return out.subarray(0,j)
};
function oldLabels(read){
 const prior={"P5448":"c40d1e14507ff50ba1c40212fdd4d70f02d96f3f","P5449":"88801d850f4b4052779f7ef78d0ca3878d6d173a","R9138":"52aec25724461f25f19988f0cd4d078ba01d3c8a"};
 const raw=new Uint8Array(900000);
 let pos=0;
 for(let k of ['P5448','P5449']){
    let oid=prior[k],bytes=checked(read(oid),oid);
    raw.set(bytes,pos);pos+=bytes.length
 }
 need(pos===900000&&raw[0]===31&&raw[1]===139&&raw[2]===8&&raw[3]===0,'prior');
 const t=JSON.parse(utf(checked(read(prior.R9138),prior.R9138)));
 let b=partInflate(raw.subarray(10),850000,true);
 for(let i=0;i+512<=b.length;i+=512){
    const get=(j,n)=>String.fromCharCode(...b.subarray(i+j,i+j+n)).split('\0')[0];
    if(get(0,100)!=='newton/per_clip.npz')continue;
    let len=parseInt(get(124,12),8),data=b.slice(i+512,i+512+len);
    need(data.length===len&&digest(data)===t.loss_sha,'prior per_clip');
    let z=unpack(data).tensors.label.arr;
    need(z.length===1311&&z.every(v=>v>=0&&v<72&&Number.isInteger(v)),'prior labels');
    return z
 }
 throw Error('no labels')
}
function quality(a,y){
 let loss=0,ok=0;
 for(let i=0;i<y.length;i++){
    let p=i*72,top=p;
    for(let j=1;j<72;j++)if(a[p+j]>a[top])top=p+j;
    loss+=ln(a,p,a,0)-a[p+y[i]];if(top===p+y[i])ok++
 }
 return [loss/y.length,ok/y.length]
}
function states(map,read,r){
 const groups={},payloads=new Map(),records=[];
 const sizes=new Map();
 for(let [m,start]of [[8522,5142],[8520,5111]]){
   const src=r[m],f=field(map,read,src,start),duration=m===8522?30:120;
   for(let row of r[m-1]){
      const dir=row.arm+'-'+row.seed+'/',key=dir+'m'+duration;
      const j=JSON.parse(utf(f[key+'.json']));
      need(j.arm===row.arm&&j.seed===row.seed&&j.steps===row.steps&&j.budget_s===duration&&j.weights_sha256===row.weights_sha256&&row.weights_sha256===src.members_sha256[key+'.pt']&&j.dev_brier===row.dev_brier,'state');
      if(duration===30)need(r[8537].fee_development[row.arm].find(x=>x.seed===row.seed).dev_brier===row.dev_brier,'development');
      const bytes=f[key+'.pt'],mem=central(bytes),cols={};
      for(let t of mem){
         if(!/^m(?:30|120)\/data\/[0-9]+$/.test(t.name))continue;
         need(t.m===0&&t.size===t.length,'raw storage');
         const raw=bytes.subarray(t.off,t.off+t.length);
         let crc=-1;for(let a of raw)crc=crc>>>8^CRC[(crc^a)&255];
         need((~crc)>>>0===t.crc,'CRC');
         const h=digest(raw);sizes.set(h,t.size);cols[t.name.split('/').at(-1)]={h,size:t.size}
      }
      let bytesTotal=Object.values(cols).reduce((s,z)=>s+z.size,0);
      need(bytesTotal>0,'storage');
      records.push({duration,arm:row.arm,seed:row.seed,parameters:row.parameters,bytesTotal,cols,brier:row.dev_brier})
   }
 }
 need(records.length===32,'states');
 const sum=set=>Array.from(set).reduce((s,k)=>s+sizes.get(k),0),all=[];
 for(let arm of ['literal','smooth','gru','attention']){
    let cells=records.filter(x=>x.arm===arm),ref=cells[0],common=new Set(Object.values(ref.cols).map(z=>z.h));
    let changed=0,same=0,allBlocks=new Set(),transitions=[];
    for(let x of cells){
       need(x.parameters===ref.parameters&&x.bytesTotal===ref.bytesTotal,'shape');
       const set=new Set(Object.values(x.cols).map(z=>z.h));
       for(let k of common)if(!set.has(k))common.delete(k);
       for(let k of set)allBlocks.add(k);
       if(x.duration===30){
          let post=cells.find(y=>y.duration===120&&y.seed===x.seed),c=0;
          for(let [k,z]of Object.entries(x.cols)){
             need(post.cols[k].size===z.size,'block alignment');
             if(post.cols[k].h===z.h)same+=z.size;
             else{c+=z.size;changed+=z.size}
          }
          transitions.push({seed:x.seed,changed_bytes_in_blocks:c,dev_before:x.brier,dev_after:post.brier})
       }
    }
    all.push(common);
    groups[arm]={parameters:ref.parameters,storage_blocks:Object.keys(ref.cols).length,bytes:ref.bytesTotal,common_bytes:sum(common),unique_across_eight:sum(allBlocks),
        mean_30:avg(transitions.map(x=>x.dev_before)),mean_120:avg(transitions.map(x=>x.dev_after)),same,changed,transitions}
 }
 const shared=new Set(Array.from(all[0]).filter(k=>all[1].has(k)));
 return {groups,shared_literal_smooth:sum(shared),nearest_neighbor_dev:r[8517].development_brier}
}
function ln(z,k,b,t){
 let m=-Infinity;for(let j=k;j<k+72;j++)m=Math.max(m,(1-t)*z[j]+t*b[j]);
 let s=0;for(let j=k;j<k+72;j++)s+=Math.exp((1-t)*z[j]+t*b[j]-m);
 return m+Math.log(s)
}
function treatment(a,b,la,lb,labels){
 const n=1311;let left=0,right=0,small=0,half=0,disagree=0,hit=0,changed=0,regressed=0,recovered=0,outsider=0,mixNLL=0;
 for(let i=0;i<n;i++){
    let k=i*72,za=ln(a,k,b,0),zb=ln(a,k,b,1),l=k,u=k;
    for(let j=k;j<k+72;j++){
       let diff=(a[j]-za)-(b[j]-zb);
       left+=Math.exp(a[j]-za)*diff;right-=Math.exp(b[j]-zb)*diff;
       if(a[j]>a[l])l=j;if(b[j]>b[u])u=j
    }
    if(l!==u)disagree++;
    let top=k;
    for(let j=k+1;j<k+72;j++)if(a[j]+b[j]>a[top]+b[top])top=j;
    let y=k+labels[i];hit+=+(top===y);changed+=+(top!==u);
    regressed+=+(u===y&&top!==y);recovered+=+(u!==y&&top===y);outsider+=+(top!==u&&top!==l);
    mixNLL+=ln(a,k,b,1/2)-(a[y]+b[y])/2;
    small+=(15*za+zb)/16-ln(a,k,b,1/16);
    half+=(za+zb)/2-ln(a,k,b,1/2)
 }
 need(Math.abs(mixNLL/n-((la+lb)/2-half/n))<1e-10,'mix');
 return {hit,changed,regressed,recovered,outsider,end_b:lb,end_a:la,derivative_b:la-lb-right/n,derivative_a:lb-la-left/n,
    mix_1_16:(15*lb+la)/16-small/n,mix_half:(la+lb)/2-half/n,disagree}
}
function signed(map,read,r,h){
 const labels=oldLabels(read);let err=0,topError=0;
 const idx=r[9812],seal=r[9813],t=r[9814],by={},summary={};
 need(h[9813]===t.seal_sha256,'seal');
 let bytes=0,dev=0,test=0;
 for(let i=7741;i<=7770;i++){
    const oid=map['P'+i],raw=checked(read(oid),oid),body=gzip(raw),hash=digest(body),id=digest(raw);
    let refs=Object.values(idx).filter(x=>x.sha256===hash);
    need(refs.length>0&&refs.every(x=>x.bytes===body.length&&x.storage.compressed_sha256===id),'manifest');
    const a=unpack(body).tensors.logits;
    need(a.k==='<f4'&&['1147,72','1311,72'].includes(a.dims.join(',')),'logits');
    if(a.dims[0]===1147)dev++;else test++;
    by[hash]=a.arr;bytes+=raw.length
 }
 const held=new Set();
 for(let budget of ['cpu60','wall60']){
   let panel={};for(let arm of ['signed','nonfinancial','free','noforce']){
      let entries=[137,311,557].map(seed=>{
         let base=arm+'-'+seed,meta=t.metrics[base+'/'+budget],a=seal[base][budget],file=idx[base+'/'+budget+'-held.npz'];
         need(meta.held_sha256===file.sha256&&a.steps===meta.steps&&by[file.sha256]?.length===1311*72,'associated');
         need(a.dev_sha===idx[base+'/'+a.dev].sha256&&a.weight_sha===idx[base+'/'+a.weight].sha256,'link');
         const q=quality(by[file.sha256],labels);
         err=Math.max(err,Math.abs(q[0]-meta.quality[0]));topError=Math.max(topError,Math.abs(q[1]-meta.quality[1]));
         held.add(file.sha256);
         return {loss:meta.quality[0],top:meta.quality[1],logits:by[file.sha256]}
      });
      let nll=avg(entries.map(x=>x.loss)),top=avg(entries.map(x=>x.top));
      need(Math.abs(nll-t.means[budget][arm][0])<1e-9&&Math.abs(top-t.means[budget][arm][1])<1e-9,'terminal');
      panel[arm]={nll,top,entries}
   }
   const mixes={};for(let [a,b]of [['signed','nonfinancial'],['signed','free'],['signed','noforce'],['free','nonfinancial']]){
      let rows=panel[a].entries.map((u,i)=>{let v=panel[b].entries[i];return treatment(u.logits,v.logits,u.loss,v.loss,labels)});
      mixes[a+'_into_'+b]=Object.fromEntries(Object.keys(rows[0]).map(k=>[k,['disagree','hit','changed','regressed','recovered','outsider'].includes(k)?rows.reduce((s,u)=>s+u[k],0):avg(rows.map(v=>v[k]))]))
   }
   for(let v of Object.values(panel))delete v.entries;
   summary[budget]={panel,mixes}
 }
 need(err<1e-10&&topError<1e-12,'target agreement');
 return {err,topError,bytes,distinct:Object.keys(by).length,dev,test,distinct_held:held.size,summary}
}
function finStudy(map,read){
 const {r,h}=readRecords(map,read);
 return {field:states(map,read,r),signed:signed(map,read,r,h)}
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(finStudy(map,read))+'\n',{flag:'wx'});
