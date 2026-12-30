import {readFileSync,writeFileSync,lstatSync} from "node:fs";
import {join} from "node:path";
import {checked,digest,need,same,mean} from "./history_probe.mjs";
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
    const quantize=x=>{
      let t=Math.round(x*16777216);
      need(Number.isInteger(t)&&t>=-2147483648&&t<=2147483647,'Q24 signed word');
      return t;
    };

// The task exposes slots explicitly. This controller uses no cached features or fitted coefficients.
function decodeReadout(features,weights){
   const Q=BigInt(weights.scale);
   let sum=BigInt(weights.bias_q24)*Q;
   for(let i=0;i<4;i++)sum+=BigInt(weights.weights_q24[i])*BigInt(features[i]);
   need(sum%Q===0n,'integer output');
   return Number(sum/Q);
}
class TwoMessage {
  constructor(weights,choose){this.choose=choose;this.spec=weights;this.ua=0;this.ub=0;this.t=0;this.best=-Infinity;this.a=0;this.b=0;this.q=0}
  push(u){
    need(this.t<40&&u.length===5&&u.every(Number.isFinite),'input window');
    const step=this.t++;
    this.ua=this.choose(this.ua,quantize(u[this.spec.A.channel]),Number(step===0));
    this.ub=this.choose(this.ub,quantize(u[this.spec.B.channel]),Number(u[this.spec.B.flag]>this.best));
    if(step===0){this.a=u[this.spec.A.channel];this.qa=quantize(this.a)}
    if(u[this.spec.B.flag]>this.best){this.b=u[this.spec.B.channel];this.qb=quantize(this.b);this.best=u[this.spec.B.flag];this.marker=step}
    if(step===this.spec.query.when)this.q=Math.sign(u[this.spec.query.channel]);
  }
  finish(){
    need(this.t===40&&Math.abs(this.q)===1,'query or length');
    let {a,b,q}=this;
    const A=this.qa,B=this.qb;
    need(this.ua===A&&this.ub===B,'HIA slots');
    const v=decodeReadout([A,B,q*A,q*B],this.spec);
    need(this.choose(this.ua,this.ub,(q+1)/2)===v,'HIA output');
    need(Number.isSafeInteger(v)&&v===(q===-1?A:B),'exact selection');
    return {real:(a+b+q*(b-a))/2,word:v/16777216,no_query:(a+b)/2,invert:(a+b-q*(b-a))/2,first:a,last:b};
  }
}
function testEvents(input,target,weights,choose){
 const N=target.length,ss={},worst={};let first=40,last=-1;
 need(input.length===N*200&&N===1024,'evaluation batch');
 for(let n=0;n<N;n++){
   let cell=new TwoMessage(weights,choose);
   for(let t=0;t<40;t++)cell.push(input.subarray(n*200+5*t,n*200+5*t+5));
   let outputs=cell.finish();first=Math.min(first,cell.marker);last=Math.max(last,cell.marker);
   let y=target[n];
   for(let [name,p]of Object.entries(outputs)){
      let e=Math.abs(p-y);ss[name]=(ss[name]||0)+e*e;worst[name]=Math.max(worst[name]||0,e);
   }
 }
 return {N,marker_range:[first,last],mse:Object.fromEntries(Object.entries(ss).map(([k,v])=>[k,v/N])),max_abs:worst};
}
function verifyHead(model,data,target){
 const n=target.length,x=data.raw_features32.arr,z=data.normalized_features32.arr,H=model.readout.arr,B=model.offset.arr[0],M=model.center32.arr,S=model.scale32.arr,ref=data.prediction32.arr;
 need(n===1024&&x.length===n*24&&z.length===x.length&&H.length===24&&M.length===24&&S.length===24&&S.every(v=>v>0)&&ref.length===n,'FP32 contract');
 let error=0,left=0,diff=0,changes=0;
 const f=Math.fround;
 for(let i=0;i<n;i++){
   let s=0;
   for(let j=0;j<24;j++){
     let t=i*24+j;
     let v=f(f(x[t]-M[j])/S[j]);
     need(v===z[t],'normalization');
     s=f(s+f(v*H[j]));
   }
   let pred=f(s+B);
   let d=pred-ref[i];
   if(d)changes++;
   diff=Math.max(diff,Math.abs(d));
   error+=(ref[i]-target[i])**2;
   left+=(pred-target[i])**2;
 }
 return {saved_mse:error/n,scalar_float32_mse:left/n,max_abs_delta:diff,changes};
}
function matchedPopulations(np,report,weights,choose){
 need(weights.scale===16777216&&weights.channels===5&&weights.frames===40,'fixed word');
 let all=[],grouped={};
 const arms=['generic_force','generic_rewards','hcsn','tanh_state_matched'];
 let maxAbsError=0;
 for(let s=0;s<3;s++)for(let d=0;d<2;d++){
   const data=np[2093+d*3+s],x=data.x.arr,target=data.target.arr;
   same(data.x.dims,[1024,40,5],'sequence shape');
   need(x.every((v,i)=>Math.fround(v)===data.x32.arr[i]),'input cast');
   const direct=testEvents(x,target,weights,choose),models={};
   for(let h=0;h<4;h++){
      const rank=2045+16*s+4*h;
      models[arms[h]]=verifyHead(np[rank+3],np[rank+1+d],target);
   }
   all.push({seed:[65201,65203,65209][s],condition:d?'ood':'id',models,direct});
 }
 for(let cond of ['id','ood']){
   const r=all.filter(t=>t.condition===cond);
   const archived={},control={};
   for(let arm of arms){
     archived[arm]=mean(r.map(t=>t.models[arm].saved_mse));
     maxAbsError=Math.max(maxAbsError,Math.abs(report.means[arm][cond]-archived[arm]));
   }
   for(let k of Object.keys(r[0].direct.mse))control[k]=mean(r.map(t=>t.direct.mse[k]));
   grouped[cond]={archived,control};
 }
 need(maxAbsError<1e-12,'population means');
 const hcsn_first=all.filter(t=>arms.every(a=>t.models.hcsn.saved_mse<=t.models[a].saved_mse)).length;
 return {all,grouped,hia_scalar_calls:all.reduce((a,v)=>a+v.direct.N*81,0),hcsn_first,max_abs_error_vs_report:maxAbsError};
}

