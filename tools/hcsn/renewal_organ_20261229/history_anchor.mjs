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
function selectZip(oid,read,declared,pick){
 let raw=checked(read(oid),oid),tab=central(raw),result={};
 need(digest(raw)===declared.sha256&&(!declared.size||raw.length===declared.size),'archive');
 for(let m of tab){
   if(!pick.test(m.name))continue;
   let x=raw.subarray(m.off,m.off+m.length),b;
   if(m.m===8)b=inflate(x,m.size,m.crc);else{
      need(m.m===0&&x.length===m.size,'storage');b=x.slice();let crc=-1;
      for(let y of b)crc=crc>>>8^CRC[(crc^y)&255];need((~crc)>>>0===m.crc,'CRC')
   }
   need(!Object.hasOwn(result,m.name),'duplicate');result[m.name]={sha:digest(b),raw:b}
 }
 return result
}
function anchorStudy(map,read){
 let r={},h={};
 for(let [k,oid]of Object.entries(map))if(k[0]==='R'){
   let z=checked(read(oid),oid);r[k.slice(1)]=JSON.parse(utf(z));h[k.slice(1)]=digest(z)
 }
 need(h[9291]===r[9289].result_sha256&&h[9292]===r[9285].reference_seal,'links');
 let groups={};
 for(let [first,last,id,name]of [[7594,7597,9284,'cost'],[7598,7599,9287,'exact'],[7600,7609,9289,'first'],[7610,7612,9293,'audit']]){
    let table={};for(let i=first;i<=last;i++){
       let batch=selectZip(map['P'+i],read,r[id].archives[i-first],/^(?:part\/|.*\/(?:fit\.json|selected\.pt|weights\.npz|predictions\.npz|first-predictions\.npz|test\.json)$)/);
       for(let [k,data]of Object.entries(batch)){
          need(!Object.hasOwn(table,k),'repeated');table[k]=data
       }
    }
    groups[name]=table
 }
 let matrices={};for(let [k,info]of Object.entries(r[9293].files)){
    need(info.parts.length===1,'single');let t=groups.audit[info.parts[0][1]];
    need(t.raw.length===info.size&&t.sha===info.sha256&&t.sha===info.parts[0][2],'fragment');
    let seed=k.split('/')[0];
    if(k.endsWith('.npz')){
       need(t.sha===r[9294].rows.find(v=>v.seed===+seed).data_sha256,'design seal');
       matrices[seed]=unpack(t.raw).tensors
    }
 }
 let bits=new DataView(new ArrayBuffer(4)),counts={matrices:0,cases:0,score_rows:0,cost_copies:0,replay_copies:0,confirmed:0,raw_elements:0};
 function toInt(x){
    bits.setFloat32(0,x);let u=bits.getUint32(0),e=(u>>>23)&255;
    let n=e?BigInt(8388608|(u&8388607))<<BigInt(e-1):BigInt(u&8388607);
    return u>>>31?-n:n
 }
 function certificate(X,bound){
    let [m,n]=X.dims,a=Array.from(X.arr,toInt);need(X.k==='<f4'&&a.length===n*m,'matrix');
    let q=BigInt(Math.floor(.99*bound*10**8));need(q>0n,'positive');
    let G=Array.from({length:n},()=>Array(n).fill(0n));
    let k=0;
    for(let h=0;h<m;h++)for(let i=0;i<n;i++){
       let x=a[n*h+i];for(let j=i;j<n;j++)G[i][j]+=x*a[n*h+j]
    }
    for(let i=0;i<n;i++)for(let j=i;j<n;j++){
       G[i][j]*=10000000000000000n;
       if(i===j)G[i][j]-=q*q*(1n<<298n)
    }
    let old=1n;
    for(let h=0;h<n;h++){
       let p=G[h][h];need(p>0n,'leading principal minor');
       for(let i=h+1;i<n;i++)for(let j=i;j<n;j++){
          let v=p*G[i][j]-G[h][i]*G[h][j];need(v%old===0n,'integer minor');G[i][j]=v/old
       }
       old=p;k++
    }
    counts.confirmed+=k;counts.raw_elements+=m*n;counts.matrices++;
    return Number(q)/1e8
 }
 let proof=[],methods={},panels={};
 function metric(X,d){
    let v=0,[m,n]=X.dims;for(let j=0;j<16;j++)for(let i=0;i<m;i++){let s=0;for(let k=0;k<n;k++)s+=X.arr[i*n+k]*d[k*16+j];v+=s*s}return Math.sqrt(v)
 }
 for(let row of r[9294].rows){
    let seed=row.seed,lower={};for(let [k,v]of Object.entries(row.observed))lower[k]=certificate(matrices[seed][k],v.singular_values.at(-1));
    proof.push({seed,lower})
 }
 let f=groups.first,logits={},votes={};
 for(let y of r[9291].rows){
    let key=y.seed+'/'+y.method,root=key+'/',z=f[root+'predictions.npz'],w=f[root+'weights.npz'];
    let rec=JSON.parse(utf(f[root+'fit.json'].raw)),t=JSON.parse(utf(f[root+'test.json'].raw));
    need(r[9292].models[key]===f[root+'selected.pt'].sha&&rec.selected_sha256===r[9292].models[key]&&rec.candidate_weights_sha256===w.sha&&t.prediction_sha256===z.sha,'fit');
    if(groups.cost[root+'predictions.npz']){
       let c=groups.cost;
       need(c[root+'predictions.npz'].sha===z.sha&&c[root+'selected.pt'].sha===r[9286].models[key],'replay');counts.cost_copies++
    }
    let W=unpack(w.raw).tensors,L=unpack(z.raw).tensors;logits[key]=L;votes[key]={};
    let delta=Array.from(W[y.choice].arr,(x,i)=>Math.fround(x)-Math.fround(W.keep.arr[i])),norm=Math.sqrt(delta.reduce((a,v)=>a+v*v,0));
    need(delta.length===224&&Math.abs(norm-y.delta_norm)<1e-9,'materialized');
    let m=methods[y.method]??={passes:0,selected:0,ar:{old_correct:0,correct:0,gained:0,lost:0},eng:{old_correct:0,correct:0,gained:0,lost:0},changes:[]};
    m.passes+=+(y.primary_gate===true);m.selected+=+(y.choice!=='keep');counts.cases++;
    let X=matrices[y.seed].first_input,observed=metric(X,delta),low=proof.find(t=>t.seed===y.seed).lower.first_input;
    need(observed>=norm*low,'bound');m.changes.push({seed:y.seed,weight:norm,first:observed});
    for(let [k,n]of [['ar',2200],['eng',1000]]){
       let id=digest(L[k+'_id'].data)+digest(L[k+'_y'].data);panels[k]??=id;need(id===panels[k],'panels');
       let p=L[k+'_scores'].arr;need(p.length===10*n,'scores');
       let corr=[];for(let i=0;i<n;i++){
          let best=0;for(let j=1;j<10;j++)if(p[i*10+j]>p[i*10+best])best=j;
          need(best===L[k+'_class'].arr[i],'argmax');corr.push(+(best===L[k+'_y'].arr[i]));counts.score_rows++
       }
       votes[key][k]=corr;
       let ref=votes[y.seed+'/keep'][k],g=corr.filter((v,j)=>v&&!ref[j]).length,b=corr.filter((v,j)=>!v&&ref[j]).length,u=corr.reduce((a,b)=>a+b,0);
       need(b===y[k].forget_count&&g===y[k].gain_count&&u===y[k].correct,'comparison');
       m[k].correct+=u;m[k].old_correct+=u+b-g;m[k].gained+=g;m[k].lost+=b
    }
 }
 let exactMatches={};
 for(let [name,t]of Object.entries(groups.exact))if(name.endsWith('.npz')){
    let q=unpack(t.raw).tensors,s=name.split('/')[0],v=[];
    for(let [key,data]of Object.entries(logits))if(key.startsWith(s+'/')&&['ar','eng'].every(k=>digest(q[k+'_scores'].data)===digest(data[k+'_scores'].data)))v.push(key.split('/')[1]);
    exactMatches[s]=v;counts.replay_copies+=+(v.length>0)
 }
 return {counts,proof,methods,exactMatches,reported_all_direct_primary:r[9291].all_direct_primary,reported_all_replacement:r[9291].all_replacement_gates}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(anchorStudy(map,read))+'\n',{flag:'wx'});
