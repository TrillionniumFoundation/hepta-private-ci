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
return {size:raw.length,plain:tar.length,body:tar}}function sparseStem(map,read){
 let files={},total=0;
 for(let [k,b]of Object.entries(map)){
    let z=readGzip(b,read);
    files[k.slice(1)]={object:JSON.parse(utf(z.body)),sha:digest(z.body)};total+=z.size
 }
 const o=i=>files[i].object,g=o(8898),gp=o(8899),[before,after]=g.profiles,rows=o(8901),Q=2**24;
 const installed=o(8900).filter(z=>z.command.command.operation==='install').map(z=>z.command.command.population.heads[0]);
 need(gp.optimizer_steps===0&&gp.backward_calls===0&&gp.input_sha256===files[8898].sha&&gp.protocol_sha256===g.protocol_sha256,'artifact link');
 need(JSON.stringify(before.cases)===JSON.stringify(o(8897))&&JSON.stringify(after.cases)===JSON.stringify(o(8896)),'reference');
 let stats={bytes:total,full_scalars:0,float_changes:0,q_changes:[],tiny_residual:0,float_max_deviation:0,score_products:0,before:0,after:0,simple_history:0,simple_history_events:0,one_step_input_ceiling:0,zero_slow:0,recorded_q24:0,profiles:[],action_flips:0};
 const r=t=>Math.abs(t%1)===.5?2*Math.round(t/2):Math.round(t),quant=x=>r(Q*x);
 const d=(w,x)=>w.reduce((a,z,k)=>a+z*x[k],0);
 const mul=(w,x)=>Number(w.reduce((a,z,k)=>a+BigInt(z)*BigInt(x[k]),0n)/BigInt(Q));
 const win=s=>['ACT','WAIT','OBSERVE','other'][s.indexOf(Math.max(...s))];
 const small=before.weights.map(h=>h.map(v=>v.map(quant)));let baseline=JSON.parse(JSON.stringify(small));
 for(let i=0;i<11;i++)for(let j=0;j<4;j++)for(let k=0;k<26;k++){
   const t=before.weights[i][j][k],u=after.weights[i][j][k];stats.full_scalars++;stats.float_changes+=+(t!==u);
   if(quant(t)!==quant(u)){
       stats.q_changes.push([i,j,k,quant(t),quant(u)]);
       need((i===4||i===8)&&j===2&&k===4&&quant(t)===Q&&quant(u)===2*Q,'two cells');
       small[i][j][k]=2*Q
   }else stats.tiny_residual=Math.max(stats.tiny_residual,Math.abs(t-u))
 }
 need(stats.q_changes.length===2&&stats.full_scalars===1144,'support');
 const byCurrent={},a0=[],a1=[];
 function simplify(events,j){
   return events[j].uncertainty>=.5?'OBSERVE':events[j].risk>0||(j>0&&events[j-1].risk>0)?'WAIT':'ACT'
 }
 for(let [t,p]of g.profiles.entries()){
   let w=installed[t].weights_q24;
   need(installed[t].bias_q24.every(x=>x===0)&&w.length===156&&w.slice(0,104).join()===(t===0?baseline:small)[4].flat().join(),'installed');
   for(let [i,test]of p.cases.entries()){
      for(let [j,ref]of test.reference.entries()){
         const f=ref.features,x=f.map(quant),native=rows[54*t+2*i+j];
         need(f.length===26&&f.every(z=>Math.abs(z)<=1)&&native.features_q24.join()===x.join()&&native.profile===p.name&&native.event_index===j&&native.case===test.name,'input');
         for(let h=0;h<11;h++)for(let m=0;m<4;m++){
             let v=d(p.weights[h][m],f);
             stats.float_max_deviation=Math.max(stats.float_max_deviation,Math.abs(v-ref.heads[h][m]));
             stats.score_products++;
         }
         let scores=Array.from({length:6},(_,k)=>mul(w.slice(26*k,26*(k+1)),x));
         let obs=native.native_output;
         need(scores.join()===native.expected_scores_q24.join()&&scores.join()===native.actual_scores_q24.join()&&scores.join()===[...obs.action_logits_q24,obs.value_q24,obs.uncertainty_q24].join(),'native');
         stats.recorded_q24+=scores.length;
         need(win(scores.slice(0,4))===ref.action&&ref.action===native.host_action&&ref.action===win(ref.heads[4]),'action');
         if(t===1){
            stats.simple_history_events+=+(simplify(test.events,j)===ref.action);
            need(f.join()===before.cases[i].reference[j].features.join(),'same state');
            stats.action_flips+=+(before.cases[i].reference[j].action!==ref.action)
         }
      }
      need(test.reference.length===2&&test.action===test.reference[1].action,'events');
      stats[p.name]+=+(test.action===test.expected_action);
      if(t===1){
        const signature=JSON.stringify(test.events[1]),counts=byCurrent[signature]??={};
        counts[test.expected_action]=(counts[test.expected_action]||0)+1;
        let x=test.reference[1].features.map(quant),v=x.slice();v[16]=0;
        stats.zero_slow+=+(win(small[4].map(w=>mul(w,v)))===test.expected_action);
        stats.simple_history+=+(simplify(test.events,1)===test.expected_action);
        if(test.group==='new_rule'){
           for(let [model,vec]of [[baseline,a0],[small,a1]]){
              let l=0,h=Q;
              function isObserve(q){let z=x.slice();z[4]=q;return win(model[4].map(w=>mul(w,z)))==='OBSERVE'}
              need(!isObserve(0)&&isObserve(Q),'range');
              while(h>l+1){let m=Math.floor((l+h)/2);if(isObserve(m))h=m;else l=m}
              vec.push(h);
           }
        }
      }
   }
 }
 for(let group of Object.values(byCurrent))stats.one_step_input_ceiling+=Math.max(...Object.values(group));
 stats.observe_threshold_Q24={before:a0,after:a1};
 for(let prof of gp.results){
    let p=g.profiles.find(z=>z.name===prof.profile);
    let hits=0,total=0;
    for(let [i,c]of prof.cases.entries()){
        let test=p.cases[i];need(c.name===test.name&&c.cpu_actions.join()===test.reference.map(t=>t.action).join()&&c.gpu_actions.join()===c.cpu_actions.join(),'gpu agreement record');
        hits+=+(c.gpu_actions[1]===test.expected_action);total+=c.gpu_actions.length
    }
    need(hits===prof.target_action_agreement.matches&&total===54&&p.model_id===prof.model_id,'GPU receipt');
    stats.profiles.push([prof.profile,prof.dtype,hits,prof.cases.length])
 }
 need(stats.float_max_deviation<1e-12&&stats.before===18&&stats.after===27&&stats.simple_history===27,'contract');
 return stats
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(sparseStem(map,read))+'\n',{flag:'wx'});
