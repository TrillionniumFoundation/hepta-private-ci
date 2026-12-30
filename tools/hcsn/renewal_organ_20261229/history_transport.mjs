import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const central=a=>{let dv=new DataView(a.buffer,a.byteOffset,a.byteLength),u=i=>dv.getUint16(i,true),U=i=>dv.getUint32(i,true),j=a.length-22;
if(U(j)!==0x06054b50||u(j+20)!==0||u(j+4)+u(j+6)!==0||u(j+8)!=u(j+10)||u(j+8)>250)throw Error("eocd");let t=U(j+16),total=0,list=[];
let end=t+U(j+12);if(end!==j&&!(end==j-76&&U(end)===0x06064b50&&U(j-20)===0x07064b50))throw Error('extent');
for(let k=0;k<u(j+8);k++){
 if(U(t)!==0x02014b50||u(t+8)&1)throw Error('central');
 let q=U(t+42),m=u(t+10),crc=U(t+16),size=U(t+24),length=U(t+20),n=u(t+28),p=t+46,off=q+30+u(q+26)+u(q+28),name=String.fromCharCode(...a.subarray(p,p+n));
 if(U(q)!==0x04034b50||u(q+8)!==m||u(q+6)&1||off+length>U(j+16)||String.fromCharCode(...a.subarray(q+30,q+30+u(q+26)))!==name||[0,8].indexOf(m)<0||name.includes('..')||name.startsWith('/'))throw Error('local');
 total+=size;if(total>24000000)throw Error('aggregate');
 list.push({name,m,crc,size,length,off});t=p+n+u(t+30)+u(t+32);
}
if(t!==end||new Set(list.map(x=>x.name)).size!==list.length)throw Error('invalid');
return list},inflate=(raw,len,checksum)=>{let n=raw.length,pos=0;if(len<0||len>9500000)throw Error('length');let out=new Uint8Array(len),j=0,bit=pos*8;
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
  if(!/^[a-z0-9_.-]+\.npy$/i.test(t.name))throw Error('not an array');
  let x=parseNPY(raw);result[t.name.slice(0,-4)]=x;words+=x.arr?.length??0;
 }
 return {tensors:result,words};
}
const CRC=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});
function packZip(raw){
 let result={},table=central(raw);
 for(let t of table){
  const slice=raw.subarray(t.off,t.off+t.length);let u;
  if(t.m===8)u=inflate(slice,t.size,t.crc);
  else{u=slice.slice();let crc=-1;for(let a of u)crc=crc>>>8^CRC[(crc^a)&255];need((~crc)>>>0===t.crc&&u.length===t.size,'stored')}
  let name=t.name.split('/').at(-1);need(!Object.hasOwn(result,name),'duplicate');
  if(name.endsWith('.json'))result[name]={info:JSON.parse(utf(u)),bytes:u.length,sha:digest(u)};
  else if(name.endsWith('.npy'))result[name]={tensor:parseNPY(u),bytes:u.length,sha:digest(u)};
  else throw Error('extension')
 }
 return result
}function ustar(bytes){
 need(bytes.length<=3500000&&bytes.length%512===0,'tar length');
 let i=0,files={};
 const ascii=(off,n)=>String.fromCharCode(...bytes.subarray(i+off,i+off+n)).split('\0')[0];
 const oct=(off,n)=>{let s=ascii(off,n).trim();need(/^[0-7]+$/.test(s),'octal');return parseInt(s,8)};
 while(i+512<=bytes.length){
   let name=ascii(0,100);
   if(!name)break;
   need(/^(?:stage[0-5]\.(?:json|npz)|held[0-5]\.npz)$/.test(name)&&!(name in files),'fixed members');
   need(ascii(257,6)==='ustar'&&ascii(345,155)===''&&[0,48].includes(bytes[i+156]),'file');
   let sum=0;for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
   need(sum===oct(148,8),'header');
   const n=oct(124,12);
   need(n<=900000&&n>0&&i+512+n<=bytes.length,'size');
   files[name]=bytes.slice(i+512,i+512+n);i+=512+Math.ceil(n/512)*512;
 }
 need(Object.keys(files).length===18&&i+1024<=bytes.length&&bytes.subarray(i).every(t=>!t),'tail');
 return files;
}function weightStudy(map,read){
 const ledger={},raw=i=>{let b=map['P'+i];return checked(read(b),b)};
 for(let [k,b]of Object.entries(map))if(k[0]==='R')ledger[k.slice(1)]=JSON.parse(utf(checked(read(b),b)));
 const index=packZip(raw(1107))['WEIGHT_INDEX.json'].info;
 need(JSON.stringify(index)===JSON.stringify(ledger[4195]),'index equality');
 const keyed={};
 let counts={stage_sets:0,packages:0,archive_bytes:raw(1107).length,tensors:0,words:0,logical_matches:0,head_values:0,zero_values:0,checks:0,declared_development:0,held_pass:0,both_pass:0},stats={};
 for(let [name,link]of Object.entries(index.weights)){
   (keyed[link.package_sha256]??=[]).push([name,link]);
   counts.stage_sets++
 }
 need(counts.stage_sets===index.logical_stage_sets&&Object.keys(keyed).length===index.unique_stage_packages,'package count');
 const checkpoints={};
 for(let [j,seed]of [137,311,557].entries()){
   let f=ustar(raw([8431,8440,8449][j]));
   let x=unpack(f['stage0.npz']).tensors.W0;
   need(x.dims[0]===96&&x.dims[1]===256&&x.k==='<f4','parent');
   checkpoints[seed]=x.arr
 }
 let dv=new DataView(new ArrayBuffer(8));
 const F=Math.fround;
 function integer(x){
    dv.setFloat64(0,x);let m=dv.getBigUint64(0),e=Number(m>>52n&2047n),mantissa=m&((1n<<52n)-1n);
    return (m>>63n?-1n:1n)*(e?(mantissa+(1n<<52n))<<BigInt(e-1):mantissa)
 }
 const fp=i=>{dv.setUint32(0,i);return dv.getFloat32(0)};
 function nearest(x,r,h){
   dv.setFloat32(0,h);let u=dv.getUint32(0);
   let below=h===0?-(2**(-149)):fp(h>0?u-1:u+1),above=h===0?2**(-149):fp(h>0?u+1:u-1);
   need(Number.isFinite(below+above),'range');
   let target=3n*integer(x)+integer(r),center=integer(h),low=2n*(integer(below)+center),high=2n*(center+integer(above));
   let tie=target===low||target===high;
   return {tie,exact:(low<target&&target<high)||(tie&&(u&1)===0)}
 }
 const models={};
 for(let rank=1108;rank<=1197;rank++){
   let pack=raw(rank),sha=digest(pack),aliases=keyed[sha];
   need(!!aliases,'archive identity');counts.archive_bytes+=pack.length;counts.packages++;
   let contents=packZip(pack),meta=contents['PACKAGE_MANIFEST.json'].info;
   let key=meta.first_logical_key;
   need(aliases.some(([n])=>n===key),'canonical member');
   for(let [n,m]of aliases){
     need(Object.keys(m.original_members).length===Object.keys(meta.members).length,'alias size');
     for(let [k,v]of Object.entries(m.original_members)){
       let z=contents[k];need(!!z&&z.sha===v.payload_sha256&&z.bytes===meta.members[k].bytes&&meta.members[k].sha256===z.sha&&z.tensor.k===v.dtype&&z.tensor.dims.join(',')===v.shape.join(','),'member');
       counts.logical_matches++
     }
   }
   for(let [name,v]of Object.entries(contents))if(v.tensor){counts.tensors++;counts.words+=v.tensor.arr.length}
   let [stage,name,t]=key.split('/'),id=name.split('-'),arm=id[0],seed=id[1],s=Number(t.slice(5));
   need(seed in checkpoints&&s>=0&&s<6,'layout');
   let W=checkpoints[seed],H=contents['HEADS.npy'].tensor.arr,R=contents['RAW.npy'].tensor.arr;
   need(H.length===W.length&&R.length===W.length&&contents['HEADS.npy'].tensor.k==='<f4','shape');
   let group=stats[arm]??={n:0,coefficients:0,exact_failures:0,ties:0,double_failures:0,subtraction_fp32:0,blend_fp32:0,raw_fp32:0,recursive_drift:0,recursive_values:0,max_reconstruction_error:0,edited:0,raw_reconstruction_changes:0,held_pass:0,dev_pass:0,both_pass:0};
   let prev=models[name+'_'+(s-1)];if(s)need(!!prev,'order');
   models[name+'_'+s]=H;
   for(let i=0;i<H.length;i++){
      let w=W[i],r=R[i],h=H[i],real=.75*w+.25*r,gate=nearest(w,r,h);
      group.coefficients++;group.edited+=+(w!==h);group.exact_failures+=+(!gate.exact);group.ties+=+gate.tie;group.double_failures+=+(F(real)!==h);
      group.subtraction_fp32+=+(F(w+.25*F(F(r)-w))!==h);
      group.blend_fp32+=+(F(F(.75*w)+.25*F(r))!==h);
      group.raw_fp32+=+(F(.75*w+.25*F(r))!==h);
      if(prev){group.recursive_values++;group.recursive_drift+=+(F(.75*prev[i]+.25*r)!==h)}
      let reconstruction=4*h-3*w;
      group.max_reconstruction_error=Math.max(group.max_reconstruction_error,Math.abs(reconstruction-r));group.raw_reconstruction_changes+=+(reconstruction!==r);
      counts.head_values++;counts.zero_values+=+(h===0)
   }
   group.n++;
   let row=ledger[4179].rows[arm+'/'+seed+'/'+s],x=row.metrics,y=row.parent;
   let test=(y.current.nll-x.current.nll>=.1&&(!s||y.past.nll-x.past.nll>=.05)&&x.protected.nll-y.protected.nll<=.1&&y.protected.top1-x.protected.top1<=.02);
   need(test===row.held_pass&&row.both_pass===(test&&row.dev_pass),'held');
   counts.checks++;counts.held_pass+=+test;counts.declared_development+=+row.dev_pass;counts.both_pass+=+row.both_pass;
   group.held_pass+=+test;group.dev_pass+=+row.dev_pass;group.both_pass+=+row.both_pass
 }
 let failure=ledger[4177].failures['transport_ggn64/137/4'];
 let q=failure.dev_record;
 const dev_loss=q.parent.protected.top1-q.metrics.protected.top1;
 need(dev_loss>.02&&!q.dev_gate&&ledger[4179].new_blind_test===false,'retention');
 return {counts,stats,dev_loss}
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(weightStudy(map,read))+'\n',{flag:'wx'});
