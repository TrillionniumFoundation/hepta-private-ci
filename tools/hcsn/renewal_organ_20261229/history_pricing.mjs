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

function cohort(b){
 const npz=zipReplay(b,k=>k==='data/test.npz').out['data/test.npz'];
 const slot=zipReplay(npz.bytes,k=>['scores.npy','read_scores.npy','dt.npy','target.npy','group.npy'].includes(k)).out;
 function get(k,shape,type){let t=parseNPY(slot[k+'.npy'].bytes);need(t.k===type&&t.dims.join()===shape,'shape');return t}
 const y=get('target','48','<i8').arr,dt=get('dt','48,6','<f8').arr;
 const votes=['scores','read_scores'].map(k=>get(k,'48,6,2','<f8').arr);
 need(dt.every(v=>v===.48)&&y.every(v=>v===0||v===1),'truth/clock');
 const bytes=get('group','48','<U16').data;
 const lookup=new Map();
 const groups=Array.from({length:48},(_,i)=>{
   const key=digest(bytes.subarray(i*64,i*64+64));
   if(!lookup.has(key))lookup.set(key,lookup.size);
   return lookup.get(key)
 });
 need(lookup.size===6&&groups.every(k=>groups.filter(v=>v===k).length===8),'anonymized balance');
 function point(i,t,a){
    need(Number.isInteger(t)&&t>=0&&t<6&&(a===0||a===1),'action');
    const j=(6*i+t)*2,d=Math.exp(-.2*.48*t),s=votes[a];
    const hit=+(Number(s[j+1]>s[j])===y[i]);
    return {a,t,hit,r:d*hit,c:.3*d*a+2*(1-d)}
 }
 function replay(obs){
    let u=0,r=0,c=0,n=0,reads=0,wait=0,group=Array.from({length:6},()=>[0,0]);
    const path=[];
    for(let i=0;i<48;i++){
      const q=point(i,obs.exit_prefix[i],obs.terminal_action[i]);
      need(obs.hits[i]===q.hit&&Math.abs(obs.episode_utility[i]-(q.r-q.c))<1e-12,'row');
      path.push(q);u+=q.r-q.c;r+=q.r;c+=q.c;n+=q.hit;reads+=q.a;wait+=q.t;
      group[groups[i]][0]+=q.r/8;group[groups[i]][1]+=q.c/8
    }
    need(obs.reads===reads&&obs.wait_steps===wait&&Math.abs(obs.utility-u/48)<1e-12&&n/48===obs.r1,'arm');
    return {n,reads,wait,group,path,u:u/48,r:r/48,c:c/48}
 }
 const grid=groups.map((_,i)=>Array.from({length:12},(_,j)=>point(i,j>>1,j%2)));
 const oracle={};
 for(let [name,ok]of Object.entries({first:x=>x.t===0&&!x.a,free:x=>!x.a,immediate:x=>x.t===0,any:x=>true})){
    const best=grid.map(list=>list.filter(ok).sort((a,b)=>(b.r-b.c)-(a.r-a.c))[0]);
    oracle[name]={hits:best.reduce((s,x)=>s+x.hit,0),utility:avg(best.map(x=>x.r-x.c))}
 }
 return {replay,oracle,sha:npz.sha}
}
function interval(a,b){
 let lo=0,hi=1;
 function line(gap,c){
    // gap-lambda*c>=0
    if(c>1e-14)hi=Math.min(hi,gap/c);
    else if(c< -1e-14)lo=Math.max(lo,gap/c);
    else if(gap < -1e-12)hi=-1
 }
 line(a.n/48-.7,0);line(a.r-.6,a.c);
 const diff=a.group.map(([r,c],j)=>[r-b.group[j][0],c-b.group[j][1]]);
 for(let [r,c]of diff)line(r+.05,c);
 return {interval:lo<=hi?[lo,hi]:null,worst:Math.min(...diff.map(([r,c])=>r-c))}
}
function change(a,b){
 if(!a&&!b)return 0;
 const x=a.flat(Infinity),y=b.flat(Infinity);
 need(x.length===y.length&&x.every(Number.isFinite)&&y.every(Number.isFinite),'weights');
 return x.filter((v,i)=>v!==y[i]).length
}

