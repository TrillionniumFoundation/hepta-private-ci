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
function zipRead(map,read,m,start,parts,bytes,files){
 const raw=new Uint8Array(bytes);let pos=0;
 need(m.archive_bytes===bytes&&m.parts.length===parts&&Object.keys(m.members).length===files,'size');
 for(let [i,[name,len,sha]] of m.parts.entries()){
    const oid=map['P'+(start+i)],b=checked(read(oid),oid);
    need(name===String(i).padStart(4,'0')+'.part'&&b.length===len&&digest(b)===sha,'part '+i);
    raw.set(b,pos);pos+=len
 }
 need(pos===bytes&&digestLarge(raw)===m.archive_sha256,'archive');
 let entries=central(raw),out=Object.create(null);
 need(entries.length===files,'entries');
 for(let t of entries){
    let [len,sha]=m.members[t.name],u=raw.subarray(t.off,t.off+t.length),data=t.m===8?inflate(u,t.size,t.crc):u.slice();
    need(len===data.length&&digest(data)===sha,'file');
    if(t.name.endsWith('.npy'))out[t.name]=parseNPY(data);
    else if(t.name.endsWith('.npz'))out[t.name]=unpack(data).tensors;
    else if(t.name.endsWith('.json'))out[t.name]=JSON.parse(utf(data));
    else throw Error('kind')
 }
 return out
}
// Operate on exact dyadic differences of archived binary64 values.
function exactRank(a,b){
 const v=new DataView(new ArrayBuffer(8));
 function dyad(x){
    v.setFloat64(0,x,true);const u=v.getBigUint64(0,true),e=Number((u>>52n)&2047n);
    let m=u&((1n<<52n)-1n);if(e)m+=1n<<52n;
    return [(u>>63n)?-m:m,e?e-1:0]
 }
 const x=Array.from(a,dyad),y=Array.from(b,dyad);
 const min=Math.min(...x.concat(y).filter(z=>z[0]).map(z=>z[1]));
 const integer=([m,e])=>m?m<<BigInt(e-min):0n;
 let rows=a.length/12,p=Array.from({length:rows},(_,j)=>Array.from({length:12},(_,k)=>integer(x[12*j+k])-integer(y[12*j+k]))),d=1n,r=0;
 for(let k=0;k<12;k++){
    let f=r;while(f<rows&&p[f][k]===0n)f++;
    if(f===rows)continue;
    [p[r],p[f]]=[p[f],p[r]];let pivot=p[r][k];
    for(let i=r+1;i<rows;i++)for(let j=k+1;j<12;j++){
        let t=p[i][j]*pivot-p[i][k]*p[r][j];need(t%d===0n,'division');p[i][j]=t/d
    }
    d=pivot;r++
 }
 return r
}
// Column-pivoted orthogonal projection. Reconstruct original differences to report the actual residual.
function width(a,b){
 const m=a.length/12,c=12,cols=Array.from({length:c},(_,k)=>Array.from({length:m},(_,i)=>a[i*c+k]-b[i*c+k]));
 const dot=(x,y)=>x.reduce((s,v,i)=>s+v*y[i],0);
 const norm=Math.sqrt(cols.reduce((s,y)=>s+dot(y,y),0)),rank=exactRank(a,b);
 if(norm===0)return {rank,width:0,norm,frac:0};
 const basis=[],work=cols.map(z=>z.slice());
 function residual(){
    let r=0;
    for(const x of cols){
       let v=x.slice();for(const y of basis){let z=dot(x,y);for(let i=0;i<m;i++)v[i]-=z*y[i]}
       r+=dot(v,v)
    }
    return Math.sqrt(r)/norm
 }
 for(let j=0;j<c;j++){
    const f=work.map(y=>dot(y,y)),u=Math.max(...f),v=work[f.indexOf(u)].slice();
    for(const y of basis){let z=dot(v,y);for(let i=0;i<m;i++)v[i]-=z*y[i]}
    let l=Math.sqrt(dot(v,v));if(l===0)break;
    const q=v.map(x=>x/l);basis.push(q);
    for(let x of work){let z=dot(x,q);for(let i=0;i<m;i++)x[i]-=z*q[i]}
    let frac=residual();if(frac<=1e-6)return {rank,width:basis.length,norm,frac}
 }
 return {rank,width:c,norm,frac:0}
}
function inspectWeights(states,r){
 const result={},methods=['joint','receiver','bp','lora','ridge','wrong','lm_joint','lm_receiver','lbfgs'],arches=['literal','smooth'],seeds=[271,577,911],rungs=[3,15,60],npz=new Set();
 function get(k){npz.add(k);let v=states[k];for(let a of Object.values(v))need(a.k==='<f8','state dtype');return v}
 let total=0,onlyHead=0,duplicates={};
 for(let arch of arches)for(let seed of seeds){
    let base=arch+'_'+seed+'/',parent=get(base+'parent.npz'),traces=new Set();
    need(parent.encoder.dims.join(',')==='16,12'&&parent.W.dims.join(',')==='12,12','shape');
    for(let method of methods)for(let rung of rungs){
      const k=base+method+'_'+rung+'.npz',state=get(k);
      traces.add(r[8484].members[k][1]);total++;
      if(method==='ridge'){
         need(state.w.dims.join(',')==='96,10'&&state.mean.arr.length===96&&state.scale.arr.length===96,'ridge');onlyHead++;continue
      }
      const g=result[arch+'/'+method]??={};
      for(let [name,orig]of [['sender',parent.encoder],['receiver',parent.W]]){
         need(state[name].dims.join(',')===orig.dims.join(','),'shape');
         const v=width(state[name].arr,orig.arr),q=g[name]??={rank:[],width:[],rel:[],error:[]};
         const norm=Math.sqrt(orig.arr.reduce((s,x)=>s+x*x,0));
         q.rank.push(v.rank);q.width.push(v.width);q.rel.push(v.norm/norm);q.error.push(v.frac)
      }
    }
    duplicates[arch+'/'+seed]=traces.size
 }
 const words=Array.from(npz).reduce((s,k)=>s+Object.values(states[k]).reduce((x,a)=>x+a.arr.length,0),0);
 return {total,onlyHead,words,states:npz.size,unique_nonparent_by_group:duplicates,order:'seed 271,577,911 then rung 3,15,60',result}
}
// Each input double is exact in units of 2^-1074. Compute the last global Q24 mix
// preserving every original winner under lowest-index tie breaking.
const unit=1<<24,dv64=new DataView(new ArrayBuffer(8));
function exact(v){
 dv64.setFloat64(0,v,true);let bits=dv64.getBigUint64(0,true),exp=Number(bits>>52n&2047n),m=bits&((1n<<52n)-1n);
 need(exp!==2047,'finite');
 if(exp)m=(m+(1n<<52n))<<BigInt(exp-1);
 return bits>>63n?-m:m
}
const select=(a,k)=>{let b=0;for(let j=1;j<10;j++)if(a[k+j]>a[k+b])b=j;return b};
function cap(old,edit){
 let q=BigInt(unit);
 for(let k=0;k<old.length;k+=10){
    const w=select(old,k),orig=exact(old[k+w]),top=exact(edit[k+w]);
    for(let j=0;j<10;j++)if(j!==w){
      const strict=j<w,final=top-exact(edit[k+j]);if(final>0n||final===0n&&!strict)continue;
      const start=orig-exact(old[k+j]),den=start-final;
      need(den>0n&&start>=0n&&(!strict||start>0n),'start');
      const limit=((start<<24n)-(strict?1n:0n))/den;
      if(limit<q)q=limit
    }
 }
 return Number(q)
}
function winner(old,edit,k,q){
 if(q===0)return select(old,k);
 if(q===unit)return select(edit,k);
 let a=BigInt(unit-q),b=BigInt(q),best=0,score=exact(old[k])*a+exact(edit[k])*b;
 for(let j=1;j<10;j++){let x=exact(old[k+j])*a+exact(edit[k+j])*b;if(x>score){score=x;best=j}}
 return best
}
function coverage(t){
 const n=t.dims[0],bytes=t.data.length/n,ids=new Map(),bins=[],freq=[];
 // Opaque equality only. Group keys never leave this function.
 for(let j=0;j<n;j++){
    let key=String.fromCharCode(...t.data.subarray(j*bytes,(j+1)*bytes)),i=ids.get(key);
    if(i===undefined){i=ids.size;ids.set(key,i);freq.push(0)}
    bins.push(i);freq[i]++
 }
 return {bins,freq}
}
function score(old,edit,q,meta,isOld){
 const bins=meta.groups.bins,n=meta.y.length;
 need(old.length===n*10&&edit.length===n*10,'size');
 const values=Array.from({length:3},()=>new Float64Array(meta.groups.freq.length));
 let changed=0,moved=0,regressed=0,recovered=0,next=0;
 for(let i=0;i<n;i++){
    const k=i*10,o=select(old,k),e=select(edit,k),s=winner(old,edit,k,q),y=meta.y[i],g=bins[i];
    if(s!==o)moved++;
    if(isOld){
       if(o!==e)changed++;
       if(o===y&&e!==y)regressed++;
       if(o!==y&&e===y)recovered++;
       if(q<unit&&winner(old,edit,k,q+1)!==o)next++
    }
    if(o===y)values[0][g]++;
    if(e===y)values[1][g]++;
    if(s===y)values[2][g]++
 }
 if(isOld)need(moved===0&&(q===unit||next>0),'maximality');
 const acc=values.map(v=>avg(Array.from(v,(x,j)=>x/meta.groups.freq[j])));
 return {acc,changed,moved,regressed,recovered,next}
}
function inspectScores(db,r){
 const info=db['schema.json'],entries=info.entries,m=r[8481].members;
 let seen=new Set(),tot=0;
 for(const [k,v]of Object.entries(entries)){
    if(k!=='complete.json')need(v.sha===db['complete.json'][k],'schema');
    if(v.copied)need(m[k][1]===v.sha,'copied');
    if(v.members)for(let [_,h]of v.members){
       need(m['arrays/'+h+'.npy'][1]===h,'array sha');seen.add(h);tot++
    }
 }
 need(tot-seen.size===info.duplicate_arrays,'duplicates');
 const get=k=>Object.fromEntries(entries[k+'.npz'].members.map(([name,h])=>[name,db['arrays/'+h+'.npy']]));
 const t=get('targets'),parts=['old','A','B','C'],seeds=[271,577,911],meta={};
 for(let d of parts){
    const y=t[d+'_y'].arr,groups=coverage(t[d+'_speaker']);
    need(y.length===groups.bins.length&&y.every(x=>x>=0&&x<10),'labels');meta[d]={y,groups}
 }
 const teams={},aggregate={},checks={schema_members:tot,distinct_arrays:seen.size,candidate_states:0,anchors:0,zero_dose:0,full_dose:0,tiny_dose:0,next_nonempty:0,old_changes:0,regressions:0,recoveries:0,old_moves_post:0,other_moves_post:0,max_original_accuracy_error:0,selection_supported:r[8482].filter(x=>x.supported).length,quality_reported:r[8483].filter(x=>x.quality_gate).length};
 const cohorts=Object.fromEntries(parts.map(d=>[d,[meta[d].y.length,meta[d].groups.freq.length]]));
 for(let arch of ['literal','smooth'])for(let [si,seed]of seeds.entries()){
    let key=arch+'_'+seed,cur=get(key);
    for(let row of r[8483].filter(z=>z.arch===arch&&z.method!=='keep')){
       let code=row.method+'_'+row.rung,name=arch+'/'+code;
       let q=cap(cur.keep_0_old.arr,cur[code+'_old'].arr);
       let scores=parts.map((d,i)=>score(cur['keep_0_'+d].arr,cur[code+'_'+d].arr,q,meta[d],i===0));
       let keep=r[8483].find(z=>z.arch===arch&&z.method==='keep'&&z.rung===row.rung);
       let s=aggregate[name]??={q:[],changes:0,regressions:0,recoveries:0,old:[0,0,0],A:[0,0,0],B:[0,0,0],C:[0,0,0]};
       s.q.push(q);
       checks.anchors+=meta.old.y.length;checks.candidate_states++;if(q===0)checks.zero_dose++;if(q===unit)checks.full_dose++;if(q<unit/100)checks.tiny_dose++;
       for(let [j,d]of parts.entries()){
          const a=scores[j],expected=row.seed_accuracies[d][si],before=keep.seed_accuracies[d][si];
          checks.max_original_accuracy_error=Math.max(checks.max_original_accuracy_error,Math.abs(a.acc[1]-expected),Math.abs(a.acc[0]-before));
          for(let k=0;k<3;k++)s[d][k]+=a.acc[k]/3;
          if(j===0){
             checks.old_changes+=a.changed;checks.regressions+=a.regressed;checks.recoveries+=a.recovered;
             checks.old_moves_post+=a.moved;if(a.next)checks.next_nonempty++;
             s.changes+=a.changed;s.regressions+=a.regressed;s.recoveries+=a.recovered
          }else checks.other_moves_post+=a.moved
       }
    }
 }
 return {checks,cohorts,aggregate}
}
function finStudy(map,read){
 const {r}=readRecords(map,read);
 const states=zipRead(map,read,r[8484],5081,18,4507615,237);
 let right=inspectWeights(states,r);
 const db=zipRead(map,read,r[8481],4989,92,23884091,491);
 return {weights:right,effects:inspectScores(db,r)}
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
