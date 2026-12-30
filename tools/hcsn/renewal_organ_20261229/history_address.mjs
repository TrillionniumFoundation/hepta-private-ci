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
function addressStudy(map,read){
 const parity=x=>{let y=0;while(x){y^=1;x&=x-1}return y};
 const weight=x=>{let y=0;while(x){y++;x&=x-1}return y};
 const all=Array.from({length:15},(_,i)=>i+1);
 const archives=[],banks=new Set(),sources=new Set(),roles=all.slice(0,11),touched=new Set();
 for(let i of roles)for(let k of roles)if(i!==k)touched.add(i^k);
 need(touched.size===15,'differences');
 for(let i of [8883,8886,8887]){
    let z=selectedZip(map['P'+i],read,/^(?:bank\/weights\.npz|manifest\.json|cell_role\.rs|cpu_raw\.npz|cpu_report\.json)$/);
    let m=z['manifest.json'].data,t=z['cpu_report.json'].data,b=z['bank/weights.npz'],{K,V}=b.data,u=z['cpu_raw.npz'];
    need(m.K_sha256===digest(K.data)&&m.V_sha256===digest(V.data)&&t.raw_sha256===u.hash&&t.source_sha256===z['cell_role.rs'].hash,'archive');
    need(K.dims.join(',')==='11,32'&&V.dims.join(',')==='11,32','bank');
    let raw=u.data,altered=0;
    for(let j=0;j<11;j++){
       const claim=m.knowledge_propositions[j],word=parseInt(claim.key_word_hex,16);
       need(claim.source_fact.tag===j&&claim.positive_value_coordinates.length===2,'roles');
       for(let k=0;k<32;k++){
          const h=32*j+k,code=parity((j+1)&k),v=+claim.positive_value_coordinates.includes(k);
          need(code===(word>>>k&1)&&K.arr[h]===code*2-1&&raw.keys.arr[h]===K.arr[h]&&V.arr[h]===v&&raw.exact_values.arr[h]===v,'coordinates');
          need(raw.counterfactual_values.arr[h]===V.arr[j? h:32+k]&&raw.counterfactual_first_return.arr[k]===V.arr[32+k],'counterfactual');
          altered+=+(raw.counterfactual_values.arr[h]!==v)
       }
    }
    archives.push({changed:altered,source:z['cell_role.rs'].hash,bank:b.hash});
    banks.add(m.K_sha256+m.V_sha256);sources.add(t.source_sha256)
 }
 const base=[[1,2,4,8],[1,2,4,8,15],all.slice(3,10),all.slice(7),all.slice(4),all.slice(3),all.slice(1),all];
 const codes=[],evidence=[];
 for(let d=1;d<=16;d++){
    let positions=d<=8?base[d-1]:all.concat(base[d-9].map(x=>x+16));
    const n=positions.length,lower=[1,2,4,8].reduce((s,b)=>s+Math.ceil(d/b),0);
    need(new Set(positions).size===n&&lower===n,'Griesmer');
    const word=m=>positions.reduce((v,x,i)=>v+(parity(x&m)<<i),0),words=roles.map(word);
    need(Math.min(...all.map(m=>weight(word(m))))===d,'distance');
    let t=(d-1)>>1,volume=1,coefficient=1;
    for(let j=1;j<=t;j++){coefficient=coefficient*(n+1-j)/j;volume+=coefficient}
    codes.push({distance:d,columns:positions,correct:t,accepted:11*volume,total:2**n});
    if(d<3||d>6)continue;
    let verified=0,correct=0,beyond_wrong=0,beyond_reject=0,rejected_unused=0,joint=0;
    for(let v=0;v<2**n;v++){
       let dist=words.map(x=>weight(x^v)),nearest=Math.min(...dist),chosen=nearest<=t?dist.indexOf(nearest):-1;
       need(chosen===-1||dist.filter(k=>k<=t).length===1,'decoder');
       if(chosen!==-1)joint++;
       for(let [j,a]of dist.entries()){
          if(a<=t){verified++;correct+=+(j===chosen)}
          else if(a===t+1){beyond_wrong+=+(chosen!==-1);beyond_reject+=+(chosen===-1)}
       }
    }
    for(let m of [0,12,13,14,15])rejected_unused+=+(Math.min(...words.map(y=>weight(y^word(m))))>t);
    need(joint===11*volume&&verified===correct&&verified===joint&&rejected_unused===5,'coverage');
    evidence.push({d,n,t,verified,correct,beyond_wrong,beyond_reject,rejected_unused})
 }
 return {archives,numeric_banks:banks.size,sources:sources.size,differences:touched.size,codes,evidence}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(addressStudy(map,read))+'\n',{flag:'wx'});
