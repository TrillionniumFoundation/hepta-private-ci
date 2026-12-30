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
// This selector never reads oracle values, training rows or held-out labels.
function policy(features,valid,prior,choose,spec){
 const [g,c]=spec.inputs.map(i=>Math.round(features[i]*spec.q));
 const gap=spec.coefficients[0]*g+spec.coefficients[1]*c;
 const ticks=Math.round(features[spec.time]*spec.time_scale),budget=Math.round(features[spec.budget]*spec.budget_scale);
 const last=features[spec.job]===1;
 const {stop,skip,read,fire}=spec.indices;
 need(Number.isSafeInteger(gap)&&Number.isSafeInteger(c)&&Number.isSafeInteger(g)&&ticks>=1&&budget>=0&&valid[fire]&&valid[prior],'active');
 need(valid[read]===+(ticks>=2&&budget>0)&&valid[skip]===+(ticks>=2),'feasibility');
 const plus=gap>spec.strict_margin,minus=gap< -spec.strict_margin;
 const direct=choose(fire,read,+(valid[read]&&plus));
 let guarded=choose(prior,fire,+(prior===stop));
 // One tick or no remaining reads gives an exact maximizer.
 if(ticks===1||budget===0)guarded=choose(fire,skip,+valid[skip]);
 // Two ticks leave a single possible read. The next job earns nothing.
 else if(ticks===2&&(plus||minus))guarded=choose(skip,read,+plus);
 // Only one job remains. A profitable read dominates firing now.
 else if(last&&guarded===fire&&plus)guarded=read;
 // With one unit of budget the current read ends information acquisition.
 else if(last&&budget===1&&guarded===read&&minus)guarded=skip;
 need(valid[direct]&&valid[guarded],'valid result');
 const firstGuard=guarded;
 // Algebraic extension. With unit budget, a current READ spends the last unit.
 if(budget===1&&guarded===read&&minus)guarded=fire;
 // On the last job or with <=3 ticks, immediate FIRE cannot add continuation.
 if((last||ticks<=3)&&ticks>=2&&guarded===fire)guarded=choose(skip,read,+(valid[read]&&plus));
 need(valid[guarded],'extended guard');
 return {direct,guarded,firstGuard};
}
function replayFits(map,read,spec,hia){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(map)))==='dcb1855c0131bdcd01cfb1e102f0ae5e37705d7f8f88f98d62e9991d22aa00b2','fit inventory');
 need(JSON.stringify(spec)==="{\"q\":16777216,\"inputs\":[13,7],\"coefficients\":[1,-1],\"strict_margin\":1,\"budget_scale\":4,\"time_scale\":10,\"job\":5,\"budget\":4,\"time\":3,\"indices\":{\"stop\":0,\"skip\":1,\"read\":2,\"fire\":3}}",'weights');
 const choose=readChooser(hia);
 let arrays={},words=0,files=0,bytes=0,tensors=0;
 for(let [tag,h] of Object.entries(map)){
   let blob=checked(read(h),h),table=unpack(blob);
   need(blob.length<=300000,'size');
   arrays[+tag.slice(1)]=table.tensors;
   files++;bytes+=blob.length;words+=table.words;tensors+=Object.keys(table.tensors).length;
 }
 const a=arrays[828],b=arrays[3006],state={};
 for(const [name,w] of Object.entries(a)){
    let c=b[name],part=name.split('__')[0];
    if(!w.arr){need(name==='schema'&&w.k===c.k&&w.data.length===c.data.length&&w.data.every((x,i)=>x===c.data[i]),'schema');continue}
    need(c&&c.arr.length===w.arr.length&&c.k===w.k&&JSON.stringify(c.dims)===JSON.stringify(w.dims),'state shape');
    let group=state[part]??={words:0,changed:0,max_abs:0};
    for(let i=0;i<w.arr.length;i++){let d=Math.abs(w.arr[i]-c.arr[i]);group.words++;group.changed+=+(d>0);group.max_abs=Math.max(group.max_abs,d)}
 }
 const checkData=(t,n)=>{
    need(t.x.arr.length===40*n&&t.q.arr.length===4*n&&t.first.arr.length===4*n&&t.action.arr.length===n&&t.valid.arr.length===4*n,'state shape');
    let invalid=0;
    for(let i=0;i<n;i++){
      let best=-Infinity,which=-1;
      for(let j=0;j<4;j++){
        const a=i*4+j;if(!t.valid.arr[a]){invalid++;need(t.q.arr[a]===-4&&t.first.arr[a]===-4,'invalid target');continue;}
        if(t.q.arr[a]>best){best=t.q.arr[a];which=j}
      }
      need(which===t.action.arr[i],'optimal action');
    }
    return invalid;
 };
 const all=[],controls=[],summary={},solver={train:0,validation:0,invalid_train:0,invalid_validation:0,mean_max_diff:0,scale_max_diff:0,normal_equation_max_abs:0};
 const ctr=()=>({n:0,disagreement:0,positive_regret:0,regret:0,first_guard_regret:0,guard_disagreement:0,guard_positive_regret:0,guard_regret:0,changed:0,better:0,worse:0});
 function evaluate(s,who,v,i){
    let x=v.x.arr.subarray(i*40,i*40+40),valid=v.valid.arr.subarray(i*4,i*4+4);
    let {direct,guarded,firstGuard}=policy(x,valid,who??3,choose,spec);
    if(who===null){who=direct;({guarded,firstGuard}=policy(x,valid,who,choose,spec))}
    const target=v.action.arr[i],q=v.q.arr,optimal=q[i*4+target],d=optimal-q[i*4+who],dg=optimal-q[i*4+guarded];
    s.first_guard_regret+=optimal-q[i*4+firstGuard];s.n++;s.disagreement+=+(target!==who);s.regret+=d;s.positive_regret+=+(d>1e-10);
    s.guard_disagreement+=+(target!==guarded);s.guard_regret+=dg;s.guard_positive_regret+=+(dg>1e-10);
    s.changed+=+(who!==guarded);s.better+=+(d-dg>1e-10);s.worse+=+(dg-d>1e-10);
 }
 function combine(tag,t){
    const s=summary[tag]??=ctr();for(let k of Object.keys(t))s[k]+=t[k];
 }
 for(let k=0;k<5;k++){
   let top=2951+k*11,train=arrays[top+9],v=arrays[top+10];
   solver.train+=2160;solver.validation+=864;
   solver.invalid_train+=checkData(train,2160);solver.invalid_validation+=checkData(v,864);
   const m=new Float64Array(40),scale=new Float64Array(40);
   for(let i=0;i<2160;i++)for(let j=1;j<40;j++)m[j]+=train.x.arr[i*40+j];
   for(let j=1;j<40;j++)m[j]/=2160;
   for(let i=0;i<2160;i++)for(let j=1;j<40;j++)scale[j]+=(train.x.arr[i*40+j]-m[j])**2;
   for(let j=0;j<40;j++)scale[j]=Math.sqrt(scale[j]/2160)<1e-8?1:Math.sqrt(scale[j]/2160);
   for(let [tag,prior] of [['always_fire',3],['direct_now',null]]){
      let s=ctr();for(let i=0;i<864;i++)evaluate(s,prior,v,i);
      controls.push([k,tag,s]);combine(tag,s);
   }
   let candidates={};
   for(let r=0;r<9;r++){
      let tag=['first','q','action'][Math.floor(r/3)],ridge=[.001,.1,.00001][r%3];
      const model=arrays[top+r],w=model.weights.arr,mu=model.mean.arr,std=model.scale.arr;
      need(w.length===160&&mu.length===40&&std.length===40,'model shape');
      for(let j=0;j<40;j++){
         solver.mean_max_diff=Math.max(solver.mean_max_diff,Math.abs(m[j]-mu[j]));
         solver.scale_max_diff=Math.max(solver.scale_max_diff,Math.abs(scale[j]-std[j]));
      }
      let residual=new Float64Array(160),s=ctr(),mse=0;
      for(let split of ['train','validation']){
         const t=split==='train'?train:v;
         for(let i=0;i<t.action.arr.length;i++){
            const x=new Float64Array(40),y=new Float64Array(4);
            for(let j=0;j<40;j++){
               x[j]=(t.x.arr[i*40+j]-mu[j])/std[j];
               for(let a=0;a<4;a++)y[a]+=x[j]*w[j*4+a];
            }
            let best=-Infinity,who=-1;
            for(let a=0;a<4;a++){
               const d=y[a]-(tag==='action'?+(t.action.arr[i]===a):t[tag].arr[i*4+a]);
               if(split==='train'){for(let j=0;j<40;j++)residual[j*4+a]+=x[j]*d}
               else{
                  mse+=d*d;
                  if(t.valid.arr[i*4+a]&&y[a]>best){best=y[a];who=a}
               }
            }
            if(split==='validation')evaluate(s,who,v,i);
         }
      }
      mse/=864*4;
      for(let j=0;j<160;j++)solver.normal_equation_max_abs=Math.max(solver.normal_equation_max_abs,Math.abs(residual[j]+(j>=4?ridge*w[j]:0)));
      let candidate={P:top+r,tag,ridge,mse,s};(candidates[tag]??=[]).push(candidate);all.push(candidate);
   }
   for(let [tag,options] of Object.entries(candidates)){
      const crit=r=>tag==='action'?r.s.disagreement:r.mse;
      let chosen=options.sort((a,b)=>crit(a)-crit(b)||a.ridge-b.ridge)[0];chosen.historical_rule=true;
      combine(tag,chosen.s);
   }
 }
 for(let s of Object.values(summary)){s.mean_regret=s.regret/s.n;s.mean_first_guard_regret=s.first_guard_regret/s.n;s.mean_guard_regret=s.guard_regret/s.n}
 return {files,bytes,words,tensors,checkpoint_vs_recovered:state,solver,summary,guard_harms_across_45:all.reduce((v,r)=>v+r.s.worse,0),controls,all};
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}
const weights=JSON.parse(readFileSync(new URL('./task_dominance_q24.json',import.meta.url),'utf8'));
const hia=readFileSync(new URL('./two_slot_q24.hepta',import.meta.url),'utf8');
const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(replayFits(map,read,weights,hia))+'\n',{flag:'wx'});
