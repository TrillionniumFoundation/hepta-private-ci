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
return {size:raw.length,plain:tar.length,body:tar}}function intervalStudy(map,read){
 const files={};let bytes=0,plain=0;
 for(let [k,b]of Object.entries(map)){
    let z=readGzip(b,read);files[k.slice(1)]=JSON.parse(utf(z.body));bytes+=z.size;plain+=z.plain
 }
 const study=files[9813],equal=files[9811],replay=files[9833],smoke=files[9816];
 need([study,equal,replay].every(v=>v.records.length===324)&&smoke.records.length===4,'records');
 const keys=v=>[v.group,v.seed,v.shots,v.protected,v.level,v.k].join('|');
 function dict(v){let d=Object.fromEntries(v.records.map(t=>[keys(t),t]));need(Object.keys(d).length===v.records.length,'keys');return d}
 let altern=dict(equal),verify=dict(replay),digests=new Set(),heads=new Set(),stats={},paired={},aux={};
 function aggregate(g,n,h,loss){
    let m=stats[g]??={n:0,hits:0,loss:0};m.n+=n;m.hits+=h;m.loss+=loss*n
 }
 function counter(g){
    return paired[g]??={cases:0,support:0,raw_invalid_support:0,raw_invalid_query:0,raw_invalid_older:0,peak_support_error:0,peak_query_error:0,peak_probability_error:0,query_hit_changes_alt:0,old_hit_changes_alt:0,softmax_switches:0,win_loss:0,lose_loss:0}
 }
 for(let row of study.records){
   let alt=altern[keys(row)],v=verify[keys(row)];need(!!alt&&!!v&&alt.query_digest===row.query_digest,'id');
   digests.add(row.query_digest);
   let group=row.protected?'protected':'regular';
   for(let part of ['query','older']){
      let u=v.before[part];need(u.hits===row.before[part].hits&&u.n===row[part+'_n'],'base');
      aggregate(group+'_'+part+'_base',u.n,u.hits,u.mean_nll)
   }
   for(let name of ['target_only','strict_output']){
      let z=row.editors[name],q=alt.editors[name],h=v.heads[name],s=counter(group+'_'+name);
      need(z.status==='returned'&&z.converged&&q.status==='returned'&&q.converged&&h.status==='passed'&&h.converged&&h.weight_sha256.length===64,'solver');
      heads.add(h.weight_sha256);s.cases++;s.support+=row.support_n;s.raw_invalid_support+=z.support.violated_rows;s.peak_support_error=Math.max(s.peak_support_error,z.support.simplex_violation);
      for(let part of ['query','older']){
         let y=h.panels[part];need(y.hits===z[part].hits&&y.n===row[part+'_n']&&h.matches_primary[part]&&y.minimum>=0,'replay');
         s['raw_invalid_'+part]+=z[part].violated_rows;s.peak_probability_error=Math.max(s.peak_probability_error,y.mass_error);
         s.softmax_switches+=y.probability_argmax_mismatch;
         aggregate(group+'_'+part+'_'+name,y.n,y.hits,y.mean_nll)
      }
      s.peak_query_error=Math.max(s.peak_query_error,z.query.simplex_violation);
      s.query_hit_changes_alt+=+(z.query.hits!==q.query.hits);
      s.old_hit_changes_alt+=+(z.older.hits!==q.older.hits);
      let reference=v.heads[name==='target_only'?'strict_output':'target_only'].panels.query.mean_nll,loss=h.panels.query.mean_nll;
      s.win_loss+=+(loss<reference);s.lose_loss+=+(loss>reference)
   }
 }
 for(let s of Object.values(stats)){s.loss/=s.n;s.accuracy=s.hits/s.n}
 for(let ix of [9822,9824,9827]){
    let cases=files[ix].records,s=aux[ix]={rows:cases.length,methods:0,completed:0,converged:0,total:0,hits:0};
    let visit=(q,ok,a)=>{
       s.methods++;s.completed+=+ok;s.converged+=+!!a?.converged;
       if(q){need(Number.isInteger(q.n)&&Number.isInteger(q.hits)&&q.n>=q.hits,'metrics');s.total+=q.n;s.hits+=q.hits}
    };
    for(let x of cases)if(x.methods)for(let u of Object.values(x.methods))visit(u.evaluation?.query,u.status==='returned',u.audit);
    else visit(x.result?.quality?.query,x.exit_code===0&&!x.timed_out,x.result?.audit)
 }
 return {bytes,plain,smoke:smoke.records.length,settings:study.records.length,query_digests:digests.size,head_digests:heads.size,stats,paired,aux}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(intervalStudy(map,read))+'\n',{flag:'wx'});