function prefixes(map,read,r,h){
 const manifest=r[8835].archives,summary=r[8845],check=r[8844].checks;
 const selectedRows=(i,pat)=>{
   const oid=map['P'+i],bytes=checked(read(oid),oid),m=manifest['records-0'+(i-5190)+'.zip'];
   need(digest(bytes)===m.sha256&&bytes.length===m.bytes,'origin');
   const files=selected(bytes,pat);
   for(let [k,f]of Object.entries(files))need(f.sha===m.files[k].sha256&&f.size===m.files[k].bytes,'bound origin');
   return files
 };
 const partial=selectedRows(5194,/^outcomes\/(?:families|partial_bounds)\.released\.json$/);
 const z=selectedRows(5197,/^validation\/early_known\.json$/)['validation/early_known.json'];
 const e=z.value,p=partial['outcomes/partial_bounds.released.json'],f=partial['outcomes/families.released.json'];
 need(z.sha===check.partial_prefix.archived_sha256&&p.sha===check.partial_bounds.archived_sha256&&f.sha===check.families.archived_sha256,'release');
 need(p.sha===r[8836].report_sha256&&h[8836]===check.verify_partial_bounds.archived_sha256&&h[8841]===check.verify_policy.archived_sha256,'upstream');
 need(f.value.confirmation_manifest_sha===summary.confirmation_manifest_sha256&&[e.selection_seal,f.value.selection_seal_sha,p.value.selection_seal_sha,r[8841].selection_seal].every(x=>x===summary.selection_seal_sha256),'seals');
 const keys=Object.keys(e.observed_prefixes).sort((a,b)=>e.observed_prefixes[a]-e.observed_prefixes[b]);
 need(keys.length===2&&e.observed_prefixes[keys[0]]===0&&e.observed_prefixes[keys[1]]===5,'prefix');
 keys.forEach((k,i)=>{
    const obs=e.partial_frontend[k];
    need(obs.paid_probability.length===6&&obs.free_probability.length===i*5,'support');
    for(let pair of obs.paid_probability)need(pair.length===2&&pair[0]!==pair[1]&&((pair[1]>pair[0]?1:0)===obs.target)===!i,'paid truth');
    if(i)need(obs.free_probability[0].indexOf(Math.max(...obs.free_probability[0]))===obs.target,'free truth');
 });
 const known=e.partial[keys[1]];
 for(let [k,v]of Object.entries(known)){
    const arm=v.chosen,read=+k.startsWith('read-');
    need(arm.exit_prefix===0&&(arm.terminal_action===0||arm.terminal_action===read)&&arm.hit===1-arm.terminal_action,'known contrast');
 }
 need(Object.keys(known).length===66,'roster');
 return {...p.value.with_certified_prefixes,known}
}
function intervention(map,read,r,h){
 const partial=prefixes(map,read,r,h);
 const manifest=r[8835].archives,rows=r[8845],all=Object.create(null),close=(a,b)=>need(Math.abs(a-b)<1e-10,'numeric');
 need(r[8848].partial_identification.includes('five WAITs')&&r[8849].timing.includes('independently fitted dynamic noREAD'),'protocol');
 for(const i of [5195,5196,5197]){
   const oid=map['P'+i],bytes=checked(read(oid),oid),m=manifest['records-0'+(i-5190)+'.zip'];
   need(digest(bytes)===m.sha256&&bytes.length===m.bytes,'origin');
   const files=selected(bytes,choose);
   for(let [k,f] of Object.entries(files)){
      const row=m.files[k];
      need(row.sha256===f.sha&&row.bytes===f.size&&!all[k],'member');
      all[k]=f.value
   }
 }
 const trials={},meanBy=(a,groups)=>avg([...new Set(groups)].map(g=>avg(a.filter((x,i)=>groups[i]===g))));
 function policy(u,group){
   const a=u.terminal_action,y=u.episode_hit;
   need(a.length===22&&a.every(v=>v===0||v===1)&&y.length===22&&y.every(v=>v===0||v===1),'truth');
   need(u.exit_prefix.every(v=>v===0)&&!u.wait_steps&&!u.waiting_queries,'wait');
   const utility=y.map((v,i)=>v-.3*a[i]),m=x=>meanBy(x,group);
   utility.forEach((v,i)=>close(v,u.episode_utility[i]));
   close(u.r1,m(y));close(u.utility,m(utility));close(u.reads,avg(a)*22);
   return {hit:m(y),money:m(utility),rate:m(a),hits:avg(y)*22,count:u.reads,decisions:a,truth:y}
 }
 for(let[k,u]of Object.entries(all))if(k.includes('/confirm/')){
   const fit=all[k.replace('/confirm/','/fit/')];
   need(['seed','availability','mode','method'].every(q=>fit[q]===u[q]),'identity');
   need(u.group.length===22&&new Set(u.group).size===6,'groups');
   const a=policy(u.chosen,u.group),b=policy(u.disable_read,u.group);
   need(!b.count,'mask');
   for(let i=0;i<22;i++){
      const v=u.q[i][0].slice();
      need(v.length===3&&v.every(Number.isFinite),'value');
      if(u.availability==='noread')v[1]=-Infinity;
      need(v.indexOf(Math.max(...v))===a.decisions[i],'argmax')
   }
   const key=u.mode+'-'+u.method,arm=(trials[key]??={})[u.seed]??={};
   need(!arm[u.availability],'duplicate');
   arm[u.availability]={a,b,seed:u.seed,g:u.group,theta:change(fit.theta,fit.keep_theta),head:change(fit.head,fit.keep_head)}
 }
 const groups={};
 for(let[key,list]of Object.entries(trials)){
   need(Object.keys(list).length===3,'seed');
   const x=Object.values(list).map(({read,noread})=>{
     const a=read.a,b=noread.a;
     need(read.g.every((g,j)=>g===noread.g[j])&&!b.count,'pair');
     const delta=a.truth.map((v,j)=>v-b.truth[j]);
     need(delta.every((v,j)=>a.decisions[j]||v===0),'same input');
     close(read.b.money,b.money);
     const hitLift=a.hit-b.hit;
    const L=2*Math.exp(-.48)-2,hiHit=+1;
     // All paid choices on the wholly missing free track are hits.
     // Over all 64 possible free-hit sequences and all terminal choices,
     // a paid-capable policy vs a no-read policy has contrast in [L-1,1-L].
     const span=hiHit-L,gross=a.hits-b.hits-.3*a.count;
     const target=partial.read_arms['read-'+key+'-'+read.seed];
     const bought=e=>partial.known[e+'-'+key+'-'+read.seed].chosen.terminal_action,extra=bought('read');
     const D=[(gross-1.3*extra-span)/24,(gross-1.3*extra+span)/24];
     D.forEach((v,i)=>close(v,target.paired.trained_dynamic_noread.macro[i]));
     for(const [u,raw]of [[target.absolute,a.hits-.3*a.count+1-1.3*extra],[target.comparator_absolute.trained_dynamic_noread,b.hits+1]]){
        [L,hiHit].forEach((v,i)=>close((raw+v)/24,u.utility.macro[i]))
     }
     return {u:a.money,r:a.hit,n:a.count,rate:a.rate,baseline:b.money,hitLift,extra,lower:D[0],upper:D[1],
         wins:delta.filter(v=>v===1).length,losses:delta.filter(v=>v===-1).length,
         gross:a.hits-b.hits-.3*a.count,theta:read.theta,head:read.head}
   });
   const m=k=>avg(x.map(v=>v[k])),ref=rows.complete_22_neural_family_means.find(g=>g.family===key);
   close(ref.r1,m('r'));close(ref.utility,m('u'));close(ref.reads_per_seed,m('n'));close(ref.waited_per_seed,0);
   close(ref.delta_vs_refit_noread,m('u')-m('baseline'));close(ref.delta_vs_masked_read,m('u')-m('baseline'));
   const broad=(2-2*Math.exp(-.48)+.3*Math.exp(-.48))+1;
   const bound=rows.original_24_neural_family_bounds[key].mean_seed_deltas.trained_dynamic_noread;
   const lo=(m('gross')-2*broad)/24,hi=(m('gross')+2*broad)/24;
   need(lo<=bound[0]+1e-10&&bound[1]<=hi+1e-10,'broad bound');
   close(m('lower'),bound[0]);close(m('upper'),bound[1]);
   groups[key]={utility:m('u'),baseline:m('baseline'),hit:m('r'),read_count:Math.round(m('n')*3),
      wins:Math.round(m('wins')*3),losses:Math.round(m('losses')*3),
      delta:m('u')-m('baseline'),fair_price:m('hitLift')/m('rate'),delta24_conservative:[lo,hi],
      prefix_delta24:bound,known_partial_paid:Math.round(m('extra')*3),price24_upper_zero:.3+24*bound[1]/(m('n')+m('extra')),theta_changed:Math.round(3*m('theta')),head_changed:Math.round(3*m('head'))}
 }
 need(Object.keys(all).length===132&&Object.keys(groups).length===11,'count');
 return {matches:Object.keys(all).length/2,families:groups,sealed_archives_checked:true}
}
function geometry(r,h){
 need(r[9104]['hcsn_qvi_retrieval/evidence/geometry_confirm_outcome.json'].sha256===h[9108],'geometry');
 const result={};
 for(let row of r[9108].rows){
    const delta=row.values.map(([a,b])=>b-a),n=delta.filter(v=>v<-.05).length;
    need(delta.length===32&&Math.abs(avg(delta)-row.mean_delta)<1e-11&&n===row.failures_below_retention,'geometry counts');
    need(Math.abs(Math.min(...delta)-row.worst_world_delta)<1e-11&&!row.passed,'worst');
    (result[row.domain]??=[]).push({mean:avg(delta),below:n,worst:Math.min(...delta)})
 }
 return result
}

