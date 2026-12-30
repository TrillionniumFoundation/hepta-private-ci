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
return list},inflate=(raw,len,checksum)=>{let n=raw.length,pos=0;if(len<0||len>16000000)throw Error('length');let out=new Uint8Array(len),j=0,bit=pos*8;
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
return {size:raw.length,plain:tar.length,body:tar}}function loops(map,read){
 const result={objects:0,bytes:0,plain:0,independent:0,subset_event:0,episodes:0,complete:0,utility_error:0,cost_error:0,parity:{reported:0,failed:0},intervention:{},fits:{blocks:0,weights:0,development:0},training:{files:0,train_rows:0,validation_rows:0},groups:{}};
 let old={},refs={},pairs={};
 const check=q=>{
   result.utility_error=Math.max(result.utility_error,Math.abs(q.utility-(q.reward-q.charged_cost)));
   result.cost_error=Math.max(result.cost_error,Math.abs(q.charged_cost-(q.latency_cost+q.query_cost)));
   need(q.correct_jobs<=q.completed_jobs&&Number.isFinite(q.utility),'outcome')
 };
 for(let [k,b]of Object.entries(map)){
    result.objects++;
    if(k[0]==='R'){
        let h=checked(read(b),b),v=JSON.parse(utf(h));result.bytes+=h.length;result.plain+=h.length;
        if(k==='R9427'){need(v.entries.length===85&&v.entries.every((e,i)=>e.index_zero_based===i),'layout');result.layout=v.entries.length}
        else result.endpoint_nll=Object.values(v.results).map(x=>x.best_result.nll);
        continue
    }
    let q=readGzip(b,read),v=JSON.parse(utf(q.body)),i=Number(k.slice(1));
    result.bytes+=q.size;result.plain+=q.plain;
    if(i===1269){old.perturbation=v;continue}
    if(i===9960){old.native=v;continue}
    if(i===10039){old.main=v;continue}
    if(i===10040){
       need(v.exploratory&&!v.used_for_admission&&!v.used_for_checkpoint_selection&&!v.used_for_training,'scope');
       result.diagnostics=v.episode_rows?.length||v.episode_rows;continue
    }
    if(i===10056){old.replay=v;continue}
    if(v.controllers){
       for(let [name,h]of Object.entries(v.controllers)){
          let w=Object.values(h.weights).flat(2);
          need(w.length===h.receipt.parameter_count&&w.every(Number.isFinite),'weights');
          result.fits.blocks++;result.fits.weights+=w.length;
          if(i===1290)result.fits.development++
       }
       continue
    }
    if(v.train&&v.validation){
       result.training.files++;
       result.training.train_rows+=v.train.rows.length;result.training.validation_rows+=v.validation.rows.length;continue
    }
    if(i>=1270&&i<=1274){
       for(let row of v.rows){
          let x=row.scores.baseline;check(x);need(x.labels_accessed_after_all_three_terminal,'terminal');
          for(let [name,c]of Object.entries(row.comparisons)){
              let y=row.scores[name],g=result.intervention[name]??={n:0,latent:0,changed:0,reads:0,utility_changed:0,better:0,worse:0,delta:0};
              check(y);let delta=y.utility-x.utility;
              need(Math.abs(c.utility_delta-delta)<1e-12&&c.actions_changed===!!c.first_disagreement&&y.labels_accessed_after_all_three_terminal,'counterfactual');
              g.n++;g.latent+=+c.latent_changed;g.changed+=+c.actions_changed;g.reads+=+(JSON.stringify(c.baseline_read_schedule)!==JSON.stringify(c.intervention_read_schedule));
              g.utility_changed+=+(Math.abs(delta)>1e-12);g.better+=+(delta>1e-12);g.worse+=+(delta< -1e-12);g.delta+=delta
          }
       }
       continue
    }
    let series=i<10040?'native':'factorial';
    for(let t of v.rows){
       result.episodes++;
       if(t.status!=='complete')continue;
       result.complete++;let s=t.score;check(s);
       need(s.label_access_after_terminal,'terminal');
       if(t.parity){result.parity.reported++;result.parity.failed+=+(!t.parity.passed)}
       if(series==='factorial'){result.independent++;result.subset_event+=t.events.length}
       let id=String(t.session_id),r=(refs[[series,t.split,t.seed,id].join('|')]??={series,split:t.split});need(!(t.policy in r),'duplicate');r[t.policy]=t.score.utility;
       let g=result.groups[series+'_'+t.split+'_'+t.policy]??={n:0,reward:0,fee:0,utility:0,jobs:0,correct:0,reads:0};
       g.n++;g.reward+=s.reward;g.fee+=s.charged_cost;g.utility+=s.utility;g.jobs+=s.completed_jobs;g.correct+=s.correct_jobs;g.reads+=t.counts.READ
    }
 }
 for(let row of Object.values(refs)){
    let {series:s,split:t}=row,a=row.analytic_value,b=row.ordinary_value,c=row.fitted_dp,d=s==='native'?row.direct_fixed:row.fixed_boundary;
    need([a,b,c,d].every(Number.isFinite),'paired');
    let g=pairs[s+'_'+t]??={n:0,analytic_win:0,analytic_loss:0,analytic_over_dp:0,analytic_below_dp:0,analytic_over_fixed:0,analytic_below_fixed:0,fixed_disagreement:0};
    g.n++;g.analytic_win+=+(a>b+1e-12);g.analytic_loss+=+(a<b-1e-12);
    g.analytic_over_dp+=+(a>c+1e-12);g.analytic_below_dp+=+(a<c-1e-12);g.analytic_over_fixed+=+(a>d+1e-12);g.analytic_below_fixed+=+(a<d-1e-12);
    if(s==='native')g.fixed_disagreement+=+(row.ordinary_fixed!==d||row.analytic_fixed!==d)
 }
 result.paired=pairs;
 for(let [name,g]of Object.entries(result.intervention)){
   let y=old.perturbation.summary[name];
   need(y.actions_changed_cases===g.changed&&y.latent_changed_cases===g.latent&&g.n===old.perturbation.paired_sessions,'intervention');
   g.delta/=g.n
 }
 for(let t of Object.values(result.groups))for(let k of ['reward','fee','utility'])t[k]/=t.n;
 need(result.independent===old.main.input_rows&&result.independent===old.replay.independently_replayed_episodes&&result.subset_event===old.replay.independently_replayed_events,'historical tallies');
 result.flags={factorial:old.main.admission.main_activation,native:old.native.production_admission,intervention:old.perturbation.production_activation,statistical:old.native.statistical_gates_passed};
 return result
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(loops(map,read))+'\n',{flag:'wx'});
