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
function ln(z,k,b,t){
 let m=-Infinity;for(let j=k;j<k+72;j++)m=Math.max(m,(1-t)*z[j]+t*b[j]);
 let s=0;for(let j=k;j<k+72;j++)s+=Math.exp((1-t)*z[j]+t*b[j]-m);
 return m+Math.log(s)
}
function readTorchArchive(raw,entry) {
 const records=central(raw),members=[],crcTable=Array.from({length:256},(_,x)=>{
    for(let i=0;i<8;i++)x=(x>>>1)^(x&1?0xedb88320:0);return x});
 let prior=0,order=false;
 for(const e of [...records].sort((a,b)=>a.off-b.off)) {
    need(!e.m&&e.length===e.size&&e.off>=prior,'stored');
    let bytes=raw.subarray(e.off,e.off+e.length);prior=e.off+e.length;
    let crc=-1;
    for(const x of bytes)crc=(crc>>>8)^crcTable[(x^crc)&255];
    need(((~crc)>>>0)===e.crc,'member crc');
    if(e.name.endsWith('/byteorder')){need(utf(bytes)==='little','little');order=true}
    const match=/^[^/]+\/data\/([0-9]+)$/.exec(e.name);
    if(!match)continue;
    let i=Number(match[1]);need(i===members.length&&e.size%4===0,'position');
    members.push({id:i,bytes,hash:digest(bytes)})
 }
 need(order,'byte order');
 return members
}
function confirmSource(read){
 const ids={"run.py":"7d0b499d5155eedc1d5f40657b312e617913f251","timing_confirmation.py":"a12298cfad2cb8fb4d3ca0bc43ff2b9a266f3915","network.py":"d9075a77f302d4f920b6ac18c3243d6373d1d370","force_kernel.py":"c867e013ba4606b9e9d9272cd5fe2c26803f1bf0","law4.npz":"ca0a1370f20065af2f482539ca317f459b2b5afa","raw_encoder.py":"d1738f5233eecaca9b15181091d7d33407fb6c80"};
 const sources=Object.fromEntries(Object.entries(ids).map(([name,oid])=>[name,checked(read(oid),oid)]));
 const run=utf(sources['run.py']),timing=utf(sources['timing_confirmation.py']),force=utf(sources['force_kernel.py']),layout=utf(sources['network.py']);
 for(let k of ['law4.npz','raw_encoder.py'])need(run.includes(digest(sources[k])),'matched external input');
 need(run.includes('torch.optim.AdamW(')&&timing.includes('torch.optim.AdamW(')&&run.includes('loss.backward()')&&timing.includes('loss.backward()'),'fitting');
 need(force.includes('1.3*torch.tanh(.5493061443340548+w/3)')&&force.includes('1.3*torch.sigmoid(w)'),'gain');
 need(layout.includes('new.feedback.zero_()')&&layout.includes('"literal",96,16,upper'),'initialization');
 const laws=unpack(sources['law4.npz']).tensors;
 return {ids,laws}
}
function narrowLaw(laws,members){
 const slots={};
 for(let [k,t]of Object.entries(laws)){
   const h=digest(t.data),matches=members.filter(x=>x.hash===h);
   need(matches.length===1&&t.k==='<f4','unique law block');
   slots[k]=matches[0].id
 }
 const width=4097*4*5;
 let other=members.filter(m=>m.bytes.length===4*width&&m.id!==slots.kernel);
 need(other.length===1,'force matrix count');
 const view=new DataView(other[0].bytes.buffer,other[0].bytes.byteOffset,other[0].bytes.length);
 let defect=0;
 for(let j=0;j<width;j+=5){
    let v=0;for(let k=0;k<5;k++){
      const a=view.getFloat32(4*(j+k),true);need(a>=0&&a<=1,'transition');v+=a
    }
    defect=Math.max(defect,Math.abs(v-1))
 }
 need(defect<1e-6,'mass');
 return {slots,physical:other[0].id,physical_sha:other[0].hash,defect}
}
function asFloat(m){
 need(m.bytes.length%4===0,'four-byte');
 let v=new DataView(m.bytes.buffer,m.bytes.byteOffset,m.bytes.length);
 let a=new Float64Array(m.bytes.length/4);
 for(let i=0;i<a.length;i++)a[i]=v.getFloat32(4*i,true);
 need(a.every(Number.isFinite),'f32');return a
}
const offset=.5493061443340548;
const left=w=>1.3/(1+Math.exp(-w));
const right=w=>1.3*Math.tanh(offset+w/3);
const lift=w=>1.5*(Math.log1p(2*Math.exp(w))-2*offset);
const restrictGate=w=>Math.log(.5*Math.expm1(2*(offset+w/3)));
const qScale=2**24;
const qGain=g=>Math.floor(g*qScale+.5);
function gates(a,arm,laws) {
 let raw=[Math.min(...a),Math.max(...a)],gmin=2,gmax=-2,nonpositive=0,err=0,reparam=0,cast=0,disagree=0,plain=0,delta=0;
 let Q=[];
 for(let w of a) {
    const free=arm==='free',g=arm==='noforce'?0:free?right(w):left(w),q=qGain(g);
    need(Number.isSafeInteger(q)&&Math.abs(q)<=21810381,'Q24');
    gmin=Math.min(gmin,g);gmax=Math.max(gmax,g);nonpositive+=g<=0;
    err=Math.max(err,Math.abs(g-q/qScale));
    if(free||arm==='signed'){
        need(g>0&&g<1.3,'invertible');
        const fn=free?left:right,v=free?restrictGate(w):lift(w),c=fn(v);
        plain=Math.max(plain,Math.abs(g-fn(w)));delta=Math.max(delta,Math.abs(w-v));
        reparam=Math.max(reparam,Math.abs(g-c));cast=Math.max(cast,Math.abs(g-fn(Math.fround(v))));
        disagree+=q!==qGain(c)
    }
    Q.push(q)
 }
 return {raw,gmin,gmax,nonpositive,err,reparam,cast,disagree,plain,delta,Q}
}
function collapse(list){
 const n=list.length;
 const scale={objects:n,coordinates:n*192,raw_min:Math.min(...list.map(x=>x.raw[0])),raw_max:Math.max(...list.map(x=>x.raw[1]))};
 for(let k of ['gmin','gmax','nonpositive','err','reparam','cast','disagree','plain','delta']){
   let vals=list.map(x=>x[k]);scale[k]=['nonpositive','disagree'].includes(k)?vals.reduce((a,b)=>a+b,0):k==='gmin'?Math.min(...vals):Math.max(...vals)
 }
 return scale
}
function staticBounds(laws) {
 const x=Array.from(laws.grid.arr),r=laws.reset.arr;
 const xstar=x.reduce((s,z,i)=>s+z*r[i],0),M=Math.max(...x.map(z=>Math.abs(z-xstar))),k=laws.kappa.arr[0];
 const gainMax=Math.ceil(1.3*qScale)/qScale;
 const drift=Math.abs(.08-.02-.23**2/2)+.15+gainMax*(1+M)+4*Math.log((1+k)/(1-k));
 const forceError=(1+M)/(2*qScale);
 need(drift<5,'bounded drift');
 const p=laws.pmid.arr[2*1+1];
 return {xstar,max_deviation:M,kappa:k,drift,forceError,reset_price:p,signed_reset_at_zero:-left(0)*Math.tanh(p)}
}function checkSources(read,recipe){
 const src=confirmSource(read);
 for(let k of ['force_kernel.py','run.py','network.py'])need(digest(checked(read(src.ids[k]),src.ids[k]))===recipe.sources[k],'source hash');
 for(let k of ['raw_encoder.py','law4.npz'])need(digest(checked(read(src.ids[k]),src.ids[k]))===recipe.inputs['src/'+k.replace('raw_','')],'input hash');
 return src
}
const referenceSchema=[1152,192,4,4,81940,8,8,2,2,2,1,81940,6144,96,75264,96,5760,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,96,36864,384,36864,96,36864,384,36864,96,36864,384,36864,96,36864,384,36864,96,36864,384,36864,96,36864,384,36864,96,96,96,24576,32,1536,16,256,9216,96,9216,96,7680,32,1536,16,256,256,9216,96,9216,96,7680,32,1536,16,256,256,9216,96,9216,96,7680,32,1536,16,256,256,9216,96,9216,96,7680,32,1536,16,256,256,9216,96,9216,96,7680,32,1536,16,256,256,9216,96,9216,96,7680];
function tarKnown(raw,manifest){
 need(raw.length<=12000000,'bounded');
 let files=Object.create(null),i=0;
 while(i+512<=raw.length&&raw[i]){
   const get=(j,n)=>String.fromCharCode(...raw.subarray(i+j,i+j+n)).split('\0')[0];
   const key=get(0,100),kind=get(156,1),length=parseInt(get(124,12),8);
   let check=0;
   for(let j=0;j<512;j++)check+=j>=148&&j<156?32:raw[i+j];
   need(parseInt(get(148,8),8)===check&&length>=0&&length<=4000000&&i+512+length<=raw.length,'header');
   need(['','0','5','x'].includes(kind),'kind');
   if(!kind||kind==='0'){
      const m=manifest.members[key];
      need(m&&m.bytes===length&&Object.hasOwn(manifest.members,key)&&!Object.hasOwn(files,key),'member');
      const b=raw.slice(i+512,i+512+length);
      need(digest(b)===m.sha256,'member hash');
      files[key]=b
   }
   i+=512*(1+Math.ceil(length/512))
 }
 need(raw.subarray(i).every(v=>v===0)&&Object.keys(files).length===Object.keys(manifest.members).length,'complete');
 return files
}
function oneHistory(ordinal,map,read,r,y,src){
 let arm=['free','noforce','nonfinancial','signed'][Math.floor(ordinal/3)],seed=[137,311,557][ordinal%3],key=arm+'-'+seed,m=r[9817][key+'.tar.gz'];
 let zipped=new Uint8Array(m.bytes),i=0;
 for(let n=7876+15*ordinal;n<7891+15*ordinal;n++){
    let oid=map['P'+n],b=checked(read(oid),oid);
    zipped.set(b,i);i+=b.length
 }
 need(i===m.bytes&&digest(zipped)===m.sha256,'sealed transport');
 let all=tarKnown(gzip(zipped),m),stages={},staged=[];
 for(let mode of ['epoch1','time60']){
    const seal=r[9819][key][mode],obs=r[9820].metrics[key+'/'+mode];
    const filename=key+'/'+seal.weight,dev=key+'/'+seal.development_scores,held=obs.held_file;
    need(seal.weight_sha===m.members[filename].sha256&&seal.development_sha===m.members[dev].sha256&&obs.held_sha===m.members[held].sha256,'registered');
    const devA=unpack(all[dev]).tensors.logits,heldA=unpack(all[held]).tensors.logits;
    need(devA.dims.join()==='1147,72'&&heldA.dims.join()==='1311,72','shape');
    const [loss,rate]=quality(heldA.arr,y);
    need(Math.abs(loss-obs.nll)<1e-10&&Math.abs(rate-obs.top1)<1e-12&&obs.steps===seal.steps,'evaluation');
    if(mode==='epoch1'){
        need(seal.steps===312&&seal.samples===4984,'protocol');
        let control=r[9813][key][mode];
        need(seal.weight_sha===control.weight_sha&&seal.development_sha===control.dev_sha,'shared epoch')
    }
    const blocks=readTorchArchive(all[filename]);
    const layout=blocks.map(m=>m.bytes.length/4);
    need(JSON.stringify(layout)===JSON.stringify(referenceSchema),'same counts');
    const p=narrowLaw(src.laws,blocks);
    need(p.physical_sha==='37aea22017f734062b847c3d340080a85df42471b017e6a6e77af29a52490c4d','same kernel');
    const gate=blocks.filter(m=>m.bytes.length===128).map(m=>[...asFloat(m)]).flat();
    const probe=gates(gate,arm,src.laws);delete probe.Q;
    need((arm==='noforce')===gate.every(g=>g===0),'origin');
    const floats=blocks.map(asFloat);
    stages[mode]={steps:seal.steps,loss:obs.nll,rate:obs.top1,
      delta_loss:Math.abs(loss-obs.nll),delta_rate:Math.abs(rate-obs.top1),probe,
      floats,logits:heldA.arr};
 }
 return {key,bytes:i,members:Object.keys(all).length,stages}
}function pairAtStage(a,b){
 const by={},gates=[68,77,87,97,107,117];
 let total=0,base=0,changed=0,blocks=0,different=0;
 for(let k=0;k<127;k++){
    const group=k>=2&&k<=11?'physics':k<17?'front':k<65?'norm_ff':k<68?'out':gates.includes(k)?'gates':'mixer';
    let row=by[group]??={slots:0,changed_slots:0,n:0,changed:0,delta2:0,norm2:0};
    let x=a.floats[k],y=b.floats[k],n=0,d=0,p=0;
    for(let j=0;j<x.length;j++){
       n+=x[j]!==y[j];d+=(x[j]-y[j])**2;p+=x[j]**2
    }
    row.slots++;row.changed_slots+=n>0;row.n+=x.length;row.changed+=n;row.delta2+=d;row.norm2+=p;
    if(group!=='physics'){total+=d;base+=p;changed+=n;blocks+=n>0}
 }
 need(by.physics.changed===0&&by.gates.n===192&&total>0,'comparison');
 for(let i=0;i<1311;i++){
    let j=i*72,l=j,r=j;
    for(let k=j+1;k<j+72;k++){
      if(a.logits[k]>a.logits[l])l=k;
      if(b.logits[k]>b.logits[r])r=k
    }
    different+=l!==r
 }
 return {by,base,delta2:total,mask_residual:Math.sqrt((total-by.gates.delta2)/total),
  changed,blocks,different,step_difference:a.steps-b.steps,loss_difference:a.loss-b.loss,
  top_difference:a.rate-b.rate}
}
function summarizePair(map,read,ord){
 const {r,h}=readRecords(map,read),y=oldLabels(read),src=checkSources(read,r[9818]);
 need(h[9819]===r[9820].seal_sha256,'seal');
 const [a,b]=ord.map(i=>oneHistory(i,map,read,r,y,src));
 let comparisons={};
 for(let mode of ['epoch1','time60']){
   comparisons[mode]=pairAtStage(a.stages[mode],b.stages[mode]);
   for(const x of [a,b]){delete x.stages[mode].floats;delete x.stages[mode].logits}
 }
 return {a,b,comparisons}
}
function whole(pairs,r,h){
 need(pairs.length===6&&h[9819]===r[9820].seal_sha256,'all');
 const data=pairs.flatMap(pair=>[pair.a,pair.b]);
 const profile={};
 for(let stage of ['epoch1','time60']){
   let stats={};
   for(let arm of ['free','signed','noforce','nonfinancial']){
     const z=data.filter(x=>x.key.split('-')[0]===arm).map(x=>x.stages[stage]);
     const x={loss:avg(z.map(v=>v.loss)),rate:avg(z.map(v=>v.rate))};
     const reported=r[9820].means[stage][arm];
     need(z.length===3&&Math.abs(reported[0]-x.loss)<1e-11&&Math.abs(reported[1]-x.rate)<1e-13,'mean');
     x.steps=z.map(v=>v.steps);x.rawlo=Math.min(...z.map(v=>v.probe.raw[0]));
     x.rawhi=Math.max(...z.map(v=>v.probe.raw[1]));
     x.nonpos=z.reduce((s,v)=>s+v.probe.nonpositive,0);
     x.disagree=z.reduce((s,v)=>s+v.probe.disagree,0);
     stats[arm]=x
   }
   const summary=(p)=>{
      const c=p.map(t=>t.comparisons[stage]);
      const bounds=name=>[Math.min(...c.map(x=>x[name])),Math.max(...c.map(x=>x[name]))];
      const shares=Object.fromEntries(Object.keys(c[0].by).map(k=>[k,avg(c.map(x=>x.by[k].delta2/x.delta2))]));
      return {step_differences:c.map(x=>x.step_difference),heading_changes:c.reduce((s,v)=>s+v.different,0),
         loss_difference:avg(c.map(v=>v.loss_difference)),rating_difference:avg(c.map(v=>v.top_difference)),
         different_positions:bounds('changed'),different_blocks:bounds('blocks'),mask_residual:bounds('mask_residual'),shares}
   };
   profile[stage]={stats,signed_vs_free:summary(pairs.slice(0,3)),nonfinancial_vs_noforce:summary(pairs.slice(3))}
 }
 return {bytes:data.reduce((s,x)=>s+x.bytes,0),members:data.reduce((s,x)=>s+x.members,0),
   max_loss_error:Math.max(...data.flatMap(v=>Object.values(v.stages).map(z=>z.delta_loss))),
   max_rate_error:Math.max(...data.flatMap(v=>Object.values(v.stages).map(z=>z.delta_rate))),
   reported_superiority:r[9820].signed_superiority,profile,pairs}
}
function finStudy(map,read){
 const pairs=[[9,0],[10,1],[11,2],[6,3],[7,4],[8,5]].map(ord=>summarizePair(map,read,ord));
 const {r,h}=readRecords(map,read);return whole(pairs,r,h)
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
