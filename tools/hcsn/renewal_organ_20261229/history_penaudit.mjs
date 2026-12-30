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
}function assemble(map,read,start,count){
 let n=0,parts=[];for(let i=0;i<count;i++){let oid=map['P'+(start+i)],b=checked(read(oid),oid);n+=b.length;parts.push(b)}
 need(n<14000000,'group');
 let raw=new Uint8Array(n);n=0;
 for(let b of parts){raw.set(b,n);n+=b.length}
 return raw
}
const groups=[[2348,1],[2353,1],[7659,5],[7664,2],[7666,15],[7693,5],[7702,5]];
function numericOnly(bytes,keys){
 const members=zipReplay(bytes,k=>keys.includes(k.replace(/\.npy$/,'')));
 const result=Object.create(null);
 for(let k of keys){
    const t=parseNPY(members.out[k+'.npy'].bytes);
    need(t.arr&&t.arr.every(Number.isFinite),'numeric');result[k]=t.arr
 }
 return result
}
function best(z,i,n=10){
 let k=0;
 for(let j=1;j<n;j++)if(z[i*n+j]>z[i*n+k])k=j;
 return k
}
function phaseCross(map,read,y,r){
 const match={};
 for(let [x,seed]of [[7693,65003],[7702,65017]]){
    const archive=assemble(map,read,x,5),meta=r[9549].seeds.find(v=>v.seed===seed);
    need(meta.input_hashes['predictions.npz']===digest(archive),'shared input');
    const panel=meta.final_scores.filter(v=>v.split==='test'),key=v=>seed+'_'+v.arm+'_final_test_logits';
    const raw=numericOnly(archive,panel.map(v=>key(v)));
    let observed={};
    for(let v of panel){
       const a=raw[key(v)];
       need(a.length===34980&&v.n===3498&&y.length===3498,'full rows');
       const hits=y.reduce((s,t,i)=>s+(t===best(a,i)),0);
       observed[v.arm]=[hits,v.correct]
    }
    match[seed]=observed
 }
 return match
}const prior={"P7693":"cb79bb86eb55c6d169982f309f36cff2d5beb49c","P7694":"07cd5534f2f13bfd8497a46fda7c3d99d447cb00","P7695":"9120416947b2ef23412002ea6dfc492364cb4b7f","P7696":"4b25f9edf19ce67a425bd53c1ad034097244355f","P7697":"6e3a88e6d106ec3f26c3ef246f50febd489431fe","P7702":"6c9bcd7a683bc9f9b3e52ef84999762ee57624d9","P7703":"57a6c47bb1f589ac51f8c06e7d012341ae428dc3","P7704":"107fb86a60736a23606b625873550ebb5421d9cb","P7705":"9b9e8b5756d389dbe78299d0e77a95a7c76e12f1","P7706":"d1dd8489ac9245dab83211dd6f67e10daab2dc29"};
function evaluateArm(a,expected){
 const {pred:p,scores:z,y}=a;
 need(z.length===34980&&p.length===3498&&y.length===3498,'shape');
 let brier=0,hits=0;
 for(let i=0;i<3498;i++){
    need(y[i]>=0&&y[i]<10&&Number.isInteger(y[i])&&best(z,i)===p[i],'pred');
    hits+=p[i]===y[i];
    let sum=0;for(let k=10*i;k<10*i+10;k++)sum+=Math.exp(z[k]-z[10*i+p[i]]);
    for(let k=10*i;k<10*i+10;k++){
       let f=Math.exp(z[k]-z[10*i+p[i]])/sum;
       brier+=(f-Number(y[i]===k%10))**2
    }
 }
 brier/=3498;
 need(Math.abs(hits/3498-expected.acc)<1e-12&&Math.abs(brier-expected.brier)<1e-6,'score');
 return {hits,rate:hits/3498,brier,reported_gap:Math.abs(brier-expected.brier)}
}
function tableAlignment(r,map,read){
 const b=checked(read(map.P7593),map.P7593),inputs=r[9283];
 need(digest(b)===inputs.archives[0].sha256,'align archive');
 const v=zipReplay(b,k=>/^(?:107|211|431)\/raw\.npz$/.test(k));
 let out=[];
 for(const seed of [107,211,431]){
    const item=v.out[seed+'/raw.npz'];
    need(item.sha===inputs.rows.find(x=>x.seed===seed).raw_sha256,'align');
    let keys=['keep','direct','wronglabel','unconditional','bp'];
    const a=numericOnly(item.bytes,keys.flatMap(k=>[k+'_physical_error',k+'_correct',k+'_margin']));
    const results={};
    for(let k of keys){
       let err=a[k+'_physical_error'],score=a[k+'_correct'],baseline=a.keep_correct;
       let improved=0,fix=0,damage=0;
       for(let j=0;j<1000;j++){
          improved+=err[j]<a.keep_physical_error[j];
          fix+=score[j]&&!baseline[j];damage+=!score[j]&&baseline[j]
       }
       results[k]={mean_error:avg(err),accuracy:avg(score),margin:avg(a[k+'_margin']),improved,fix,damage}
    }
    out.push({seed,results})
 }
 return {bytes:b.length,rows:out}
}
function compactTorch(t){
 const items=zipReplay(t.bytes,k=>/^[^/]+\/data\/[0-9]+$/.test(k));
 const list=Object.entries(items.out).map(([k,v])=>[Number(k.split('/').pop()),v.sha,v.bytes.length]).sort((a,b)=>a[0]-b[0]);
 need(list.length&&list.every((u,j)=>u[0]===j),'storage ids');
 return list
}
function inventoryPen(map,read,r){
 let files=Object.create(null),total=0,ignored=0,eligible=0,sample=[];
 for(let j=7613;j<=7633;j++){
    let oid=map['P'+j],b=checked(read(oid),oid);
    total+=b.length;
    let q=zipReplay(b,k=>/^(107|211|431)\/(bp|direct|gru|keep|raw|rbf|shuffle)\/(fit\.json|predictions\.npz|selected\.pt|test\.json)$/.test(k));
    ignored+=q.count-Object.keys(q.out).length;
    for(let [k,v]of Object.entries(q.out)){
       need(!Object.hasOwn(files,k),'unique');files[k]=v;eligible++
    }
 }
 need(eligible===84,'complete');
 let rows=[],y,delta=0;
 for(const seed of [107,211,431]){
    let metrics={},arms={};
    for(let k of ['bp','direct','gru','keep','raw','rbf','shuffle']){
       const x=t=>files[seed+'/'+k+'/'+t],model=x('selected.pt'),scores=x('predictions.npz');
       const fit=JSON.parse(utf(x('fit.json').bytes)),test=JSON.parse(utf(x('test.json').bytes));
       need(fit.arm===k&&fit.seed===seed&&fit.selected_sha===model.sha&&test.predictions_sha===scores.sha,'links');
       const arrays=numericOnly(scores.bytes,['pred','scores','y']);
       if(!y)y=arrays.y;
       need(y.every((v,j)=>arrays.y[j]===v),'label order');
       let raw=compactTorch(model);
       const evaluation=evaluateArm(arrays,test.metric);
       delta=Math.max(delta,evaluation.reported_gap);
       metrics[k]={...evaluation,hidden:fit.hidden_delta,sites:fit.site_changes?.length,blocks:raw.length};
       arms[k]={model:model.sha,raw,archive:scores.sha,pred:arrays.pred,scores:arrays.scores,selected:fit.selected};
    }
    let comparisons={};
    for(let k of ['direct','bp','shuffle']){
       let a=arms.keep,t=arms[k];
       need(a.raw.length===t.raw.length,'layout');
       comparisons[k]={same_file:a.model===t.model,changed_storage:a.raw.filter((v,i)=>v[1]!==t.raw[i][1]).map(v=>v[0]),
          same_npz:a.archive===t.archive,different_scores:t.scores.filter((v,i)=>v!==a.scores[i]).length,
          different_top:t.pred.filter((v,i)=>v!==a.pred[i]).length,keep:t.selected===a.selected}
    }
    rows.push({seed,metrics,comparisons})
 }
 return {total,eligible,ignored,rows,delta,shared:phaseCross({...map,...prior},read,y,r)}
}
function finStudy(map,read){
 let {r}=readRecords(map,read);
 return {pen:inventoryPen(map,read,r),alignment:tableAlignment(r,map,read)}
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
