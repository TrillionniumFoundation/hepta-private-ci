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
function selectedZip(oid,read,pick){
 const raw=checked(read(oid),oid),result={};
 for(let t of central(raw)){
   if(!pick.test(t.name))continue;
   let name=t.name,s=raw.subarray(t.off,t.off+t.length),b;
   if(t.m===8)b=inflate(s,t.size,t.crc);
   else{
     need(t.m===0&&t.size===s.length,'store');b=s.slice();let v=-1;
     for(let x of b)v=v>>>8^CRC[(v^x)&255];
     need((~v)>>>0===t.crc,'CRC')
   }
   need(!Object.hasOwn(result,name),'duplicate');let hash=digest(b);
   result[name]={hash,data:name.endsWith('.npz')?unpack(b).tensors:name.endsWith('.npy')?parseNPY(b):name.endsWith('.json')?JSON.parse(utf(b)):null};
 }
 return result
}
function ujiStudy(map,read){
 const index={},fits={},pred={},same={},r={};
 for(let [k,oid]of Object.entries(map))if(k[0]==='R')r[k.slice(1)]=JSON.parse(utf(checked(read(oid),oid)));
 for(let q of r[9040])if(q.path!=='raw.zip')index[q.sha256]=q;
 for(let [k,oid]of Object.entries(map))if(k[0]==='P'){
    let z=checked(read(oid),oid),m=index[digest(z)],data=selectedZip(oid,read,/\.(npz|json)$/);
    need(z.length===m.size&&Object.keys(m.members).length===Object.keys(data).length,'size');
    for(let [name,y]of Object.entries(data)){
       need(m.members[name]===y.hash,'member');
       const key=name.split('/').at(-1).split('.')[0];
       if(name.endsWith('.json')){
          need(!fits[key]&&y.data.seed+'-'+y.data.arm===key,'fits');fits[key]=y.data.model
       }else{need(!pred[key],'pred');pred[key]=y.data}
    }
 }
 const Q=16777216n,bits=new DataView(new ArrayBuffer(8));
 function exact(x){
    bits.setFloat64(0,x);let u=bits.getBigUint64(0),a=u&((1n<<52n)-1n),e=(u>>52n)&2047n;
    need(e<2047n,'finite');if(e)a=(a+(1n<<52n))<<(e-1n);return u>>63n?-a:a
 }
 function top(v){let k=0;for(let j=1;j<v.length;j++)if(v[j]>v[k])k=j;return k}
 function limit(u,v){
    const k=top(u);let cap=Q;
    for(let j=0;j<26;j++)if(j!==k){
       let a=u[k]-u[j],d=a-(v[k]-v[j]);if(d<=0n)continue;
       let b=(Q*a-(j<k?1n:0n))/d;if(b<cap)cap=b
    }
    return cap
 }
 function forecast(u,v,q){return top(u.map((x,j)=>(Q-q)*x+q*v[j]))}
 function total(){return {rows:0,changed:0,retained_correct:0,lost:0,gained:0,both_wrong:0}}
 function tally(rec,z,q){
    let old=top(z.a),x=forecast(z.a,z.b,q),y=z.label;
    rec.rows++;rec.changed+=+(old!==x);
    rec[old===y?(x===y?'retained_correct':'lost'):(x===y?'gained':'both_wrong')]++
 }
 let count=0,models=0,values=0,metrics={},arms={};
 for(let [key,p]of Object.entries(pred)){
    let [seed,name]=key.split('-'),ref=seed+'-physicalBP',w=fits[key],parent=fits[ref];
    models++;let d=metrics[name]??={old:0,new:0};
    let fields=['w1','b1','w2','b2','v','vb'];
    for(let k of fields){need(w[k].every(Number.isFinite),'parameters');values+=w[k].length}
    let isEdit=Object.hasOwn(r[9044].gate,name);
    if(isEdit)for(let k of fields)need(w[k].length===parent[k].length&&w[k].filter((x,j)=>x!==parent[k][j]).length===(k==='w2'?512:0),'w2 update');
    const data={};
    for(let h of ['old','new']){
       let y=p[h+'_label'],writer=p[h+'_writer'],v=p[h+'_logits'],u=pred[ref][h+'_logits'];
       let sig=[h+'_writer',h+'_label',h+'_id'].map(k=>digest(p[k].data)).join('/');
       same[h]??=sig;need(same[h]===sig&&v.dims.join(',')==='208,26','same panel');
       data[h]=[];
       for(let i=0;i<208;i++){
          let xs=Array.from(v.arr.slice(26*i,26*i+26));count+=26;
          d[h]+=+(top(xs)===y.arr[i]);
          if(isEdit)data[h].push({a:Array.from(u.arr.slice(26*i,26*i+26),exact),b:xs.map(exact),label:y.arr[i],group:writer.arr[i]})
       }
    }
    if(!isEdit)continue;
    const rec=arms[name]??={crossOld:total(),crossNew:total(),jointOld:total(),jointNew:total(),halfOld:total(),halfNew:total(),fullOld:total(),fullNew:total(),jointQ:[],crossQ:[],tight:0};
    let groups=[...new Set(data.old.map(z=>z.group))];need(groups.length===4,'groups');
    let caps=data.old.map(z=>limit(z.a,z.b));
    for(let g of [null,...groups]){
       let mode=g===null?'joint':'cross',q=Q;
       data.old.forEach((z,i)=>{if(z.group!==g&&caps[i]<q)q=caps[i]});
       rec[mode+'Q'].push(Number(q));
       let breaks=0;
       for(let z of data.old){
          if(z.group!==g){
             let y=top(z.a);need(forecast(z.a,z.b,q)===y,'protection');
             if(q<Q)breaks+=+(forecast(z.a,z.b,q+1n)!==y)
          }
          if(g===null||g===z.group)tally(rec[mode+'Old'],z,q)
       }
       need(q===Q||breaks>0,'maximal');rec.tight+=+(breaks>0);
       for(let z of data.new)tally(rec[mode+'New'],z,q)
    }
    for(let z of data.old){tally(rec.fullOld,z,Q);tally(rec.halfOld,z,Q/2n)}
    for(let z of data.new){tally(rec.fullNew,z,Q);tally(rec.halfNew,z,Q/2n)}
 }
 for(let [k,v]of Object.entries(metrics))for(let h of ['old','new'])need(Math.abs(v[h]/624-r[9044].metrics[k][h].abs_accuracy)<1e-12,'summary');
 for(let [k,v]of Object.entries(arms)){
    need(!v.jointOld.changed&&v.jointOld.rows===v.crossOld.rows&&v.crossNew.rows===4*v.jointNew.rows,'guard');
    v.crossQ.sort((a,b)=>a-b);v.crossQrange=[v.crossQ[0],v.crossQ.at(-1)];delete v.crossQ;
 }
 need(models===33&&models===r[9042].models&&count===r[9042].tested_class_logits&&count===r[9045].class_scores,'roster');
 return {models,values,count,denominator:624,metrics,reported_gate:r[9044].gate,unit:Number(Q),arms}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(ujiStudy(map,read))+'\n',{flag:'wx'});
