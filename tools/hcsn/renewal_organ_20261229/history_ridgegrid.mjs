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

function finStudy(map,read){
 const {r,h}=readRecords(map,read),manifest=r[13171],b0=r[13172],request=r[13173];
 const by={candidate:8864,dataset:8865,graph:8866,handoff:8867,receipt:8868,solver_source:8869,training_source:8870,witness:8871,parameter_layout:1244};
 const unhex=q=>{need(/^(?:[a-f0-9]{2})+$/.test(q),'wire');return Uint8Array.from(q.match(/../g),v=>parseInt(v,16))};
 const cat=(...args)=>{let u=new Uint8Array(args.reduce((s,x)=>s+x.length,0)),j=0;for(let a of args){u.set(a,j);j+=a.length}return u};
 const text=x=>Uint8Array.from(x,c=>c.charCodeAt(0));
 const encode=(values,ints=false)=>{
    const bytes=new Uint8Array(8*values.length),dv=new DataView(bytes.buffer);
    values.forEach((v,i)=>ints?dv.setBigUint64(8*i,BigInt(v),false):dv.setFloat64(8*i,v||0,false));
    return bytes
 };
 const floats=b=>{const v=new DataView(b.buffer,b.byteOffset,b.length);return Array.from({length:b.length/8},(_,i)=>v.getFloat64(i*8,false))};
 const raw={},sha={};
 for(let [k,i]of Object.entries(by)){
    const oid=map['P'+i],b=checked(read(oid),oid),wire=unhex(utf(b).trim()),f=manifest.blobs[k];
    need(digest(b)===f.transport_sha256&&wire.length===f.wire_bytes&&digest(wire)===f.wire_sha256,'transport');
    raw[k]=wire;sha[k]=f.wire_sha256
 }
 const rd=k=>JSON.parse(utf(raw[k]));
 const graph=rd('graph'),dataset=rd('dataset'),layout=rd('parameter_layout'),receipt=rd('receipt');
 need(graph.lambda===.2&&graph.cells===2&&request.data===sha.dataset&&request.graph===sha.graph&&request.layout===sha.parameter_layout,'request');
 const label=dataset.targets.values;need(label.length===32&&dataset.inputs.shape.join()==='16,12,3'&&dataset.origin.includes('training split'),'training');
 const root=cat(text('hepta.hcsn.hybrid-binding.v2\0sum-squared/all-head-ridge/f64be\0'),
   ...[digest(text(request.operation)),h[13173],sha.training_source,sha.solver_source,h[13174],sha.graph,sha.parameter_layout,sha.dataset,digest(encode(label)),h[13172]].map(unhex),
   encode([1,3,2,26,16,3,2,32],true),encode([.2,1e-10,1e-12]));
 const binding=digest(root);
 need(binding===manifest.binding_sha256&&binding===receipt.binding_sha256,'root');
 function strip(k,refs){
   const full=cat(text('hepta.hcsn.hybrid-'+k+'.v2\0'),unhex(binding),...refs.map(n=>unhex(sha[n])));
   need(full.every((v,i)=>v===raw[k][i]),'header');return raw[k].subarray(full.length)
 }
 const candidate=floats(strip('candidate',[])),block=strip('witness',['candidate']);
 need(strip('handoff',['candidate','witness','receipt']).length===0,'handoff');
 need(candidate.length===32&&block.length===16+8*158&&encode([3,2],true).every((v,i)=>block[i]===v),'shape');
 const grad=floats(block.subarray(16,16+8*78)),H=floats(block.subarray(640,1024)),Y=floats(block.subarray(1024));
 const theta=layout.independent.flatMap(v=>b0[v.name].values),W=candidate.slice(26);
 need([candidate,theta,H,Y,grad].flat().every(Number.isFinite)&&Y.every((v,i)=>v===label[i]),'finite');
 need(grad.length===78&&theta.length===26&&H.length===48&&Y.length===32,'witness');
 for(let i=0;i<3;i++)need(receipt.updates[i].gradient_sha256===digest(encode(grad.slice(i*26,i*26+26))),'update');
 need(receipt.updates[0].theta_before_sha256===digest(encode(theta))&&receipt.updates[2].theta_after_sha256===digest(encode(candidate.slice(0,26))),'updates');
 const delta=theta.map((v,j)=>candidate[j]-v),max=x=>Math.max(...x.map(Math.abs));
 const residual=max(delta.map((v,j)=>v+.01*(grad[j]+grad[j+26]+grad[j+52])));
 need(residual<1e-12,'endpoint');
 function measure(w){
   let normal=w.map(x=>.2*x),data=0,ridge=.2*w.reduce((s,v)=>s+v*v,0);
   for(let i=0;i<16;i++)for(let j=0;j<2;j++){
      let err=-Y[i*2+j];for(let t=0;t<3;t++)err+=H[i*3+t]*w[2*t+j];
      data+=err*err;for(let t=0;t<3;t++)normal[2*t+j]+=H[i*3+t]*err
   }
   return {data,ridge,total:data+ridge,stationary:max(normal)}
 }
 const fit=measure(W),oldHead=measure(b0.readout.values),noFirst=measure(W.map((v,j)=>j<2?0:v)),noSecond=measure(W.map((v,j)=>j>=2&&j<4?0:v));
 const q24=measure(W.map(v=>Math.round(v*2**24)/2**24));
 need(fit.stationary<1e-10&&Math.abs(fit.total-receipt.final_objective_sum)<1e-10,'normal condition');
 return {certificate_inputs:{H,Y,W},transports:Object.keys(by).length,training_rows:Y.length/2,binding,changed:delta.filter(v=>v!==0).length,
    norm:Math.hypot(...delta),max_update_discrepancy:residual,reported_before:receipt.updates.map(x=>x.objective_sum_before_update),fit,oldHead,noFirst,noSecond,q24}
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
