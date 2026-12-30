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
return {size:raw.length,plain:tar.length,body:tar}}function planning(map,read){
 const sets={},ops={files:0,rows:0,values:0,peak_dense:0,peak_ode:0,peak_mass:0,minimum:Infinity},pairs={},supports={};
 const all=new Set(),seen=new Set();
 let groups={files:0,raw_bytes:0,plain_bytes:0,executions:0,queries:0,actions:0,utility_error:0,worlds:0,unmatched_support_rows:0,duplicate_support_rows:0};
 const moments={};
 function check(v){
    need(v.queries.length===6&&typeof v.world==='string'&&v.world.length===64,'world');
    all.add(v.world);let r=0,f=0;
    for(let q of v.queries){
       need(Number(q.answer===q.target)===q.reward&&q.fee>=0&&Math.abs(q.utility-(q.reward-q.fee))<1e-12,'query');
       groups.queries++;groups.actions+=q.actions.length;r+=q.reward;f+=q.fee
    }
    let e=Math.max(Math.abs(r/6-v.reward),Math.abs(f/6-v.fee),Math.abs((r-f)/6-v.utility));
    need(e<1e-12,'utility');groups.utility_error=Math.max(groups.utility_error,e);
    groups.executions++
 }
 function compare(a,b,key){
    let s=pairs[key]??={n:0,changed_queries:0,changed_execution:0,changed_checkpoint:0,changed_checkpoint_execution:0,changed_utility:0,changed_compute_count:0};
    need(a.world===b.world,'paired');
    let tmp=s.changed_queries,chk=s.changed_checkpoint;
    for(let i=0;i<6;i++){
       let x=a.queries[i],y=b.queries[i];
       const behavior=t=>JSON.stringify([t.target,t.answer,t.actions,t.reward,t.utility,t.submitted_after,t.fee]);
       s.changed_queries+=+(behavior(x)!==behavior(y));s.changed_checkpoint+=+(x.checkpoint_sha256!==y.checkpoint_sha256)
    }
    s.n++;s.changed_utility+=+(a.utility!==b.utility);s.changed_execution+=+(tmp!==s.changed_queries);
    s.changed_checkpoint_execution+=+(chk!==s.changed_checkpoint);s.changed_compute_count+=+(a.belief_evaluations!==b.belief_evaluations)
 }
 for(let [k,b]of Object.entries(map)){
    let z=readGzip(b,read);groups.files++;groups.raw_bytes+=z.size;groups.plain_bytes+=z.plain;
    let v=JSON.parse(utf(z.body));
    if(v.arms){
       let names=Object.keys(v.arms),len=v.worlds.length;
       need(names.length===10&&names.every(n=>v.arms[n].length===len),'arms');
       let domain= k==='P9834'?'development':v.domain,ss=supports[domain]??={n:0,files:0,arms:{}};
       ss.files++;
       for(let j=0;j<len;j++){
          let world=v.worlds[j].fingerprint,ident=[domain,v.fit,world].join('|');
          let ok=true;
          for(let name of names){
             let row=v.arms[name][j];if(!row?.queries){need(name==='mean'&&row.invalid&&world===row.world,'flagged');ok=false;let h=groups.incomplete??={};let idx=k+'_'+name;h[idx]=(h[idx]||0)+1;continue}check(row);ok=ok&&world===row.world;
          }
          if(domain!=='development'){
             compare(v.arms.A[j],v.arms.C[j],domain+'_A_C');
             compare(v.arms.D[j],v.arms.hmm[j],domain+'_D_hmm');
             compare(v.arms.B[j],v.arms.D[j],domain+'_B_D');
             let m=moments[domain]??={};
             for(let arm of names)if(arm!=='mean'){
                 let e=m[arm]??={n:0,mean_reward:0,mean_utility:0,vs_free_win:0,vs_free_loss:0,vs_hmm_win:0,vs_hmm_loss:0};
                 let t=v.arms[arm][j];e.n++;e.mean_reward+=t.reward;e.mean_utility+=t.utility;
                 for(let control of ['free','hmm']){
                    let u=v.arms[control][j].utility;
                    e['vs_'+control+'_win']+=+(t.utility>u+1e-12);
                    e['vs_'+control+'_loss']+=+(t.utility<u-1e-12)
                 }
             }
          }
          if(!ok){groups.unmatched_support_rows++;continue}
          if(seen.has(ident)){groups.duplicate_support_rows++;continue}
          seen.add(ident);ss.n++;
          let ref=v.arms.free[j];
          for(let n of names){
             let row=v.arms[n][j],m=ss.arms[n]??={reward:0,fee:0,utility:0,beats_free:0,below_free:0};
             m.reward+=row.reward;m.fee+=row.fee;m.utility+=row.utility;
             m.beats_free+=+(row.utility>ref.utility+1e-12);m.below_free+=+(row.utility<ref.utility-1e-12)
          }
       }
    }else if(v.rows[0].fast){
       ops.files++;
       for(let t of v.rows){
          let n=t.fast.length,peak=0,ode=0,mass=0,min=Infinity;
          need(n===40,'operator');
          for(let i=0;i<n;i++){
             let s=0;
             for(let j=0;j<n;j++){
                let x=t.fast[i][j];
                min=Math.min(min,x);peak=Math.max(peak,Math.abs(x-t.dense[i][j]));
                ode=Math.max(ode,Math.abs(x-t.ode[i][j]));s+=x;ops.values++
             }
             mass=Math.max(mass,Math.abs(s-1))
          }
          need(Math.abs(peak-t.dense_error)<1e-12&&Math.abs(ode-t.ode_error)<1e-12&&Math.abs(mass-t.mass_error)<1e-12,'operator errors');
          ops.peak_dense=Math.max(ops.peak_dense,peak);ops.peak_ode=Math.max(ops.peak_ode,ode);ops.peak_mass=Math.max(ops.peak_mass,mass);ops.minimum=Math.min(ops.minimum,min);ops.rows++
       }
    }else{
       for(let t of v.rows){
          let outcomes=t.results||t.outcomes;
          if(!outcomes){check(t.record);continue}
          let first=outcomes.baseline||outcomes.dense;
          for(let [arm,row]of Object.entries(outcomes)){
             check(row);
             if(row!==first)compare(first,row,(outcomes.forest?'forest_':outcomes.batched?'batch_':'dense_')+arm)
          }
       }
    }
 }
 for(let s of Object.values(supports))for(let row of Object.values(s.arms))for(let k of ['reward','fee','utility'])row[k]/=s.n;
 groups.worlds=all.size;
 for(let dm of Object.values(moments))for(let v of Object.values(dm)){v.mean_reward/=v.n;v.mean_utility/=v.n}
 return {groups,ops,pairs,supports,moments}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(planning(map,read))+'\n',{flag:'wx'});
