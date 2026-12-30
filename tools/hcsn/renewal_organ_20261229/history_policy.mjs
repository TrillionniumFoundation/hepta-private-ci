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
return {size:raw.length,plain:tar.length,body:tar}}function policyStudy(map,read){
 let totals={files:0,bytes:0,plain:0,predicted:0,invalid:0,threshold_errors:0,correct_errors:0,range_drift:0,mass_error:0,brier_error:0,log_error:0,payoff_error:0},panels={},models={n:0,prior:0,transition:0,embedding:0,raw_reuse:0,paired_calibrations:0,trained_head_weights:0,trained_heads:0},results={},traces={files:0,episodes:0,pairs:{},utility_error:0};
 let states={},records={};
 const sum=a=>a.reduce((z,y)=>z+y,0);
 for(let [k,b]of Object.entries(map)){
    let z=readGzip(b,read),v=JSON.parse(utf(z.body)),i=Number(k.slice(1));
    totals.files++;totals.bytes+=z.size;totals.plain+=z.plain;
    if(i<3500){
      for(let row of v)for(let [name,arms]of Object.entries(row.predictions))for(let [threshold,a]of Object.entries(arms)){
         const group=row.split||(i<3374?'old_development':'new_development');
         const s=panels[group+'_'+name+'_'+threshold]??={n:0,valid:0,accepted:0,hits:0,reads:0,nll:0,brier:0,utility:0};
         totals.predicted++;s.n++;
         if(a.invalid){totals.invalid++;continue}
         const y=row.target,p=a.probability,peak=Math.max(...p);
         totals.range_drift+=+(peak>1||Math.min(...p)<0);need(p.length===4&&p.every(t=>t>=-1e-12&&t<=1+1e-12)&&a.true_probability===p[y]&&Math.abs(peak-a.confidence)<1e-12,'distribution');
         let brier=sum(p.map((x,j)=>(x-Number(y===j))**2));
         totals.mass_error=Math.max(totals.mass_error,Math.abs(sum(p)-1));
         totals.brier_error=Math.max(totals.brier_error,Math.abs(brier-a.brier));
         totals.threshold_errors+=+(a.accepted!==(a.admitted&&peak>=Number(threshold)));
         totals.correct_errors+=+(Number(p.indexOf(peak)===y)!==a.correct);
         need(p[y]>0,'nonpositive');
         let loss=-Math.log(p[y]),pay=(a.accepted?2*a.correct-1:0)-a.fee;
         totals.log_error=Math.max(totals.log_error,Math.abs(loss-a.log_loss));totals.payoff_error=Math.max(totals.payoff_error,Math.abs(pay-a.payoff));
         s.valid++;s.nll+=loss;s.brier+=brier;s.accepted+=+a.accepted;s.hits+=+(a.accepted&&a.correct===1);s.reads+=+(a.actual_read!==null);s.utility+=pay
      }
    }else if(i<9000){
       let q=v.calibration||v,m=q.models;
       if(!v.calibration){
          states[q.seed]=m;models.n++;
          let same=JSON.stringify(m.hx.payload)===JSON.stringify(m.hmm_same_matrix.payload);models.raw_reuse+=+same;
          need(!m.hmm_same_matrix.independent_training,'dependency');
          for(let u of [m.hx,m.free]){
             let x=u.payload;need(x.Q.length===40&&x.prior.every(z=>z>=0),'operator');
             models.prior=Math.max(models.prior,Math.abs(sum(x.prior)-1));
             for(let [j,a]of x.Q.entries()){
                need(a.length===40&&a.every((z,t)=>j===t||z>=0),'rate');
                models.transition=Math.max(models.transition,Math.abs(sum(a)));
             }
             for(let a of x.E_read.concat(x.E_refresh)){
                need(a.every(z=>z>=0),'emission');models.embedding=Math.max(models.embedding,Math.abs(sum(a)-1))
             }
          }
       }else{
           need(JSON.stringify(states[q.seed])===JSON.stringify(m),'embedded');
           models.paired_calibrations++;
           for(let head of Object.values(v.learned.models)){
              let a=head.weights.flat();need(a.every(Number.isFinite),'finite');
              models.trained_heads++;models.trained_head_weights+=a.length
           }
       }
    }else{
       traces.files++;records[i]=v;
       for(let t of v){
          need(t.trace.filter(x=>x.action==='READ').length===t.reads&&t.trace.filter(x=>x.action==='RESET').length===t.resets,'trace');
          traces.episodes++;traces.utility_error=Math.max(traces.utility_error,Math.abs(t.utility-(t.reward-t.fee)))
       }
    }
 }
 for(let [i,j,group]of [[9445,9446,"iid"],[9448,9449,"iid"],[9450,9451,"ood"],[9452,9453,"iid"],[9454,9455,"ood"],[9460,9461,"iid"],[9462,9463,"ood"],[9464,9465,"iid"],[9466,9467,"ood"],[9468,9469,"iid"],[9470,9471,"ood"]]){
    let z=traces.pairs[group]??={files:0,n:0,trace_changes:0,utility_changes:0,utility_b:0,utility_d:0};
    need(records[i].length===records[j].length,'paired');
    z.files++;
    for(let [ix,t]of records[i].entries()){
       let u=records[j][ix];need(u.episode===t.episode,'index');
       z.n++;z.trace_changes+=+(JSON.stringify(t.trace)!==JSON.stringify(u.trace));z.utility_changes+=+(t.utility!==u.utility);z.utility_b+=t.utility;z.utility_d+=u.utility
    }
 }
 for(let z of Object.values(traces.pairs)){z.utility_b/=z.n;z.utility_d/=z.n}
 for(let s of Object.values(panels))if(s.valid)for(let k of ['nll','brier','utility'])s[k]/=s.valid;
 const keys=['confirm_markov_mixture_0.95','confirm_pooled_iid_0.999999999999','rotor_markov_mixture_0.95','rotor_pooled_iid_0.999999999999'];
 const cents=keys.map(k=>Math.round(panels[k].utility*panels[k].n*100)),Q=16777216;
 const gain=cents[0]-cents[1],loss=8*(cents[3]-cents[2]);
 need(gain>0&&loss>0&&keys.every((k,j)=>panels[k].n===(j<2?1024:128)),'two regimes');
 const regret=x=>Math.max((Q-x)*gain,x*loss),alpha=gain/(gain+loss);
 let lo=Math.floor(Q*alpha),mix=regret(lo)<regret(lo+1)?lo:lo+1;
 const sensitivity={cents,alpha,mix,regret:regret(mix)/(Q*102400)};
 return {totals,panels,models,traces,sensitivity}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(policyStudy(map,read))+'\n',{flag:'wx'});
