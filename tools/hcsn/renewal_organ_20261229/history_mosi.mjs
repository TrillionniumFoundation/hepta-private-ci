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
function evaluate(x,y){
 let n=y.length;
 need(n===x.length&&n>0,'regression size');
 let sx=0,sy=0,sxx=0,syy=0,sxy=0,mae=0,mse=0;
 for(let j=0;j<n;j++){let a=x[j],b=y[j],d=a-b;mae+=Math.abs(d);mse+=d*d; sx+=a;sy+=b;sxx+=a*a;syy+=b*b;sxy+=a*b}
 let u=(n*sxx-sx*sx)*(n*syy-sy*sy);
 return {n,mae:mae/n,mse:mse/n,pearson:u>0?(n*sxy-sx*sy)/Math.sqrt(u):null}
}
function meanMetrics(rows){
 let out={n:rows.length};
 for(let k of ['mae','mse','pearson'])out[k]=rows.some(x=>x[k]===null)?null:rows.reduce((s,x)=>s+x[k],0)/rows.length;
 return out
}
function mosiStudy(map,read){
 let t={},r={},total={bytes:0,arrays:0,numeric:0,records:0,cold_hashes:0},controls={};
 for(let [k,b]of Object.entries(map)){
   let raw=checked(read(b),b),i=Number(k.slice(1));total.bytes+=raw.length;
   if(k[0]==='R'){r[i]=JSON.parse(utf(raw));total.records++;continue}
   let {tensors,words}=unpack(raw);total.arrays+=Object.keys(tensors).length;total.numeric+=words;t[i]=tensors
 }
 const needeq=(a,b)=>need(a.length===b.length&&a.every((v,i)=>v===b[i]),'order');
 const y=t[2668].y.arr,n=y.length;
 need(n===686,'n');
 for(let i=2668;i<=2697;i++){
   for(let k of ['clip','video','y','donors'])needeq(t[i][k].data,t[2668][k].data);
   let oid=map['P'+i],sha=digest(checked(read(oid),oid));
   let first=i<2671?10299+3*(i-2668):10308+i-2671;
   for(let j=first;j<first+(i<2671?3:1);j++){need(sha===r[j].pred_sha256,'cold SHA R'+j);total.cold_hashes++}
 }
 let rows={},means={},direct={},effect={},same={},arrays={};
 const names=['raw_all','raw_av','raw_text','bp_h','fp_h','fp_h_av','fp_h_shuffle','fp_h_text','fp_r','random_h','transformer','transformer_text'];
 let arms={};for(let [j,name]of names.entries()){
   let start=j<3?2668+j:2671+(j-3)*3;
   arms[name]=Array.from({length:j<3?1:3},(_,i)=>t[start+i])
 }
 const avg=vs=>Float64Array.from(vs[0],(_,j)=>vs.reduce((s,x)=>s+x[j],0)/vs.length);
 const score=v=>evaluate(v,y);
 for(let rung of ['r15','r60','r180']){
   let rr=rows[rung]={},u=means[rung]={},probes=arrays[rung]={};
   for(let [key,sets]of Object.entries(arms)){
     let table=sets.map(z=>z[rung].arr);rr[key]=table.map(score);u[key]=meanMetrics(rr[key]);probes[key]=avg(table)
   }
   let A=probes.raw_all,T=probes.raw_text,H=probes.fp_h,L=probes.fp_h_text;
   let mix=f=>score(Float64Array.from(A,(_,j)=>f(A[j],T[j],H[j],L[j])));
   direct[rung]={raw_all:score(A),raw_text:score(T),mean_full:score(H),mean_text:score(L),equal:mix((a,t,h,l)=>(l+h)/2),raw_residual:mix((a,t,h,l)=>h+(a-t)/2),fp_residual:mix((a,t,h,l)=>t+(h-l))};
   let other={};for(let [k,v]of Object.entries(probes))other[k]=score(v);
   direct[rung].other_means=other
 }
 for(let [key,sets]of Object.entries(arms)){
   same[key]=sets.filter(z=>z.r15.arr.every((v,j)=>v===z.r180.arr[j])&&z.r15.arr.every((v,j)=>v===z.r60.arr[j])).length;
   let all=effect[key]={};
   for(let k of ['text','audio','vision','av']){
     let drop=[],swap=[],shifts=[];
     for(let x of sets){
       drop.push(score(x['drop_'+k].arr));for(let j=0;j<3;j++){
         let v=x['swap_'+k+'_'+j].arr;swap.push(score(v));
         shifts.push(evaluate(v,x.r180.arr).mae)
       }
     }
     all[k]={drop:meanMetrics(drop),swap:meanMetrics(swap),distance_from_r180:shifts.reduce((s,v)=>s+v,0)/shifts.length}
   }
 }
 const compiled={},restored={},source=r[10340],seeds=[413,677,941];
 for(let i=2698;i<=2704;i++){
   const a=t[i];
   for(let k of ['clip','video','y'])needeq(a[k].data,t[2668][k].data);
   if(i<2702){
     const key=(i<2700?'fp_h':'transformer')+'-'+(i%2===0?'eager':'inductor');
     let record=r[[10335,10336,10338,10339][i-2698]],oid=map['P'+i],raw=checked(read(oid),oid),sha=digest(raw);
     need(sha===source[key+'.npz'].sha256&&raw.length===source[key+'.npz'].size&&sha===record.score_file_sha256,'compiled hash');
     let diff=[],base=i<2700?2674:2692;
     for(let j=0;j<3;j++){let v=a[seeds[j]].arr,w=t[base+j].r180.arr;
        diff.push(Math.max(...Array.from(v,(x,h)=>Math.abs(x-w[h]))))
     }
     compiled[key]={r180_peak:Math.max(...diff),points:3*n};
   }else{
     let raw=t[2668+i-2702],matched=0;
     for(let [k,v]of Object.entries(a)){
       let name=k==='intact'?'r15':k;
       needeq(v.data,raw[name].data);matched++
     }
     restored[i]=matched
   }
 }
 const sourceIds=t[2668].video.data;
 need(sourceIds.length%n===0,'rows');
 let classes=new Map(),groups=[];
 for(let j=0;j<n;j++){
   let m=sourceIds.length/n,tag=sourceIds.subarray(j*m,(j+1)*m).join('.');
   if(!classes.has(tag)){classes.set(tag,groups.length);groups.push([])}
   groups[classes.get(tag)].push(j)
 }
 const compare=(a,b)=>{
   let delta=groups.map(g=>g.reduce((s,j)=>s+Math.abs(a[j]-y[j])-Math.abs(b[j]-y[j]),0));
   let mean=delta.reduce((s,v)=>s+v,0),leave=delta.map((v,k)=>(mean-v)/(n-groups[k].length));
   return {sample_delta:mean/n,video_delta:delta.reduce((s,v,j)=>s+v/groups[j].length,0)/delta.length,better:delta.filter(v=>v<0).length,worse:delta.filter(v=>v>0).length,min_leave_one_out:Math.min(...leave),max_leave_one_out:Math.max(...leave)}
 };
 let q=arrays.r180,paired={
   all_minus_text:compare(q.fp_h,q.fp_h_text),text_minus_transformer_text:compare(q.fp_h_text,q.transformer_text),
   all_minus_bp:compare(q.fp_h,q.bp_h),all_minus_shuffle:compare(q.fp_h,q.fp_h_shuffle),all_minus_transformer:compare(q.fp_h,q.transformer),
   equal_minus_text:compare(avg([q.fp_h,q.fp_h_text]),q.fp_h_text),text_minus_raw_text:compare(q.fp_h_text,q.raw_text)
 };
 return {total,n,rows,means,direct,effect,same,compiled,restored,video_count:groups.length,paired}

}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(mosiStudy(map,read))+'\n',{flag:'wx'});
