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
function tables(raw){
 need(raw.length<=8640000,'archive limit');
 const all=Object.create(null);let i=0;
 while(i+512<=raw.length&&raw[i]){
   const get=(j,n)=>String.fromCharCode(...raw.subarray(i+j,i+j+n)).split('\0')[0];
   const key=get(0,100),kind=get(156,1),length=parseInt(get(124,12),8);
   let check=0;
   for(let j=0;j<512;j++)check+=j>=148&&j<156?32:raw[i+j];
   need(parseInt(get(148,8),8)===check&&length>=0&&length<=5500000&&i+512+length<=raw.length,'header');
   need(['','0','5','x'].includes(kind),'kind');
   if(!kind||kind==='0'){
      need(!Object.hasOwn(all,key)&&/^[a-zA-Z0-9_./-]+\.(npz|json)$/.test(key)&&!key.includes('..')&&!key.startsWith('/'),'member');
      const b=raw.slice(i+512,i+512+length);
      all[key]={b,h:digest(b)}
   }
   i+=512*(1+Math.ceil(length/512))
 }
 need(i+1024<=raw.length&&raw.subarray(i).every(v=>v===0),'complete');
 return all
}function zipReplay(a,pick){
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
   if(pick(key))out[key]={bytes}
 }
 return {out,count,total}
}
function arrays(bytes,keys){
 const members=zipReplay(bytes,k=>keys.includes(k.replace(/\.npy$/,'')));
 const result=Object.create(null);
 for(let k of keys){
    const t=parseNPY(members.out[k+'.npy'].bytes);
    need(t.arr&&t.arr.every(Number.isFinite),'numeric');result[k]=t
 }
 return result
}
function take(tab,k,dims,type){
 const t=tab[k];need(t&&t.dims.join()===dims.join()&&t.k===type,'shape '+k+':'+t?.k+'/'+t?.dims);
 return t.arr
}
const Ns=1311,K=72,H=96,O=256;
const heads=['parent','rls-1','rls-4','rls-32','recent-1','recent-4','recent-32'];
const mus=[1,4,32],seeds=[137,311,557];
const idsFor=(seed)=>{let i=seeds.indexOf(seed),a=8431+9*i;
 return [a,a+5,a+6,8462+4*i,a+3,a+4,8461+4*i]
};
function extract(raw,seed,arm,r){
 const large=arm.endsWith('-32');
 const tab=large?r[10501]:r[10499],root=seed+'-'+arm,m=tab.objects[root+'.tar'];
 need(m.size===raw.length&&m.sha256===digest(raw),'archive');
 const key=seed+'/'+arm,assertion=large?r[10500].registry[key]:r[10498].stages[key];
 const out=[],files=tables(raw);need(Object.keys(files).length===18,'file count');
 for(let t=0;t<6;t++){
    const meta=files['stage'+t+'.json'],ws=files['stage'+t+'.npz'],scores=files['held'+t+'.npz'],info=assertion[t];
    const u=JSON.parse(utf(meta.b));
    need(ws.h===(large?info.weights_sha256:info.weights_hash)&&ws.h===u.archive_sha256&&meta.h===(large?info.stage_sha256:info.metadata),'weight identity');
    need(u.arm===arm&&u.owner_seed===seed&&u.stage===t&&u.anchor_count===200,'metadata');
    const s=arrays(scores.b,['scores0','original_y','edited_y']);
    const z=take(s,'scores0',[Ns,K],'<f4'),y=take(s,'original_y',[Ns],'<i8'),q=take(s,'edited_y',[Ns],'<i8');
    need(y.every((a,i)=>a>=0&&a<K&&q[i]===(a<6*(t+1)?a+1-6*Number(a%6===5):a)),'labels');
    const w=arrays(ws.b,['W0','last','inverse']);
    const readout=take(w,'W0',[H,O],'<f4'),last=take(w,'last',[H,O],'<f8');
    need(readout.every((v,i)=>v===Math.fround(last[i])),'stored rounding');
    const inv=arm.startsWith('rls')?take(w,'inverse',[H,H],'<f8'):null;
    need(inv?inv.every((v,i)=>inv[(i%H)*H+Math.floor(i/H)]===v):w.inverse.arr.length===0,'inv');
    need((large?r[10495].cold[key][t].archive_sha256:r[10507].cold_scores[key][t].scores_sha256)===scores.h,'scores identity');
    const rec=large?r[10495].cold[key][t][0]:r[10507].cold_scores[key][t].budgets[0];
    const pick=(large?r[10500]:r[10498]).picks[key][t];
    const selected=(large?pick.first_dev_gate:pick.earliest_dev_gate_budget)===0;
    need(selected===u.records[0].gate,'dev screen');
    out.push({last,inv,z,y,q,m:large?rec.metrics:rec.cold,pass:large?rec.held_gate:rec.gate,selected,delta:u.records[0].frobenius_delta,chg:u.records[0].changed,anchor:u.anchor_ids_sha256})
 }
 return out
}
function summarize(parent,previous,item,t){
 let {z,y,q,m}=item;
 const fields=['all','current','past','future','protected'],s={};
 for(let key of fields)s[key]={n:0,top1:0,agreement:0,nll:0,target_margin:0,kl_parent_edited:0,old_right:0,old_lost:0,old_gained:0,prior_right:0,prior_lost:0,prior_gained:0};
 for(let i=0;i<Ns;i++){
    const target=q[i],start=i*K,g=Math.floor(y[i]/6);
    const category=g>=6?'protected':g===t?'current':g<t?'past':'future';
    let iz=0,io=0,ip=0,other=-Infinity;
    for(let j=0;j<K;j++){
       const k=start+j;
       if(z[k]>z[start+iz])iz=j;
       if(parent[k]>parent[start+io])io=j;
       if(previous[k]>previous[start+ip])ip=j;
       if(j!==target)other=Math.max(other,z[k]);
    }
    const maxz=z[start+iz],maxo=parent[start+io];
    let sumz=0,sumo=0,diff=0;
    for(let k=start;k<start+K;k++){
       const mass=Math.exp(parent[k]-maxo);sumz+=Math.exp(z[k]-maxz);
       sumo+=mass;diff+=mass*(parent[k]-z[k])
    }
    const lz=maxz+Math.log(sumz),lo=maxo+Math.log(sumo);
    for(let key of ['all',category]){
       const x=s[key];
       x.n++;x.top1+=+(iz===target);x.agreement+=+(iz===io);x.nll+=lz-z[start+target];
       x.target_margin+=Math.fround(z[start+target]-other);x.kl_parent_edited+=diff/sumo+lz-lo;
       x.old_right+=+(io===target);x.old_lost+=+(io===target&&iz!==target);x.old_gained+=+(io!==target&&iz===target);
       x.prior_right+=+(ip===target);x.prior_lost+=+(ip===target&&iz!==target);x.prior_gained+=+(ip!==target&&iz===target)
    }
 }
 let error=0,nchecks=0;
 for(let k of fields)if(s[k].n){
    const x=s[k];need(x.n===m[k].n,'population');
    for(let f of ['nll','top1','target_margin','kl_parent_edited','agreement']){
       x[f]/=x.n;const e=Math.abs(x[f]-m[k][f]);error=Math.max(error,e);need(e<2e-10,'saved '+f+' '+e);nchecks++;
    }
 }else{need(!m[k],'extra');delete s[k]}
 return {s,error,nchecks}
}
function gate(x,p){
 return p.current.nll-x.current.nll>=.10&&(!x.past||p.past.nll-x.past.nll>=.05)&&x.protected.nll-p.protected.nll<=.10&&p.protected.top1-x.protected.top1<=.02
}
const eye=Float64Array.from({length:H*H},(_,i)=>Number(i%(H+1)===0));
function chol(A){
 const L=new Float64Array(H*H);
 for(let i=0;i<H;i++)for(let j=0;j<=i;j++){
   let s=A[i*H+j];for(let k=0;k<j;k++)s-=L[i*H+k]*L[j*H+k];
   if(i===j){need(s>0,'positive '+s);L[i*H+i]=Math.sqrt(s)}
   else L[i*H+j]=s/L[j*H+j]
 }
 return L
}
function solve(A,B){
 const L=chol(A),n=B.length/H,v=B.slice();need(Number.isInteger(n),'solve dims');
 for(let i=0;i<H;i++){
    const offset=i*n;
    for(let j=0;j<i;j++){
       const x=L[i*H+j],s=j*n;for(let k=0;k<n;k++)v[offset+k]-=x*v[s+k]
    }
    const h=L[i*H+i];for(let k=0;k<n;k++)v[offset+k]/=h
 }
 for(let i=H-1;i>=0;i--){
    const offset=i*n;
    for(let j=i+1;j<H;j++){
       const x=L[j*H+i],s=j*n;for(let k=0;k<n;k++)v[offset+k]-=x*v[s+k]
    }
    const h=L[i*H+i];for(let k=0;k<n;k++)v[offset+k]/=h
 }
 return v
}
function multiply(A,B){
 const n=B.length/H,C=new Float64Array(H*n);
 for(let i=0;i<H;i++)for(let j=0;j<H;j++){
    const x=A[i*H+j],p=j*n,q=i*n;for(let k=0;k<n;k++)C[q+k]+=x*B[p+k]
 }
 return C
}
const combine=(a,b,u)=>a.map((x,i)=>x+b[i]*u);
const sub=(a,b)=>combine(a,b,-1);
const maxerr=(x,y)=>{let e=0;for(let i=0;i<x.length;i++)e=Math.max(e,Math.abs(x[i]-y[i]));return e};
function algebra(cache){
 const base=cache.parent[0].last;
 const m0=solve(cache['rls-1'][0].inv,eye),m4=solve(cache['rls-4'][0].inv,eye),anchors=sub(m4,m0).map(x=>x/15);
 chol(combine(anchors,eye,1e-8));
 let G=new Float64Array(H*H),B=new Float64Array(O*H);
 let tests={};
 for(let mu of mus)tests[mu]={current:0,full:0,saved_inverse:0,terms:0};
 for(let t=0;t<6;t++){
   const a=cache['rls-1'][t];
   const M=t===0?m0:solve(a.inv,eye),g=sub(sub(M,eye),anchors),b=multiply(M,sub(a.last,base));
   const dg=sub(g,G),db=sub(b,B);
   chol(combine(dg,eye,1e-7));
   for(let mu of mus){
      const win=cache['rls-'+mu][t],recent=cache['recent-'+mu][t],sum=combine(eye,anchors,mu*mu);
      const full=combine(sum,g,1),one=combine(sum,dg,1);
      const predicted=multiply(win.inv,b),now=solve(one,db),err=tests[mu];
      err.current=Math.max(err.current,maxerr(now,sub(recent.last,base)));
      err.full=Math.max(err.full,maxerr(predicted,sub(win.last,base)));
      err.saved_inverse=Math.max(err.saved_inverse,maxerr(eye,multiply(full,win.inv)));
      err.terms+=1
   }
   G=g;B=b
 }
 return tests
}
function record(seed,map,read,r) {
 let cache={};
 for(let [k,id]of idsFor(seed).entries()){
   const b=map['P'+id];cache[heads[k]]=extract(checked(read(b),b),seed,heads[k],r)
 }
 const p=cache.parent[0];
 let error=0,checks=0,maxNormGap=0;
 const out={};
 for(let arm of heads){
   out[arm]=[];
   for(let t=0;t<6;t++){
      const a=cache[arm][t];
      need(a.anchor===p.anchor&&a.y.every((v,i)=>v===p.y[i]),'same labels/anchor');
      if(arm==='parent')need(!maxerr(a.last,p.last)&&!maxerr(a.z,p.z),'fixed parent');
      let norm=0,changes=0;
      for(let i=0;i<a.last.length;i++){
         const delta=Math.fround(a.last[i])-p.last[i];norm+=delta*delta;changes+=+(delta!==0)
      }
      const gap=Math.abs(Math.sqrt(norm)-a.delta);maxNormGap=Math.max(maxNormGap,gap);
      need(gap<=1e-9&&changes===a.chg,'stored norm');
      const previous=t?cache[arm][t-1]:p;
      const {s,error:e,nchecks:n}=summarize(p.z,previous.z,a,t);error=Math.max(e,error);checks+=n;
      const pass=gate(s,arm==='parent'?s:out.parent[t].s);
      need(pass===a.pass,'held gate');
      if(!arm.endsWith('-32'))need((a.selected&&pass)===r[10507].quality_gates[arm][t].by_seed[seed].qualified,'joint gate');
      out[arm].push({s,selected:a.selected,pass})
   }
 }
 const tests=algebra(cache);
 for(let x of Object.values(tests))need(x.current<1e-9&&x.full<1e-9&&x.saved_inverse<1e-8,'state agreement');
 const A=sub(solve(cache['rls-4'][0].inv,eye),solve(cache['rls-1'][0].inv,eye)).map(x=>x/15);
 return {out,error,checks,maxNormGap,tests,rank:rankCheck(A)}
}
function rankCheck(A){
 const tests=[];
 for(let power of [24,38]){
   const scale=2**power,shift=power===24?0:560;
   const m=[];
   for(let i=0;i<H;i++){
      let r=[];
      for(let j=0;j<=i;j++){
         const q=Math.round((A[i*H+j]+A[j*H+i])*(scale/2));
         need(Number.isSafeInteger(q),'round');
         r.push(BigInt(q)-(i===j?BigInt(shift):0n))
      }
      m.push(r)
   }
   let prev=1n,pivots=0;
   for(let k=0;k<H;k++){
      const pivot=m[k][k];if(pivot<=0n)break;
      pivots++;
      for(let i=k+1;i<H;i++)for(let j=k+1;j<=i;j++){
         const num=pivot*m[i][j]-m[i][k]*m[j][k];
         const q=num/prev;need(q*prev===num,'integer minor');
         m[i][j]=q
      }
      prev=pivot
   }
   tests.push({power,shift,positive_leading_minors:pivots});
   need(power===24||pivots===H,'PD');
 }
 return tests
}
function finStudy(map,read){
 const {r,h}=readRecords(map,read);
 need(Object.keys(map).length===28&&new Set(Object.values(map)).size===28,'objects');
 need(r[10499].terminal_sha256===h[10507]&&r[10501].terminal_sha256===h[10495],'terminals');
 need(r[10498].prepared_sha256===h[10502]&&h[10502]===r[10499].objects['prepared.json'].sha256,'fixed setup');
 need(h[10498]===r[10507].seal_sha256&&h[10498]===r[10499].objects['development_seal.json'].sha256,'first seal');
 need(h[10500]===r[10495].selection_sha256&&h[10500]===r[10501].objects['development_seal.json'].sha256,'matched seal');
 need(r[10498].source_sha256===r[10499].objects['study_edit.py'].sha256&&r[10498].core_sha256===r[10499].objects['rls_core.py'].sha256&&r[10500].source_sha256===r[10501].objects['matched_mu.py'].sha256,'source fingerprints');
 const all=seeds.map(seed=>record(seed,map,read,r));
 const sum=xs=>xs.reduce((s,x)=>s+x,0);
 const total=fn=>sum(all.map(z=>fn(z.out))),mean=fn=>total(fn)/3;
 const exact={};
 for(let arm of heads){
    let rows=[];
    for(let t=0;t<6;t++){
       const xs=all.map(q=>q.out[arm][t]),g=s=>xs.map(x=>x.s[s]);
       const agg=(s,k)=>sum(g(s).map(a=>a[k]));
       const q={dev:xs.filter(x=>x.selected).length,held:xs.filter(x=>x.pass).length,qualified:xs.filter(x=>x.pass&&x.selected).length};
       if(arm.endsWith('-32'))need(q.qualified===r[10495].profiles[arm][t].passing_seeds,'recheck matched');
       for(let s of ['all','current','past','protected']){
          if(!g(s)[0])continue;
          const row={n:agg(s,'n'),top1:agg(s,'top1')/3,nll:agg(s,'nll')/3,agreement:agg(s,'agreement')/3};
          if(s==='protected'||s==='past'){
             for(let k of ['old_right','old_lost','old_gained','prior_right','prior_lost','prior_gained'])row[k]=agg(s,k)
          }
          q[s]=row
       }
       rows.push(q)
    }
    exact[arm]=rows
 }
 const controls={};
 for(let arm of ['ce-32','quad-32']){
    controls[arm]=Array.from({length:6},(_,t)=>{
       const summary={qualified:r[10495].profiles[arm][t].passing_seeds};
       for(let s of ['all','current','past','protected'])if(t||s!=='past'){
         const rows=seeds.map(seed=>r[10495].cold[seed+'/'+arm][t][128].metrics[s]);
         summary[s]={top1:avg(rows.map(x=>x.top1)),nll:avg(rows.map(x=>x.nll))}
       }
       return summary
    })
 }
 const paired={};
 for(let mu of mus){
    const rows=[];
    for(let {out}of all)for(let t=1;t<6;t++){
       const a=out['rls-'+mu][t].s,b=out['recent-'+mu][t].s;
       rows.push(Object.fromEntries(['current','past','protected','all'].map(g=>[g,a[g].nll-b[g].nll])))
    }
    paired[mu]=Object.fromEntries(['current','past','protected','all'].map(g=>[g,{lower:rows.filter(x=>x[g]<0).length,total:rows.length,mean:avg(rows.map(x=>x[g]))}]))
 }
 const tests=all.map(({out,...q})=>q);
 return {recursive_minus_recent_NLL:paired,samples:Ns,stages:6,seeds,arms:heads,cached_states:seeds.length*heads.length*6,
   rechecked_scalar_metrics:sum(tests.map(x=>x.checks)),checks_by_seed:tests,
   reconstructed_from_archived_scores:exact,reported_gradient_control_full_budget_only:controls}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>4250000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(finStudy(map,read))+'\n',{flag:'wx'});
