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
function scoreCore(z,y){
 const K=72;let n=y.length;
 need(n*K===z.length&&y.every(x=>Number.isInteger(x)&&x>=0&&x<K),'labels');
 let nll=0,ok=0,margin=0;
 for(let i=0,j=0;i<n;i++,j+=K){
   let m=j,s=0,e=0;
   for(let c=j;c<j+K;c++){if(z[c]>z[m])m=c;s+=z[c]}
   for(let c=j;c<j+K;c++)e+=Math.exp(z[c]-z[m]);
   const v=z[j+y[i]];
   nll+=z[m]+Math.log(e)-v;ok+=+(m===j+y[i]);margin+=v-s/K
 }
 return {n,nll:nll/n,accuracy:ok/n,correct:ok,centered_true:margin/n}
}
function arraysMatch(ref,newset){
 if(ref.length!==newset.length)return false;
 for(let i=0;i<ref.length;i++)if(ref[i]!==newset[i])return false;
 return true
}
function scoreGroup(A,V,U,B,y){
 const contrast=(a,b,c,d)=>Float64Array.from(A,(x,j)=>a*x+b*V[j]+c*U[j]+d*B[j]);
 let S=contrast(0,1,1,-1),I=contrast(1,-1,-1,1),J=contrast(.5,.5,.5,-.5),C=contrast(1,0,0,-1),D=contrast(1,-.5,-.5,0);
 return Object.fromEntries(Object.entries({A,V,U,B,S,I,J,C,D}).map(([k,v])=>[k,scoreCore(v,y)]))
}
function meanAcross(z){let c=z.length;return Float64Array.from(z[0],(_,j)=>z.reduce((s,x)=>s+x[j],0)/c)}
function scoresAverage(scores){
 need(scores.length>0,'average');
 const n=scores.length;
 return {members:n,...Object.fromEntries(['nll','accuracy','centered_true'].map(k=>[k,scores.reduce((s,x)=>s+x[k],0)/n]))}
}
function rankArray(reader,oid){let raw=checked(reader(oid),oid),{tensors,words}=unpack(raw);return {tensors,words,bytes:raw.length}}
function q24read(scores,Q=16777216n){
 const z=Array.from(scores);
 need(z.length===72&&z.every(Number.isFinite)&&Q>=74n&&Q<=16777216n,'Q24 input');
 const h=Math.max(...z),w=z.indexOf(h),e=z.map(x=>Math.exp(x-h)),s=e.reduce((x,y)=>x+y,0);
 const x=e.map(v=>v*Number(Q-73n)/s),base=x.map(Math.floor),r=x.map((v,i)=>v-base[i]);
 const left=Number(Q)-73-base.reduce((a,b)=>a+b,0);
 need(left>=0&&left<=72,'Hamilton');
 let order=z.map((v,i)=>i).sort((i,j)=>r[j]-r[i]||i-j);
 const p=base.map((v,i)=>BigInt(v+1+(i===w)));
 for(let j=0;j<left;j++)p[order[j]]++;
 need(p.reduce((a,b)=>a+b,0n)===Q&&p.every((v,j)=>j===w||p[w]>v),'quantized');
 const R=Array(12).fill(0n),C=Array(6).fill(0n);
 for(let k=0;k<72;k++){R[Math.floor(k/6)]+=p[k];C[k%6]+=p[k]}
 let Y=p.map((_,i)=>R[Math.floor(i/6)]*C[i%6]),X=p.map(a=>a*Q);
 let a=1n,b=2n;
 for(let i=0;i<72;i++)if(Y[i]>Y[w]){
   let g=X[w]-X[i],d=2n*(g+Y[i]-Y[w]);
   if(g*b<a*d){a=g;b=d}
 }
 const Z=X.map((v,i)=>(b-a)*v+a*Y[i]),T=b*Q*Q;
 const rr=Array(12).fill(0n),cc=Array(6).fill(0n);
 for(let k=0;k<72;k++){
   rr[Math.floor(k/6)]+=Z[k];cc[k%6]+=Z[k];
   need((k===w||Z[w]>Z[k])&&2n*Z[k]>=b*X[k],'output bounds')
 }
 need(T<2n**99n&&Z.reduce((x,y)=>x+y,0n)===T&&rr.every((u,i)=>u===b*Q*R[i])&&cc.every((u,i)=>u===b*Q*C[i]),'exact margins');
 return {Z,T,p,Q,w}
}
function exactStudy(map,read){
 let groups={fisher:{},gates:{},run:{}};
 for(let [k,b]of Object.entries(map)){
   if(!k.startsWith('P')||+k.slice(1)<2563)continue;
   let i=+k.slice(1),{tensors}=rankArray(read,b),y=(tensors.y||tensors.labels).arr;
   let z=tensors.scores.arr,old=scoreCore(z,y);
   let r={n:y.length,old:old.nll,apportioned:0,edited:0,correct:0,peak_bits:0};
   for(let j=0;j<y.length;j++){
     let o=q24read(z.subarray(j*72,j*72+72));
     r.apportioned-=Math.log(Number(o.p[y[j]])/Number(o.Q));r.edited-=Math.log(Number(o.Z[y[j]])/Number(o.T));r.correct+=+(o.w===y[j]);
     r.peak_bits=Math.max(r.peak_bits,o.T.toString(2).length)
   }
   r.apportioned/=r.n;r.edited/=r.n;need(r.correct===old.correct,'count');
   groups[i<2611?'fisher':i<2640?'gates':'run'][i]=r
 }
 let totals={};for(let [k,group]of Object.entries(groups)){
   let records=Object.values(group),N=records.length,t=totals[k]={N};
   t.n=records.reduce((s,x)=>s+x.n,0);t.correct=records.reduce((s,x)=>s+x.correct,0);t.peak_bits=Math.max(...records.map(x=>x.peak_bits));
   for(let key of ['old','apportioned','edited'])t[key]=records.reduce((s,x)=>s+x[key],0)/N;
   t.wins=records.filter(x=>x.edited<x.old).length;t.worst_change=Math.max(...records.map(x=>x.edited-x.old));
 }
 return {groups,totals}
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(exactStudy(map,read))+'\n',{flag:'wx'});