function finStudy(map,read){
 const {r,h}=readRecords(map,read),study=r[9104],root='hcsn_qvi_retrieval/evidence/';
 const file=(i,k)=>{const oid=map['P'+i],b=checked(read(oid),oid);let m=study[root+k+'.zip'];need(m.bytes===b.length&&m.sha256===digest(b),'zip');return b};
 const c=r[9117].cost,s=r[9117].success;
 need(c.wait_rate===.4&&c.read_price===.3&&c.discount===.2&&c.correct_reward===1,'price');
 need(s.utility_at_least===.6&&s.retrieval_R1_at_least===.7&&s.worst_actor_utility_delta_at_least===-.05,'thresholds');
 const z=cohort(file(5370,'inputs'));
 const all={};
 for(let [i,stem]of [[5368,'encoder_controls_runs'],[5369,'external_surface_runs'],[5371,'primary_runs']]){
   const files=selected(file(i,stem),choose);
   for(let k of Object.keys(files).filter(k=>k.startsWith('confirm/'))){
      const fit=files[k.replace('confirm/','fit/')],item=files[k].value;
      need(fit.sha===(item.fit_hash||item.fit_sha256)&&item.test_hash===z.sha,'binding');
      const w=fit.value,a=z.replay(item.chosen),b=z.replay(item.keep),score=interval(a,b);
      need(Math.abs(score.worst-item.worst_actor_delta)<1e-10,'retention');
      const key=item.mode+'/'+item.method;
      (all[key]??=[]).push({u:a.u,r1:a.n/48,reads:a.reads,wait:a.wait,
       direction:change(w.theta,w.keep_theta),head:change(w.head,w.keep_head),
       changed:a.path.filter((v,j)=>v.a!==b.path[j].a||v.t!==b.path[j].t).length,
       delta:a.u-b.u,...score})
   }
 }
 const groups={};
 for(let [k,a] of Object.entries(all)){
    need(a.length===3,'family');
    const vals=f=>a.reduce((s,x)=>s+x[f],0);
    let feasible=null;
    if(a.every(x=>x.interval)){
       const lo=Math.max(...a.map(x=>x.interval[0])),hi=Math.min(...a.map(x=>x.interval[1]));
       if(lo<=hi)feasible=[lo,hi]
    }
    groups[k]={u:vals('u')/3,r1:vals('r1')/3,reads:vals('reads'),wait:vals('wait'),
      theta_changed:vals('direction'),head_changed:vals('head'),changed:vals('changed'),mean_delta:vals('delta')/3,
      worst:Math.min(...a.map(q=>q.worst)),feasible}
 }
 const rows=Object.values(all).flat();
 return {intervention:intervention(map,read,r,h),geometry:geometry(r,h),oracle:z.oracle,arms:rows.length,families:Object.keys(groups).length,
   peak_observed:Math.max(...rows.map(x=>x.u)),individually_feasible:rows.filter(x=>x.interval).length,
   best_scaled_price:Math.max(0,...rows.filter(x=>x.interval).map(x=>x.interval[1])),groups}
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
