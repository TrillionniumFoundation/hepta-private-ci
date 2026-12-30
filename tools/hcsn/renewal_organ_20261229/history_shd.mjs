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
const scoreAverage=t=>t.reduce((s,v)=>s+v,0)/t.length;
function speakerMetrics(z,y,s){
 const groups=new Map(),len=y.length;
 need(z.length===20*len&&s.length===len&&len===2264,'SHD shape');
 let loss=0,correct=0;
 for(let i=0;i<len;i++){
   let key=s[i];if(!groups.has(key))groups.set(key,{n:0,correct:0,loss:0});
   let row=groups.get(key),offset=20*i,idx=offset,sum=0;
   for(let k=offset+1;k<offset+20;k++)if(z[k]>z[idx])idx=k;
   for(let k=offset;k<offset+20;k++)sum+=Math.exp(z[k]-z[idx]);
   let nll=z[idx]-z[offset+y[i]]+Math.log(sum),ok=+(idx===offset+y[i]);
   row.n++;row.correct+=ok;row.loss+=nll;correct+=ok;loss+=nll
 }
 let cells=[...groups.values()];need(cells.length===12,'speaker count');
 return {macro_accuracy:scoreAverage(cells.map(t=>t.correct/t.n)),macro_nll:scoreAverage(cells.map(t=>t.loss/t.n)),accuracy:correct/len,nll:loss/len}
}
function averageMetrics(ar){
 return Object.fromEntries(['macro_accuracy','macro_nll','accuracy','nll'].map(k=>[k,scoreAverage(ar.map(t=>t[k]))]))
}
function runSHD(map,read){
 let R={},stats={records:0,bytes:0,arrays:0,words:0,loaded:0,paired_rows:0,comparisons:0,max_nll_diff:0,max_accuracy_diff:0};
 for(let [key,b] of Object.entries(map)){
   if(key[0]!=='R')continue;
   let x=checked(read(b),b);R[key.slice(1)]=JSON.parse(utf(x));stats.records++;stats.bytes+=x.length
 }
 const retrieve=i=>{
   let key=map['P'+i],x=checked(read(key),key),{tensors,words}=unpack(x);stats.bytes+=x.length;stats.words+=words;stats.loaded++;stats.arrays+=Object.keys(tensors).length;return tensors
 };
 const kinds=['attention','cnn','fixed','lif','literal','no_feedback','smooth','fused_native','fused_reference','v2_native','v2_reference'];
 const inputs=['natural','fast','slow','reverse','silent'];
 let out={stats,methods:{}},first=null;
 const match=(a,b)=>a.length===b.length&&a.every((v,j)=>v===b[j]);
 function compare(v,acc,nll){
   const da=Math.abs(v.macro_accuracy-acc),dl=Math.abs(v.macro_nll-nll);
   need(Number.isFinite(da+dl),'finite reference');stats.comparisons++;
   stats.max_accuracy_diff=Math.max(stats.max_accuracy_diff,da);stats.max_nll_diff=Math.max(stats.max_nll_diff,dl)
 }
 let views={};
 for(let [j,name]of kinds.entries()){
   const datasets=[0,1,2].map(k=>retrieve(2397+j*3+k));
   if(!first)first=datasets[0];
   let y=first.y.arr,s=first.speaker.arr;
   for(let sample of datasets){
     for(let key of ['row','y','speaker'])need(match(sample[key].arr,first[key].arr),'SHD index '+name);
     stats.paired_rows+=y.length
   }
   const result=out.methods[name]={};
   result.silent_unique=datasets.map(t=>{
      let p=t.silent.arr,rows=new Set();for(let h=0;h<p.length;h+=20)rows.add(p.subarray(h,h+20).join(','));return rows.size
   });
   if(j>=7)views[name]=datasets;
   result.scores={};
   for(let input of inputs){
     let p=result.scores[input]={};
     for(let [key,a]of (input==='silent'?[['base',0]]:[['base',0],['cancel',1],['half',.5]])){
       let zs=datasets.map(o=>Float64Array.from(o[input].arr,(v,i)=>v-a*o.silent.arr[i]));
       let rows=zs.map(z=>speakerMetrics(z,y,s)),avg=averageMetrics(rows);
       let combo=Float64Array.from(zs[0],(v,i)=>(v+zs[1][i]+zs[2][i])/3);
       p[key]={average:avg,pool:speakerMetrics(combo,y,s)};
       if(key==='base'){
         if(j<7){
           let ref=R[9699].methods[name][input];compare(avg,ref.macro_accuracy,ref.macro_nll)
         }else if(j===7||j===9){
           let ref=R[j===7?9716:9755].seed_metrics[input];
           for(let [k,seed]of [137,311,557].entries())compare(rows[k],ref[seed].speaker_macro_accuracy,ref[seed].speaker_macro_nll)
         }
       }
     }
   }
 }
 out.parity={};
 for(let type of ['fused','v2']){
    let max=0,n=0,nonidentical=0,flips=0;
    for(let k=0;k<3;k++)for(let inp of inputs){
      let x=views[type+'_native'][k][inp].arr,y=views[type+'_reference'][k][inp].arr;
      for(let h=0;h<x.length;h+=20){
        let a=h,b=h;
        for(let i=h;i<h+20;i++){
           if(x[i]>x[a])a=i;if(y[i]>y[b])b=i;
           n++;max=Math.max(max,Math.abs(x[i]-y[i]));nonidentical+=+(x[i]!==y[i])
        }
        flips+=+(a!==b)
      }
    }
    out.parity[type]={n,max,nonidentical,flips}
 }
 out.other=otherStudies(map,read,R,retrieve);
 return out
}
function otherStudies(map,read,R,retrieve){
 let result={};
 const close=(a,b,e=1e-10)=>need(Math.abs(a-b)<=e,'archive difference '+(a-b));
 let flickr=result.flickr={max_difference:0,arms:{}};
 for(let [j,arm]of ['dense','hcsn','lif','mean','smooth'].entries()){
    let ar=R[9330].arms[arm],scores=[];
    for(let k=0;k<3;k++){
      let t=retrieve(2320+3*j+k),sum=a=>a.reduce((s,x)=>s+x,0),n=sum(t.tokens.arr);
      need(t.tokens.arr.length===384&&n>0,'token groups');
      let paired=sum(t.paired.arr)/n,shifted=sum(t.shifted.arr)/n,diff=shifted-paired;
      close(paired,ar.per_seed_nll[k]);close(diff,ar.per_seed_shift_penalty[k]);scores.push({paired,shifted,diff});
      flickr.max_difference=Math.max(flickr.max_difference,Math.abs(paired-ar.per_seed_nll[k]),Math.abs(diff-ar.per_seed_shift_penalty[k]))
    }
    let paired=scoreAverage(scores.map(z=>z.paired)),delta=scoreAverage(scores.map(z=>z.diff));
    close(paired,ar.ood_nll);close(delta,ar.shift_penalty);flickr.arms[arm]={paired,delta}
 }
 let left=retrieve(2297),right=retrieve(2298),L=left.w.arr,D=right.w.arr;
 let norm=v=>Math.sqrt(v.reduce((s,x)=>s+x*x,0));
 for(let k of ['mean','scale'])need(left[k].arr.every((v,i)=>v===right[k].arr[i]),'standardization');
 need(left.scale.arr.every(x=>x>0)&&L.length===2304&&D.length===2304,'matrix shape');
 result.raw={direct_norm:norm(D),ce_norm:norm(L),distance:norm(D.map((x,j)=>x-L[j])),cos:D.reduce((s,x,j)=>s+x*L[j],0)/(norm(D)*norm(L))};
 const old='b31685244d30162af3ec78b609d70db5d31cfdf8';
 let wire=checked(read(old),old);
 need(digest(wire)===R[9144].per_clip_sha256,'per clip binding');
 need(digest(checked(read(map.R9144),map.R9144))===R[9145].terminal_sha256,'terminal');
 let t=unpack(wire).tensors,rows=R[9144].results,n=t.label.arr.length;
 need(n===1311&&Object.keys(rows).length===42,'receipt size');
 result.clips={n,models:42,arms:{}};
 let mix=(a,b)=>{let m=Math.min(a,b);return m-Math.log(.5*(Math.exp(m-a)+Math.exp(m-b)))};
 for(let arm of ['returning','irreversible','stationary','disconnected','smooth','lif','raw']){
    let panels=[],total=[];
    for(let seed of [137,311,557]){
       const row=m=>arm+'-'+seed+'-'+m;
       for(let k of ['direct','cross_entropy']){
         let name=row(k),a=t[name].arr;need(a.length===2*n,'per clip arrays');
         close(scoreAverage(a.slice(0,n)),rows[name].nll);close(scoreAverage(a.slice(n)),rows[name].top1)
       }
       let a=t[row('direct')].arr.slice(0,n),b=t[row('cross_entropy')].arr.slice(0,n);
       let ac=t[row('direct')].arr.slice(n),bc=t[row('cross_entropy')].arr.slice(n);
       let blend=Float64Array.from(a,(x,j)=>mix(x,b[j]));
       panels.push({direct:scoreAverage(a),ce:scoreAverage(b),mixture:scoreAverage(blend),direct_top1:scoreAverage(ac),ce_top1:scoreAverage(bc)})
    }
    result.clips.arms[arm]=Object.fromEntries(Object.keys(panels[0]).map(k=>[k,scoreAverage(panels.map(t=>t[k]))]))
 }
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
writeFileSync(target,JSON.stringify(runSHD(map,read))+'\n',{flag:'wx'});
