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

const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,'0')).join('');
const peak=(x,y)=>x.reduce((s,v,i)=>Math.max(s,Math.abs(v-y[i])),0);
function nativeReview(map,read,r,h){
 function bin(i){let b=map['P'+i];return checked(read(b),b)}
 const candidate=bin(10348),wire=bin(10349),prediction=bin(10347);
 const readout=bin(1908),parent=bin(1909),parts=r[99].candidate.files;
 for(let [a,q]of [[parent,'base'],[readout,'weights']]){
    const z=parts.find(v=>v.role===q);need(z.bytes===a.length&&digest(a)===z.sha256,'handoff')
 }
 need(r[98].feature_sha256===h[101]&&r[100].sha256===digest(parent),'calibration');
 const base=central(parent);need(base.some(t=>t.name.endsWith('data.pkl')),'torch zip');
 const w=unpack(readout).tensors.weight;need(w.dims.join()==='41,3'&&r[101].scale.length===41,'linear handoff');
 const old=zipReplay(parent,k=>/^archive\/data\/\d+$/.test(k));
 const header=(b,n)=>String.fromCharCode(...b.subarray(0,n));
 need(header(candidate,8)==='HCSNQ001'&&candidate.length===1526&&digest(candidate)===r[557].bytes_digest,'candidate');
 need(header(wire,29)==='hepta.pft.boundary-handoff.v1'&&wire.length===639&&hex(wire.slice(415,447))===digest(candidate),'wire');
 need(header(prediction,8)==='HCSNPI01'&&prediction.length===1372,'prediction');
 let alt=new DataView(prediction.buffer,prediction.byteOffset),cv=new DataView(candidate.buffer,candidate.byteOffset);
 need(cv.getUint32(20)===166&&cv.getUint32(16)===7&&alt.getUint32(8)===32,'count');
 const F=Array.from({length:166},(_,j)=>cv.getFloat64(198+8*j,true));
 const distinct=Array.from({length:166},(_,j)=>alt.getFloat64(44+8*j,true));
 need([...F,...distinct].every(Number.isFinite),'finite');
 const pins=r[560].source_pins,db={};
 for(let [key,i]of [['HOLDOUT_16',2759],['HOLDOUT_64',2760],['TARGETS',2761],['TEACHER_FOR_VERIFICATION_ONLY',2762]]){
   let q=bin(i);need(digest(q)===pins['qualification/'+key+'.npz'],'pinned');
   db[key]=unpack(q).tensors
 }
 const T=[];let owners=new Set(r[559].owners.flatMap(v=>v.indices));
 need(owners.size===166&&Math.min(...owners)===0&&Math.max(...owners)===165,'ownership');
 for(let [i,a]of r[559].arrays.entries()){
    const at=128+10*i,t=db.TEACHER_FOR_VERIFICATION_ONLY[a.name];
    need(t.k==='<f8'&&t.dims.join()===a.shape.join()&&a.offset===T.length&&a.count===t.arr.length,'layout');
    need(cv.getUint16(at)===t.dims.length&&cv.getUint16(at+2)===t.dims[0]&&cv.getUint16(at+4)===(t.dims[1]??1)&&cv.getUint32(at+6)===a.count,'descriptor');
    T.push(...t.arr)
 }
 const errs=peak(F,T);need(errs===r[561].parameter_edit_linf_against_base,'parameter error');
 function changed(a,b,round){return a.filter((x,i)=>round(x)!==round(b[i])).length}
 const grid={};
 for(let p of [20,24,28,32,36,40,44,48])grid[p]=changed(F,T,x=>Math.round(x*2**p));
 const rows=[];
 for(let n of [16,64]){
    const d=db['HOLDOUT_'+n],truth=d.target_logits.arr,obs=d.actual_logits.arr;
    need(truth.length===120&&obs.length===120&&d.inputs.dims.join()==='12,'+n+',5','held shape');
    const ab=peak(d.target_boundaries.arr,d.actual_boundaries.arr),ag=peak(truth,obs);
    let gap=Infinity,same=0;
    for(let i=0;i<12;i++){
       let order=Array.from({length:10},(_,j)=>10*i+j);
       order.sort((u,v)=>truth[v]-truth[u]);let [p,q]=order;
       gap=Math.min(gap,truth[p]-truth[q]);order.sort((u,v)=>obs[v]-obs[u]);
       same+=+(order[0]===p)
    }
    rows.push({n,ab,ag,gap,same});
 }
 return {archived_affine:{shape:w.dims,weight_sha256:digest(readout),data_blocks:Object.keys(old.out).length,pickle_read:false},
     candidate:{sha256:digest(candidate),parameters:F.length,bytes:candidate.length,wire_bytes:wire.length,
         numerical_changes:changed(F,T,x=>x),peak_error:errs,changes_at_fractional_bits:grid,held:rows,
         distinct_native_prediction_header:header(prediction,8),prediction_sha256:digest(prediction),
         activation_in_receipt:r[561].positive.activation_executed}}
}

