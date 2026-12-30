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
function motionPair(a,b,c){
 const x=new Float32Array(a.slice().buffer),y=new Float32Array(b.slice().buffer),z=new Float32Array(c.slice().buffer);
 need(x.length===y.length&&x.length===z.length,'three heads');
 const sign=new Uint8Array(Math.ceil(x.length/5)),y2=new Float32Array(x.length),z2=new Float32Array(x.length);
 const exact=new Uint32Array(z.buffer),pred=new Uint32Array(z2.buffer);
 let counts=[0,0,0],error=0;
 for(let i=0;i<x.length;i++){
    y2[i]=2*x[i];z2[i]=2.5*x[i];
    let d=exact[i]-pred[i];
    need(Math.abs(d)<=1&&y[i]===y2[i],'integer drift');
    error=Math.max(error,Math.abs(z[i]-z2[i]));
    counts[d+1]++;sign[Math.floor(i/5)]+=(d+1)*(3**(i%5))
 }
 for(let i=0;i<x.length;i++)pred[i]+=Math.floor(sign[Math.floor(i/5)]/(3**(i%5)))%3-1;
 need(digest(new Uint8Array(y2.buffer))===digest(b)&&digest(new Uint8Array(z2.buffer))===digest(c),'lossless');
 return {words:x.length,corrections:counts,peak:error,raw_bytes:3*a.length,coded_bytes:a.length+sign.length,packed_sha256:digest(sign)}
}function hiaRoute(map,read){
 const Q=16777216,M=671089;
 const raw={},r={};let arrays=0,words=0,total=0;
 for(let [k,b]of Object.entries(map)){
   let a=checked(read(b),b);total+=a.length;
   if(k[0]==='R')r[k.slice(1)]=JSON.parse(utf(a));
   else {raw[k.slice(1)]=a;let z=new Float32Array(a.slice().buffer);
      need(z.every(Number.isFinite),'f32');words+=z.length;arrays++
   }
 }
 const round=t=>Number.isInteger(t)?t:Math.abs(t%1)===.5?2*Math.round(t/2):Math.round(t);
 const route=(d,mask)=>{
    let a=d.map(x=>Number(x/BigInt(Q))),b=d.map((x,k)=>Number((mask>>k&1?x:x-BigInt(4*Q*Q))/BigInt(Q)));
    need(a.every(z=>Math.abs(z)<=4*Q),'guard input');
    let c=a.map((s,i)=>[s,i]).filter(([s,i])=>mask>>i&1),cand=c.concat([[0,4],[0,4]]).sort((x,y)=>y[0]-x[0]);
    let v=Math.min(Q,cand[0][0]),u=Q-v,select=cand[0][0]-cand[1][0]>=M?cand[0][1]:4;
    let im=b.indexOf(Math.max(...b)),second=Math.max(...b.filter((_,k)=>k!==im));
    need(select===(v>=M&&b[im]-second>=M?im:4),'two rules');
    let r=Infinity;
    if(select!==4){
       let s=a[select];r=s-M;
       for(let [t,j]of c)if(j!==select)r=Math.min(r,Math.floor((s-t-M)/2))
    }else for(let [s,i]of c){
       let k=M-s;
       for(let [t,j]of c)if(j!==i)k=Math.max(k,Math.ceil((M+t-s)/2));
       r=Math.min(r,k-1)
    }
    need(r>=0,'margin');
    return {a,b,v,u,select,r}
 };
 let axis=r[15034].axis,stream=new Uint8Array(r[15034].tests),count=0,abst=0,rawChanges=0;
 need(axis.length===13&&stream.length===456976&&r[15034].margin===M,'grid');
 for(let a of axis)for(let b of axis)for(let c of axis)for(let d of axis){
    let s=[a,b,c,d],x=s.map(z=>BigInt(z*Q));
    for(let mask=0;mask<16;mask++){
       let j=route(x,mask).select;
       let order=s.map((y,i)=>[y,i]).filter(t=>mask>>t[1]&1).sort((x,y)=>y[0]-x[0]||y[1]-x[1]);
       let naive=order.length&&(order.length===1||order[0][0]-order[1][0]>=M)?order[0][1]:4;
       rawChanges+=+(naive!==j);stream[count++]=j;abst+=+(j===4)
    }
 }
 need(count===stream.length&&abst===r[15034].abstentions&&rawChanges===r[15034].raw_policy_changes&&digest(stream)===r[15034].action_stream_sha256,'grid results');
 let remainders=0;
 const edge=[-4*Q,-1,0,M-1,M,M+1,4*Q];
 for(let a of edge)for(let b of edge)for(let sign of [-1,1])for(let mask=0;mask<16;mask++){
   let d=[a,b,0,-1].map(z=>BigInt(z*Q+(Q-1)*(Math.sign(z)||sign)));
   route(d,mask);remainders++
 }
 need(remainders===r[15034].remainder_cases&&r[15038].authority==='DENY_ALL'&&r[15038].external_actions===0&&digest(checked(read(map.R15035),map.R15035))===r[15038].rows_sha256,'history');
 const panels={},mean=v=>v.reduce((a,b)=>a+b,0)/v.length;
 for(let [j,name]of ['0.1B','0.5B','1B'].entries()){
   let card=r[15038].sizes[j],n=card.width,A=raw[7+j],B=raw[10+j];
   let p=new Float32Array(A.slice().buffer),s=new Float32Array(B.slice().buffer);
   need(card.size===name&&card.fixture_sha256===digest(A)&&card.fixture_bytes===A.length&&p.length===8*n+4&&s.length===p.length&&r[15036].models[name]===r[15165][name].source_sha256,'input');
   let diff=0,delta=0;
   for(let k=0;k<p.length;k++)if(s[k]!==p[k]){need(k<4*n,'same weights');diff++;delta=Math.max(delta,Math.abs(p[k]-s[k]))}
   let stats={changed_fixture:diff,peak_fixture:delta,raw_changes:0,peak_scores:0,decisions:0,abstentions:0,alt_flips:0,decision_radius:Infinity,changed_rounding:0,post_mask_changes:0};
   for(let frame=0;frame<4;frame++){
      function dot(x){
         let dots=[];
         for(let h=0;h<4;h++){
           let a=4*n+h*(n+1);
           let t=BigInt(round(Q*x[a+n]))*BigInt(Q);
           for(let k=0;k<n;k++)t+=BigInt(round(Q*x[frame*n+k]))*BigInt(round(Q*x[a+k]));
           dots.push(t)
         }
         return dots;
      }
      let left=dot(p),right=dot(s);
      for(let k=0;k<4;k++){
         let z=Number((left[k]/BigInt(Q))-(right[k]/BigInt(Q)));
         stats.raw_changes+=+(z!==0);stats.peak_scores=Math.max(stats.peak_scores,Math.abs(z));
         stats.changed_rounding+=+(round(Number(left[k])/Q)!==Number(left[k]/BigInt(Q)))
      }
      for(let mask=0;mask<16;mask++){
         let m=r[15035].filter(t=>t.size===name&&t.frame===frame&&t.mask===mask);
         let x=route(left,mask),y=route(right,mask);
         need(m.length===1,'unique row');
         let z=m[0];need(z.raw_q24.join()===x.a.join()&&z.routed_q24.join()===x.b.join()&&z.v_q24===x.v&&z.u_q24===x.u&&z.selected===x.select,'physical result');
         stats.decisions++;stats.abstentions+=+(x.select===4);stats.alt_flips+=+(x.select!==y.select);stats.decision_radius=Math.min(stats.decision_radius,x.r);
         for(let k=0;k<4;k++)stats.post_mask_changes+=+(x.b[k]!==x.a[k]-(mask>>k&1?0:4*Q))
      }
   }
   need(stats.abstentions===card.abstentions&&stats.decisions===card.cases,'counts');
   let original=raw[13+j],parent=r[15165][name],v=new Float32Array(original.slice().buffer);
   const norm=x=>Math.sqrt(x.reduce((a,y)=>a+y*y,0));
   need(original.length===parent.bytes&&v.length===32*(n+1)&&v.filter(x=>x!==0).length===parent.edit.changed_coefficients&&Math.abs(norm(v)-parent.edit.stored_norm)<1e-9&&digest(original)===parent.weights_sha256&&parent.weights_sha256===r[15178].physical[name].motion_weights_sha256,'motion');
   let q={norm:norm(v),old_changed:parent.edit.changed_coefficients};
   if(j<2){
     let start=16+3*j;
     for(let [i,k]of [[start,2],[start+1,0],[start+2,3]]){
       let ix=15166+4*j+(k===2?0:2);
       let from=r[ix],u=r[ix+1],candidate=from.candidates[k],sha=digest(raw[i]);
       need(u.preset===name&&u.original===parent.weights_sha256&&u.weights['motion_0'+k+'.f32']===sha&&candidate.sha256===sha&&r[15180][name][k].fp32===sha&&Math.abs(norm(new Float32Array(raw[i].slice().buffer))-candidate.stats.stored_norm)<1e-9,'child');
       need(from.selection_counts.reduce((a,b)=>a+b)===102&&from.training_windows===102&&from.optimizer_steps===0&&from.training_steps===0,'selection')
     }
     need(r[15180][name][10].fp32===parent.weights_sha256,'reconstructed');
     q.siblings=motionPair(raw[start+1],raw[start],raw[start+2]);
     q.same_two_retained=[r[15166+4*j].retain.mse,r[15168+4*j].retain.mse]
   }
   panels[name]={stats,q}
 }
 const paired=(primary,alt)=>{
    const names=Object.keys(primary),d=names.map(k=>alt[k]-primary[k]);need(names.length===Object.keys(alt).length&&d.every(Number.isFinite),'cohort');
    const omit=d.map(t=>(d.length*mean(d)-t)/(d.length-1));
    return {n:d.length,wins:d.filter(x=>x>0).length,losses:d.filter(x=>x<0).length,mean_reduction:mean(d),omit:[Math.min(...omit),Math.max(...omit)]}
 };
 const h=r[1299].results,m=r[15181],base=h.model['0.1B'].scores.normal;
 let earlier={},overlap={},effects={};
 function compare(t,u){
    need(u.wins===t.wins&&u.losses===t.losses&&Math.abs(u.mean_reduction-t.mean_reduction)<1e-14&&(u.omit||u.exclude_one).every((x,i)=>Math.abs(x-t.omit[i])<1e-14),'pair scores')
 }
 for(let [k,u]of Object.entries(r[1299].comparisons)){
    let v=h.baselines[k]||h.model['0.1B'].scores[k],t=paired(base.capture_mse,v.capture_mse);
    compare(t,u);earlier[k]=t
 }
 let small=m.scores['0.1B'].captures;
 need(Object.keys(small).every(k=>k in base.capture_mse)&&m.new_independent_captures===0&&m.exploratory,'duplicate');
 for(let [k,u]of Object.entries(m.comparisons)){
    let t=paired(small,m.scores[k].captures);compare(t,u);overlap[k]=t
 }
 for(let [k,v]of Object.entries(h.model)){
    let own=v.scores.normal.capture_mse;
    let tmp={};
    for(let [s,o]of Object.entries({latest:h.baselines.latest,persist:h.baselines.persist,direct:h.baselines.direct,direct_gated:h.baselines.direct_gated,reset:v.scores.reset,no_gate:v.scores.no_gate,zero:v.scores.zero}))tmp[s]=paired(own,o.capture_mse);
    effects[k]={mean_mse:mean(Object.values(own)),function:v.function,utility:v.utility,advantage:v.advantage,delta:tmp}
 }
 return {arrays,words,total,grid:{count,abst,rawChanges,remainders},panels,original_failure:r[15179].exit,earlier,overlap,effects}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(hiaRoute(map,read))+'\n',{flag:'wx'});
