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
 total+=size;if(total>12000000)throw Error('aggregate');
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
const partInflate=(raw,len,partial)=>{let n=raw.length,pos=0;if(len<0||len>40000000)throw Error('length');let out=new Uint8Array(len),j=0,bit=pos*8;
const take=k=>{let b=bit>>3,y=(raw[b]|raw[b+1]<<8|raw[b+2]<<16)>>(bit&7);bit+=k;return y&((1<<k)-1)};
const huff=ls=>{let mx=Math.max(...ls),a=new Int32Array(1<<mx),cum=0;for(let i=1;i<=mx;i++){cum*=2;for(let q=0;q<ls.length;q++)if(ls[q]==i){let r=cum++,w=0;for(let l=0;l<i;l++){w=w*2+(r&1);r>>=1}for(let k=w;k<a.length;k+=1<<i)a[k]=q*16+i}}
return ()=>{let i=a[take(mx)];if(!i)throw Error("bad code");bit+=i%16-mx;return i>>4}}
let last=0;while(!last){if(partial&&bit===n*8)return out.subarray(0,j);if(bit>=n*8||j>=len)throw Error("end");last=take(1);let typ=take(2);if(!typ){bit=(bit+7)&~7;let z=take(16),v=take(16);if(z+v!==65535)throw Error("bad block");if(j+z>len||bit+8*z>n*8)throw Error("overshoot");while(z-->0)out[j++]=take(8);continue}
let lit,dis;if(typ===1){lit=huff(Array.from({length:288},(_,k)=>k<144?8:k<256?9:k<280?7:8));dis=huff(Array(32).fill(5))}else if(typ===2){let a=257+take(5),b=1+take(5),c=4+take(4),ls=Array(19).fill(0),seq=[];for(let i=0;i<c;i++)ls[[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15][i]]=take(3);let nxt=huff(ls);while(seq.length<a+b){let f=nxt();if(f<16)seq.push(f);else{let val=f==16?seq.at(-1):0,n=f==16?3+take(2):f==17?3+take(3):11+take(7);while(n-->0)seq.push(val)}}lit=huff(seq.slice(0,a));dis=huff(seq.slice(a))}else throw Error("type")
for(;;){if(j>len||bit>=n*8)throw Error("overrun");let x=lit();if(x<256)out[j++]=x;else if(x===256)break;else{let l=x-257,more=(l>>2)-1;let r=l<8?l+3:l===28?258:3+((4+(l%4))<<more)+take(more),d=dis(),de=(d>>1)-1;let step=d<4?1+d:1+((2+(d&1))<<de)+take(de);if(step>j)throw Error("bad offset");while(r-->0){out[j]=out[j-step];j++}}}}
need(!partial&&Math.ceil(bit/8)===n&&j<=len,'suffix end');return out.subarray(0,j)
};
function sliceParts(map,read,m,index,end){
 let size=m.parts.slice(index,end).reduce((a,z)=>a+z.size,0),raw=new Uint8Array(size),pos=0;
 for(let i=index;i<end;i++){
   let oid=map['P'+(7461+i)],z=checked(read(oid),oid),u=m.parts[i];
   need(z.length===u.size&&digest(z)===u.sha256,'part');
   raw.set(z,pos);pos+=z.length
 }
 need(pos===size,'part set');return raw
}
function partialMembers(map,read,m){
 need(!map.P7485&&m.parts.length===47,'missing part 024');
 const a=sliceParts(map,read,m,0,24),b=sliceParts(map,read,m,25,47);
 need(a[0]===31&&a[1]===139&&a[2]===8&&a[3]===0,'gzip header');
 let stop=450000*23+438256,start=14013;
 function block(v,i){let n=v[i+1]+256*v[i+2];need(v[i]===0&&v[i+3]+256*v[i+4]+n===65535,'stored block');return i+5+n}
 need(block(a,23*450000+421850)===stop&&block(b,block(b,start))===46799,'restart');
 let pre=partInflate(a.subarray(10,stop),12000000,true),post=partInflate(b.subarray(start,b.length-8),12000000,false);
 let full=new DataView(b.buffer).getUint32(b.length-4,true);
 need(full===21422080&&pre.length+post.length<full,'span');
 // Only inspect complete, aligned tar members. Require the independent SHA256 for each.
 let files=Object.create(null),side=[];
 for(let [bytes,offset]of [[pre,0],[post,full-post.length]]){
   let count=0;
   for(let i=(512-offset%512)%512;i+512<=bytes.length;i+=512){
      if(bytes[i+257]!==117||bytes[i+258]!==115||bytes[i+259]!==116||bytes[i+260]!==97||bytes[i+261]!==114)continue;
      const get=(k,n)=>String.fromCharCode(...bytes.subarray(i+k,i+k+n)).split('\0')[0];
      const key=get(0,100),kind=get(156,1);
      if(kind==='x')continue;
      need(kind==='0'||kind==='','member');
      if(!Object.hasOwn(m.files,key))continue;
      let n=parseInt(get(124,12),8),sum=0;
      for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
      need(parseInt(get(148,8),8)===sum&&n>=0&&n<=3000000,'tar header');
      if(i+512+n>bytes.length)continue;
      let data=bytes.slice(i+512,i+512+n),hash=digest(data);
      need(hash===m.files[key]&&!Object.hasOwn(files,key),'tar SHA');
      files[key]={hash,size:n,data:key.endsWith('.json')?JSON.parse(utf(data)):unpack(data).tensors};count++
   }
   side.push({size:bytes.length,members:count})
 }
 return {all:files,side,full,missing:Object.keys(m.files).filter(x=>!files[x])}
}
const seeds=['137','311','557'],arms=['financial','smooth','lif','sdpa_matched','sdpa_width'];
const mods=['visual','audio','text'],length=17,n=1311,dev=1147,parts=[17*n,17*n,8218];
const byMode=f=>mods.map((_,i)=>f(i));
function analyze(data,terminal){
 const rows=terminal.rows,choices=terminal.primary;
 const test={},development={},masks=[new Uint8Array(n*17),new Uint8Array(dev*17)];
 let totals={endpoints:0,stored_floats:0,table_floats:0,trained_floats:0,test_values:0,dev_values:0,worst_nll:0,worst_dev:0};
 for(let [k,x]of Object.entries(rows)){
    const wt=data[k+'.npz'].data,a=data[k+'-original-test.npz'],b=data[k+'-dev.npz'].data;
    if(a){need(a.hash===x.scores,'scores');test[k]=a.data}
    else need(k==='sdpa_matched-557-time60','unexpected missing');
    development[k]=b;
    let count=0;
    for(let [key,v]of Object.entries(wt)){
       need(v.k==='<f4','weight dtype');
       totals.stored_floats+=v.arr.length;
       if(key.endsWith('.table'))totals.table_floats+=v.arr.length;
       else{count+=v.arr.length;totals.trained_floats+=v.arr.length}
    }
    need(count===x.params,'parameter count '+k+' '+count+' '+x.params);
    for(let [j,v]of [a?.data,b].entries()){
       if(!v)continue;
       const m=j?dev:n;
       need(v.logp.k==='<f4'&&v.logp.dims.join(',')===(m*3)+',17','logp');
       let p=v.logp.arr,mask=masks[j];need(p.every(x=>x<=0),'logp range');
       for(let i=0;i<17*m;i++)if(p[2*17*m+i]!==0)mask[i]=1
    }
    if(a)for(let t of ['generated','teacher_choice'])need(a.data[t].k==='<i2'&&a.data[t].dims.join(',')==='3933,17','choice');
    totals.endpoints++
 }
 const devCount=masks[1].reduce((a,b)=>a+b,0);
 need(masks[0].reduce((a,b)=>a+b,0)===8218,'mask');
 for(let [k,x]of Object.entries(rows)){
    for(let [j,v]of [test[k],development[k]].entries()){
       if(!v)continue;
       let m=j?dev:n;
       for(let t=0;t<3;t++){
           let tokens=t===2?(j?devCount:8218):17*m,s=0;
           for(let i=0;i<m*17;i++)s-=v.logp.arr[t*m*17+i];
           let loss=s/tokens,e=Math.abs(loss-(j?x.valid:x.nll)[t]);
           let tag=j?'worst_dev':'worst_nll';totals[tag]=Math.max(totals[tag],e);
           totals[j?'dev_values':'test_values']+=tokens
       }
    }
 }
 need(totals.worst_nll<1e-7&&totals.worst_dev<1e-7,'NLL '+totals.worst_nll+' '+totals.worst_dev);
 const group={},choice=(arm,s)=>choices[arm][s];
 for(let arm of arms){
    let picked=seeds.map(s=>choice(arm,s)).filter(k=>test[k]),selected=picked.map(k=>rows[k]);
    need(selected.every(x=>x.chosen),'primary');
    let drops=byMode(t=>{
       let total=0,agree=0,first=0,same=0,cert=0,impossible=0,firstMismatch=Array(18).fill(0);
       for(let k of picked){
          const z=test[k],p=z.logp.arr,g=z.generated.arr,u=z.teacher_choice.arr;
          for(let i=0;i<n;i++){
             let ok=true,can=true,strong=true,where=17;
             for(let j=0;j<17;j++){
                if(t<2?j===16:!masks[0][17*i+j])continue;
                let q=(t*n+i)*17+j;total++;
                if(p[q]<=-Math.LN2)strong=false;
                if(p[q]<-Math.log(90))can=false;
                if(g[q]===u[q])agree++;else {ok=false;if(j===0)first++;if(where===17)where=j}
             }
             if(ok)same++;if(strong)cert++;if(!can)impossible++;firstMismatch[where]++
          }
       }
       return {sequences:n*picked.length,tokens:total,matched_tokens:agree,first_mismatch:first,identical_prefix:same,all_prob_gt_half:cert,any_prob_lt_uniform:impossible,firstMismatch}
    });
    group[arm]={selected:picked.map(k=>k.split('-').slice(-2).join('-')),params:selected[0].params,avg_nll:byMode(t=>avg(selected.map(x=>x.nll[t]))),reported_token_acc:byMode(t=>avg(selected.map(x=>x.modalities[t].greedy_token_acc))),reported_exact:byMode(t=>selected.reduce((s,x)=>s+Math.round(n*x.modalities[t].greedy_exact),0)),reported_cut:selected.every(x=>x.cut)?byMode(t=>avg(selected.map(x=>x.cut[t]))):null,teacher_vs_free:drops}
 }
 const blend={};
 for(let arm of arms)for(let other of arms){
    if(arm===other||arm!=='financial'&&!(arm==='sdpa_matched'&&other==='sdpa_width'))continue;
    blend[arm+'__'+other]=byMode(t=>{
       let derivative=0,small=0,half=0,win=0,actual=0;
       let seedSlope=[];
       for(let s of seeds){
          if(!test[choice(arm,s)]||!test[choice(other,s)])continue;
          let a=test[choice(arm,s)].logp.arr,b=test[choice(other,s)].logp.arr,slope=0;
          for(let i=0;i<n*17;i++){
             if(t===2&&!masks[0][i])continue;
             let q=t*n*17+i,f=a[q]-b[q],d=Math.exp(f)-1;
             slope-=d;small+=Math.log1p(d/16);half+=Math.log1p(d/2);
             if(f>0)win++;actual++
          }
          derivative+=slope;seedSlope.push(slope/parts[t])
       }
       need(actual===parts[t]*seedSlope.length,'tokens');
       return {derivative:derivative/actual,slope_per_seed:seedSlope,gain_sixteenth:small/actual,gain_half:half/actual,better_count:win,total:actual}
    })
 }
 return {totals,group,blend}
}
function trifold(map,read){
 const {r,h}=readRecords(map,read),out={};
 for(let [i,p,z]of [[9179,9185,9188],[9180,9181,9183]]){
    const m=r[i],panel=r[p],a=i===9179;
    let g=a?partialMembers(map,read,m):archive(map,read,m,7508,76,33781836,199);
    if(a){
       need(g.missing.length===1&&g.missing[0]==='sdpa_matched-557-time60-original-test.npz','partial');
       out.breakdown={unavailable:'P7485',expected_size:m.parts[24].size,expected_sha256:m.parts[24].sha256,missing:g.missing,side:g.side}
    }
    need(h[p]===r[z].seal&&Object.keys(panel).every(v=>panel[v]===m.files[v]),'manifest');
    for(let j=p;j<=z+1;j++)need(Object.values(m.files).includes(h[j]),'related archive');
    out[a?'original':'paired']={bytes:g.plain||g.full,...analyze(g.all,r[z])}
 }
 let a=r[9179].files,b=r[9180].files;
 const both=Object.keys(a).filter(k=>a[k]===b[k]);
 out.repeated_members=both.length;out.repeated_test=both.filter(k=>k.endsWith('-original-test.npz')).length;
 return out
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(trifold(map,read))+'\n',{flag:'wx'});
