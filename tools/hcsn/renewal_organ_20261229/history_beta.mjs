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
function packZip(raw){
 let result={},table=central(raw);
 for(let t of table){
  const slice=raw.subarray(t.off,t.off+t.length);let u;
  if(t.m===8)u=inflate(slice,t.size,t.crc);
  else{u=slice.slice();let crc=-1;for(let a of u)crc=crc>>>8^CRC[(crc^a)&255];need((~crc)>>>0===t.crc&&u.length===t.size,'stored')}
  let name=t.name.split('/').at(-1);need(!Object.hasOwn(result,name),'duplicate');
  if(name.endsWith('.json'))result[name]={info:JSON.parse(utf(u)),bytes:u.length,sha:digest(u)};
  else if(name.endsWith('.npy'))result[name]={tensor:parseNPY(u),bytes:u.length,sha:digest(u)};
  else throw Error('extension')
 }
 return result
}function ustar(bytes){
 need(bytes.length<=3500000&&bytes.length%512===0,'tar length');
 let i=0,files={};
 const ascii=(off,n)=>String.fromCharCode(...bytes.subarray(i+off,i+off+n)).split('\0')[0];
 const oct=(off,n)=>{let s=ascii(off,n).trim();need(/^[0-7]+$/.test(s),'octal');return parseInt(s,8)};
 while(i+512<=bytes.length){
   let name=ascii(0,100);
   if(!name)break;
   need(/^(?:stage[0-5]\.(?:json|npz)|held[0-5]\.npz)$/.test(name)&&!(name in files),'fixed members');
   need(ascii(257,6)==='ustar'&&ascii(345,155)===''&&[0,48].includes(bytes[i+156]),'file');
   let sum=0;for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
   need(sum===oct(148,8),'header');
   const n=oct(124,12);
   need(n<=900000&&n>0&&i+512+n<=bytes.length,'size');
   files[name]=bytes.slice(i+512,i+512+n);i+=512+Math.ceil(n/512)*512;
 }
 need(Object.keys(files).length===18&&i+1024<=bytes.length&&bytes.subarray(i).every(t=>!t),'tail');
 return files;
}function betaStudy(map,read){
 const r={},heads={},parents={},P=i=>checked(read(map['P'+i]),map['P'+i]);
 for(let [k,b]of Object.entries(map))if(k[0]==='R')r[k.slice(1)]=JSON.parse(utf(checked(read(b),b)));
 const gate=(v,y)=>y.current.nll-v.current.nll>=.1&&(!v.past||y.past.nll-v.past.nll>=.05)&&v.protected.nll-y.protected.nll<=.1&&y.protected.top1-v.protected.top1<=.02;
 let totals={head_values:0,packages:0,dev_grid:0,interior_failures:0,dev_grid_start_fails:0,affine_values:0,affine_conflicts:0,rewrite_drift:0,peak_drift:0};
 const snapshots={},nonmonotone=[];
 for(let [idx,seed]of [137,311,557].entries()){
   let t=unpack(ustar(P(8431+9*idx))['stage0.npz']).tensors.W0;
   need(t.dims.join(',')==='96,256'&&t.k==='<f4','base');
   parents[seed]=t.arr
 }
 for(let i=8187;i<=8210;i++){
    let raw=P(i),z=packZip(raw),meta=z['PACKAGE_MANIFEST.json'],m=meta.info;
    let a=m.arm,seed=m.seed,x=m.stage_indices_zero_based,key=a+'/'+seed;
    let file='heads-'+a+'-'+seed+'-stages-'+(x[0]+1)+'-'+(x[2]+1)+'.zip',entry=r[9966].packages[file],reference=r[9963].rows[key];
    need(x.length===3&&entry.bytes===raw.length&&entry.sha256===digest(raw)&&entry.manifest_sha256===meta.sha&&reference.heads_sha256===m.fresh_container.sha256,'package');
    totals.packages++;
    for(let s of x){
       let k='s'+s+'.npy',v=z[k],n=key+'/'+s;
       need(v.tensor.k==='<f4'&&v.tensor.dims.join(',')==='96,256'&&v.sha===m.members[k].sha256&&v.bytes===m.members[k].bytes&&!heads[n],'member');
       heads[n]=v.tensor.arr;totals.head_values+=v.tensor.arr.length;
       let q=reference.traces[s],h=r[9958].rows[n];
       let dev=gate(q.metrics,q.parent),held=gate(h.metrics,h.parent);
       need(q.gain===h.gain&&dev===q.dev_gate&&dev===h.dev_pass&&held===h.held_pass&&(dev&&held)===h.both_pass,'gate '+n);
       if(a==='adaptive_beta'){
          let grid=q.candidate_metrics;
          let flags=[];
          for(let c of grid){
             let f=gate(c.metrics,q.parent);need(f===c.original_gate,'grid');
             flags.push(f);totals.dev_grid++
          }
          totals.dev_grid_start_fails+=+(!flags[0]);
          for(let j=1;j<flags.length-1;j++)if(flags[j-1]&&!flags[j]&&flags[j+1]){
             totals.interior_failures++;nonmonotone.push({seed,stage:s,gains:grid.slice(j-1,j+2).map(u=>u.gain),loss:grid.slice(j-1,j+2).map(u=>u.improvements.protected_top1_loss)})
          }
          need(q.gain===Math.max(...grid.filter(t=>t.original_gate).map(z=>z.gain)),'selection')
       }
       let rec=snapshots[a]??={dev:0,held:0,both:0,final:{current:0,past:0,protected:0}};
       rec.dev+=+dev;rec.held+=+held;rec.both+=+(dev&&held);
       if(s===5)for(let k of Object.keys(rec.final))rec.final[k]+=h.metrics[k].nll/3
    }
 }
 for(let [a,q]of Object.entries(snapshots)){
    let v=r[9958].summary[a];
    need(q.both===v.both_pass_total&&q.both===r[9956].joint_passes[a]&&q.dev===r[9956].dev_passes[a]&&Object.keys(q.final).every(k=>Math.abs(q.final[k]-v.final_nll[k])<1e-12),'summary')
 }
 const buf=new DataView(new ArrayBuffer(4));
 function bits(x){buf.setFloat32(0,x);return buf.getUint32(0)}
 function integer(b){
    let e=(b>>>23)&255,m=b&0x7fffff;need(e!==255,'finite');
    let a=e===0?BigInt(m):BigInt(m|0x800000)<<BigInt(e-1);
    return b>>>31?-a:a
 }
 function range(x){
    let u=bits(x),i=integer(u),v=x===0?-1n:integer(x>0?u-1:u+1),w=x===0?1n:integer(x>0?u+1:u-1);
    return [i+v,i+w,!(u&1)]
 }
 for(let seed of [137,311,557])for(let s=0;s<6;s++){
    let key=seed+'/'+s,W=parents[seed],A=heads['adaptive_beta/'+key],B=heads['fixed_beta/'+key],ratio=r[9958].rows['adaptive_beta/'+key].gain*4;
    let g=BigInt(4*ratio);need(g>0n&&r[9958].rows['fixed_beta/'+key].gain===.25,'gain');
    for(let i=0;i<W.length;i++){
       let [l,h,closed]=range(B[i]),[v,w,sealed]=range(A[i]),mid=2n*integer(bits(W[i]));
       let lo=(4n-g)*mid+g*l,hi=(4n-g)*mid+g*h;
       let ok=lo<4n*w&&hi>4n*v||closed&&sealed&&(lo===4n*w||hi===4n*v);
       totals.affine_values++;totals.affine_conflicts+=+(!ok);
       const y=Math.fround(W[i]+ratio*(B[i]-W[i]));
       totals.rewrite_drift+=+(y!==A[i]);totals.peak_drift=Math.max(totals.peak_drift,Math.abs(y-A[i]));
    }
 }
 let scores={},audio={members:0,rows:0,recomputed:0,unique_claim:r[57].unique};
 let common;
 for(let i=3964;i<=3978;i++){
    let z=P(i),x={};
    for(let t of central(z)){
       need(t.m===8,'compression');let v=inflate(z.subarray(t.off,t.off+t.length),t.size,t.crc),name=t.name.split('/').at(-1);
       if(['fit.json','test.json'].includes(name)){x[name]=JSON.parse(utf(v));x[name+'_digest']=digest(v)}
       if(name==='test.npz')x.tensors=unpack(v).tensors;
       if(['test.npz','initial.pt','selected.pt'].includes(name))x[name]=digest(v);
       audio.members++
    }
    let test=x['test.json'],fit=x['fit.json'],a=x.tensors,key=fit.arm+'-'+fit.seed;
    let links=r[58].roster[key];
    need(links.fit===x['fit.json_digest']&&links.initialization===x['initial.pt']&&links.weights===x['selected.pt'],'sealed');
    need(x['initial.pt']===fit.initial_file&&x['selected.pt']===fit.selected_file&&x['test.npz']===test.prediction_sha256,'audio link');
    let id=digest(a.row.data)+digest(a.y.data);common??=id;
    need(id===common&&test.total===2200&&a.scores.arr.length===22000,'same test rows');
    let hits=0;
    for(let j=0;j<2200;j++){
       let k=0;for(let u=1;u<10;u++)if(a.scores.arr[10*j+u]>a.scores.arr[10*j+k])k=u;
       need(k===a.pred.arr[j],'argmax');hits+=+(k===a.y.arr[j]);audio.rows++
    }
    need(hits===test.correct&&hits===r[60].rows[key].correct&&hits/2200===test.accuracy,'accuracy');audio.recomputed++;
    let rec=scores[fit.arm]??={original:[],reported_unique:[]};
    rec.original.push(hits/2200);rec.reported_unique.push(r[57].dedup_accuracy[key]);
 }
 for(let [arm,d]of Object.entries(scores)){
    for(let k in d)d[k]=d[k].sort((x,y)=>x-y)[1];
    need(d.original===r[60].medians[arm].accuracy,'medians')
 }
 need(digest(checked(read(map.R58),map.R58))===r[60].seal_hash&&r[9958].held_actors===16,'roster');
 need(r[9955].same_ids_and_labels_all_three&&r[9958].held_count===1311&&r[9958].blind_test===false&&r[9956].scientific_goal_closed===false,'scope');
 return {totals,snapshots,nonmonotone,audio,scores}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(betaStudy(map,read))+'\n',{flag:'wx'});
