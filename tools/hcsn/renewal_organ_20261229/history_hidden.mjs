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
function floorMatrix(){
 const n=72,q=2**24,m=4096,s=q-n*m;
 const a=Int32Array.from({length:n*n},(_,i)=>m+(i%n===Math.floor(i/n)?s:0));
 for(let i=0;i<n;i++){
   let v=0;for(let j=0;j<n;j++)v+=a[j*n+i];
   need(v===q,'column')
 }
 return {classes:n,q,floor:m,diagonal:m+s,offdiag:m,int32_le_hash:digest(new Uint8Array(a.buffer)),loss_cap:Math.log(q/m),max_loss_increase:Math.log(q/s)}
}
function guardMass(p){
 const Q=2**24,n=p.length;need(n===72,'classes');
 const index=Array.from({length:n},(_,j)=>j),d=p.map(v=>Math.floor(Q*v)),left=Q-d.reduce((s,z)=>s+z,0);
 need(left>=0&&left<=n,'rounding');
 index.sort((i,j)=>(Q*p[j]-d[j])-(Q*p[i]-d[i])||i-j);
 for(let j=0;j<left;j++)d[index[j]]++;
 const a=d.map(x=>4096+Math.floor(503*x/512)),k=Q-a.reduce((s,z)=>s+z,0);
 need(k>=0&&k<n,'final rounding');
 index.sort((i,j)=>(503*d[j])%512-(503*d[i])%512||i-j);
 for(let j=0;j<k;j++)a[index[j]]++;
 need(a.reduce((s,z)=>s+z,0)===Q&&a.every((v,j)=>v>=4096&&v>=4094+503/512*p[j]*Q),'guarantee');
 return a
}
function lse(a,off){
 let max=-Infinity,id=-1;
 for(let j=0;j<72;j++)if(a[off+j]>max){max=a[off+j];id=j}
 let s=0;for(let j=0;j<72;j++)s+=Math.exp(a[off+j]-max);
 return [max+Math.log(s),id]
}
function ensemble(list,labels){
 const L=avg(list.map(x=>x.row.held)),n=1311,m=list.length;
 let loss=0,correct=0,gap=0,votesChanged=0,outsider=0,consensus=0;
 for(let i=0;i<n;i++){
   let row=new Float64Array(72),normalizers=0,votes=[];
   for(let u of list){
      for(let j=0;j<72;j++)row[j]+=u.z[i*72+j]/m;
      normalizers+=u.norm[i]/m;votes.push(u.ids[i])
   }
   const [v,k]=lse(row,0);
   if(labels){loss+=(v-row[labels[i]])/n;correct+=+(k===labels[i])}
   if(new Set(votes).size===1)consensus++;
   if(!votes.includes(k))outsider++;
   votesChanged+=votes.reduce((s,z)=>s+(k!==z?1:0),0);
   need(v<=normalizers+1e-10,'convexity');gap+=(normalizers-v)/n
 }
 if(labels)need(Math.abs(loss-L+gap)<1e-5,'paired');
 return {loss:labels?loss:null,correct:labels?correct:null,members:m,rows:n,input_mean:L,gain:gap,nll:L-gap,unanimous:consensus,voted_different:votesChanged,top_not_nominated:outsider}
}
function guarded(list,labels){
 const c=72,Q=2**24,g={rows:0,changed:0,tied:0,min:Q,max:0,loss:0,before_loss:0,correct:0,prior_correct:0,worst_increase:-1};
 for(let u of list)for(let [i,norm]of u.norm.entries()){
   let p=Array.from({length:c},(_,j)=>Math.exp(u.z[i*c+j]-norm)),a=guardMass(p);
   const m=Math.max(...a),t=a.indexOf(m),prior=u.ids[i];g.rows++;
   const y=labels[i],old=norm-u.z[i*c+y],now=Math.log(Q/a[y]);
   g.loss+=now;g.before_loss+=old;g.worst_increase=Math.max(g.worst_increase,now-old);
   g.prior_correct+=+(prior===y);g.correct+=+(t===y);if(t!==prior)g.changed++;
   if(a.lastIndexOf(m)!==t)g.tied++;
   g.min=Math.min(g.min,...a);g.max=Math.max(g.max,m);
   need(m===a[prior],'guard margin')
 }
 g.loss/=g.rows;g.before_loss/=g.rows;return g
}
function bound(loss){return Math.min(Math.log(4096),-Math.log(4094/2**24+(503/512)*Math.exp(-loss)))}
function evalHidden(r,h,all,labels){
 const src=r[9132],models={},errors=[],stats={words:0,scores:0,parameters:0,table:0,rows:0};
 const tr=new Set(),heads=new Set(),hidden=new Set(),shapes=new Set();
 for(let [i,name]of [[9132,'terminal'],[9131,'panel'],[9130,'cold_timing']])need(all[name+'.json'].hash===h[i],'record');
 for(let [name,f]of Object.entries(r[9131])){
    const seal=all[name].data;need(f===all[name].hash,'seal');
    for(let end of seal.rows){
       let k=end.key,raw=all[k+'.npz'],s=all[k+'-scores.npz'],row=src.rows[k];
       need(end.weights===raw.hash&&s.hash===row.scores&&Math.abs(end.dev-row.development)<1e-6,'panel');
       for(let split of ['held','dev']){
          let a=s.data[split];need(a.k==='<f4'&&a.dims.join(',')===(split==='held'?'1311,72':'1147,72'),'score shape');stats.scores+=a.arr.length
       }
       let z=s.data.held.arr,norm=[],ids=[],loss=0,correct=0;
       for(let j=0;j<labels.length;j++){
          let y=labels[j],[v,b]=lse(z,j*72);norm.push(v);ids.push(b);
          loss+=v-z[j*72+y];correct+=+(b===y)
       }
       errors.push([Math.abs(loss/labels.length-row.held),Math.abs(correct/labels.length-row.top1)]);
       let m=raw.data;
       for(let [j,a]of Object.entries(m)){
          need(a.k==='<f4','weight');
          stats.words+=a.arr.length;
          if(j==='table'){stats.table+=a.arr.length;tr.add(digest(a.data))}
          else stats.parameters+=a.arr.length;
          shapes.add(j+'='+a.dims.join('x'))
       }
       stats.rows++;heads.add(digest(m['out.weight'].data));
       hidden.add(['layers.0.weight','layers.0.bias','layers.1.weight','layers.1.bias'].map(j=>digest(m[j].data)).join(','));
       models[k]={z,norm,ids,row,weight:m,seed:seal.seed,write_count:(seal.hidden_writes||[]).length}
    }
 }
 need(stats.scores===src.native_floats&&stats.rows===src.models,'model count');
 const max_abs_nll=Math.max(...errors.map(a=>a[0])),max_abs_top1=Math.max(...errors.map(a=>a[1]));
 const aligned=max_abs_nll<1e-6&&max_abs_top1<1e-9,targets=aligned?labels:null;
 let means={},compared={},groups={},mixed={},integerLoss={};
 for(let [k,v]of Object.entries(src.summary)){
   let g=Object.values(v).map(q=>models[q.best]);
   let loss=avg(g.map(u=>u.row.held)),loss0=avg(g.map(u=>u.row.disconnected_held));
   groups[k]=g;means[k]={loss,disconnected:loss0,top1:avg(g.map(x=>x.row.top1)),elapsed:avg(g.map(x=>x.row.completed_path)),writes:g.map(x=>x.write_count),jensen_cap:bound(loss),disconnected_cap:bound(loss0)};
   mixed[k]=ensemble(g,targets);if(aligned)integerLoss[k]=guarded(g,labels)
 }
 for(let [key,z] of Object.entries(src.pairs)){
    let [u,v]=key.split(' minus ');need(Math.abs(means[u].loss-means[v].loss-z.nll)<1e-8,'pair')
 }
 const kinds=['financial','smooth','no_memory'],methods=['direct','five'];
 for(let k of kinds){
    const left=groups[k+'-direct'],right=groups[k+'-five'];let rows=[];
    for(let i=0;i<3;i++){
       let a=left[i].weight,b=right[i].weight,changed={},sum=0;
       need(left[i].seed===right[i].seed,'seed');
       for(let [key,d]of Object.entries(a)){
         let z=b[key].arr;need(z.length===d.arr.length,'shape');let c=0;
         for(let j=0;j<z.length;j++)if(d.arr[j]!==z[j])c++;
         changed[key]=c;sum+=c
       }
       rows.push({seed:left[i].seed,changed,sum})
    }
    compared[k]=rows;mixed[k+'_both']=ensemble([...left,...right],targets)
 }
 for(let m of methods)mixed[m+'_all']=ensemble(kinds.flatMap(k=>groups[k+'-'+m]),targets);
 mixed.six_all=ensemble(kinds.flatMap(k=>methods.flatMap(m=>groups[k+'-'+m])),targets);
 return {stats,shapes:Array.from(shapes),unique:{tables:tr.size,heads:heads.size,hidden:hidden.size},alignment:{aligned,max_abs_nll,max_abs_top1},means,compared,mixed,integerLoss}
}
function verifyNewtonHead(all,r,h){
 const p=all['newton/per_clip.npz'],rows=p.data;
 need(rows.label.dims.join(',')==='1311'&&rows.label.arr.every(y=>Number.isInteger(y)&&y>=0&&y<72),'labels');
 need(h[9135]===r[9136].seal&&h[9137]===r[9138].seal_sha&&h[9131]===r[9132].seal,'seals');
 for(let [k,i]of [['newton/analytic_check.json',9133],['newton/seal.json',9137],['newton/terminal.json',9138],['precondition/seal.json',9135],['precondition/terminal.json',9136]])need(all[k].hash===h[i],'record '+i);
 need(Object.keys(all).length===118&&r[9138].loss_sha===p.hash,'count');
 let n=0,err=0,allWords=0,pre=0,families={},counts={},hashes=new Set();
 for(let [k,z]of Object.entries(r[9137])){
    let a=all['newton/'+k+'.npz'];
    need(a.hash===z.sha,'head');
    let values=rows[k].arr,q=r[9138].results[k];
    let x=avg(values.slice(0,1311)),y=avg(values.slice(1311));
    err=Math.max(err,Math.abs(x-q.nll),Math.abs(y-q.top1));
    let g=k.replace(/-\d+-/,'-'),f=families[g]??={nll:0,top1:0,runs:0};
    f.runs++;f.nll+=x/3;f.top1+=y/3;n++
 }
 for(let w of Object.values(r[9135]))for(let u of w.history){
   const b=all['precondition/'+u.key+'.npz'];need(b.hash===u.sha,'pre');pre++
 }
 for(let [k,b]of Object.entries(all)){
   if(!k.endsWith('.npz')||k.endsWith('per_clip.npz'))continue;
   const tensors=b.data;
   for(let a of Object.values(tensors))if(a.arr)allWords+=a.arr.length;
   const g=tensors.w?.dims?.join('x')||'extra';counts[g]=(counts[g]||0)+1;
   hashes.add(b.hash)
 }
 return {files:Object.keys(all).length,counts,words:allWords,unique_archives:hashes.size,matched_seals:n,matched_history:pre,max_abs_per_clip:err,families}
}
function study(map,read){
 const {r,h}=readRecords(map,read);
 const z=archive(map,read,r[9134],5448,47,21030024,118),labels=z.all['newton/per_clip.npz'].data.label.arr;
 const newton=verifyNewtonHead(z.all,r,h);
 const t=archive(map,read,r[9129],5373,75,33313536,123);
 return {bytes:[t.plain,z.plain],weight:floorMatrix(),newton,hidden:evalHidden(r,h,t.all,labels)}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(study(map,read))+'\n',{flag:'wx'});
