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
return {size:raw.length,plain:tar.length,body:tar}}function editMicro(ref){
 let stats={cases:0,rows:0,coefficients:0,already_exact:0,changed_cases:0,naive_keep_fail:0,naive_edit_fail:0,max_keep_lsu:0,max_edit_lsu:0,nonzero_corrections:0,peak_correction:0,complete_after:{},residual_cases:[],exact_checks:0,writes:[]};
 const gcd=(a,b)=>b?gcd(b,a%b):a<0n?-a:a;
 function parse(v){let [a,b='1']=v.split('/');return [BigInt(a),BigInt(b)]}
 function rank(X){
    if(!X.length)return 0;
    let a=X.map(v=>v.map(BigInt)),m=0;
    for(let j=0;j<X[0].length;j++){
       let i=m;while(i<a.length&&!a[i][j])i++;if(i===a.length)continue;
       [a[i],a[m]]=[a[m],a[i]];
       for(let t=m+1;t<a.length;t++){
          let q=a[t][j];
          for(let k=j;k<a[t].length;k++)a[t][k]=a[t][k]*a[m][j]-a[m][k]*q;
       }
       m++
    }
    return m
 }
 const Q=16777216;
 for(let c of ref.cases){
    stats.cases++;
    let d=c.K0.length,p=c.K0[0].length,n=c.Ke[0].length;
    let a=Array.from({length:p+n},(_,k)=>Array.from({length:d},(_,j)=>k<p?c.K0[j][k]:c.Ke[j][k-p]));
    need(d<=5&&n+p<=8&&a.flat().every(x=>Number.isInteger(x)&&Math.abs(x)<=32)&&c.R.flat().every(x=>Number.isInteger(x)&&Math.abs(x)<100000),'small integers');
    const joint=rank(a);
    need(joint===c.actual.exact_joint_rank&&rank(a.slice(0,p))===c.actual.exact_preserved_rank,'rank');
    let keep=0,put=0,peak=0,writes=[],norm=0n,normd=1n;
    for(let [row,r]of c.exact_update_rationals.entries()){
       let z=r.map(parse),den=z.reduce((m,[a,b])=>m*b/gcd(m,b),1n),num=z.map(([u,v])=>u*(den/v));
       let b=Array(p).fill(0).concat(c.R[row]);
       need(rank(a.concat([num]))===joint,'row span');
       for(let k=0;k<a.length;k++){
          need(a[k].reduce((s,x,j)=>s+BigInt(x)*num[j],0n)===BigInt(b[k])*den,'rational interpolation');
          stats.exact_checks++
       }
       norm=norm*den*den+normd*num.reduce((s,u)=>s+u*u,0n);normd*=den*den;
       let w=num.map(u=>{
          let q=u*BigInt(Q),v=q<0n?-q:q,k=v/den,t=2n*(v%den);
          if(t>den||(t===den&&k%2n))k++;
          return Number(q<0n?-k:k)
       });
       need(w.every(x=>Math.abs(x)<2**31-32),'Q24 range');
       let e=a.map((t,k)=>Q*b[k]-t.reduce((s,v,j)=>s+v*w[j],0));
       keep=Math.max(keep,...e.slice(0,p).map(Math.abs));put=Math.max(put,...e.slice(p).map(Math.abs));
       let q=0,step=Array(d).fill(0);
       function find(i){
          if(i===d){
             for(let k=0;k<a.length;k++){
                let s=0;for(let j=0;j<d;j++)s+=step[j]*a[k][j];
                if(s!==e[k])return false
             }
             return true
          }
          for(let j=0;j<=2*q;j++){
             step[i]=j%2?-(j+1)/2:j/2;
             if(find(i+1))return true
          }
          return false
       }
       for(q=0;q<=8;q++)if(find(0))break;
       if(q>8){
          need([6,11].includes(c.case)&&d===a.length+1,'exceptional dimensions');
          const det=x=>x.length===1?BigInt(x[0][0]):x[0].reduce((s,y,i)=>s+(i%2?-1n:1n)*BigInt(y)*det(x.slice(1).map(t=>t.filter((_,k)=>i!==k))),0n);
          let slot=0,t,D;
          for(;slot<d;slot++){
             t=a.map(r=>r.filter((_,k)=>k!==slot));D=det(t);if(D)break
          }
          need(!!D,'invertible');
          let best=129,correction;
          for(let v=-128;v<=128;v++){
              let r=e.map((x,i)=>x-v*a[i][slot]);
              let nums=r.map((_,k)=>det(t.map((a,i)=>a.map((y,j)=>k===j?r[i]:y))));
              if(nums.some(x=>x%D))continue;
              let test=nums.map(x=>Number(x/D));test.splice(slot,0,v);
              let bound=Math.max(...test.map(Math.abs));
              if(bound<best){best=bound;correction=test}
          }
          if(correction)step=correction;q=best
       }
       if(q<=128){
          let final=w.map((x,j)=>x+step[j]);
          for(let k=0;k<a.length;k++)need(a[k].reduce((s,x,j)=>s+BigInt(x)*BigInt(final[j]),0n)===BigInt(Q*b[k]),'exact fixed-point');
          stats.nonzero_corrections+=step.filter(x=>x!==0).length;stats.peak_correction=Math.max(stats.peak_correction,q);
          writes.push(final)
       }else writes.push(null);
       stats.rows++;stats.coefficients+=d;peak=Math.max(peak,q)
    }
    let [u,v]=parse(c.exact_squared_minimum_norm);need(norm*v===u*normd,'norm');
    stats.max_keep_lsu=Math.max(stats.max_keep_lsu,keep);stats.max_edit_lsu=Math.max(stats.max_edit_lsu,put);
    stats.naive_keep_fail+=+(keep>0);stats.naive_edit_fail+=+(put>0);stats.already_exact+=+(!keep&&!put);
    if(peak>128)stats.residual_cases.push(c.case);else stats.complete_after[peak]=(stats.complete_after[peak]||0)+1;
    if(peak>0&&peak<=128)stats.changed_cases++;
    stats.writes.push({case:c.case,radius:peak<=128?peak:null,Q24:writes})
 }
 return stats
}function geometry(map,read){
 let tensors={},r={},stats={bytes:0,members:0,words:0,zones:{}};
 for(let [k,b]of Object.entries(map)){
    let i=Number(k.slice(1));
    if(i>8000){
       let q=readGzip(b,read);r[i]=JSON.parse(utf(q.body));stats.bytes+=q.size
    }else{
       let data=checked(read(b),b),v=unpack(data);
       stats.bytes+=data.length;stats.members+=Object.keys(v.tensors).length;stats.words+=v.words;
       tensors[i]=Object.fromEntries(Object.entries(v.tensors).map(([n,t])=>[n,t.arr]))
    }
 }
 const numeric=(a,b)=>{need(a.length===b.length,'shape');let peak=0,ss=0;
    for(let i=0;i<a.length;i++){peak=Math.max(peak,Math.abs(a[i]-b[i]));ss+=(a[i]-b[i])**2}
    return {peak,rms:Math.sqrt(ss/a.length)}};
 for(let id of [2731,2732,2730]){
    let t=tensors[id];stats.zones[t.times.length-1]={density:numeric(t.density_actual,t.density_reference),flux:numeric(t.flux_sample,t.reference_flux),boundary:numeric(t.boundary_sample,t.reference_boundary)}
 }
 stats.reset={};
 for(let id of [2736,2737,2738,2739]){
    let t=tensors[id],a=stats.reset[id]={};
    for(let k of [16,32,64,128]){
       let v=a[k]={current:numeric(t['density_'+k],t.reference)};let u=t['old_density_'+k];
       if(u)v.previous=numeric(u,t.reference)
    }
 }
 stats.mesh={};
 for(let id of [2754,2751,2752,2753,2750]){
   let t=tensors[id],a=t.density,n=t.grid.length,m=t.intensity.length;
   need(n*m===a.length&&t.weights.length===n,'mesh dimensions');
   let low=Infinity,high=-Infinity;
   for(let i=0;i<m;i++){
       let mass=0;for(let j=0;j<n;j++)mass+=t.weights[j]*a[i*n+j];
       low=Math.min(low,mass);high=Math.max(high,mass)
   }
   stats.mesh[m-1]={low,high}
 }
 const edit=editMicro(r[8874]);let geo=r[8875];
 const angles=geo.angle_sweep.map(z=>{
   let a=z.angle_radians;
   let ideal=a===0?null:Math.sqrt(17)/4/Math.sin(a);
   if(ideal!==null)need(Math.abs(ideal-z.theoretical_minimum_norm)<=1e-12*ideal,'angle');
   if(z.exact.update_norm!==undefined)need(Math.abs(z.exact.update_norm-ideal)<=1e-12*ideal,'exact norm');
   return [a,z.exact.status,ideal,ideal===null?null:1/Math.sin(a)<128]
 });
 let moment={};
 for(let i of [8873,8877,8878]){
    let a=r[i],t=a.records.moment_nonclosure;
    need(!a.all_blockers_closed&&!a.bp_replacement&&!a.multimodal_foundation_advantage,'boundary');
    let now=numeric(t.moments_plus,t.moments_minus).peak,future=Math.abs(t.future_risk_plus-t.future_risk_minus);
    need(Math.abs(now-t.max_current_moment_difference)<1e-13&&Math.abs(future-t.future_risk_difference)<1e-13,'moments');
    moment[i]={now,future,first_passage:a.records.first_passage.length,renewal:a.records.renewal.length}
 }
 const axes=[r[8862].time,...r[8863].map(z=>z.time),r[8872].times];
 need(axes.every(a=>a.every((x,j)=>Number.isFinite(x)&&(!j||x>a[j-1]))),'trajectory');
 stats.time_points=axes.map(x=>x.length);
 stats.flow={ratio:r[8774].improvement_ratio,failures:r[8819].failures.length};
 return {edit,angles,moment,stats}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(geometry(map,read))+'\n',{flag:'wx'});
