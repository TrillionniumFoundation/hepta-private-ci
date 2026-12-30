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
function scoreCore(z,y){
 const K=72;let n=y.length;
 need(n*K===z.length&&y.every(x=>Number.isInteger(x)&&x>=0&&x<K),'labels');
 let nll=0,ok=0,margin=0;
 for(let i=0,j=0;i<n;i++,j+=K){
   let m=j,s=0,e=0;
   for(let c=j;c<j+K;c++){if(z[c]>z[m])m=c;s+=z[c]}
   for(let c=j;c<j+K;c++)e+=Math.exp(z[c]-z[m]);
   const v=z[j+y[i]];
   nll+=z[m]+Math.log(e)-v;ok+=+(m===j+y[i]);margin+=v-s/K
 }
 return {n,nll:nll/n,accuracy:ok/n,correct:ok,centered_true:margin/n}
}
function arraysMatch(ref,newset){
 if(ref.length!==newset.length)return false;
 for(let i=0;i<ref.length;i++)if(ref[i]!==newset[i])return false;
 return true
}
function scoreGroup(A,V,U,B,y){
 const contrast=(a,b,c,d)=>Float64Array.from(A,(x,j)=>a*x+b*V[j]+c*U[j]+d*B[j]);
 let S=contrast(0,1,1,-1),I=contrast(1,-1,-1,1),J=contrast(.5,.5,.5,-.5),C=contrast(1,0,0,-1),D=contrast(1,-.5,-.5,0);
 return Object.fromEntries(Object.entries({A,V,U,B,S,I,J,C,D}).map(([k,v])=>[k,scoreCore(v,y)]))
}
function meanAcross(z){let c=z.length;return Float64Array.from(z[0],(_,j)=>z.reduce((s,x)=>s+x[j],0)/c)}
function scoresAverage(scores){
 need(scores.length>0,'average');
 const n=scores.length;
 return {members:n,...Object.fromEntries(['nll','accuracy','centered_true'].map(k=>[k,scores.reduce((s,x)=>s+x[k],0)/n]))}
}
function rankArray(reader,oid){let raw=checked(reader(oid),oid),{tensors,words}=unpack(raw);return {tensors,words,bytes:raw.length}}

function factor(z,y,rows=12){
 const cols=72/rows,ar=new Float64Array(rows),ac=new Float64Array(cols),q=new Float64Array(z.length),buf=new Float64Array(72);
 let a=0,b=0,c=0,d=0,mi=0,shift=0,changed=0,disagree=0,pacc=0,qacc=0;
 const pick=v=>v.indexOf(Math.max(...v));
 for(let i=0,j=0;i<y.length;i++,j+=72){
   ar.fill(0);ac.fill(0);let idx=0;
   for(let k=1;k<72;k++)if(z[j+k]>z[j+idx])idx=k;
   let total=0;
   for(let k=0;k<72;k++){let u=Math.exp(z[j+k]-z[j+idx]);need(u>0,'underflow');buf[k]=u;ar[Math.floor(k/cols)]+=u;ac[k%cols]+=u;total+=u}
   let mr=pick(ar),mc=pick(ac),r=Math.floor(y[i]/cols),s=y[i]%cols;
   a+=+(r===mr);b+=+(s===mc);c+=+(r===Math.floor(idx/cols));d+=+(s===idx%cols);
   changed+=+(idx!==mr*cols+mc);pacc+=+(idx===y[i]);qacc+=+(mr*cols+mc===y[i]);
   for(let k=0;k<72;k++){
     let v=buf[k]/total,e=ar[Math.floor(k/cols)]*ac[k%cols]/total**2;
     q[j+k]=Math.log(e);mi+=v*(Math.log(v)-q[j+k]);
     if(k===y[i])shift+=Math.log(v)-q[j+k]
   }
 }
 let P=scoreCore(z,y),Q=scoreCore(q,y);need(Math.abs(shift/y.length-(Q.nll-P.nll))<1e-10,'factor identity');
 return {product_nll:Q.nll,product_accuracy:Q.accuracy,mean_mi:mi/y.length,interaction_gain:shift/y.length,reassigned:changed,row_marginal_top1:a/y.length,col_marginal_top1:b/y.length,row_joint_top1:c/y.length,col_joint_top1:d/y.length}
}

