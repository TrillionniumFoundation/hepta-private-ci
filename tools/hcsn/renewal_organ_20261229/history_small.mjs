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
function smallStudy(map,read){
 const r={},h={},ids=[],arms={},widths={},common={};let packages=0,rows=0,checks=0,bytes=0;
 for(let [k,oid]of Object.entries(map))if(k[0]==='R'){
    let x=checked(read(oid),oid);r[k.slice(1)]=JSON.parse(utf(x));h[k.slice(1)]=digest(x)
 }else ids.push(oid);
 let protocol=utf(checked(read(map.R9839),map.R9839)).replace(/"(?:\\.|[^"\\])*"|\s+/g,t=>t.startsWith('"')?t:'');
 const auth=digest(Uint8Array.from(protocol,c=>c.charCodeAt(0)));
 let seal=r[9883],origin=r[9839];
 need(seal.protocol_sha256===auth&&origin.data.length===12&&origin.data.test_sources===8&&origin.data.test_per_source===64,'protocol');
 let grid={},cells={};
 for(let i of [9884,9885,9886])for(let v of r[i].attempts)if(v.returncode===0)grid[v.attempt]=r[i].neurons;
 let ref,shape;const names=new Set();
 function summary(){return {updates:0,selected:0,params:0,at_cap:0,cases:0,initial:0,final:0,stopped:0,stopSteps:0,midpoint:0,midVote:0,allVote:0,stability:0,stableSteps:0,changed:0,lost:0,gained:0,seedRuns:0,midUtilityWins:0,voteUtilityWins:0,stableUtilityWins:0}}
 function fold(rec,t){for(let k in rec)rec[k]+=t[k]}
 function verify(p,m,start,q){
    let raw=start?p.initial_prefix_logits:p.prefix_logits,l=0,g=0,stop=0,late=0,delay=0,n=0,correct=0,b=0,ce=0;
    let categories={},units={};
    for(let i=0;i<512;i++){
       let a=raw.map(t=>t[i][1]-t[i][0]),d=a[11],prediction=d>0?1:0;
       need(a.length===12&&a.every(Number.isFinite),'scores');
       let j=a.findIndex(x=>Math.abs(x)>=Math.log(4));if(j<0)j=11;
       let seq=a.map(x=>+(x>0));
       let vote=k=>{let v=seq.slice(0,k).reduce((u,v)=>u+v,0);return v*2===k?seq[k-1]:+(v*2>k)};
       let k=5;while(k<11&&!(seq[k]===seq[k-1]&&seq[k]===seq[k-2]))k++;
       let mid=seq[5],mv=vote(6),fv=vote(12),stable=seq[k];
       if(!start)need(d===p.final_logits[i][1]-p.final_logits[i][0],'final');
       let y=p.labels[i],s=p.source[i],hit=+(prediction===y);
       l+=+(seq[0]===y);g+=+(seq[p.late_step[i]-1]===y);stop+=+(seq[j]===y);
       late+=+(j<p.late_step[i]);delay+=j;correct+=hit;n++;
       categories[s]=(categories[s]||0)+hit;units[s]=(units[s]||0)+1;
       b+=2*(1/(1+Math.exp(-d))-y)**2;ce+=Math.log1p(Math.exp((y?-1:1)*d));
       if(start){q.initial+=hit;continue}
       rows++;q.cases++;q.final+=hit;q.midpoint+=+(mid===y);q.midVote+=+(mv===y);q.allVote+=+(fv===y);q.stability+=+(stable===y);q.stableSteps+=k;
       q.changed+=+(mid!==prediction);q.gained+=+(mid===y&&prediction!==y);q.lost+=+(mid!==y&&prediction===y)
    }
    if(!start){q.stopped=stop;q.stopSteps=delay}
    const check=(x,y,k)=>{need(Math.abs(x-y)<1e-10,k);checks++};
    for(let [key,val]of Object.entries({accuracy:correct/n,brier:b/n,cross_entropy:ce/n,early_accuracy:l/n,pre_late_accuracy:g/n,
       mean_stop_step:delay/n,stop_accuracy:stop/n,stop_before_late_fraction:late/n,stopping_utility:(stop-delay/275)/n,
       worst_source_accuracy:Math.min(...Object.keys(categories).map(k=>categories[k]/units[k]))}))check(val,m[key],key);
    for(let k in categories)check(categories[k]/units[k],m.source_accuracy[k],'sources')
 }
 for(let oid of ids){
    let z=readGzip(oid,read),m=r[9841].files.find(x=>x.sha256===z.hash);
    need(m&&m.bytes===z.size,'archive');packages++;bytes+=z.size;
    let f=untarSelected(z.body,/\/(?:checkpoint\.pt|result\.json|test_predictions\.json|test_result\.json)$/);
    for(let [name,t]of Object.entries(f))need(m.entries.some(x=>x.path.endsWith('/'+name)&&x.sha256===t.hash&&x.bytes===t.size),'member');
    let d=f['test_result.json'].data,p=f['test_predictions.json'].data,t=f['result.json'].data,a=d.attempt;
    need(t.checkpoint_sha256===f['checkpoint.pt'].hash&&d.predictions_sha256===f['test_predictions.json'].hash,'model links');
    need(seal.attempts[a]===f['result.json'].hash&&grid[a]===t.neurons&&p.protocol_sha256===t.protocol_sha256&&t.protocol_sha256===auth,'seal');
    need(!names.has(a)&&m.file==='training--'+a+'.tar.gz'&&r[9836].rows.some(x=>x.attempt===a&&x.predictions_sha256===d.predictions_sha256),'attempt');names.add(a);
    need(d.arm===t.arm.id&&origin.arms.some(u=>JSON.stringify(t.arm)===JSON.stringify(u))&&origin.seeds.includes(d.seed)&&d.seed===t.seed&&d.neurons===t.neurons,'axes');
    ref??=p.data_sha256;let panel=JSON.stringify([p.labels,p.ids,p.source,p.late_step]);shape??=panel;
    need(panel===shape&&ref===p.data_sha256&&ref===d.data_sha256,'alignment');
    let rec=summary();rec.seedRuns=1;need(t.training_cpu_budget===180&&t.attempted_updates<=512,'budget');rec.updates=t.attempted_updates;rec.selected=t.selected_step;rec.params=t.parameter_count;rec.at_cap=+(t.attempted_updates===512);
    verify(p,d.initial_metrics,true,rec);verify(p,d.metrics,false,rec);
    let score=q=>275*q,stop=score(rec.stopped)-rec.stopSteps;
    rec.midUtilityWins=+(score(rec.midpoint)-5*512>stop);rec.voteUtilityWins=+(score(rec.midVote)-5*512>stop);
    rec.stableUtilityWins=+(score(rec.stability)-rec.stableSteps>stop);
    fold(cells[d.neurons+'/'+d.arm]??=summary(),rec);fold(arms[d.arm]??=summary(),rec);fold(widths[d.neurons]??=summary(),rec);fold(common.all??=summary(),rec)
 }
 need(packages===72&&names.size===72,'total');
 for(let v of [...Object.values(cells),...Object.values(arms),...Object.values(widths),common.all]){
    need(v.midpoint-v.final===v.gained-v.lost&&v.gained+v.lost===v.changed,'pairs');
    v.fullUtility=v.final/v.cases-.04;v.stoppedUtility=(v.stopped-v.stopSteps/275)/v.cases;
    v.midUtility=v.midpoint/v.cases-5/275;v.midVoteUtility=v.midVote/v.cases-5/275;v.stabilityUtility=(v.stability-v.stableSteps/275)/v.cases
 }
 const cellSummaries={};for(let [k,v]of Object.entries(cells))cellSummaries[k]={runs:v.seedRuns,params:v.params,updates:v.updates,selected:v.selected,final:v.final,stoppedUtility:v.stoppedUtility,fullUtility:v.fullUtility,stabilityUtility:v.stabilityUtility};
 return {packages,bytes,rows,checks,...common,arms,widths,cellSummaries}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(smallStudy(map,read))+'\n',{flag:'wx'});
