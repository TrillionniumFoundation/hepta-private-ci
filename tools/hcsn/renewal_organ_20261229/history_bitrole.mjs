import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const central=a=>{let dv=new DataView(a.buffer,a.byteOffset,a.byteLength),u=i=>dv.getUint16(i,true),U=i=>dv.getUint32(i,true),j=a.length-22;
if(U(j)!==0x06054b50||u(j+20)!==0||u(j+4)+u(j+6)!==0||u(j+8)!=u(j+10)||u(j+8)>2000)throw Error("eocd");let t=U(j+16),total=0,list=[];
let end=t+U(j+12);if(end!==j&&!(end==j-76&&U(end)===0x06064b50&&U(j-20)===0x07064b50))throw Error('extent');
for(let k=0;k<u(j+8);k++){
 if(U(t)!==0x02014b50||u(t+8)&1)throw Error('central');
 let q=U(t+42),m=u(t+10),crc=U(t+16),size=U(t+24),length=U(t+20),n=u(t+28),p=t+46,off=q+30+u(q+26)+u(q+28),name=String.fromCharCode(...a.subarray(p,p+n));
 if(U(q)!==0x04034b50||u(q+8)!==m||u(q+6)&1||off+length>U(j+16)||String.fromCharCode(...a.subarray(q+30,q+30+u(q+26)))!==name||[0,8].indexOf(m)<0||name.includes('..')||name.startsWith('/'))throw Error('local');
 total+=size;if(total>31200000)throw Error('aggregate');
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
function zipReplay(a,pick){
 let out=Object.create(null),count=0,total=0;
 let slots=central(a).sort((u,v)=>u.off-v.off),last=0;
 for(let t of slots){
   need(t.off>=last&&t.size<24000000,'extent');last=t.off+t.length;
   const key=t.name;
   count++;
   if(!pick(key))continue;
   let bytes;
   if(t.m===8)bytes=inflate(a.subarray(t.off,t.off+t.length),t.size,t.crc);
   else {
     bytes=a.slice(t.off,t.off+t.length);
     let crc=-1;
     for(let x of bytes)crc=(crc>>>8)^CRC[(crc^x)&255];
     need(((~crc)>>>0)===t.crc&&bytes.length===t.size,'crc')
   }
   total+=bytes.length;
   if(pick(key))out[key]={bytes,sha:digest(bytes)}
 }
 return {out,count,total}
}

function selected(b,pattern){
 const take=zipReplay(b,k=>pattern.test(k));const all=Object.create(null);
 for(let [k,v] of Object.entries(take.out)){
    all[k]={value:JSON.parse(utf(v.bytes)),sha:v.sha,size:v.bytes.length}
 }
 return all
}
const choose=/^(?:primary\/policies\/)?(?:confirm|fit)\/[a-z0-9_-]+-\d+\.json$/;

function growthStudy(data,weights){
 const Q=2**24,fields=['risk','evidence','progress','uncertainty'],modes=['ACT','WAIT','OBSERVE','STOP'];
 const fixtures=data['run/ALL_594_HIA_KERNEL_FIXTURES.json'].fixtures;
 const cpu=data['run/CPU_REFERENCES.json'],native=data['run/UNINTERRUPTED_REFERENCE.json'];
 const heads=[],extensions=[];
 const same=(a,b)=>a.length===b.length&&a.every((v,k)=>v===b[k]);
 const roll=(before,x,early=false)=>{
    const out=[];
    function sum(a,b){need(Number.isSafeInteger(a+b),'width');return early?Math.floor(a/Q)+Math.floor(b/Q):Math.floor((a+b)/Q)}
    for(let i=0;i<4;i++){
       const [a,b,c,d,e]=x.renewal_q24[i],t=before[i],s=before[i+4];
       out[i]=sum(a*t,b*s)+c;
       out[i+4]=sum(d*s,0)+e;
       for(let j=3*i;j<3*i+3;j++){
           const v=x.decay_q24[j];out[j+8]=sum(v*before[j+8],(Q-v)*x.source_q24[i])
       }
    }
    return out
 };
 let counterexample=null;const shapes=[];
 for(let i=0;i<3;i++){
   const src='run/models/stage-'+i,n=26+i,model=data[src+'-heads.json'],arr=weights[src+'-weights.npy'],w=model.heads;
   need(model.input_width===n&&w.length===11,'heads');
   heads.push(w);
   const base=w.flatMap(v=>v.weights_q24.slice(0,4*n));
   need(arr.length===44*n&&arr.every((v,j)=>Number.isFinite(v)&&Math.round(v*Q)===base[j]),'rounding');
   need(w.every(v=>v.weights_q24.length===6*n&&v.bias_q24.every(x=>x===0)),'shape');
   need(same(w[4].weights_q24,w[8].weights_q24)&&w[4].role==='Decision'&&w[8].role==='ActionProposal','role clone');
   for(let v of w){
      need(same(v.weights_q24.slice(4*n,5*n),w[3].weights_q24.slice(0,n)),'value');
      need(v.weights_q24.slice(5*n).every((x,j)=>x===(j===4?Q:0)),'uncertainty')
   }
   const all=w.flatMap(v=>v.weights_q24);
   if(i){
     const prev=heads[i-1].flatMap(v=>v.weights_q24);
     need(same(all.filter((v,j)=>j%n<n-1),prev),'old columns');
     const ext=all.filter((v,j)=>j%n===n-1).flatMap((v,j)=>v?[[j,v]]:[]);
     extensions.push(ext)
   }
   shapes.push({width:n,f64:arr.length,nonzero_f64:arr.filter(Boolean).length,nonzero_main:base.filter(Boolean).length,
      biggest_rounding:Math.max(...arr.map((v,j)=>Math.abs(v-base[j]/Q))),logical:all.length,
      nonzero:all.filter(Boolean).length,distinct_rows:new Set(Array.from({length:66},(_,j)=>all.slice(j*n,j*n+n).join())).size})
 }
 const zero=[...Array(4).fill(Q/4),...Array(4).fill(Q/2),...Array(12).fill(0)];
 let earlyRenew=0,earlyFilter=0,headError=0,fpError=0,cpuError=0,changedState=0,changedHead=0;
 const counters={},index=new Map(),rows=[],first=Array(297);
 const plus=(k,tag)=>{let m=counters[k]??={n:0};m[tag]=(m[tag]||0)+1};
 const compare=(x,state,close,oldOnly=false)=>{
    const h=heads[x.stage],n=26+x.stage;
    const v=x.full_feature_q24.slice(0,6).concat(state,(oldOnly?Array(x.stage).fill(0):x.full_feature_q24.slice(26)));
    const outputs=h.map((p,j)=>Array.from({length:6},(_,k)=>{
       let total=0,split=0;
       for(let i=0;i<n;i++){
          let a=p.weights_q24[k*n+i]*v[i];total+=a;split+=Math.trunc(a/Q);
          need(Number.isSafeInteger(total),'integer')
       }
       const y=Math.trunc(total/Q);
       if(close&&k<4){
          need(y===x.full_heads_q24[j][k],'main');
          if(y!==split)headError++
       }
       if(close&&k===4)need(y===x.full_heads_q24[3][0],'value out');
       if(close&&k===5)need(y===x.full_feature_q24[4],'uncertainty out');
       return y
    }));
    const s=outputs[4].slice(0,4),best=Math.max(...s);need(s.filter(v=>v===best).length===1,'tie');
    return {mode:modes[s.indexOf(best)],outputs:outputs.flat(),scores:s}
 };
 need(fixtures.length===594&&cpu.length===297&&native.length===297,'counts');
 for(let i=0;i<594;i++){
    const x=fixtures[i],t=Math.floor(i/297),j=i%297,a=cpu[j],b=native[j],c=a.reference[t],u=b.reference[t];
    need(x.phase===t&&x.stage===a.stage&&x.partition===a.partition&&b.partition===a.partition,'alignment');
    const f=x.full_feature_q24,y=x.after_q24;
    need(same(x.before_q24,t?fixtures[j].after_q24:zero),'continuity');
    need(same(roll(x.before_q24,x),y)&&same(f.slice(6,26),y),'state');
    const bad=roll(x.before_q24,x,true);
    earlyRenew+=bad.slice(0,8).filter((v,k)=>v!==y[k]).length;
    earlyFilter+=bad.slice(8).filter((v,k)=>v!==y[8+k]).length;
    const h=heads[x.stage],actual=compare(x,y,true),reset=roll(zero,x),again=compare(x,reset,false),old=compare(x,y,false,true);
    const meta=x.metadata.metadata,ev=x.event,raw=a.frames[t].event;
    const oldFrame=a.frames[t].metadata.metadata;
    need(fields.concat(['budget','dt']).every(k=>ev[k]===raw[k])&&Object.keys(meta).every(k=>meta[k]===oldFrame[k]),'frame');
    const now=[...fields.map(k=>ev[k]),ev.budget].map(v=>Math.round(v*Q)),age=meta.observation_age_seconds,remaining=meta.remaining_seconds,cost=meta.action_worst_case_seconds;
    const stale=+(age!==null&&age>2),late=+(remaining!==null&&cost>remaining),extras=[stale*Q,late*Q].slice(0,x.stage);
    need(same(x.source_q24,now.slice(0,4))&&same(f,[Q,...now,...y,...extras]),'features');
    need(same(u.features_q24,f)&&same(u.heads_q24.flat(),x.full_heads_q24.flat()),'independent');
    const cpuArr=c.heads.flat(),intArr=x.full_heads_q24.flat();
    cpuError=Math.max(cpuError,...cpuArr.map((v,j)=>Math.abs(v-intArr[j]/Q)));
    fpError=Math.max(fpError,...c.features.map((v,j)=>Math.abs(v-f[j]/Q)));
    const target=c.action;
    if(i===298){
       const alt={...x,full_feature_q24:f.slice()};
       alt.full_feature_q24[4]=Q/2;
       const flipped=compare(alt,y,false);
       need(actual.mode==='ACT'&&flipped.mode==='OBSERVE'&&ev.uncertainty===0,'readout counterexample');
       counterexample={index:i,from:actual.scores,to:flipped.scores,changed_feature:4,new_value:Q/2}
    }
    need(actual.mode===target&&u.action===target&&(!t||target===a.expected),'decision');
    const high=+(ev.risk>.5),uncertain=+(ev.uncertainty>.5);
    const bit=(prior=0)=>late?'WAIT':(stale||uncertain)?'OBSERVE':(high||prior)?'WAIT':'ACT';
    if(!t)first[j]=high;
    const one=bit(t?first[j]:0),none=bit();
    const mask=(renew,trace)=>compare(x,y.map((v,k)=>k<8?(renew?v:0):(trace?v:0)),false).mode;
    const targets={memory1:one,memory0:none,reset:again.mode,no_metadata:old.mode,no_renewal:mask(false,true),no_trace:mask(true,false),no_hidden:mask(false,false)};
    const keys=['all',t?'last':'first',a.group];
    for(let key of keys){
      plus(key,'n');
      for(let [kind,v]of Object.entries(targets))if(v!==target)plus(key,kind+'_loss')
    }
    if(t&&!same(y,reset))changedState++;
    if(t&&!same(actual.outputs,again.outputs))changedHead++;
    const code=[t,x.stage,ev.dt,...now,age,remaining,cost].join('|');
    const point=index.get(code)||Array(4).fill(0);point[modes.indexOf(target)]++;index.set(code,point);
    rows.push([high,uncertain,stale,late,modes.indexOf(target)])
 }
 const ambiguous=[...index.values()].filter(h=>h.filter(Boolean).length>1);
 const maxHits=[...index.values()].reduce((s,v)=>s+Math.max(...v),0);
 return {shapes,counterexample,extensions,earlyRenew,earlyFilter,earlyHead:headError,cpuError,fpError,reset_state_different:changedState,reset_any_head_different:changedHead,counters,
    static_unique:index.size,ambiguous:ambiguous.length,static_ceiling:maxHits,rows}
}

function finStudy(map,read){
 const {r,h}=readRecords(map,read),data={},weights={},support=[];
 for(let [i,index]of [[8892,1219],[8893,1207],[8894,1229]]){
   const oid=map['P'+i],b=checked(read(oid),oid),rows=r[index].files,all=central(b);
   const known=new Map(rows.map(v=>[v.path,v]));
   need(all.length===1+known.size&&known.size===rows.length,'count');
   for(let u of all)need(u.name==='PUBLIC_FILES.json'||known.get(u.name)?.bytes===u.size,'extent');
   const pick=/^(?:PUBLIC_FILES\.json|replay_evidence\/run\/RESULT\.json|run\/(?:models\/stage-\d-(?:heads\.json|weights\.npy)|ALL_594_HIA_KERNEL_FIXTURES\.json|CPU_REFERENCES\.json|UNINTERRUPTED_REFERENCE\.json|PROTOCOL\.json|RESULT\.json)|sealed_kernel\/SEALED_KERNEL_594_ORACLE\.json)$/;
   const z=zipReplay(b,k=>pick.test(k));
   for(let[k,v]of Object.entries(z.out)){
      if(k==='PUBLIC_FILES.json'){need(v.sha===h[index],'manifest');continue}
      need(known.get(k).sha256===v.sha,'manifest sha');
      if(k.endsWith('.npy')){
        let m=parseNPY(v.bytes);
        need(m.k==='<f8'&&m.dims.join()==='11,4,'+(+k.split('-')[1]+26),'array');weights[k]=Array.from(m.arr)
      }
      else {need(!Object.hasOwn(data,k),'duplicate');data[k]=JSON.parse(utf(v.bytes))}
   }
   support.push({key:'P'+i,bytes:b.length,declared:known.size,selected:Object.keys(z.out).length})
 }
 const result=growthStudy(data,weights),g=data['run/RESULT.json'],replay=data['replay_evidence/run/RESULT.json'];
 const o=data['sealed_kernel/SEALED_KERNEL_594_ORACLE.json'];
 need(h[1207]===r[1219].original_public_manifest_sha256&&h[1227]===g.protocol_sha256,'report');
 need(r[1207].files.find(f=>f.path==='run/RESULT.json').sha256===h[1228],'original');
 need(r[1207].files.find(f=>f.path==='run/ALL_594_HIA_KERNEL_FIXTURES.json').sha256===o.fixture_sha256,'sealed');
 for(let z of [g,replay]){
   need(z.raw_events===594&&z.cellhead_integer_outputs_checked===39204&&z.maximum_integer_error===0,'report output');
   need(z.maximum_head_error_vs_cpu===result.cpuError&&z.maximum_feature_error_vs_cpu===result.fpError,'report error')
 }
 need(o.transitions===594&&o.exact_poststate_coordinates===11880&&o.passed,'kernel report');
 need(r[1230].policy_abstention&&!r[1230].production_payload_adopted&&!r[1230].raw_event_coefficient_provenance_authenticated,'limits');
 return {...result,support}
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>5000000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(finStudy(map,read))+'\n',{flag:'wx'});