// Restricted evaluator for our own scalar HIA artifact. No external or archived programs.
function readChooser(text){
 const lines=text.trim().split('\n').map(s=>s.trim());
 need(lines.length===10&&lines[0]==='hia-asm.v1 hepta.hia.program.v9 hcsn_two_slot_q24'&&
   lines[1]==='fn choose(left:u64,right:u64,bit:u64) -> (u64) effects(trap) entry(start)'&&
   lines[2]==='block start(left:u64,right:u64,bit:u64)'&&lines[8]==='ret(result)'&&lines[9]==='end','HIA shape');
 const steps=[],names=['left','right','bit'];
 for(let l of lines.slice(3,8)){
   let a=/^(\w+):u64 = const\(\) \{"value":(\d+)\}$/.exec(l);
   let b=/^(\w+):u64 = int\.(add|sub|mul)\.checked\((\w+),(\w+)\)$/.exec(l);
   need((a||b)&&!names.includes((a||b)[1]),'syntax');
   if(a)steps.push(['constant',BigInt(a[2]),0]);
   else{
      need(names.includes(b[3])&&names.includes(b[4]),'operand');
      steps.push([b[2],names.indexOf(b[3]),names.indexOf(b[4])]);
   }
   names.push((a||b)[1]);
 }
 need(names.at(-1)==='result','return register');
 const bias=2147483648n;
 const checked=x=>{if(x<0n||x>18446744073709551615n)throw Error('u64 trap');return x};
 return (a,b,bit)=>{
    need([a,b].every(x=>Number.isInteger(x)&&x>=-2147483648&&x<=2147483647),'signed input');
    const v=[BigInt(a)+bias,BigInt(b)+bias,checked(BigInt(bit))];
    for(let [op,i,j] of steps){
      let z=op==='constant'?i:op==='add'?v[i]+v[j]:op==='mul'?v[i]*v[j]:v[i]-v[j];
      v.push(checked(z));
    }
    return Number(v.at(-1)-bias);
 };
}
function selectorChecks(op,w){
 const edge=[-2147483648,-16777217,-1,0,1,16777217,2147483647];
 let tests=0,refusals=0;
 for(let a of edge)for(let b of edge)for(let q of [-1,1]){
   let y=op(a,b,(q+1)/2);
   need(y===(q===1?b:a)&&y===decodeReadout([a,b,q*a,q*b],w),'word path');tests++;
 }
 for(let k of [-1,2])try{op(0,1,k)}catch{refusals++}
 need(refusals===2,'selector guard');
 return {integer_cases:tests,trapped:refusals};
}