function crossRead(ref,read){
 const names=['lif','literal','sdpa','smooth'], keys=['aligned','video_swapped','audio_swapped','both_swapped'];
 let split_check=[],encoding_12=0,encoding_6=0,components={},z={},frozen=null,target=null,cells=[],scores={},total={bytes:0,arrays:0,numeric:0},scores_by_ordinal={};
 function pull(i){
   let v=rankArray(read,ref['P'+i]);total.bytes+=v.bytes;total.arrays+=Object.keys(v.tensors).length;total.numeric+=v.words;return v.tensors
 }
 function sameSplit(t){let y=t.labels||t.y;need(y&&t.ids&&arraysMatch(t.ids.data,frozen)&&arraysMatch(target,y.arr),'split P');return y.arr}
 for(let j=0;j<4;j++){
   let t=pull(2484+j);
   if(!frozen){frozen=t.ids.data;target=t.labels.arr;need(target.length===1311,'cold')}
   sameSplit(t);
   let a=keys.map(k=>t[k].arr);
   cells.push(a);
   z[names[j]]=scoreGroup(...a,target);
   let old=JSON.parse(utf(checked(read(ref.R10105),ref.R10105))).held_actors[names[j]].by_mode;
   components[names[j]]=a.map((x,l)=>{
     let golden=old[keys[l]],m=factor(x,target,12),alt=factor(x,target,6);
     const eq=(r,c)=>Math.abs(r-golden.script_top1)<1e-9&&Math.abs(c-golden.instruction_top1)<1e-9;
     encoding_12+=+eq(m.row_marginal_top1,m.col_marginal_top1);encoding_6+=+eq(alt.col_marginal_top1,alt.row_marginal_top1);
     return {order12:m,order6:alt}
   })
 }
 let blend=keys.map((_,i)=>meanAcross(cells.map(t=>t[i])));
 z.mean=scoreGroup(...blend,target);
 return {components,encoding_12,encoding_6,z,pull,sameSplit,total,names,frozen,target,scores_by_ordinal}
}

