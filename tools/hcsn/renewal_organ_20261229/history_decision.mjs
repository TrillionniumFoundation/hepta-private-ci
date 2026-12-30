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
return {hash:digest(raw),size:raw.length,plain:tar.length,body:tar}}
function decisionStudy(map,read){
 const r={},p=[];
 for(let [k,oid]of Object.entries(map))if(k[0]==='R'){
   let t=checked(read(oid),oid);r[k.slice(1)]=JSON.parse(utf(t));r[k]=digest(t)
 }else p.push([Number(k.slice(1)),oid]);
 const near=(a,b)=>need(Math.abs(a-b)<1e-11,'numerical consistency');
 let original=0,retry=0,missing=0,complete=0,paired=0,unpacked=0;
 const init=()=>({reward:0,fees:0,episode_advantage:0,query_advantage:0,changed_sequences:0,changed_answers:0,changed_episodes:0,gained:0,lost:0,invalid:0,per_seed:[],other:{}});
 const results={iid:init(),ood:init()},cohorts=new Set(),feeUnit=20000;
 const encode=y=>y.actions.map(t=>t.action).join('-');
 function verify(x){
    if(x.status!=='completed')return false;
    need(x.queries.length===6,'query count');
    let fees=0,rewards=0;
    for(let q of x.queries){
       let n=0,ticks=0;
       for(let a of q.actions){
          need(['WAIT','READ','REFRESH'].includes(a.action),'unknown action');
          n+=a.action==='REFRESH'?2:1;
          ticks+=a.action==='READ'?500:a.action==='REFRESH'?1400:0
       }
       let fee=Math.round(n*q.dt*60+ticks*q.price_scale);
       near(q.submitted_after,n*q.dt);near(q.fee,fee/feeUnit);
       need(q.reward===+(q.target===q.answer),'reward');
       near(q.utility,q.reward-q.fee);fees+=fee;rewards+=q.reward;
       q.feeUnits=fee
    }
    near(x.fee,fees/(6*feeUnit));near(x.reward,rewards/6);near(x.utility,x.reward-x.fee);
    return true
 }
 need(r[14457].completed_workers===11&&r[14457].failed_workers===5&&!r[14457].scientific_effects_aggregated,'discard rule');
 need(r[14459].statistics.minimum_gain===.01&&r[14463].confirmation_episodes_per_fit_domain===128,'frozen');
 for(let [id,oid]of p){
    let z=readGzip(oid,read),a=JSON.parse(utf(z.body)),d=a.domain;
    unpacked+=z.plain;
    let key=a.seed+'_'+d+'.json.gz';
    need(!a.development&&a.count===128&&a.world_tapes.length===128,'count');
    if(id<8939){
       let s=r[14457].completed_result_archives['run_01/confirmation/'+key];
       need(z.hash===s.sha256&&z.size===s.bytes,'first');
       original++;continue
    }
    need(a.freeze_sha256===r.R14535&&r[14535].original_freeze_sha256===r.R14479,'freeze');
    need(r[14471].input_files.some(t=>t.path==='run_02/confirmation/'+key&&t.sha256===z.hash),'second');
    need(!cohorts.has(key)&&r[14459].seeds.includes(a.seed),'cohort');cohorts.add(key);retry++;
    const out=results[d],fits=a.arms,refs=r[14473].domains[d].arms;
    need(Object.keys(fits).length===13,'arms');
    for(let [name,m]of Object.entries(fits)){
       need(m.episodes.length===128,'episodes');
       let invalid=0;
       for(let [i,e]of m.episodes.entries()){
          need(e.world===a.world_tapes[i].fingerprint,'world');
          if(!verify(e)){need(name==='mean_value'&&e.status==='invalid_support','invalid');invalid++}
          else complete+=6;
       }
       if(name==='mean_value'){missing+=invalid;out.invalid+=invalid;continue}
       let rank=r[14459].seeds.indexOf(a.seed);
       for(let k of ['reward','fee','utility'])near(m.episodes.reduce((y,x)=>y+x[k],0)/128,refs[name][k].fit_values[rank]);
    }
    let sum=0;
    for(let j=0;j<128;j++){
       let choose=name=>fits[name].episodes[j],D=choose('D'),B=choose('B');
       need(JSON.stringify(D.queries)===JSON.stringify(choose('hmm_same_matrix').queries),'HMM');
       paired++;let advantage=0,changed=0;
       for(let i=0;i<6;i++){
          let y=D.queries[i],x=B.queries[i],r=y.reward-x.reward,v=y.feeUnits-x.feeUnits,gain=r*feeUnit-v;
          out.reward+=r;out.fees+=v;out.gained+=+(r>0);out.lost+=+(r<0);
          out.changed_sequences+=+(encode(y)!==encode(x));out.changed_answers+=+(y.answer!==x.answer);
          out.query_advantage+=Math.max(0,gain);advantage+=gain;
          changed+=+(encode(y)!==encode(x)||y.answer!==x.answer);
          for(let name of ['factorized_value','free_value','memoryless_value','learned_ordinary_dual','learned_stop_value','learned_state_confidence','learned_value_risk']){
             let q=choose(name).queries[i],c=out.other[name]??={changed_actions:0,changed_answers:0};
             c.changed_actions+=+(encode(y)!==encode(q));c.changed_answers+=+(y.answer!==q.answer)
          }
       }
       out.changed_episodes+=+(changed>0);out.episode_advantage+=Math.max(0,advantage);
       sum+=advantage
    }
    out.per_seed.push(sum)
 }
 need(original===11&&retry===16&&complete===r[14468].raw_complete_query_records_verified&&paired===r[14468].paired_world_tapes&&missing===r[14465].mean_support.invalid_support,'coverage');
 let pvalues=[];
 for(let [d,v]of Object.entries(results)){
    let s=v.per_seed,positive=s.filter(x=>x>0).length,negative=s.filter(x=>x<0).length;
    let value=s.reduce((a,b)=>a+b,0);
    need(s.length===8&&value===v.reward*feeUnit-v.fees,'arithmetic');
    let extreme=0;for(let mask=0;mask<256;mask++)extreme+=+(Math.abs(s.reduce((a,b,i)=>a+(mask>>i&1?b:-b),0))>=Math.abs(value));
    let denom=6144*feeUnit;
    Object.assign(v,{mean:value/denom,episode_upper:v.episode_advantage/denom,query_upper:v.query_advantage/denom,positive,negative,extreme,p:extreme/256});
    pvalues.push([d,v.p]);
    near(v.mean,r[14465].primary_result[d].D_minus_B.mean);near(v.p,r[14473].domains[d].D_minus_B_sign_flip.p_value);
    for(let [name,c]of Object.entries(v.other)){
        let o=r[14471].domains[d].comparisons['D__vs__'+name];
        need(o.full_action_sequence_different===c.changed_actions&&o.answer_different===c.changed_answers,'comparisons')
    }
 }
 pvalues.sort((a,b)=>a[1]-b[1]);let prev=0;
 for(let [i,[d,p]]of pvalues.entries()){
     prev=Math.max(prev,Math.min(1,p*(2-i)));results[d].holm=prev;near(prev,r[14465].primary_result[d].Holm_p)
 }
 return {original_nonaggregated:original,retry,paired,missing,complete,unpacked,feeUnit,results}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(decisionStudy(map,read))+'\n',{flag:'wx'});
