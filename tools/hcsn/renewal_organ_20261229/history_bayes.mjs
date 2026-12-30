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
function untarSelected(bytes,pattern){
 let i=0,files=Object.create(null);
 while(i+512<=bytes.length&&bytes[i]){
    const get=(k,n)=>String.fromCharCode(...bytes.subarray(i+k,i+k+n)).split('\0')[0];
    let name=get(0,100),kind=get(156,1),sum=0;
    const number=s=>{let t=s.trim();need(/^[0-7]+$/.test(t),'integer');return parseInt(t,8)};
    const length=number(get(124,12));for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
    need(number(get(148,8))===sum&&length<=7500000&&i+512+length<=bytes.length,'header');
    need(kind==='x'||kind==='0'||kind==='','tar member type');
    if(kind!=='x'&&pattern.test(name)){
       let key=name.split('/').at(-1);need(!Object.hasOwn(files,key),'duplicate');
       let b=bytes.slice(i+512,i+512+length);
       files[key]={hash:digest(b),size:length,data:key.endsWith('.json')?JSON.parse(utf(b)):key.endsWith('.npz')?unpack(b).tensors:null}
    }
    i+=512*(1+Math.ceil(length/512));
 }
 need(bytes.slice(i).every(a=>!a),'trailing');
 return files
}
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
return {hash:digest(raw),size:raw.length,plain:tar.length,body:tar}}
function bayesStudy(map,read){
 let r={},h={};
 for(let [k,oid]of Object.entries(map))if(k[0]==='R'){
    let x=checked(read(oid),oid);r[k.slice(1)]=JSON.parse(utf(x));h[k.slice(1)]=digest(x)
 }
 let pack=readGzip(map.P8855,read),copy=readGzip(map.P8854,read),a=untarSelected(pack.body,/\/(?:manifest\.json|weights\.npz|cases_v2\.json)$/);
 let w=a['weights.npz'],m=a['manifest.json'].data,casefile=a['cases_v2.json'];
 need(w.hash===m.weights_sha256&&m.identity===r[604].identity&&m.identity===r[579].numeric_identity&&h[604]===a['manifest.json'].hash,'model');
 need(casefile.hash===r[576].cases_sha256&&casefile.hash===r[587].cases_sha256&&casefile.hash===r[594].cases_sha256,'cases');
 for(let i of [577,579])for(let x of [pack.hash,w.hash,casefile.hash])need(r[i].files.some(t=>t.sha256===x),'file manifest');
 need(h[12753]===digest(copy.body)&&h[12739]===r[12753].binding_sha256&&h[12739]===r[12752].binding_sha256,'binding');
 need(r[12753].model_digest===r[12754].model_digest&&r[12753].model_digest===r[12739].model_digest,'identity');
 need(h[12424]===r[12417].qualification_sha256&&h[12419]===r[12427].report_sha256&&h[12743]===r[12419].source_bounds_sha256,'proof receipts');
 const historical=[];
 for(let i of [582,584,586]){
    let p=r[i];need(p.core_identity===m.identity&&!p.dense_scaling_gain_proved&&!p.dense_semantic_quality_gain_proved&&!p.broad_foundation_capability_proved,'scope');
    let sum=k=>p.groups.reduce((s,v)=>s+(Array.isArray(v[k])?v[k].length:v[k]),0);
    historical.push({reported_size:p.original_dense_parameters,events:sum('events'),full_coordinate_changes:sum('full_q24_changed_coordinates'),full_mismatches:sum('full_decision_mismatches'),lane_mismatches:sum('lane_decision_mismatches')})
 }
 need(r[592].groups.length===8&&!r[592].broad_foundation_capability_proved,'compact');
 let Q=2**24,U=w.data.event_weights;
 need(U.k==='<f8'&&U.dims.join(',')==='2,2,2,2','kernel');
 let M=Array.from({length:4},(_,i)=>Array.from(U.arr.slice(4*i,4*i+4)));
 const step=(p,a,o)=>{let [x,y,z,t]=M[2*a+o],u=(1-p)*x+p*z,v=(1-p)*y+p*t;return [v/(u+v),u+v]};
 const edits=[['native24',24],['late24',24],['late30',30]],validation={};
 for(let [mode,b]of edits){
    let W=M.map(row=>row.map(x=>Math.round(2**b*x)));
    function update(p,a,o){
       let [x,y,z,t]=W[a*2+o].map(BigInt),R=BigInt(Q),s=BigInt(p);
       let u=(R-s)*x+s*z,v=(R-s)*y+s*t;
       if(mode==='native24'){u=(u+R/2n)/R;v=(v+R/2n)/R}
       let n=u+v,k=0n,y0=v;
       for(let i=0;i<3;i++){
          let shift=y0*256n;need(shift<(1n<<63n),'range');k=k*256n+shift/n;y0=shift%n
       }
       k+=BigInt(2n*y0>=n);
       need(k===(2n*v*R+n)/(2n*n),'exact quotient');return Number(k)
    }
    let local=0,steps=0,global=0,tested=0,compared=0,changed=0;
    for(let data of r[12744].cases)if(data.expected.status==='returned'){
       if(mode==='native24')need(update(...data.arguments)===data.expected.values[0],'workload');
       compared++
    }
    for(let y of r[12753].one_step_results){
       let [i,a,o]=y.arguments,v=update(i,a,o),ref=step(i/Q,a,o)[0];
       need(Math.abs(ref-y.fp64_probability)<1e-13,'reference');
       if(mode==='native24')need(v===y.native_q24&&v===y.oracle_q24,'source');
       local=Math.max(local,Math.abs(v/Q-ref));tested++
    }
    for(let e of r[12753].episodes){
       let u=e.initial_q24,p=u/Q;
       for(let t of e.trajectory){
          if(mode==='native24')need(u===t.input_q24,'state');
          p=step(p,t.action,t.observation)[0];
          u=update(u,t.action,t.observation);steps++;
          need(Math.abs(p-t.fp64_probability)<1e-13,'ideal');
          if(mode==='native24')need(u===t.native_q24&&u===t.oracle_q24,'transition');
          global=Math.max(global,Math.abs(p-u/Q));changed+=+(u!==t.native_q24)
       }
    }
    validation[mode]={W,valid_workload:compared,tested,local,steps,global,changed}
 }
 const memory={};
 for(let n of [6,12,16]){
   let post=[.5],mass=[1];
   for(let i=0;i<n;i++){
      let P=[],H=[];
      for(let j=0;j<post.length;j++)for(let o of [0,1]){
         let [p,s]=step(post[j],0,o);P.push(p);H.push(s*mass[j])
      }
      post=P;mass=H
   }
   const losses={};
   for(let k of [0,1,2,3,4,6,8,12,16])if(k<=n){
      let N=1<<k,v=new Float64Array(N),s=new Float64Array(N);
      for(let j=0;j<post.length;j++){v[j%N]+=post[j]*mass[j];s[j%N]+=mass[j]}
      let loss=0;for(let j=0;j<post.length;j++)loss+=mass[j]*(post[j]-v[j%N]/s[j%N])**2;
      losses[k]=loss/mass.reduce((a,b)=>a+b,0)
   }
   memory[n]=losses
 }
 need(Math.abs(memory[6][1]-r[594].optimal_latest_observation_lower_bound.brier_excess_lower_bound)<1e-13,'suffix');
 return {historical,matrices:M,weight_hash:w.hash,archive_hash:pack.hash,native_prior_review_upper:r[12419].uniform_probability_error_nearest_q24_initial.display,upstream_valid_inputs:r[12424].checked,validation,memory}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(bayesStudy(map,read))+'\n',{flag:'wx'});
