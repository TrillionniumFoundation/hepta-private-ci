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
function retain(z,y,cap){
 let out={n:y.length,origin:0,product:0,half:0,guard:0,half_changed:0,guard_kl:0,retained:0,weight:0,head_delta:0,row_error:0,column_error:0,min_probability_ratio:1};
 const p=new Float64Array(72),q=p.slice(),mix=p.slice(),safe=p.slice(),mr=new Float64Array(12),mc=new Float64Array(6);
 const pick=v=>v.indexOf(Math.max(...v));
 for(let i=0,j=0;i<y.length;i++,j+=72){
   mr.fill(0);mc.fill(0);
   let v=z.subarray(j,j+72),k=pick(v),m=v[k],s=0;
   for(let h=0;h<72;h++){p[h]=Math.exp(v[h]-m);s+=p[h]}
   for(let h=0;h<72;h++){p[h]/=s;mr[Math.floor(h/6)]+=p[h];mc[h%6]+=p[h]}
   for(let h=0;h<72;h++){q[h]=mr[Math.floor(h/6)]*mc[h%6];mix[h]=(p[h]+q[h])/2}
   const limit=(h)=>{let u=p[k]-p[h],d=q[h]-q[k];return d<=0?1:u/(u+d)};
   let t=cap ? .5 : 1;
   if(cap||pick(q)!==k)for(let h=0;h<72;h++)t=Math.min(t,.5*limit(h));
   for(let h=0;h<72;h++)if(h!==k&&p[h]===p[k])t=0;
   for(let h=0;h<72;h++)safe[h]=(1-t)*p[h]+t*q[h];
   if(pick(safe)!==k){t=0;safe.set(p)}
   need(pick(safe)===k,'argmax');
   let sr=new Float64Array(12),sc=new Float64Array(6);
   for(let h=0;h<72;h++){
     sr[Math.floor(h/6)]+=safe[h];sc[h%6]+=safe[h];
     out.guard_kl+=p[h]*Math.log(p[h]/safe[h]);
     out.min_probability_ratio=Math.min(out.min_probability_ratio,safe[h]/p[h]);
   }
   for(let h=0;h<12;h++)out.row_error=Math.max(out.row_error,Math.abs(sr[h]-mr[h]));
   for(let h=0;h<6;h++)out.column_error=Math.max(out.column_error,Math.abs(sc[h]-mc[h]));
   let w=y[i];
   out.origin-=Math.log(p[w]);out.product-=Math.log(q[w]);out.half-=Math.log(mix[w]);out.guard-=Math.log(safe[w]);
   out.half_changed+=+(pick(mix)!==k);out.weight+=t;out.retained+=+(k===pick(safe));out.head_delta+=+(pick(q)!==k)
 }
 for(let k of ['origin','product','half','guard','guard_kl','weight'])out[k]/=out.n;
 need((!cap||out.min_probability_ratio>=.5)&&out.row_error<1e-12&&out.column_error<1e-12&&out.retained===out.n,'guard');
 return out
}
function retentionReport(map,read,cap){
 let groups={fisher:{},gates:{},run:{}};
 for(let [k,b]of Object.entries(map)){
   if(!k.startsWith('P')||+k.slice(1)<2563)continue;
   let i=+k.slice(1),{tensors}=rankArray(read,b),y=tensors.y||tensors.labels;
   let r=retain(tensors.scores.arr,y.arr,cap);
   groups[i<2611?'fisher':i<2640?'gates':'run'][i]=r;
 }
 let totals={};
 for(let [g,rows]of Object.entries(groups)){
   let records=Object.values(rows),N=records.length;
   let t=totals[g]={N,n:0,retained:0,head_delta:0,half_changed:0};
   for(let k of ['origin','product','half','guard','guard_kl','weight'])t[k]=records.reduce((s,r)=>s+r[k],0)/N;
   for(let k of ['product','half','guard'])t[k+'_wins']=records.filter(r=>r[k]<r.origin).length;
   for(let k of ['n','retained','head_delta','half_changed'])t[k]=records.reduce((s,r)=>s+r[k],0);
   t.worst_deterioration=Math.max(...records.map(r=>r.guard-r.origin))
   t.min_probability_ratio=Math.min(...records.map(r=>r.min_probability_ratio));
 }
 return {totals,groups}
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(({uncapped:retentionReport(map,read,false),bounded:retentionReport(map,read,true)}))+'\n',{flag:'wx'});