function study(ref,read,phase=2){
 const {components,encoding_12,encoding_6,z,pull,sameSplit,total,names,frozen,target,scores_by_ordinal}=crossRead(ref,read);
 const R=i=>{let oid=ref['R'+i];return JSON.parse(utf(checked(read(oid),oid)))},upstream={},devel={};
 let record_bytes=0;for(let [key,oid]of Object.entries(ref))if(key[0]==='R'){let b=checked(read(oid),oid);JSON.parse(utf(b));record_bytes+=b.length}
 let evidence={records:record_bytes,panels:0,full_dev:0,swaps:0,development_hashes:0,max_nll_error:0,max_acc_error:0,gate_replays:0,run_replays:0,fisher_replays:0};
 function compare(s,g,n='nll',a='top1'){
  let delta=Math.abs(s.nll-g[n]);
  need(Number.isFinite(delta)&&delta<1e-5,'loss '+delta);evidence.max_nll_error=Math.max(evidence.max_nll_error,delta);
  if(!a)return;
  let e=Math.abs(s.accuracy-g[a]);need(e<1e-8,'accuracy '+e);
  evidence.max_acc_error=Math.max(evidence.max_acc_error,e)
 }
 const bymode=R(10105).held_actors;
 for(let j=0;j<4;j++){
  let arm=names[j],r=R(10106+j),fit=R(10110+j*3),oid=ref['P'+(2484+j)];
  need(fit.arm===arm&&r.arm===arm&&r.step===fit.selected_step&&r.sha256===digest(checked(read(oid),oid)),'recovery link');
  upstream[arm]={params:fit.params,width:fit.width,seed:fit.seed,steps:fit.train_steps.length,selected:fit.selected_step,first_grad_scalars:fit.train_steps[0].grad_scalars};
  for(let [mode,k]of Object.entries({aligned:'A',video_swapped:'V',audio_swapped:'U',both_swapped:'B'})){
    compare(z[arm][k],r.metrics[mode]);compare(z[arm][k],bymode[arm].by_mode[mode],'nll','joint_top1');evidence.swaps++
  }
  devel[arm]={};
  for(let [j2,name]of ['full',0,16,4].entries()){
    let i=2488+j*4+j2,t=pull(i),y=t.labels.arr;
    let obs=fit.observations.find(x=>x.step===(name==='full'?16:name));
    let expected=name==='full'?obs.full_dev_sha256:obs.panel_sha256;
    let b=ref['P'+i];need(digest(checked(read(b),b))===expected,'development digest');evidence.development_hashes++;
    let s=scoreCore(t.aligned.arr,y);devel[arm][name]=s;compare(s,name==='full'?obs.full_development.aligned:obs.panel.aligned);
    if(name==='full')evidence.full_dev++;else evidence.panels++
  }
 }
 let result={upstream,evidence,total,devel,encoding_12,encoding_6,recovery:z,components};
 if(phase===1)return result;
 const seal=R(10191),fisher=R(10193),up=R(10192),gate=R(10194);
 need(digest(checked(read(ref.R10191),ref.R10191))===fisher.seal_sha256,'seal digest');
 let terminal_sha=digest(checked(read(ref.R10193),ref.R10193));
 need(terminal_sha===up.terminal_sha256,'fisher receipt');
 const summaries={};
 function armScore(i,temperature=null){
   let t=pull(i),y=t.y||t.labels;
   let paired=arraysMatch(frozen,t.ids.data)&&arraysMatch(target,y.arr);
   let v=t.scores.arr;need(y.arr.length===1311,'size');
   let row={paired,raw:scoreCore(v,y.arr),order12:factor(v,y.arr,12),order6:factor(v,y.arr,6)};
   if(temperature!==null){
     let prior=Float64Array.from(v,(_,j)=>Math.log(seal.counts[j%72]));
     let restored=Float64Array.from(v,(x,j)=>temperature*x+prior[j]);
     let scaled=Float64Array.from(v,x=>temperature*x);
     row.temperature=temperature;row.restored=scoreCore(restored,y.arr);row.scaled=scoreCore(scaled,y.arr);row.prior=scoreCore(prior,y.arr)
   }
   scores_by_ordinal[i]=row;return row
 }
 for(let [j,method] of ['bp','full','head','shuffled'].entries()){
   for(let [h,prefix]of [128,16].entries()){
     let rows=[];
     for(let [k,seed]of [137,311,557].entries()){
       let i=2563+12*j+4*k+2*h;
       let key=method+'-'+seed,entry=seal.candidates[key].find(t=>t.steps===prefix);
       let u=armScore(i,entry.temperature),gold=fisher.cold[key][prefix];
       compare(u.raw,gold.raw);compare(u.restored,gold.temperature_prior);
       for(let mode of ['raw','temperature_prior'])if(seal.picks[key][mode]===key+'-'+prefix+'.pt')compare(mode==='raw'?u.raw:u.restored,fisher.chosen[key][mode]);rows.push(u);evidence.fisher_replays++
     }
     summaries[method+'_'+prefix]=group(rows)
   }
 }
 function group(rows){
   let o=scoresAverage(rows.map(t=>t.raw));o.paired=rows.filter(t=>t.paired).length;
   if(rows[0].restored)for(let x of ['restored','scaled','prior'])o[x]=scoresAverage(rows.map(t=>t[x]));
   for(let k of ['order12','order6']){
     o[k]={};for(let field of ['interaction_gain','mean_mi','product_nll','product_accuracy','row_marginal_top1','col_marginal_top1'])o[k][field]=rows.reduce((s,t)=>s+t[k][field],0)/rows.length
   }
   return o
 }
 const names_gate={"2611":"lif-137-step829","2612":"lif-137-step9099","2613":"lif-311-step787","2614":"lif-311-step8337","2615":"lif-557-step656","2616":"lif-557-step8119","2617":"literal-137-step128","2618":"literal-137-step383","2619":"literal-137-step4783","2620":"literal-311-step366","2621":"literal-311-step3834","2622":"literal-557-step128","2623":"literal-557-step3988","2624":"literal-557-step423","2625":"sdpa-137-step1238","2626":"sdpa-137-step128","2627":"sdpa-137-step13559","2628":"sdpa-311-step1127","2629":"sdpa-311-step11872","2630":"sdpa-557-step1107","2631":"sdpa-557-step128","2632":"sdpa-557-step9222","2633":"smooth-137-step128","2634":"smooth-137-step4378","2635":"smooth-311-step344","2636":"smooth-311-step4236","2637":"smooth-557-step128","2638":"smooth-557-step4459"};
 let gates_found=0;
 for(let [rank,name]of Object.entries(names_gate)){
   let [arm,step]=name.split('-step'),u=armScore(rank);
   let binding=gate.cells[arm].independent_replay['step'+step+'.pt'];
   let b=ref['P'+rank];need(binding.scores_sha256===digest(checked(read(b),b)),'gate binding');compare(u.raw,binding);
   let g=Object.values(gate.cells[arm].gates).filter(x=>x&&x.step===Number(step));
   for(let v of g){compare(u.raw,v,'cold_nll',null);gates_found++}
   evidence.gate_replays++
 }
 evidence.gate_entries=gates_found;
 let runs=[];
 for(let [j,arm]of names.entries()){
   let rows=[];
   for(let [k,seed]of [137,311,557].entries()){
     let i=2640+j*6+2*k,u=armScore(i),gold=gate.cells[arm+'-'+seed];
     compare(u.raw,gold,'nll','accuracy');rows.push(u);evidence.run_replays++
   }
   summaries['run_'+arm]=group(rows)
 }
 result.gates=summaries;result.numeric=scores_by_ordinal;
 return result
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