function mse(a,b){
 need(a.length===b.length&&a.length,'target length');
 let s=0;
 for(let i=0;i<a.length;i++){let x=a[i]-b[i];s+=x*x}
 return s/a.length;
}
function oldMemory(np,hash,report){
 let grid=0,candidates=0,archived=0,matched=0,worst=0,base=[],query={};
 const arms=['generic_force','generic_rewards','hcsn','hcsn_frozen','tanh_state_matched'];
 const keep=[0,1,2,4];
 for(let seed=0;seed<3;seed++){
   let train=np[2114+seed],target=train.test_y.arr;
   need(target.length===256,'primary count');
   for(let j=0;j<arms.length;j++){
     let i=2099+5*seed+j,c=np[i];
     const r=report.records.find(t=>t.arm===arms[j]&&t.seed===[65201,65203,65209][seed]);
     need(r.artifact_sha256===hash[i],'training binding');
     const table=[['test_prediction','test_mse'],['query_prediction','permuted_query_mse'],['no_new_prediction','without_new_content_mse']];
     let y={arm:arms[j],seed:r.seed};
     for(let [field,metric]of table){
       const u=mse(c[field].arr,target);
       y[metric]=u;worst=Math.max(worst,Math.abs(u-r[metric]));matched++;
     }
     base.push(y);
     if(j===3)continue;
     let a=2045+seed*16+4*keep.indexOf(j),fit=np[a],model=np[a+3];
     for(let key of ['input','bias','recurrent']){
        let initial=c['initial_'+key].arr,current=model[key].arr;
        need(initial.length===current.length&&initial.every((v,k)=>Math.fround(v)===current[k]),'frozen weights');
        archived+=current.length;
     }
     for(let key of ['center32','scale32'])same(fit[key].arr,model[key].arr,'normalizer identity');
     let losses=[];
     for(let z=0;z<8;z++){
       const pred=fit.grid_validation_prediction32.arr.subarray(z*64,64*(z+1));
       losses.push(mse(pred,train.validation_y.arr));grid++;
     }
     const chosen=losses.indexOf(Math.min(...losses));
     need(chosen===fit.selected_grid_index.arr[0],'reported validation selection');
     same(fit.grid_weights32.arr.subarray(25*chosen,25*(chosen+1)),[...model.readout.arr,...model.offset.arr],'chosen weights');
     candidates++;
   }
   for(let j=0;j<2;j++)for(let k=0;k<3;k++){
     const ordinal=2003+seed*12+j*6+k*2;
     const arm=j?'tanh_state_matched':'hcsn',mode=['linear','query_interaction','query_linear'][k];
     const key=arm+'_'+mode;
     const p=np[ordinal+1].prediction.arr;
     (query[key]??=[]).push(mse(p,target));
   }
 }
 need(worst<1e-12&&matched===45&&candidates===12&&grid===96,'primary replay');
 const byArm={};
 for(let arm of arms){
   const rows=base.filter(r=>r.arm===arm);
   byArm[arm]=Object.fromEntries(['test_mse','permuted_query_mse','without_new_content_mse'].map(k=>[k,mean(rows.map(z=>z[k]))]));
 }
 return {recomputed_results:matched,max_abs_error:worst,verified_validation_candidates:grid,serialized_choices:candidates,
    hidden_parameter_bindings:archived,primary:byArm,explicit_query:Object.fromEntries(Object.entries(query).map(([k,v])=>[k,mean(v)]))};
}
function tranches(np,words,hash,runs){
 let by=new Map(runs.map(t=>[t.checkpoint_sha256,t]));
 let minDelta=Infinity,maxDelta=0,sizes=new Set(),zero=0,groups={},diff=[];
 for(let i=1696;i<=1804;i++)if(i!==1750){
   let r=by.get(hash[i]);need(r&&r.receipt.checkpoint_sha256===hash[i],'training checkpoint');
   if(r.parameter_count!==words[i])diff.push([i,r.parameter_count,words[i]]);
   by.delete(hash[i]);sizes.add(r.width);
   let u=Object.values(r.receipt.parameter_delta_l2),n=Math.hypot(...u);
   if(n===0)zero++;
   minDelta=Math.min(minDelta,n);maxDelta=Math.max(maxDelta,n);
   (groups[r.task]??={})[r.family]=((groups[r.task]??{})[r.family]||0)+1;
 }
 need(!by.size,'checkpoint grid');
 return {matched_training_checkpoints:runs.length,training_table:groups,widths:Array.from(sizes).sort((a,b)=>a-b),
   reported_parameter_change_range:[minDelta,maxDelta],reported_zero_change:zero,count_discrepancies:diff};
}
function perClip(arr,upstream){
 const roles=['returning','irreversible','stationary','disconnected','smooth','lif','raw'];
 need(arr.actor.k==='<U4','actor bin width');
 const n=arr.actor.dims[0],bins=Array.from({length:n},(_,i)=>digest(arr.actor.data.subarray(16*i,16*(i+1))));
 let rows={},actors=new Set(bins),checks=0;
 need(n===1311&&upstream.models===42&&upstream.score_values===42*1311*72,'prior counts');
 for(let name of roles){
   let groups={};
   for(let mode of ['direct','cross_entropy']){
     let hits=0,nll=0,participants=new Map();
     for(let seed of [137,311,557]){
       let block=arr[name+'-'+seed+'-'+mode];
       same(block.dims,[2,n],'clip metrics');
       for(let i=0;i<n;i++){
         let actor=bins[i],loss=block.arr[i],right=block.arr[n+i];
         need(loss>=0&&(right===0||right===1),'metrics bounds');
         hits+=right;nll+=loss;
         let g=participants.get(actor)||[0,0,0];g[0]+=loss;g[1]+=right;g[2]++;participants.set(actor,g);
       }
       checks++;
     }
     let per=Array.from(participants.values());
     groups[mode]={clip_nll:nll/(3*n),clip_accuracy:hits/(3*n),actor_nll:mean(per.map(v=>v[0]/v[2])),actor_accuracy:mean(per.map(v=>v[1]/v[2]))};
   }
   rows[name]=groups;
 }
 return {clips:n,actors:actors.size,scored_models:checks,rows};
}

