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
function onlineStudy(map,read){
 let r={},h={};
 for(let [k,oid]of Object.entries(map))if(k[0]==='R'){
   let z=checked(read(oid),oid);r[k.slice(1)]=JSON.parse(utf(z));h[k.slice(1)]=digest(z)
 }
 const sources=r[9034],weights={},probes={},pred={},all={};
 for(let i=5282;i<=5296;i++){
    let sha256=sources.archives['archive-'+String(i-5282).padStart(3,'0')+'.zip'];
    let data=selectZip(map['P'+i],read,{sha256},/./);
    for(let [n,v]of Object.entries(data)){
       need(v.sha===n,'chunk');all[n]=v
    }
 }
 const records=Object.entries(sources.files);
 for(let [k,v]of records){
    let bytes=all[v.sha256].raw;
    need(bytes.length===v.bytes&&v.chunks.length===1,'member');
    if(k.startsWith('fits/')){
       need(r[9033].sha256[k]===v.sha256,'seal');
       let key=k.split('/').slice(1,3).join('-');
       if(k.endsWith('.npy'))weights[key]=parseNPY(bytes);
       else probes[key]=JSON.parse(utf(bytes));
    }else if(k.startsWith('cold/'))pred[k.split('/')[1].split('.')[0]]=unpack(bytes).tensors
 }
 let panels={},result={},checkedLogits=0,allPass=0,edited=0;
 for(let [key,W]of Object.entries(weights)){
    let [seed,arm]=key.split('-'),parent=seed+'-KEEP',a=weights[parent],t=probes[key];
    let expected=sources.files['fits/'+seed+'/'+arm+'/W2.npy'];
    need(W.dims.join(',')==='32,16'&&W.k==='<f4'&&t.checkpoint===expected.sha256&&t.history.length===(key===parent?0:4),'checkpoint');
    let d=Array.from(W.arr,(x,i)=>x-a.arr[i]),changed=d.filter(e=>e!==0).length;
    let norm=Math.sqrt(d.reduce((s,v)=>s+v*v,0)/a.arr.reduce((s,v)=>s+v*v,0));
    if(key!==parent){
       let w=r[9035][seed].terminal[arm];need(changed===w.weights_changed&&Math.abs(norm-w.relative_matrix_change)<1e-6,'matrix');edited+=changed
    }
    let rec=result[arm]??={relative:0,changed:0,domains:{}};rec.relative+=norm/3;rec.changed+=changed;
    allPass+=+(r[9038].gate[key]===true);
    for(let [k,N]of [['fsdd',1000],['arabic',2200],['gsc',1200]]){
       let identity=['_speaker','_id','_y'].map(n=>digest(pred[key][k+n].data)).join('/');
       panels[k]??=identity;need(identity===panels[k],'panel');
       let by=new Map(),z=pred[key][k+'_speaker'],width=z.data.length/N,classification=(x,i)=>{
          let y=pred[x][k+'_scores'].arr;need(y.length===10*N,'shape');let m=0;
          for(let j=1;j<10;j++)if(y[10*i+j]>y[10*i+m])m=j;return m
       };
       let dom=rec.domains[k]??={hits:0,changed:0,lost:0,gained:0,macro:0,groups:0,group_loss:0,group_gain:0};
       for(let i=0;i<N;i++){
          let w=Array.from(z.data.subarray(i*width,(i+1)*width)).join(',');
          let x=by.get(w)||[0,0,0],label=pred[key][k+'_y'].arr[i],u=classification(key,i),v=classification(parent,i);
          x[0]++;x[1]+=+(u===label);x[2]+=+(v===label);by.set(w,x);
          dom.hits+=+(u===label);dom.lost+=+(u!==label&&v===label);dom.gained+=+(u===label&&v!==label);dom.changed+=+(u!==v);
          checkedLogits+=10
       }
       let q=[...by.values()],macro=q.reduce((a,t)=>a+t[1]/t[0],0)/q.length;
       need(Math.abs(macro-r[9038].rows[key][k].macro)<1e-12,'balanced');
       dom.macro+=macro/3;dom.groups+=q.length;
       dom.group_loss+=q.filter(t=>t[1]<t[2]).length;dom.group_gain+=q.filter(t=>t[1]>t[2]).length
    }
 }
 for(let [arm,v]of Object.entries(result))for(let [k,d]of Object.entries(v.domains)){
    need(Math.abs(r[9038].agg[arm][k].macro-d.macro)<1e-12,'group');
    need(d.hits-result.KEEP.domains[k].hits===d.gained-d.lost,'correctness changes')
 }
 need(checkedLogits===r[9038].verified_logits&&Object.keys(weights).length===24&&r[9036].num_coordinates===24*512,'scope');
 const paired={};for(let arm of Object.keys(result)){
   let scores=paired[arm]={};
   for(let [name,size]of [['fsdd',1000],['arabic',2200],['gsc',1200]]){
     let out=scores[name]={before:0,majority:0,strict:0,attempted:0,changed:0,gained:0,lost:0};
     for(let i=0;i<size;i++){
        let vote=(kind)=>[409,571,647].map(seed=>{
            let v=pred[seed+'-'+kind][name+'_scores'].arr,b=0;
            for(let k=1;k<10;k++)if(v[i*10+k]>v[i*10+b])b=k;
            return b
        });
        const decide=t=>t[1]===t[2]?t[1]:t[0];
        let parents=vote('KEEP'),replacement=vote(arm),a=decide(parents),b=decide(replacement);
        let c=replacement.every(v=>v===b)&&parents.includes(b)?b:a;
        let y=pred['409-KEEP'][name+'_y'].arr[i];
        out.before+=+(a===y);out.majority+=+(b===y);out.strict+=+(c===y);
        out.attempted+=+(b!==a);out.changed+=+(c!==a);out.gained+=+(c===y&&a!==y);out.lost+=+(c!==y&&a===y)
     }
   }
 }
 return {members:records.length,checkedLogits,reported_gate_passes:allPass,passing:Object.keys(r[9038].gate).filter(k=>r[9038].gate[k]),edited,result,paired}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(onlineStudy(map,read))+'\n',{flag:'wx'});
