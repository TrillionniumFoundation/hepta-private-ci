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
 if(!h||h[2]!=='False')throw Error("numeric structure");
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
function replaySpiking(map,read,binding){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(map)))==='8035912e8740bdbe62feca8ca749efa77a5ce91bb39909614095b49eb98c3757','inventory');
 const seen=new Set(),flags={P:0,R:0,payload_bytes:0,manifest_bytes:0,crc_arrays:0,numeric_words:0,utf32_arrays:0,verified_segments:0,tensor_records:0};
 function source(tag){
   const oid=map[tag];need(oid&&!seen.has(oid),'identity overlap '+tag);
   seen.add(oid);
   let b=checked(read(oid),oid);
   if(tag.startsWith('P')){flags.P++;flags.payload_bytes+=b.length}
   else{flags.R++;flags.manifest_bytes+=b.length}
   return b;
 }
 function parse(t,b){
    const k=t.dtype,shape=t.shape;
    let n=shape.reduce((s,v)=>s*v,1);
    need(b.length===t.nbytes&&n*(k.includes('U')?4*Number(k.slice(2)):Number(k.slice(2)))===b.length,'shape');
    let a;
    if(k==='<f4')a=new Float32Array(b.buffer);
    else if(k==='<f8')a=new Float64Array(b.buffer);
    else if(k==='<i8')a=Float64Array.from(new BigInt64Array(b.buffer),v=>Number(v));
    else if(k==='<i4')a=new Int32Array(b.buffer);
    else if(k==='|b1'||k==='|u1')a=b;
    else if(!/^<U[0-9]+$/.test(k))throw Error('dtype '+k);
    if(a)need(a.length===n&&a.every(Number.isFinite),'numeric');
    return {arr:a,k,data:b,dims:shape};
 }
 function openGroup(r,ps,kind){
    let meta=r?JSON.parse(utf(source('R'+r))):null,segments=[],whole=0,views;
    for(let [j,p] of ps.entries()){
       let u=source('P'+p),blob=unpack(u).tensors;
       flags.crc_arrays+=Object.keys(blob).length;
       if(meta?.parts){
          need(meta.parts.length===ps.length&&meta.parts[j].sha256===digest(u),'compressed digest P'+p);
          need(Object.keys(blob).length===1&&blob.bytes.k==='|u1','byte slice');
          segments.push(blob.bytes.arr);whole+=blob.bytes.arr.length;flags.verified_segments++;
       }else{
          need(ps.length===1,'standalone');
          if(meta){
             need(meta.payload_sha256===digest(u)&&meta.payload_bytes===u.length,'state');
             for(let [name,t] of Object.entries(meta.arrays)){
                const w=blob[name];need(t.sha256===digest(w.data)&&t.bytes===w.data.length&&JSON.stringify(w.dims)===JSON.stringify(t.shape),'state field');
             }
          }
          views=blob;
       }
    }
    if(segments.length){
       need(whole<=16000000&&(!meta.nbytes||whole===meta.nbytes),'bounded concatenation');
       let all=new Uint8Array(whole),off=0;
       for(let s of segments){all.set(s,off);off+=s.length}
       const weights=kind==='checkpoint';
       need(meta.format===(weights?'concatenated_state_v1':'hcsn_followup_arrays_v1'),'format');
       const records=weights?meta.tensors:Object.entries(meta.arrays).map(([name,t])=>({name,...t}));
       records.sort((a,b)=>a.offset-b.offset);off=0;views=Object.create(null);
       for(let t of records){
          need(t.offset===off&&Number.isInteger(t.nbytes)&&t.nbytes>=0&&!(t.name in views),'partition');
          const data=all.slice(off,off+t.nbytes);off+=t.nbytes;
          need(digest(data)===t.sha256,'unpacked digest');
          views[t.name]=parse(t,data);
       }
       need(off===whole,'trailing bytes');
    }
    for(let v of Object.values(views)){
       flags.tensor_records++;if(v.arr)flags.numeric_words+=v.arr.length;else flags.utf32_arrays++;
    }
    return {meta,views};
 }
 function classify(logits,labels){
    const [n,d]=logits.dims;
    need(logits.arr.length===n*d&&labels.arr.length===n,'classifier shape');
    let pred=[],ce=0,correct=0,majority=new Uint32Array(d),hits=new Uint32Array(d),conf=0;
    for(let i=0;i<n;i++){
      let best=-Infinity,y=-1;
      for(let j=0;j<d;j++)if(logits.arr[i*d+j]>best){best=logits.arr[i*d+j];y=j}
      let z=0;for(let j=0;j<d;j++)z+=Math.exp(logits.arr[i*d+j]-best);
      let truth=labels.arr[i];need(Number.isInteger(truth)&&truth>=0&&truth<d,'label');
      ce+=Math.log(z)+best-logits.arr[i*d+truth];correct+=+(y===truth);conf+=1/z;
      majority[truth]++;hits[y]++;pred.push(y);
    }
    return {n,d,correct,accuracy:correct/n,ce:ce/n,confidence:conf/n,majority:Math.max(...majority)/n,predicted_classes:hits.filter(t=>t>0).length,pred};
 }
 let ck=[],predictions=[],parity=[],batches=[],snapshots=[],anchors=[];
 for(let [r,ps,kind,task] of binding){
   let {meta,views:v}=openGroup(r,ps,kind);
   if(kind==='checkpoint'){
      let fields=Object.entries(v);
      const size=test=>fields.reduce((a,[k,t])=>a+(test(k)?t.arr.length:0),0);
      let backbone=size(k=>k.startsWith('backbone.')),physical=size(k=>k.includes('.raw_')),readout=size(k=>k.startsWith('readout.')),total=size(()=>true);
      const step=meta.extra?.selected_step??meta.extra?.selected_update;
      need(Number.isInteger(step)&&backbone>0&&readout>0,'selected checkpoint '+r);
      ck.push({r,task,total,backbone,physical,readout,step});
   }else if(kind==='predictions'){
      let stats=classify(v.logits,v.labels),tt=digest(v.labels.data),source_ids=v.sample_ids?digest(v.sample_ids.data):'';
      predictions.push({P:ps[0],task,...stats,tt,source_ids});
   }else if(kind==='parity_arrays'){
      let f=v.full_sequence_prefix_logits,g=v.incremental_prefix_logits;
      need(f&&g&&f.arr.length===g.arr.length&&f.dims.length===3,'parity shape');
      const d=f.dims[2],n=f.arr.length/d;
      let flips=0,peak=0,unequal=0;
      for(let i=0;i<n;i++){
         let a=0,b=0;
         for(let j=0;j<d;j++){
             const ix=i*d+j;
             if(f.arr[ix]>f.arr[i*d+a])a=j;
             if(g.arr[ix]>g.arr[i*d+b])b=j;
             peak=Math.max(peak,Math.abs(f.arr[ix]-g.arr[ix]));
             unequal+=+(f.arr[ix]!==g.arr[ix]);
         }
         flips+=+(a!==b);
      }
      parity.push([r,n,flips,peak,unequal,f.arr.length]);
   }else if(kind==='batch_indices'){
       batches.push([ps[0],...v.indices.dims]);
   }else if(kind==='state'){
       snapshots.push([r,Object.keys(v).length]);
   }else if(kind==='arrays'){
       anchors.push([r,v.batch_indices?.dims[0]??0,v.update_records?.dims[0]??0,v.validation_anchor_logits?.dims[0]??0,Object.keys(v).length]);
   }
 }
 need(seen.size===Object.keys(map).length,'coverage');
 const ckstats={},predstats={};
 for(let task of [...new Set(ck.map(t=>t.task))].sort()){
   let items=ck.filter(t=>t.task===task);
   const range=f=>[Math.min(...items.map(t=>t[f])),Math.max(...items.map(t=>t[f]))];
   ckstats[task]={count:items.length,total:range('total'),backbone:range('backbone'),readout:range('readout'),raw_physical:range('physical'),step:range('step')};
 }
 for(let task of [...new Set(predictions.map(t=>t.task))].sort()){
    let items=predictions.filter(t=>t.task===task),n=items.length;
    const avg=f=>items.reduce((s,t)=>s+t[f],0)/n;
    const acc=avg('accuracy');
    const sd=n>1?Math.sqrt(items.reduce((s,t)=>s+(t.accuracy-acc)**2,0)/(n-1)):null;
    let pairs=0,total=0,diff=0;
    for(let j=0;j<n;j++)for(let k=0;k<j;k++){
       let a=items[j],b=items[k];if(!a.source_ids||a.source_ids!==b.source_ids||a.tt!==b.tt)continue;
       need(a.n===b.n,'pair length');
       pairs++;total+=a.n;
       for(let i=0;i<a.n;i++)diff+=+(a.pred[i]!==b.pred[i]);
    }
    predstats[task]={arms:n,exposures:items.reduce((s,t)=>s+t.n,0),accuracy:acc,sd,ce:avg('ce'),mean_confidence:avg('confidence'),
       majority:avg('majority'),predicted_classes:avg('predicted_classes'),paired_seed_comparisons:pairs,
       disagreement:total?diff/total:null};
 }
 const sum=(a,k)=>a.reduce((s,v)=>s+v[k],0);
 const max=(a,k)=>a.reduce((s,v)=>Math.max(s,v[k]),0);
 return {flags,checkpoints:ck.length,
      zero_checkpoint_steps:ck.filter(t=>t.step===0).length,checkpoint_groups:ckstats,checkpoint_schema:['R1','total','backbone','readout','raw_physical','step'],
      checkpoint_data:ck.map(r=>[r.r,r.total,r.backbone,r.readout,r.physical,r.step]),
      predictions:predictions.length,prediction_schema:['P1','samples','classes','correct','cross_entropy','mean_confidence','majority_fraction','classes_predicted'],
      prediction_data:predictions.map(v=>[v.P,v.n,v.d,v.correct,v.ce,v.confidence,v.majority,v.predicted_classes]),prediction_groups:predstats,
      parity:{groups:parity.length,exposures:sum(parity,1),flips:sum(parity,2),max_abs:max(parity,3),different_numbers:sum(parity,4),logits:sum(parity,5),
        schema:['R1','prefix_exposures','flips','max_abs','different_numbers','logits'],parity},
      standalone_indices:batches,training_and_replay_schema:['R1','batches','updates','anchor_logits_rows','arrays'],training_and_replay:anchors,snapshots};
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}
const binding=[[2057,[1417],"parity_arrays","2.representation.fsdd"],[2060,[1418],"parity_arrays","2.representation.long_memory"],[2066,[1419],"arrays","2.representation.mnist"],[2068,[1421],"state","2.representation.mnist"],[2069,[1422],"parity_arrays","2.representation.mnist"],[2072,[1423],"parity_arrays","2.representation.multimodal_select"],[2075,[1424],"parity_arrays","2.scaling.config00"],[2078,[1425],"parity_arrays","2.scaling.config01"],[2081,[1426],"parity_arrays","2.scaling.config02"],[2084,[1427],"parity_arrays","2.scaling.config03"],[2087,[1428],"parity_arrays","2.scaling.config04"],[2090,[1429],"parity_arrays","2.scaling.config05"],[2093,[1430],"parity_arrays","2.scaling.config06"],[2096,[1431],"parity_arrays","2.scaling.config07"],[2099,[1432],"parity_arrays","2.scaling.config08"],[2107,[1433],"arrays","2.mechanism.multimodal_select"],[2108,[22],"checkpoint","2.mechanism.multimodal_select"],[2110,[1434],"arrays","2.mechanism.multimodal_select"],[2111,[23],"checkpoint","2.mechanism.multimodal_select"],[2112,[1435],"predictions","2.mechanism.multimodal_select"],[2120,[1441],"arrays","2.mechanism.multimodal_select"],[2121,[24],"checkpoint","2.mechanism.multimodal_select"],[2123,[1442],"arrays","2.mechanism.multimodal_select"],[2124,[25],"checkpoint","2.mechanism.multimodal_select"],[2125,[1443],"predictions","2.mechanism.multimodal_select"],[2132,[1444],"arrays","2.mechanism.multimodal_select"],[2133,[26],"checkpoint","2.mechanism.multimodal_select"],[2135,[1445],"arrays","2.mechanism.multimodal_select"],[2136,[27],"checkpoint","2.mechanism.multimodal_select"],[2137,[1446],"predictions","2.mechanism.multimodal_select"],[2144,[1447],"arrays","2.mechanism.multimodal_select"],[2145,[28],"checkpoint","2.mechanism.multimodal_select"],[2147,[1448],"arrays","2.mechanism.multimodal_select"],[2148,[29],"checkpoint","2.mechanism.multimodal_select"],[2149,[1449],"predictions","2.mechanism.multimodal_select"],[2156,[1450],"arrays","2.mechanism.multimodal_select"],[2157,[30],"checkpoint","2.mechanism.multimodal_select"],[2159,[1451],"arrays","2.mechanism.multimodal_select"],[2160,[31],"checkpoint","2.mechanism.multimodal_select"],[2161,[1452],"predictions","2.mechanism.multimodal_select"],[2169,[1453],"arrays","2.mechanism.synthetic"],[2170,[32],"checkpoint","2.mechanism.synthetic"],[2172,[1454],"arrays","2.mechanism.synthetic"],[2173,[33],"checkpoint","2.mechanism.synthetic"],[2174,[1455],"predictions","2.mechanism.synthetic"],[2182,[1458],"arrays","2.mechanism.synthetic"],[2183,[34],"checkpoint","2.mechanism.synthetic"],[2185,[1459],"arrays","2.mechanism.synthetic"],[2186,[35],"checkpoint","2.mechanism.synthetic"],[2187,[1460],"predictions","2.mechanism.synthetic"],[2194,[1461],"arrays","2.mechanism.synthetic"],[2195,[36],"checkpoint","2.mechanism.synthetic"],[2197,[1462],"arrays","2.mechanism.synthetic"],[2198,[37],"checkpoint","2.mechanism.synthetic"],[2199,[1463],"predictions","2.mechanism.synthetic"],[2206,[1464],"arrays","2.mechanism.synthetic"],[2207,[38],"checkpoint","2.mechanism.synthetic"],[2209,[1465],"arrays","2.mechanism.synthetic"],[2210,[39],"checkpoint","2.mechanism.synthetic"],[2211,[1466],"predictions","2.mechanism.synthetic"],[2218,[1467],"arrays","2.mechanism.synthetic"],[2219,[40],"checkpoint","2.mechanism.synthetic"],[2221,[1468],"arrays","2.mechanism.synthetic"],[2222,[41],"checkpoint","2.mechanism.synthetic"],[2223,[1469],"predictions","2.mechanism.synthetic"],[2244,[1470],"arrays","2.representation.fsdd"],[2245,[42],"checkpoint","2.representation.fsdd"],[2247,[1471],"arrays","2.representation.fsdd"],[2248,[43],"checkpoint","2.representation.fsdd"],[2249,[1472],"predictions","2.representation.fsdd"],[2257,[1477],"arrays","2.representation.fsdd"],[2258,[44],"checkpoint","2.representation.fsdd"],[2260,[1478],"arrays","2.representation.fsdd"],[2261,[45],"checkpoint","2.representation.fsdd"],[2262,[1479],"predictions","2.representation.fsdd"],[2269,[1480],"arrays","2.representation.fsdd"],[2270,[46],"checkpoint","2.representation.fsdd"],[2272,[1481],"arrays","2.representation.fsdd"],[2273,[47],"checkpoint","2.representation.fsdd"],[2274,[1482],"predictions","2.representation.fsdd"],[2282,[1483],"arrays","2.representation.long_memory"],[2283,[48],"checkpoint","2.representation.long_memory"],[2285,[1484],"arrays","2.representation.long_memory"],[2286,[49],"checkpoint","2.representation.long_memory"],[2287,[1485],"predictions","2.representation.long_memory"],[2295,[1487],"arrays","2.representation.long_memory"],[2296,[50],"checkpoint","2.representation.long_memory"],[2298,[1488],"arrays","2.representation.long_memory"],[2299,[51],"checkpoint","2.representation.long_memory"],[2300,[1489],"predictions","2.representation.long_memory"],[2307,[1490],"arrays","2.representation.long_memory"],[2308,[52],"checkpoint","2.representation.long_memory"],[2310,[1491],"arrays","2.representation.long_memory"],[2311,[53],"checkpoint","2.representation.long_memory"],[2312,[1492],"predictions","2.representation.long_memory"],[2320,[1493],"arrays","2.representation.mnist"],[2321,[54],"checkpoint","2.representation.mnist"],[2323,[1494],"arrays","2.representation.mnist"],[2324,[55],"checkpoint","2.representation.mnist"],[2325,[1495],"predictions","2.representation.mnist"],[2333,[1499],"arrays","2.representation.mnist"],[2334,[56],"checkpoint","2.representation.mnist"],[2336,[1500],"arrays","2.representation.mnist"],[2337,[57],"checkpoint","2.representation.mnist"],[2338,[1501],"predictions","2.representation.mnist"],[2345,[1502],"arrays","2.representation.mnist"],[2346,[58],"checkpoint","2.representation.mnist"],[2348,[1503],"arrays","2.representation.mnist"],[2349,[59],"checkpoint","2.representation.mnist"],[2350,[1504],"predictions","2.representation.mnist"],[2357,[1505],"arrays","2.representation.multimodal_select"],[2358,[60],"checkpoint","2.representation.multimodal_select"],[2360,[1506],"arrays","2.representation.multimodal_select"],[2361,[61],"checkpoint","2.representation.multimodal_select"],[2362,[1507],"predictions","2.representation.multimodal_select"],[2369,[1508],"arrays","2.representation.multimodal_select"],[2370,[62],"checkpoint","2.representation.multimodal_select"],[2372,[1509],"arrays","2.representation.multimodal_select"],[2373,[63],"checkpoint","2.representation.multimodal_select"],[2374,[1510],"predictions","2.representation.multimodal_select"],[2381,[1511],"arrays","2.representation.multimodal_select"],[2382,[64],"checkpoint","2.representation.multimodal_select"],[2384,[1512],"arrays","2.representation.multimodal_select"],[2385,[65],"checkpoint","2.representation.multimodal_select"],[2386,[1513],"predictions","2.representation.multimodal_select"],[2394,[1514],"arrays","2.scaling.config00"],[2395,[66],"checkpoint","2.scaling.config00"],[2397,[1515],"arrays","2.scaling.config00"],[2398,[67],"checkpoint","2.scaling.config00"],[2399,[1516],"predictions","2.scaling.config00"],[2407,[1519],"arrays","2.scaling.config00"],[2408,[68],"checkpoint","2.scaling.config00"],[2410,[1520],"arrays","2.scaling.config00"],[2411,[69],"checkpoint","2.scaling.config00"],[2412,[1521],"predictions","2.scaling.config00"],[2419,[1522],"arrays","2.scaling.config00"],[2420,[70],"checkpoint","2.scaling.config00"],[2422,[1523],"arrays","2.scaling.config00"],[2423,[71],"checkpoint","2.scaling.config00"],[2424,[1524],"predictions","2.scaling.config00"],[2431,[1525],"arrays","2.scaling.config01"],[2432,[72],"checkpoint","2.scaling.config01"],[2434,[1526],"arrays","2.scaling.config01"],[2435,[73],"checkpoint","2.scaling.config01"],[2436,[1527],"predictions","2.scaling.config01"],[2443,[1528],"arrays","2.scaling.config01"],[2444,[74],"checkpoint","2.scaling.config01"],[2446,[1529],"arrays","2.scaling.config01"],[2447,[75],"checkpoint","2.scaling.config01"],[2448,[1530],"predictions","2.scaling.config01"],[2455,[1531],"arrays","2.scaling.config01"],[2456,[76],"checkpoint","2.scaling.config01"],[2458,[1532],"arrays","2.scaling.config01"],[2459,[77],"checkpoint","2.scaling.config01"],[2460,[1533],"predictions","2.scaling.config01"],[2467,[1534],"arrays","2.scaling.config02"],[2468,[78],"checkpoint","2.scaling.config02"],[2470,[1535],"arrays","2.scaling.config02"],[2471,[79],"checkpoint","2.scaling.config02"],[2472,[1536],"predictions","2.scaling.config02"],[2479,[1537],"arrays","2.scaling.config02"],[2480,[80],"checkpoint","2.scaling.config02"],[2482,[1538],"arrays","2.scaling.config02"],[2483,[81],"checkpoint","2.scaling.config02"],[2484,[1539],"predictions","2.scaling.config02"],[2491,[1540],"arrays","2.scaling.config02"],[2492,[82],"checkpoint","2.scaling.config02"],[2494,[1541],"arrays","2.scaling.config02"],[2495,[83],"checkpoint","2.scaling.config02"],[2496,[1542],"predictions","2.scaling.config02"],[2503,[1543],"arrays","2.scaling.config03"],[2504,[84,85,86,87],"checkpoint","2.scaling.config03"],[2506,[1544],"arrays","2.scaling.config03"],[2507,[88,89,90,91],"checkpoint","2.scaling.config03"],[2508,[1545],"predictions","2.scaling.config03"],[2515,[1546],"arrays","2.scaling.config03"],[2516,[92,93,94,95],"checkpoint","2.scaling.config03"],[2518,[1547],"arrays","2.scaling.config03"],[2519,[96,97,98,99],"checkpoint","2.scaling.config03"],[2520,[1548],"predictions","2.scaling.config03"],[2527,[1549],"arrays","2.scaling.config03"],[2528,[100,101,102,103],"checkpoint","2.scaling.config03"],[2530,[1550],"arrays","2.scaling.config03"],[2531,[104,105,106,107],"checkpoint","2.scaling.config03"],[2532,[1551],"predictions","2.scaling.config03"],[2540,[1552],"arrays","2.scaling.config04"],[2541,[108],"checkpoint","2.scaling.config04"],[2543,[1553],"arrays","2.scaling.config04"],[2544,[109],"checkpoint","2.scaling.config04"],[2545,[1554],"predictions","2.scaling.config04"],[2553,[1556],"arrays","2.scaling.config04"],[2554,[110],"checkpoint","2.scaling.config04"],[2556,[1557],"arrays","2.scaling.config04"],[2557,[111],"checkpoint","2.scaling.config04"],[2558,[1558],"predictions","2.scaling.config04"],[2565,[1559],"arrays","2.scaling.config04"],[2566,[112],"checkpoint","2.scaling.config04"],[2568,[1560],"arrays","2.scaling.config04"],[2569,[113],"checkpoint","2.scaling.config04"],[2570,[1561],"predictions","2.scaling.config04"],[2578,[1562],"arrays","2.scaling.config05"],[2579,[114],"checkpoint","2.scaling.config05"],[2581,[1563],"arrays","2.scaling.config05"],[2582,[115],"checkpoint","2.scaling.config05"],[2583,[1564],"predictions","2.scaling.config05"],[2591,[1569],"arrays","2.scaling.config05"],[2592,[116],"checkpoint","2.scaling.config05"],[2594,[1570],"arrays","2.scaling.config05"],[2595,[117],"checkpoint","2.scaling.config05"],[2596,[1571],"predictions","2.scaling.config05"],[2603,[1572],"arrays","2.scaling.config05"],[2604,[118],"checkpoint","2.scaling.config05"],[2606,[1573],"arrays","2.scaling.config05"],[2607,[119],"checkpoint","2.scaling.config05"],[2608,[1574],"predictions","2.scaling.config05"],[2616,[1575],"arrays","2.scaling.config06"],[2617,[120],"checkpoint","2.scaling.config06"],[2619,[1576],"arrays","2.scaling.config06"],[2620,[121],"checkpoint","2.scaling.config06"],[2621,[1577],"predictions","2.scaling.config06"],[2628,[1578],"arrays","2.scaling.config06"],[2629,[122],"checkpoint","2.scaling.config06"],[2631,[1579],"arrays","2.scaling.config06"],[2632,[123],"checkpoint","2.scaling.config06"],[2633,[1580],"predictions","2.scaling.config06"],[2640,[1581],"arrays","2.scaling.config06"],[2641,[124],"checkpoint","2.scaling.config06"],[2643,[1582],"arrays","2.scaling.config06"],[2644,[125],"checkpoint","2.scaling.config06"],[2645,[1583],"predictions","2.scaling.config06"],[2653,[1584],"arrays","2.scaling.config07"],[2654,[126],"checkpoint","2.scaling.config07"],[2656,[1585],"arrays","2.scaling.config07"],[2657,[127],"checkpoint","2.scaling.config07"],[2658,[1586],"predictions","2.scaling.config07"],[2665,[1587],"arrays","2.scaling.config07"],[2666,[128],"checkpoint","2.scaling.config07"],[2668,[1588],"arrays","2.scaling.config07"],[2669,[129],"checkpoint","2.scaling.config07"],[2670,[1589],"predictions","2.scaling.config07"],[2677,[1590],"arrays","2.scaling.config07"],[2678,[130],"checkpoint","2.scaling.config07"],[2680,[1591],"arrays","2.scaling.config07"],[2681,[131],"checkpoint","2.scaling.config07"],[2682,[1592],"predictions","2.scaling.config07"],[2690,[1593],"arrays","2.scaling.config08"],[2691,[132],"checkpoint","2.scaling.config08"],[2693,[1594],"arrays","2.scaling.config08"],[2694,[133],"checkpoint","2.scaling.config08"],[2695,[1595],"predictions","2.scaling.config08"],[2703,[1605],"arrays","2.scaling.config08"],[2704,[134],"checkpoint","2.scaling.config08"],[2706,[1606],"arrays","2.scaling.config08"],[2707,[135],"checkpoint","2.scaling.config08"],[2708,[1607],"predictions","2.scaling.config08"],[2715,[1608],"arrays","2.scaling.config08"],[2716,[136],"checkpoint","2.scaling.config08"],[2718,[1609],"arrays","2.scaling.config08"],[2719,[137],"checkpoint","2.scaling.config08"],[2720,[1610],"predictions","2.scaling.config08"],[2726,[138],"checkpoint","1.mechanism.multimodal_select"],[2731,[139],"checkpoint","1.mechanism.multimodal_select"],[2736,[140],"checkpoint","1.mechanism.multimodal_select"],[2741,[141],"checkpoint","1.mechanism.multimodal_select"],[2746,[142],"checkpoint","1.mechanism.multimodal_select"],[2752,[143],"checkpoint","1.mechanism.synthetic"],[2757,[144],"checkpoint","1.mechanism.synthetic"],[2762,[145],"checkpoint","1.mechanism.synthetic"],[2767,[146],"checkpoint","1.mechanism.synthetic"],[2772,[147],"checkpoint","1.mechanism.synthetic"],[2779,[148],"checkpoint","1.representation.fsdd"],[2784,[149],"checkpoint","1.representation.fsdd"],[2789,[150],"checkpoint","1.representation.fsdd"],[2796,[151],"checkpoint","1.representation.long_memory"],[2801,[152],"checkpoint","1.representation.long_memory"],[2806,[153],"checkpoint","1.representation.long_memory"],[2813,[154],"checkpoint","1.representation.mnist"],[2818,[155],"checkpoint","1.representation.mnist"],[2823,[156],"checkpoint","1.representation.mnist"],[2829,[157],"checkpoint","1.representation.multimodal_select"],[2834,[158],"checkpoint","1.representation.multimodal_select"],[2839,[159],"checkpoint","1.representation.multimodal_select"],[2846,[160],"checkpoint","1.scaling.config00"],[2851,[161],"checkpoint","1.scaling.config00"],[2856,[162],"checkpoint","1.scaling.config00"],[2862,[163],"checkpoint","1.scaling.config01"],[2867,[164],"checkpoint","1.scaling.config01"],[2872,[165],"checkpoint","1.scaling.config01"],[2878,[166],"checkpoint","1.scaling.config02"],[2883,[167],"checkpoint","1.scaling.config02"],[2888,[168],"checkpoint","1.scaling.config02"],[2894,[169,170,171,172],"checkpoint","1.scaling.config03"],[2899,[173,174,175,176],"checkpoint","1.scaling.config03"],[2904,[177,178,179,180],"checkpoint","1.scaling.config03"],[2910,[181,182,183,184,185,186,187,188,189,190,191,192,193,194,195,196,197,198],"checkpoint","1.scaling.config04"],[2915,[199,200,201,202,203,204,205,206,207,208,209,210,211,212,213,214,215,216],"checkpoint","1.scaling.config04"],[2920,[217,218,219,220,221,222,223,224,225,226,227,228,229,230,231,232,233,234],"checkpoint","1.scaling.config04"],[2927,[235],"checkpoint","1.scaling.config05"],[2932,[236],"checkpoint","1.scaling.config05"],[2937,[237],"checkpoint","1.scaling.config05"],[2944,[238],"checkpoint","1.scaling.config06"],[2949,[239],"checkpoint","1.scaling.config06"],[2954,[240],"checkpoint","1.scaling.config06"],[2961,[241],"checkpoint","1.scaling.config07"],[2966,[242],"checkpoint","1.scaling.config07"],[2971,[243],"checkpoint","1.scaling.config07"],[2978,[244],"checkpoint","1.scaling.config08"],[2983,[245],"checkpoint","1.scaling.config08"],[2988,[246],"checkpoint","1.scaling.config08"],[2995,[247],"checkpoint","1.scaling.config09"],[3000,[248],"checkpoint","1.scaling.config09"],[3005,[249],"checkpoint","1.scaling.config09"],[0,[1611],"predictions","1.mechanism.multimodal_select"],[0,[1613],"predictions","1.mechanism.multimodal_select"],[0,[1614],"predictions","1.mechanism.multimodal_select"],[0,[1615],"predictions","1.mechanism.multimodal_select"],[0,[1616],"predictions","1.mechanism.multimodal_select"],[0,[1617],"batch_indices","1.mechanism.multimodal_select"],[0,[1618],"predictions","1.mechanism.synthetic"],[0,[1620],"batch_indices","1.mechanism.multimodal_select"],[0,[1621],"predictions","1.mechanism.synthetic"],[0,[1622],"batch_indices","1.mechanism.multimodal_select"],[0,[1623],"predictions","1.mechanism.synthetic"],[0,[1624],"batch_indices","1.mechanism.multimodal_select"],[0,[1625],"predictions","1.mechanism.synthetic"],[0,[1626],"batch_indices","1.mechanism.multimodal_select"],[0,[1627],"predictions","1.mechanism.synthetic"],[0,[1628],"batch_indices","1.representation.fsdd"],[0,[1629],"predictions","1.representation.fsdd"],[0,[1631],"batch_indices","1.representation.fsdd"],[0,[1632],"predictions","1.representation.fsdd"],[0,[1633],"batch_indices","1.representation.fsdd"],[0,[1634],"predictions","1.representation.fsdd"],[0,[1635],"predictions","1.representation.long_memory"],[0,[1637],"predictions","1.representation.long_memory"],[0,[1638],"predictions","1.representation.long_memory"],[0,[1639],"predictions","1.representation.mnist"],[0,[1641],"predictions","1.representation.mnist"],[0,[1642],"predictions","1.representation.mnist"],[0,[1643],"predictions","1.representation.multimodal_select"],[0,[1644],"predictions","1.representation.multimodal_select"],[0,[1645],"predictions","1.representation.multimodal_select"],[0,[1646],"batch_indices","1.scaling.config00"],[0,[1647],"predictions","1.scaling.config00"],[0,[1649],"batch_indices","1.scaling.config00"],[0,[1650],"predictions","1.scaling.config00"],[0,[1651],"batch_indices","1.scaling.config00"],[0,[1652],"predictions","1.scaling.config00"],[0,[1653],"predictions","1.scaling.config01"],[0,[1654],"predictions","1.scaling.config01"],[0,[1655],"predictions","1.scaling.config01"],[0,[1656],"predictions","1.scaling.config02"],[0,[1657],"predictions","1.scaling.config02"],[0,[1658],"predictions","1.scaling.config02"],[0,[1659],"predictions","1.scaling.config03"],[0,[1660],"predictions","1.scaling.config03"],[0,[1661],"predictions","1.scaling.config03"],[0,[1662],"predictions","1.scaling.config04"],[0,[1663],"predictions","1.scaling.config04"],[0,[1664],"predictions","1.scaling.config04"],[0,[1665],"batch_indices","1.scaling.config05"],[0,[1666],"predictions","1.scaling.config05"],[0,[1668],"batch_indices","1.scaling.config05"],[0,[1669],"predictions","1.scaling.config05"],[0,[1670],"batch_indices","1.scaling.config05"],[0,[1671],"predictions","1.scaling.config05"],[0,[1672],"batch_indices","1.scaling.config06"],[0,[1673],"predictions","1.scaling.config06"],[0,[1675],"batch_indices","1.scaling.config06"],[0,[1676],"predictions","1.scaling.config06"],[0,[1677],"batch_indices","1.scaling.config06"],[0,[1678],"predictions","1.scaling.config06"],[0,[1679],"predictions","1.scaling.config07"],[0,[1680],"predictions","1.scaling.config07"],[0,[1681],"predictions","1.scaling.config07"],[0,[1682],"predictions","1.scaling.config08"],[0,[1683],"predictions","1.scaling.config08"],[0,[1684],"predictions","1.scaling.config08"],[0,[1685],"predictions","1.scaling.config09"],[0,[1687],"predictions","1.scaling.config09"],[0,[1688],"predictions","1.scaling.config09"]];
const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(replaySpiking(map,read,binding))+'\n',{flag:'wx'});