function precisionReplay(np){
 const groups={};
 for(let k=0;k<2;k++){
  const arms={};
  for(let [arm,i]of [['hcsn_trained',1291],['hcsn_frozen',1293],['generic_force',1910],['generic_rewards',1912]]){
    let values={};
    for(let variant of ['float64','head_float32','full_float32']){
      let scores=[];
      for(let j=0;j<3;j++){
        let p=np[i+4*j+k][variant].arr,t=np[1958+2*j+k].target.arr;
        need(t.length===1024,'old precision targets');
        scores.push(mse(p,t));
      }
      values[variant]=mean(scores);
    }
    arms[arm]=values;
  }
  groups[k?'ood':'id']=arms;
 }
 return groups;
}
// Sensitivity to absolute componentwise perturbations of a realized feature vector.
// Gives a norm bound, not a claim that a particular trajectory reaches it.
function conditioning(np){
 let result={};
 for(let [key,base] of [['generic_force',251],['generic_rewards',252],['hcsn_frozen',257],['hcsn_trained',258]]){
    const norms=[];
    for(let seed=0;seed<3;seed++){
       let d=np[base+2*seed],weights=d.p64_readout.arr;
       need(weights.length===24,'coefficient count');
       let l1=weights.reduce((a,b)=>a+Math.abs(b),0);
       let delta=weights.map((v,i)=>v-d.p32_readout.arr[i]);
       norms.push({l1,componentwise_limit_for_0_01:0.01/l1,l2:Math.hypot(...weights),max_abs:Math.max(...weights.map(Math.abs)),rounding_l2:Math.hypot(...delta)});
    }
    result[key]=norms;
 }
 return result;
}

function eventStudy(map,read,weights,hia){
 need(digest(Uint8Array.from(JSON.stringify(map),s=>s.charCodeAt(0)))==='de6954935073f8ca981cdbd5072c0e365466f6bc128bdae485602f1017faa82d','ledger rank binding');
 const np={},hash={},words={},report={};
 const stats={objects:0,bytes:0,arrays:0,numbers:0,other_arrays:0};
 for(let [key,b] of Object.entries(map)){
   let bytes=checked(read(b),b),i=Number(key.slice(1));
   if(key.startsWith('R')){report[i]=JSON.parse(utf(bytes));continue}
   let x=unpack(bytes);np[i]=x.tensors;hash[i]=digest(bytes);words[i]=x.words;
   stats.objects++;stats.bytes+=bytes.length;stats.numbers+=x.words;
   stats.arrays+=Object.keys(np[i]).length;stats.other_arrays+=Object.values(np[i]).filter(t=>!t.arr).length;
 }
 need(stats.objects===399&&stats.bytes===22638379,'unique inputs');
 const choosing=readChooser(hia);
 return {stats,precision:precisionReplay(np),conditioning:conditioning(np),checks:selectorChecks(choosing,weights),matched:matchedPopulations(np,report[6235],weights,choosing),
       primary:oldMemory(np,hash,report[6256]),clip:perClip(np[2296],report[9145]),training:tranches(np,words,hash,report[3569].runs)};
}

const [mapPath,cache,target]=process.argv.slice(2);
const weights=JSON.parse(readFileSync(new URL('./two_slot_q24.json',import.meta.url),'utf8'));
const hia=readFileSync(new URL('./two_slot_q24.hepta',import.meta.url),'utf8');
if(mapPath==='--test')console.log(JSON.stringify(selectorChecks(readChooser(hia),weights)));
else{
 if(!target)throw Error("use node history_event_replay.mjs LOCAL_MAP CACHE OUTPUT");
 const map=JSON.parse(readFileSync(mapPath,'utf8'));
 function read(b){
   if(!/^[a-f0-9]{40}$/.test(b))throw Error('invalid identity');
   const p=join(cache,b),st=lstatSync(p);
   if(!st.isFile()||st.isSymbolicLink()||st.size>2625000)throw Error('input bound');
   return readFileSync(p).toString('base64');
 }
 writeFileSync(target,JSON.stringify(eventStudy(map,read,weights,hia),null,2)+'\n',{flag:'wx'});
}