function get_archive(i,map,read,r){
 function raw(j){const oid=map['P'+j],v=checked(read(oid),oid);
  const m=j===4643?r[120].transport_files['audit.json.gz']:r[81].files.find(x=>x.git_blob===oid);
  need(m&&m.bytes===v.length&&m.sha256===digest(v),'container '+j);return v}
 let z;
 if(i===4635||i===4637){
    const m=r[i===4635?103:106];z=new Uint8Array(m.compressed_bytes||m.archive_bytes);
    let pos=0;
    for(let [k,u]of m.members.entries()){
       let b=raw(i+k);need(u.offset===pos&&u.bytes===b.length&&u.sha256===digest(b),'segments');
       z.set(b,pos);pos+=b.length
    }
    need(pos===z.length&&digest(z)===(m.compressed_sha256||m.archive_sha256),'reassembly')
 }else z=raw(i);
 need(z.length<1400000&&new DataView(z.buffer,z.byteOffset).getUint32(z.length-4,true)<=3500000,'compressed limits');
 const data=gzip(z);
 if(i===4635)need(digest(data)===r[103].uncompressed_sha256&&digest(data)===r[105].raw.sha256,'horizon');
 if(i===4637)need(digest(z)===r[108].bundle_sha256,'intervention');
 if(i===4641)need(digest(z)===r[109].gzip.sha256,'final');
 if(i===4642)need(digest(z)===r[117].sha256,'ring');
 return data
}
function subset(w){
 const d=Object.create(null);let i=0;
 while(i+512<=w.length&&w[i]){
    const s=(j,n)=>String.fromCharCode(...w.subarray(i+j,i+j+n)).split('\0')[0],k=s(0,100),n=parseInt(s(124,12),8),t=s(156,1);
    let check=0;
    for(let j=0;j<512;j++)check+=j>=148&&j<156?32:w[i+j];
    need(check===parseInt(s(148,8),8)&&n>=0&&i+512+n<=w.length&&['0','5','x',''].includes(t),'tar framing');
    if((t==='0'||!t)&&(/^evidence\/n(?:8|32|64).+\.npz$/.test(k)||k==='evidence/RESULTS.json')){
      need(!Object.hasOwn(d,k)&&!k.includes('..')&&n<500000,'known item');
      const b=w.slice(i+512,i+512+n);
      d[k]={hash:digest(b),item:k.endsWith('.npz')?unpack(b).tensors:JSON.parse(utf(b))}
    }
    i+=512*(1+Math.ceil(n/512))
 }
 need(w.subarray(i).every(x=>x===0),'tar padding');return d
}
function intervention(w,r){
 const data=subset(w),summary=data['evidence/RESULTS.json'].item;
 need(summary.rows.length===9&&Object.keys(data).length===10,'branches');
 const out=[],fields=['intact','deleted','shuffled'];let maxCE=0;
 for(let row of summary.rows){
   const k=row.parent.id,m=data['evidence/'+k+'.npz'],a=m.item,y=a.labels.arr,u={};
   need(m.hash===row.prediction_sha256&&a.labels.dims.join()==='512'&&y.every(t=>t===0||t===1),'binary labels');
   const paths=[];
   for(let f of fields){
      const v=a[f],q=v.arr;need(v.dims.join()==='12,512,2','logits');
      const right=[],loss=[];
      for(let t=0;t<12;t++){
        let c=0,l=0;
        for(let i=0;i<512;i++){
            const j=2*(t*512+i),d=q[j+1]-q[j];c+=+(Number(d>0)===y[i]);
            l+=Math.log1p(Math.exp(y[i]?-d:d));
        }
        right.push(c);loss.push(l/512)
      }
      const score=row.metrics[f];
      need(score.accuracy===right[11]/512,'saved accuracy');
      maxCE=Math.max(maxCE,Math.abs(score.cross_entropy-loss[11]));
      u[f]=right[11];paths.push(right)
   }
   out.push({width:row.parent.neurons,seed:row.parent.seed,...u,counts:paths})
 }
 let total=fields.map(k=>out.reduce((s,q)=>s+q[k],0));
 for(let [j,k]of fields.entries())need(Math.abs(total[j]/4608-r[108].overall_mean[k+'_accuracy'])<1e-12,'intervention mean');
 return {total,rows:out,maxCE}
}
function ring(w){
 const data=subset(w),summary=data['evidence/RESULTS.json'].item;
 need(summary.rows.length===9&&Object.keys(data).length===46,'ring groups');
 return summary.rows.map(row=>{
   const a=data['evidence/'+row.parent+'/SOLUTIONS.npz'].item;
   const y=a.full.arr;
   let peers=0;
   for(let j=0;j<4;j++){
      let t=data['evidence/'+row.parent+'/ring/peer'+j+'/candidate.npz'].item.weight;
      need(t.arr.length===y.length,'weight shape');
      peers=Math.max(peers,peak(t.arr,a.peer.arr))
   }
   return {shape:a.full.dims,compressed:peak(y,a.compressed.arr),ring:peak(y,a.peer.arr),peers,
      equal:peak(y,a.naive_equal.arr),weighted:peak(y,a.naive_weighted.arr)}
 })
}
function horizon(q,r){
 const totals={};let maxAct=0,n=0;
 for(let group of q.groups)for(let item of group.episodes){
    let base=item.methods.full_riccati;
    maxAct=Math.max(maxAct,peak(base.actions.flat(Infinity),item.methods.pft_compressed.actions.flat(Infinity)));
    for(let [m,row] of Object.entries(item.methods)){
       const z=row.objective;
       need(Math.abs(z.total-z.task-z.retention-z.effort)<1e-10,'loss');
       (totals[group.width+'_'+m]??=[]).push(z);n++
    }
 }
 for(let registered of r[105].group_means){
    const rows=totals[registered.width+'_'+registered.method];
    need(rows.length===registered.episodes,'horizon rows');
    for(let v of ['total','task','retention','effort'])need(Math.abs(avg(rows.map(x=>x[v]))-registered[v])<1e-12,'horizon mean');
 }
 return {n,maxAct,totals:Object.fromEntries(Object.entries(totals).map(([k,v])=>[k,avg(v.map(x=>x.total))]))}
}
function linear(q){
 const s=q.results;
 return {count:s.lq_cases.length,
         compressed:Math.max(...s.lq_cases.map(x=>peak(x.full_actions.flat(Infinity),x.compressed_actions.flat(Infinity)))),
         condensed:Math.max(...s.lq_cases.map(x=>peak(x.full_actions.flat(Infinity),x.condensed_actions.flat(Infinity)))),
         pooled:s.normal_cases.map(x=>['sharded','rls','local_average','weighted_average'].map(k=>peak(x.pooled.flat(Infinity),x[k].flat(Infinity))))}
}
function pftPanels(map,read,r){
 const a=i=>get_archive(i,map,read,r),obj=i=>JSON.parse(utf(a(i)));
 return {linear:[linear(obj(4640)),linear(obj(4641))],horizon:horizon(obj(4635),r),
   intervention:intervention(a(4637),r),ring:ring(a(4642)),earlier_gate:obj(4643).circuit_confirmation.full_confirmation_admission}
}
function finStudy(map,read){let {r,h}=readRecords(map,read);return {native:nativeReview(map,read,r,h),panels:pftPanels(map,read,r)}}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(finStudy(map,read))+'\n',{flag:'wx'});
