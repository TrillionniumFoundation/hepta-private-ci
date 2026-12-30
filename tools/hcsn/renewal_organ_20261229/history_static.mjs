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
function readGzip(oid,read){
 let raw=checked(read(oid),oid);need(raw.length>18&&raw[0]===31&&raw[1]===139&&raw[2]===8,'gzip');
 let flag=raw[3],m=10;
 if(flag&4){m+=2+raw[m]+256*raw[m+1]}
 if(flag&8){while(m<raw.length&&raw[m++]);}
 if(flag&16){while(m<raw.length&&raw[m++]);}
 if(flag&2)m+=2;
 need(!(flag&224)&&m<raw.length-8,'header');
 const dv=new DataView(raw.buffer),n=raw.length;
 let size=dv.getUint32(n-4,true),crc=dv.getUint32(n-8,true);
 const tar=inflate(raw.subarray(m,n-8),size,crc);
return {size:raw.length,plain:tar.length,body:tar}}function readBundle(row,read){
 let raw=checked(read(row[2]),row[2]);need(raw.length===row[5]&&raw[0]===31&&raw[1]===139&&raw[2]===8,'gzip');
 let flag=raw[3],m=10;
 if(flag&4){m+=2+raw[m]+256*raw[m+1]}
 if(flag&8){while(m<raw.length&&raw[m++]);}
 if(flag&16){while(m<raw.length&&raw[m++]);}
 if(flag&2)m+=2;
 need(!(flag&224)&&m<raw.length-8,'header');
 const dv=new DataView(raw.buffer),n=raw.length;
 let size=dv.getUint32(n-4,true),crc=dv.getUint32(n-8,true);
 const tar=inflate(raw.subarray(m,n-8),size,crc);
 let items=[],i=0;
 const textAt=(s,k)=>String.fromCharCode(...tar.slice(i+s,i+s+k)).split('\0')[0];
 while(i+512<=size&&tar[i]){
    let name=textAt(0,100),type=textAt(156,1),len=parseInt(textAt(124,12).trim(),8),sum=0;
    for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:tar[i+j];
    need(sum===parseInt(textAt(148,8).trim(),8)&&i+512+len<=size,'tar');
    items.push([name,type,len,i+512]);i+=512+Math.ceil(len/512)*512;
 }
 return [items,tar];
}function noisyQVI(context,proof,run){
 const dist=(A,B)=>Math.sqrt(A.flat().reduce((s,x,i)=>s+(x-B.flat()[i])**2,0));
 let total={cases:0,accepted:0,fidelity:0,retention:0,pairs:0,noise_excess:0,posterior_excess:0,rows:0,groups:{},rejects:0};
 let ps=Object.fromEntries(proof.checks.map(z=>[z.case+z.method,z]));
 for(let y of run.records){
    let g=total.groups[y.method]??={n:0,accepted:0,retained:0,fidelity:0,miss_at_1e_2:0,improved_vs_noedit:0,worst:0};
    total.cases++;g.n++;if(!y.accepted){total.rejects++;continue}
    let q=ps[y.case+y.method],m=y.holdout;
    need(q.checks.length===24&&m.autonomous_records.length===24&&q.eta===y.eta&&q.method===y.method&&y.certificate.accepted,'matched');
    need(y.program.flat().length===24&&Math.abs(dist(y.program,context.teacher_program)-y.parameter_error_to_teacher)<1e-12&&Math.abs(dist(y.program,context.original_program)-y.parameter_change_from_original)<1e-12,'norms');
    total.accepted++;g.accepted++;
    let peak=0,ss=0;
    for(let [i,v]of m.autonomous_records.entries()){
       let e=q.checks[i],a=context.holdout_reference_boundary[i],b=v.boundary;
       need(a.join()===v.reference_boundary.join()&&a.length===4&&e.holdout===i&&v.index===i,'pair');
       let errors=a.map((x,j)=>Math.abs(x-b[j])),top=Math.max(...errors);
       need(Math.abs(top-v.boundary_max_error)<1e-15&&Math.abs(top-e.actual_boundary_error)<1e-15,'error');
       ss+=errors.reduce((s,x)=>s+x*x,0);peak=Math.max(peak,top);
       total.pairs++;total.rows+=4;
       total.noise_excess=Math.max(total.noise_excess,top-e.noise_based_transfer_bound);
       total.posterior_excess=Math.max(total.posterior_excess,top-e.posterior_transfer_bound)
    }
    let test=peak<=1e-4,err=Math.sqrt(ss/96);
    need(test===m.fidelity_gate&&Math.abs(err-m.rms_boundary_error)<1e-14&&Math.abs(peak-m.maximum_boundary_error)<1e-15,'fidelity');
    total.fidelity+=+test;g.fidelity+=+test;
    total.retention+=+y.retention.retention_gate;g.retained+=+y.retention.retention_gate;
    g.worst=Math.max(peak,g.worst);
    g.miss_at_1e_2+=+(!test&&y.eta===.01);
    g.improved_vs_noedit+=+(err<run.summary.no_edit_holdout_baseline.rms_boundary_error)
 }
 need(total.accepted===run.summary.accepted&&total.fidelity===run.summary.holdout_fidelity_gate_passes&&total.accepted===proof.accepted_fit_count,'tallies');
 return total
}function renewalTables(m){
 const {network:n,core:c}=m,sz=33;
 let t=Object.values(n).flat(2);need(t.length+c.raw.length===m.parameter_count&&t.every(Number.isFinite),'parameters');
 let stats={parameters:m.parameter_count,network:t.length,tables:0,values:0,peak:0,closure:0,poisson_tail_bound:0,highest_tv_contraction:0,lowest_tv_contraction:1,coefficient:{}};
 const identity=()=>Array.from({length:sz},(_,i)=>Float64Array.from({length:sz},(_,j)=>+(i===j)));
 for(let tab of c.tables){
   const G=c.generators[tab.drive],dt=tab.dt;
   const rate=Math.max(...G.map((v,i)=>-v[i])),R=G.map((v,i)=>v.map((x,j)=>x/rate+Number(i===j)));
   for(let row of R)need(row.every(x=>x>=0)&&Math.abs(row.reduce((a,x)=>a+x)-1)<1e-14,'uniformization');
   let U=identity(),P=Array.from({length:sz},()=>new Float64Array(sz)),z=rate*dt;
   let p=Math.exp(-z);need(z<120,'time');
   for(let k=0;k<=256;k++){
      for(let i=0;i<sz;i++)for(let j=0;j<sz;j++)P[i][j]+=p*U[i][j];
      p*=z/(k+1);
      let next=Array.from({length:sz},()=>new Float64Array(sz));
      for(let i=0;i<sz;i++)for(let j=0;j<sz;j++)if(R[i][j]){
          let q=R[i][j];for(let r=0;r<sz;r++)next[i][r]+=q*U[j][r]
      }
      U=next
   }
   stats.poisson_tail_bound=Math.max(stats.poisson_tail_bound,p/(1-z/258));
   stats.tables++;let tv=0;
   for(let i=0;i<sz;i++){
      stats.closure=Math.max(stats.closure,Math.abs(tab.matrix[i].reduce((a,x)=>a+x)-1));
      for(let j=0;j<sz;j++){
         stats.peak=Math.max(stats.peak,Math.abs(tab.matrix[i][j]-P[i][j]));stats.values++
      }
      for(let j=0;j<i;j++){
          let d=0;for(let k=0;k<sz;k++)d+=Math.abs(P[i][k]-P[j][k]);
          tv=Math.max(tv,d/2)
      }
   }
   stats.coefficient[tab.drive+'@'+dt]=tv;
   stats.highest_tv_contraction=Math.max(tv,stats.highest_tv_contraction);
   stats.lowest_tv_contraction=Math.min(tv,stats.lowest_tv_contraction)
 }
 return stats
}function staticModels(map,read){
 const files={},o={};
 const archive={pt_members:0,unique_pt:0,storage_segments:0,storage_bytes:0,metadata_skipped:0};
 const seen=new Set();
 let bytes=0;
 for(let [k,b]of Object.entries(map)){
    let raw=checked(read(b),b);files[k.slice(1)]=raw;bytes+=raw.length;
    if([1103,1104,1105,1221].includes(Number(k.slice(1))))o[k.slice(1)]=JSON.parse(utf(readGzip(b,read).body))
 }
 function zipRead(raw,t){
    let v=raw.subarray(t.off,t.off+t.length);
    if(t.m===8)return inflate(v,t.size,t.crc);
    need(t.m===0&&t.size===v.length,'stored');
    let crc=-1;for(let b of v)crc=crc>>>8^CRC[(crc^b)&255];
    need((~crc)>>>0===t.crc,'crc');return v
 }
 function pt(raw){
    let b=digest(raw);archive.pt_members++;
    if(seen.has(b))return;
    seen.add(b);archive.unique_pt++;
    let members=central(raw);
    for(let t of members){
       let v=zipRead(raw,t);
       if(t.name.endsWith('.pkl')){archive.metadata_skipped++;continue}
       if(/\/data\/\d+$/.test(t.name)){archive.storage_segments++;archive.storage_bytes+=v.length}
    }
 }
 for(let k of [1199,1200,1201,1219,1220]){
    let r=files[k],table=central(r);
    for(let t of table){
       let v=zipRead(r,t);
       if(t.name.endsWith('.pt'))pt(v)
    }
 }
 let records;
 for(let id of [1216,1238]){
    let raw=files[id],[items,z]=readBundle(['P',id,map['P'+id],0,0,raw.length],read);
    if(id===1216)records=items.map(([name,type,len,k])=>JSON.parse(utf(z.slice(k,k+len))));
    else for(let [name,type,len,k]of items)if(name.endsWith('.pt')&&type==='0')pt(z.slice(k,k+len));
 }
 const probability={tables:0,values:0,max_delta:0,min_mass:Infinity,max_mass:0};
 for(let id of [1103,1104,1105]){
    let sums={};
    for(let t of Object.values(o[id]))for(let [k,v]of Object.entries(t)){
       need(v.length===4096&&v.every(z=>Number.isFinite(z)&&z>=0),'array');
       probability.tables++;probability.values+=v.length;
       let s=v.reduce((a,b)=>a+b,0);sums[k]??=s;
       probability.max_delta=Math.max(probability.max_delta,Math.abs(sums[k]-s));probability.min_mass=Math.min(probability.min_mass,s);probability.max_mass=Math.max(probability.max_mass,s)
    }
 }
 let control=noisyQVI(records[0],records[1],records[2]),renewal=renewalTables(o[1221]);
 return {objects:Object.keys(map).length,bytes,archive,probability,control,renewal}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(staticModels(map,read))+'\n',{flag:'wx'});
