import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const central=a=>{let dv=new DataView(a.buffer,a.byteOffset,a.byteLength),u=i=>dv.getUint16(i,true),U=i=>dv.getUint32(i,true),j=a.length-22;
if(U(j)!==0x06054b50||u(j+20)!==0||u(j+4)+u(j+6)!==0||u(j+8)!=u(j+10)||u(j+8)>1000)throw Error("eocd");let t=U(j+16),total=0,list=[];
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
 let raw=String.fromCharCode(...v.slice(10,10+len)),h=/^\{'descr': '(<f4|<f8|<i8|<i4|<u2|\|i1|<i2|<u4|<U\d+|\|S\d+|\|b1|\|u1)', 'fortran_order': (False|True), 'shape': \(([\d ,]*)\), \}\s*$/.exec(raw);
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
function quant(t){
 const Q=2**24,N=33;
 const norm=(a,den=1)=>{
   const q=a.map(x=>Math.floor(x/den)),ord=Array.from(q.keys()).sort((i,j)=>a[j]%den-a[i]%den||i-j);
   const left=Q-q.reduce((x,y)=>x+y,0);if(left<0||left>q.length)throw Error('mass');
   for(let j=0;j<left;j++)q[ord[j]]++;
   return q
 };
 const A=Array.from({length:N},(_,j)=>norm(Array.from({length:36},(_,i)=>t.A.arr[i*N+j]*Q)));
 const col=(k,z)=>Array.from({length:N},(_,j)=>Array.from({length:z},(_,i)=>Math.round(t[k].arr[i*N+j]*Q)));
 const B=col('B',7),T=col('targets',18),mix=(p,a)=>a[0].map((x,i)=>p.reduce((s,z,j)=>s+z*a[j][i],0));
 const round=x=>Math.floor((x+Q/2)/Q);
 const w=(k,bias)=>norm(Array.from(t[k].arr.slice(11*N,12*N),x=>Q*((1-bias)*x+bias/N)));

 const u=w('p_plus',1/512),v=w('p_minus',1/512);
 for(const p of [u,v]){
    p[0]+=110;p[22]-=110;
    need(p.every(x=>Number.isInteger(x)&&x*1650>=Q)&&p.reduce((a,x)=>a+x,0)===Q,'belief')
 }
 for(const col of A)need(col.reduce((a,x)=>a+x,0)===Q&&col.every(x=>x>=0&&x<=Q),'read law');
 for(const col of B.concat(T))need(col.every(x=>Number.isInteger(x)&&x>=0&&x<=Q),'bounded coefficient');
 const read=p=>[...norm(mix(p,A),Q),...mix(p,B).map(round)];
 const observation=read(u),target=p=>mix(p,T).map(round),a=target(u),b=target(v);
 need(JSON.stringify(observation)===JSON.stringify(read(v))&&observation.length===43,'same messages');
 let gap=a.map((x,i)=>Math.abs(x-b[i])),minimaxTicks=Math.ceil(Math.max(...gap)/2);
 need(a[11]*5>3*Q&&b[11]*5<3*Q&&gap[11]===138315,'opposite sides');
 const threshold=Q/8,branch=p=>p[2]>=threshold?1:0;
 need(branch(u)===1&&branch(v)===0,'distinguishable');
 return {Q,columns_A:A,columns_B:B,columns_T:T,u,v,observation,targets_u:a,targets_v:b,gap,minimaxTicks,
    threshold,index:2,side_bit_head:[b,a]}
}

function events(t,r){
 const clip=x=>Math.max(1e-7,Math.min(1-1e-7,x));
 const arms=['literal_query','literal_flat','tangent_query','tangent_flat','fixed_query','fixed_flat','boundary_only','smooth_hazard'];
 const out={};let maxError=0;
 for(let [j,d]of ['A','B','C'].entries()){
    let p=t[2272+j],site=r[9076].cells[d],n=p.trial_count.arr[0],y=p.y_count.arr;
    need(p.anchors.arr.length===site.anchors&&site.repeats===n&&p.horizons.arr.join(',')==='1,2,4,6,8','events');
    let rows={};
    for(let k of arms){
       let a=p[k].arr,l=[0,0,0,0,0],b=[0,0,0,0,0];
       need(a.length===16950&&y.length===a.length,'dimensions');
       for(let i=0;i<a.length;i++){
          const x=clip(a[i]),z=y[i]/n;
          need(x>0&&x<1&&z>=0&&z<=1,'probability');
          l[i%5]+=-(z*Math.log(x)+(1-z)*Math.log1p(-x))/3390;
          b[i%5]+=(z*(1-x)**2+(1-z)*x*x)/3390
       }
       const want=site.score[k],newLoss=(l[1]+l[3])/2,newBrier=(b[1]+b[3])/2;
       maxError=Math.max(maxError,Math.abs(newLoss-want.new_log_loss),Math.abs(newBrier-want.new_brier));
       for(let z=0;z<5;z++)maxError=Math.max(maxError,Math.abs(l[z]-want.log_loss_by_horizon[z]),Math.abs(b[z]-want.brier_by_horizon[z]));
       rows[k]={newLoss,newBrier,all5:avg(l)}
    }
    const a=p.literal_query.arr,b=p.smooth_hazard.arr;
    let count=0,derivative=0,gain16=0,gainHalf=0;
    for(let i=0;i<a.length;i++)if(i%5===1||i%5===3){
       const z=y[i]/n,x=clip(a[i]),u=clip(b[i]),pos=x/u-1,neg=(1-x)/(1-u)-1;
       derivative-=z*pos+(1-z)*neg;gain16+=z*Math.log1p(pos/16)+(1-z)*Math.log1p(neg/16);
       gainHalf+=z*Math.log1p(pos/2)+(1-z)*Math.log1p(neg/2);count++
    }
    out[d]={repeats:n,rows,blend:{derivative:derivative/count,gain16:gain16/count,gainHalf:gainHalf/count}}
 }
 need(maxError<1e-9,'event scores '+maxError);
 return {out,maxError}
}
function contrasts(t,r,h){
 const z=r[9341],out={};let maxError=0,reference;
 for(let [i,kind]of ['hcsn','lif','smooth'].entries()){
   let v={};for(let [j,seed]of [17011,24203,39827].entries()){
      let key=kind+'-'+seed,k=2335+3*i+j,a=t[k],n=a.counts.arr.reduce((s,b)=>s+b,0);
      need(h[k]===z.cells[key].raw_sha256&&z.tokens===n&&z.scoring_train_images===a.original.arr.length,'router file');
      if(!reference)reference=a.ids.data;
      need(reference.every((v,j)=>a.ids.data[j]===v),'order');
      for(let tag of Object.keys(z.arms[kind])){
          let b=a[tag].arr,c=a.original.arr,d=b.reduce((s,x,j)=>s+(x-c[j]),0)/n;
          (v[tag]??=[]).push(d)
      }
   }
   for(let [tag,a]of Object.entries(v))maxError=Math.max(maxError,Math.abs(avg(a)-z.arms[kind][tag].nll_increment));
   out[kind]=v
 }
 need(maxError<1e-10,'router summary');return {out,maxError}
}
function checkFD(a,r){
 const steps=a.fd_steps.arr,loss=a.fd_losses.arr,grad=a.gradient_full_stopfeedback_stopinitial.arr;
 let stored=0;
 const compared=Array.from(steps,(d,i)=>{
    let worst=[0,0,0];
    for(let j=0;j<18;j++){
       let z=i*18+j,x=(loss[z*2]-loss[z*2+1])/(2*d);
       stored=Math.max(stored,Math.abs(x-a.fd_gradients.arr[z]));
       for(let k=0;k<3;k++)worst[k]=Math.max(worst[k],Math.abs(x-grad[k*18+j]))
    }
    need(Math.abs(worst[0]-r.fd_max_abs_by_step[i])<1e-10,'FD');return {step:d,worst}
 });
 return {stored,compared}
}
function finStudy(map,read){
 const {r,h}=readRecords(map,read),t={},inventory={};let bytes=0,words=0,members=0;
 for(let [key,oid]of Object.entries(map)){
   if(key[0]!=='P')continue;
   let raw=checked(read(oid),oid),k=key.slice(1),z=unpack(raw);
   h[k]=digest(raw);t[k]=z.tensors;bytes+=raw.length;words+=z.words;
   let n=Object.keys(z.tensors).length;members+=n;
   inventory[key]=[raw.length,n,z.words]
 }
 need(h[2345]===r[9423].arrays_sha256&&h[2346]===r[9435].arrays_sha256&&h[2347]===r[9441].kernels_sha256,'sources');
 need(r[9435].certificate_file.sha256===h[9432]&&r[9437].checked_targets.length===18,'target records');
 let a=t[2346];need(a.A.dims.join(',')==='36,33'&&a.B.dims.join(',')==='7,33'&&a.targets.dims.join(',')==='18,33','observations');
 let extrema=0,rows=0;
 for(let [k,v]of Object.entries(r[9078].rows))for(let sign of ['1','-1']){
    const z=t[2275][k+'_sign'+sign].arr;
    extrema=Math.max(extrema,Math.abs(Math.max(...z)-v[sign].max),Math.abs(Math.min(...z)-v[sign].min));rows++
 }
 return {totals:{bytes,members,words,inventory},events:events(t,r),router:contrasts(t,r,h),gradients:checkFD(t[2345],r[9423]),oscillations:{rows,extrema},
     fit53:{source_check:r[9437].all_checks_pass,protocol_scope:r[9435].targets[11].name,quantized:quant(a)}}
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
