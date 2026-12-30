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
function assemble(map,read,start,count){
 let n=0,parts=[];for(let i=0;i<count;i++){let oid=map['P'+(start+i)],b=checked(read(oid),oid);n+=b.length;parts.push(b)}
 need(n<14000000,'group');
 let raw=new Uint8Array(n);n=0;
 for(let b of parts){raw.set(b,n);n+=b.length}
 return raw
}
const groups=[[2348,1],[2353,1],[7659,5],[7664,2],[7666,15],[7693,5],[7702,5]];
function quantized(rows,base) {
  const ordered=rows.map(a=>a.loss).sort((x,y)=>x-y);
  const gaps=ordered.slice(1).map((x,j)=>x-ordered[j]);
  const smallest=Math.min(...gaps);
  need(smallest>0,'tie in reference');
  let limit=0;while(2**(-limit)>smallest)limit++;
  need(limit<=49,'quantization budget');
  const table=[];
  for(let b=0;b<=Math.max(limit,32);b++){
    const a=ordered.map(x=>Math.floor(x*2**b+.5));
    let ties=0;for(let i=0;i<a.length;i++)for(let j=0;j<i;j++)ties+=a[i]===a[j];
    table.push(ties)
  }
  const scaled=ordered.map(x=>Math.floor((base-x)*2**38+.5));
  const residual=[Math.min(...scaled),Math.max(...scaled)],duplicates=scaled.length-new Set(scaled).size;
  const first=table.findIndex(x=>!x),stable=table.findLastIndex(x=>x>0)+1;
  return {smallest,limit,first,stable,residual,duplicates,ties:[20,24,28,30,32].map(i=>Math.floor(table[i]))}
}function directional(a,base){
 const v=a.gradient_full_omitvelocity_omitlevel,loss=a.fd_losses;
 const sets=[];
 for(let i=0;i<3;i++){
    let raw=[],positive=0,ambiguous=0;
    for(let j=0;j<40;j++){
       let left=loss[80*i+2*j],right=loss[80*i+2*j+1];
       let up=left<right;
       positive+=up;ambiguous+=left===right;
       raw.push({j,h:a.fd_steps[i],sign:up?1:-1,loss:Math.min(left,right),score:[0,1,2].map(k=>Math.abs(v[40*k+j])*a.fd_steps[i])})
    }
    sets.push(raw)
 }
 const study=rows=>{
    let count=[0,0,0],bad=[null,null,null],pairings=0;
    for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++){
       const [u,w]=rows[i].loss<rows[j].loss?[rows[i],rows[j]]:[rows[j],rows[i]];
       if(w.loss===u.loss)continue;
       pairings++;
       for(let k=0;k<3;k++)if(u.score[k]<w.score[k]){
          count[k]++;
          if(k===0||!(u.score[0]>w.score[0]))continue;
          let gap=w.loss-u.loss;
          if(!bad[k]||gap>bad[k].gap)bad[k]={gap,u,w}
       }
    }
    return {pairings,count,bad,quantized:quantized(rows,base)}
 };
 return {single:sets.map(study),pooled:study(sets.flat())}
}function records(T) {return Object.fromEntries(Object.entries(T).map(([k,v])=>[k,v.arr]))}
function facts(x,T,r){
 const a=records(T),m=(b)=>b.reduce((p,v)=>Math.max(p,Math.abs(v)),0);
 if(x===7664){
    const v=a.gradient_full_omitvelocity_omitlevel,q=a.fd_gradients,loss=a.fd_losses;
    const rows=[];
    for(let [i,h]of a.fd_steps.entries()){
       let g=Array.from({length:40},(_,j)=>(loss[80*i+2*j]-loss[80*i+2*j+1])/(2*h));
       let check=m(g.map((x,j)=>x-q[40*i+j]));
       let controls=[0,1,2].map(c=>{
          const S=g.map((x,j)=>x-v[40*c+j]),L=S.reduce((s,v)=>s+v*v,0),G=g.reduce((s,v)=>s+v*v,0);
          const inverted=g.filter((x,j)=>x*v[40*c+j]<0).length;
          const missing=g.filter((x,j)=>Math.abs(x)>1e-10&&v[40*c+j]===0).length;
          return {max:m(S),relative:Math.sqrt(L/G),inverted,missing}
       });
       rows.push({h,check,controls})
    }
    const grids=[];
    for(let g=0;g<3;g++){
       let b=a['grid'+g+'_scaled_log_boundary'],v=a['grid'+g+'_scaled_log_boundary_velocity'];
       let n=v.length/2,s=r[9473].horizon/n;
       grids.push({n,s,err:m(v.map((x,j)=>x-(b[j+2]-b[j])/s)),size:m(v)})
    }
    const A=a.primary_active_history,B=a.primary_age_history;
    let defect=0,small=1;
    for(let i=0;i<602;i++){
      let mass=0;for(let z of [...A.slice(i*104,i*104+104),...B.slice(i*5,i*5+5)]){mass+=z;small=Math.min(small,z)}
      defect=Math.max(defect,Math.abs(mass-1))
    }
    return {rows,grids,small,defect,rank:directional(a,r[9473].primary_loss)}
 }
 if(x===7666){
   const rows=[];
   for(let i=0;i<12;i++){
     const p='row_'+String(i).padStart(2,'0')+'_',nodes=a[p+'xi'].length,s=m(a[p+'solver_rms']),c=m(a[p+'scaled_lobatto_component_rms']),q=m(a[p+'physical_lobatto_component_rms']);
     let rm=[0,0];
     for(let j=0;j<nodes-1;j++){
       for(let [idx,k]of ['scaled','physical'].entries()){
          let d=a[p+k+'_lobatto_component_rms'],ss=0;
          for(let l=0;l<12;l++)ss+=d[l*(nodes-1)+j]**2;
          rm[idx]=Math.max(rm[idx],Math.sqrt(ss))
       }
     }
     rows.push({nodes,s,c,q,rm,source:[r[9517][i].scaled_residual,r[9517][i].physical_residual]})
   }
   need(rows.every(v=>v.rm.every((x,i)=>Math.abs(x-v.source[i])<1e-15)),'residual');
   const original=rows.filter(z=>z.rm[1]<=1e-8).length;
   need(original===r[9511].physical_residual_old_1e_8_pass_count,'old threshold');
   return {rows,scaled:rows.filter(z=>z.rm[0]<=1e-8).length,physical:original}
 }
 if(x===7659) {
    const labels=r[9450].primary_predictions.map(v=>v.model);
    need(labels.join()==='truth,rate_matched_control,learned_65161,learned_65167,learned_65171','order');
    for(let i=0;i<3;i++)for(let j=0;j<3;j++)need(a.weights[6+3*i+j]===r[9441].fits[i].weights[j],'reuse');
    let stats={},w=0;
    for(let key of ['primary','reference']){
       const z=a[key+'_joint'],p=a[key+'_price'],times=[];
       let mass=0,small=1;
       for(let i=0;i<4;i++){
          const d=[],h=[];
          for(let k=0;k<5;k++){
             const b=26*(5*i+k),m=z.slice(b,b+26);
             mass=Math.max(mass,Math.abs(m.reduce((x,y)=>x+y,0)-1));
             small=Math.min(small,...m);
             d.push(m.reduce((s,v,j)=>s+Math.abs(v-z[26*5*i+j]),0)/2);
             h.push(Math.hypot(p[10*i+2*k]-p[10*i],p[10*i+2*k+1]-p[10*i+1]));
          }
          if(i>0)for(let k=2;k<5;k++)w+=d[k]<d[1]&&h[k]<h[1];
          times.push({t:a.times[i],joint_tv:d,quote_l2:h})
       }
       stats[key]={mass,small,times}
    }
    let drift=0;
    for(let k=0;k<20;k++){
       let e=0;
       for(let j=26*k;j<26*k+26;j++)e+=Math.abs(a.primary_joint[j]-a.reference_joint[j]);
       drift=Math.max(drift,e/2)
    }
    return {stats,w,drift}
 }
 if(x===2348||x===2353){
   let n=0,h=0,shared=[];
   if(x===2348){
      for(let [k,v]of Object.entries(a)){
        need(v.every(t=>Number.isSafeInteger(t)&&t>=1&&t<=80),'bins');
        if(k.startsWith('train'))n+=v.length;else h+=v.length
      }
   }else{
      for(let [k,v]of Object.entries(a)){
         if(k.endsWith('_times')){
            need(v.every(x=>x>=r[9597].protocol.refractory),'refractory');
            if(k.includes('_train_'))n+=v.length;else h+=v.length
         }
         if(k.endsWith('_events'))need(v.every(x=>x===0||x===1),'events');
         if(k.startsWith('n2048_')&&k.includes('held')){
            let b=a[k.replace('2048','8192')];shared.push(b.length===v.length&&v.every((x,j)=>x===b[j]))
         }
      }
   }
   return {n,h,shared}
 }
 return {}
}const base64draw=raw=>{let n=raw.length*3/4-(raw.endsWith("==")?2:raw.endsWith("=")?1:0),out=new Uint8Array(n),w=0,v=0,k=0,abc="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";for(let j=0;j<raw.length;j++){if(raw[j]==="=")break;let f=abc.indexOf(raw[j]);if(f<0)throw Error('invalid');w=(w<<6)|f;v+=6;if(v>=8){v-=8;out[k++]=(w>>v)&255}}if(k!==n)throw Error('len');return out};
const sources={"fullphase_experiment.py":"2c220012156f2b89524184c94fe251933aea3a57","fullphase_operators.py":"e9273b75218b4c1d66affee32d20f48c9f208901"};
function checkProtocol(r,read){
 for(let [name,oid]of Object.entries(sources)){
   const file=r[9551].files.find(v=>v.file===name);
   const data=checked(read(oid),oid);
   need(file.bytes===data.length&&file.sha256===digest(data),'source');
   if(name==='fullphase_experiment.py')need(utf(data).includes('loss.backward()'),'method')
 }
}
const readSnapshot=(state,count)=>{
 const values=[],ids=[];
 let numbers=0;
 for(let k of Object.keys(state).sort()){
    const row=state[k];
    need(row.dtype==='float32_le'&&row.data_base64.length<=20000,'bounded state');
    const raw=base64draw(row.data_base64);
    need(digest(raw)===row.sha256&&raw.length===4*row.shape.reduce((x,y)=>x*y,1),'snapshot');
    const m=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
    for(let i=0;i<raw.length;i+=4)values.push(m.getFloat32(i,true));
    ids.push(row.sha256);numbers+=raw.length/4
 }
 need(numbers===count&&values.every(Number.isFinite),'count');
 return {values,ids}
};
function argmax(a){
 need(a.length%10===0,'classification');let labels=[];
 for(let i=0;i<a.length;i+=10){let k=0;for(let j=1;j<10;j++)if(a[i+j]>a[i+k])k=j;labels.push(k)}
 return labels
}
function compareLogits(a,b){
 const x=argmax(a),y=argmax(b);
 let nonoverlap=0,delta=0,disagree=0;
 for(let i=0;i<x.length;i++){
   let diff=0,margin=Infinity;
   for(let j=10*i;j<10*i+10;j++){
      diff=Math.max(diff,Math.abs(a[j]-b[j]));
      if(j%10!==x[i])margin=Math.min(margin,a[10*i+x[i]]-a[j])
   }
   delta=Math.max(delta,diff);disagree+=x[i]!==y[i];
   if(margin>2*diff){need(x[i]===y[i],'margin');nonoverlap++}
 }
 return {n:x.length,disagree,delta,certified:nonoverlap}
}
function phaseHistory(start,seed,arr,map,read,r){
 const ref=r[9549].seeds.find(v=>v.seed===seed),json=assemble(map,read,start+5,4);
 need(digest(json)===ref.input_hashes['result.json'],'state record');
 const {rows,protocol}=JSON.parse(utf(json)),models={},accuracy={},agreement={},stability={};
 need(rows.length===8&&protocol.bp_training,'training');
 let floats=0;
 for(let row of rows){
   const k=row.arm,states={};
   need(row.checkpoints.length===6&&row.seed===seed&&row.parameter_count===(k==='tanh_full_bias'?2230:2194),'arch');
   for(let c of row.checkpoints){
      need([0,16,32,64,96,128].includes(c.update),'step');
      states[c.update]=readSnapshot(c.parameter_state,row.parameter_count);
      floats+=row.parameter_count
   }
   models[k]=states;
   const saved=row.checkpoints[row.checkpoints.length-1];
   const score=ref.final_scores.find(v=>v.arm===k&&v.split==='test');
   need(score.correct===saved.official_test.correct&&score.n===3498,'receipt');
   accuracy[k]=score.correct;
   const p=seed+'_'+k+'_',last=arr[p+'128_validation_pred'];
   const pred=argmax(arr[p+'final_validation_logits']);
   need(pred.length===750&&pred.every((x,i)=>x===last[i]),'validation');
   if(k.endsWith('RK4')){
      stability[k]={};
      for(let phase of ['validation','test'])stability[k][phase]=compareLogits(arr[p+'final_'+phase+'_logits'],arr[p+'final_half_step_'+phase+'_logits'])
   }
 }
 const pairs={};
 for(let [k,j]of [['plain_exact','plain_RK4'],['plain_exact','price_conjugate_exact'],['plain_exact','plain_exact_short'],['plain_exact','plain_exact_even']]){
    let p={},stages=[];
    for(let step of [0,16,32,64,96,128]){
       let a=models[k][step].values,b=models[j][step].values,u=0,w=0,count=0;
       for(let i=0;i<a.length;i++){u+=(a[i]-b[i])**2;w+=a[i]**2;count+=a[i]!==b[i]}
       let z=arr[seed+'_'+k+'_'+step+'_validation_pred'],v=arr[seed+'_'+j+'_'+step+'_validation_pred'];
       stages.push({step,relative:Math.sqrt(u/w),count,different:z.filter((x,i)=>x!==v[i]).length})
    }
    const test=compareLogits(arr[seed+'_'+k+'_final_test_logits'],arr[seed+'_'+j+'_final_test_logits']);
    need(Math.abs(accuracy[k]-accuracy[j])<=test.disagree,'compatible accuracy');
    pairs[j]={stages,test}
 }
 return {seed,bytes:json.length,floats,reported_correct:accuracy,pairs,stability}
}function finStudy(map,read){
 const {r}=readRecords(map,read);
 checkProtocol(r,read);
 for(let [i,part]of r[9510].parts.entries()){
    const oid=map['P'+(7666+i)],chunk=checked(read(oid),oid);
    need(oid===part.git_blob_sha&&chunk.length===part.bytes&&digest(chunk)===part.sha256,'flux transport')
 }
 let result={},total=0,values=0;
 const verified={2348:r[9441].observations_sha256,2353:r[9597].observations_sha256,7659:r[9450].arrays_sha256,
   7664:r[9473].arrays_sha256,7666:r[9510].source_sha256,7693:r[9549].seeds.find(v=>v.seed===65003).input_hashes['predictions.npz'],7702:r[9549].seeds.find(v=>v.seed===65017).input_hashes['predictions.npz']};
 need(verified[2348]===r[9438].find(v=>v.path==='observations.npz').sha256&&verified[7659]===r[9443].find(v=>v.path==='refinement_arrays.npz').sha256&&verified[7666]===r[9515].large_original.sha256,'links');
 for(const [x,n]of groups){
    let bytes=assemble(map,read,x,n);
    need(digest(bytes)===verified[x],'container');
    total+=bytes.length;
    let u=unpack(bytes);values+=u.words;
    let stats=x>=7693?phaseHistory(x,x===7693?65003:65017,records(u.tensors),map,read,r):facts(x,u.tensors,r);
    if(x>=7693)total+=stats.bytes;
    result[x]={tensors:Object.keys(u.tensors).length,values:u.words,stats}
 }
 return {sources,total,values,result}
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
