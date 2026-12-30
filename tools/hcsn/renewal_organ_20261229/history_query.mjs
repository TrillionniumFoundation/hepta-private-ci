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
function queryStudy(map,read){
 const record=i=>JSON.parse(utf(checked(read(map['R'+i]),map['R'+i])));
 const matrix=i=>unpack(checked(read(map['P'+i]),map['P'+i])).tensors;
 const x=matrix(2277),d=matrix(2276),stats=record(9084),recs=record(9080);
 const w=x.all_answers.arr,u=d.ood_answers.arr;
 need(w.length===512*32&&u.length===384*32&&stats.full_state_scalars===13&&recs.fresh_histories===384,'sizes');
 need(x.singular_values.arr.every((v,i)=>Math.abs(v-stats.centered_singular_values[i])<1e-12),'spectrum');
 const L=1n<<60n,one=1n<<36n;
 function exact(a){need(a>=1/256&&a<.5,'range');return BigInt(a*2**60)}
 let rows=Array.from({length:896},(_,i)=>Array.from(i<512?w.slice(i*32,i*32+32):u.slice((i-512)*32,(i-511)*32),exact));
 let bits=n=>Math.ceil(Math.log2(n)),max=(a,b)=>a>b?a:b,min=(a,b)=>a<b?a:b;
 let order=rows.map((_,i)=>i).sort((i,j)=>Number(rows[i][0]-rows[j][0]));
 let controls=[];
 for(let [k,h]of [2000,1000,500,200,100,50,25].entries()){
    let eps=1/h,den=BigInt(h),ref=recs.records[k];need(eps===ref.epsilon,'epsilon');
    let radius2=2n*L/den;
    const apart=(a,b)=>a.some((z,j)=>z-b[j]>radius2||b[j]-z>radius2);
    let subset=Array.from(d['clique'+k].arr);
    for(let [i,j]of subset.entries()){
       need(j>=0&&j<512,'index');for(let l=0;l<i;l++)need(apart(rows[j],rows[subset[l]]),'separation')
    }
    let oldN=subset.length,oldHi=d['centers'+k].dims[0],oldCenters=d['centers'+k].arr;
    need(oldN===ref.fixed_codes_lower_upper[0]&&oldHi===ref.fixed_codes_lower_upper[1],'source');
    let largest=0;
    for(let i=0;i<512;i++){
       let j=d['fixed'+k].arr[i];
       for(let t=0;t<32;t++)largest=Math.max(largest,Math.abs(w[i*32+t]-oldCenters[j*32+t]))
    }
    need(largest<=eps&&Math.abs(largest-ref.checked_fixed_max_error)<1e-14,'old error');
    for(let i=512;i<896;i++)if(subset.every(j=>apart(rows[i],rows[j])))subset.push(i);
    const ceil=(v,a)=>(v+a-1n)/a;
    let intervals=rows.map(a=>a.map(z=>[ceil(max(0n,z*den-L),one*den),(z*den+L)/(one*den)]));
    function cover(J){
       let cl=[];
       for(let i of J){
          let row=intervals[i],box=cl.find(B=>row.every(([lo,hi],j)=>lo<=B[j][1]&&hi>=B[j][0]));
          if(!box)cl.push(row.map(p=>p.slice()));
          else row.forEach(([lo,hi],j)=>{box[j][0]=max(box[j][0],lo);box[j][1]=min(box[j][1],hi)})
       }
       need(cl.every(a=>a.every(([l,h])=>l<=h)),'Q24 witness');
       return cl.length
    }
    let centres=cover(order),prefix=cover(order.filter(i=>i<512));
    let counts=[];
    for(let j=0;j<32;j++){
       let idx=rows.map((_,i)=>i).sort((a,b)=>Number(rows[a][j]-rows[b][j]));
       let last,needN=0,code,sol=0;
       for(let i of idx){
          let z=rows[i][j],a=intervals[i][j];if(last===undefined||z-last>radius2){last=z;needN++}
          if(code===undefined||a[0]>code){code=a[1];sol++}
       }
       counts.push([needN,sol])
    }
    let queryLo=Math.max(...counts.map(v=>v[0])),queryHi=Math.max(...counts.map(v=>v[1]));
    let fixedBits=bits(subset.length),targetBits=bits(queryLo);
    need(bits(centres)===fixedBits&&bits(queryHi)===targetBits&&bits(prefix)===bits(oldN)&&bits(oldHi)===bits(oldN)&&queryLo<=centres,'minimum lengths');
    controls.push({h,oldN,oldHi,oldBits:bits(oldN),oldQ24greedy:prefix,joinedLo:Math.max(subset.length,queryLo),joinedHi:centres,fixedBits,queryLo,queryHi,targetBits})
 }
 return {rows:rows.length,questions:32,controls}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(queryStudy(map,read))+'\n',{flag:'wx'});
