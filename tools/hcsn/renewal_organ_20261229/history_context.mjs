import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const central=a=>{let dv=new DataView(a.buffer,a.byteOffset,a.byteLength),u=i=>dv.getUint16(i,true),U=i=>dv.getUint32(i,true),j=a.length-22;
if(U(j)!==0x06054b50||u(j+20)!==0||u(j+4)+u(j+6)!==0||u(j+8)!=u(j+10)||u(j+8)>1000)throw Error("eocd");let t=U(j+16),total=0,list=[];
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
  if(!/^[a-z0-9_.:-]+\.npy$/i.test(t.name))throw Error('not an array');
  let x=parseNPY(raw);result[t.name.slice(0,-4)]=x;words+=x.arr?.length??0;
 }
 return {tensors:result,words};
}
const CRC=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});
function exactSlopeChecks(h){
 const dv=new DataView(new ArrayBuffer(4)),F=Math.fround,D=1n<<149n;
 function fixed(v){
   dv.setFloat32(0,v);
   let t=dv.getUint32(0),e=t>>>23&255,f=t&0x7fffff;
   need(e<255,'finite');
   return (t>>>31?-1n:1n)*(e?BigInt(f+0x800000)<<BigInt(e-1):BigInt(f))
 }
 let out={heads:0,denominator_power:149,conditional_forms:0,unmodified_peak:0,first_peak:0,combined_peak:0,upper_bound:1000,rounded_first_leaks:0,rounded_second_leaks:0,rounded_slope_leaks:0,max_rounded_intercept_leak:0};
 for(let key of Object.keys(h).filter(k=>k.endsWith('__weights'))){
   let w=h[key].arr,c=h[key.slice(0,-7)+'center'].arr;
   need(c.length===49&&w.length===50&&h[key].k==='<f4','F32 head');
   let W=Array.from(w,fixed),C=Array.from(c,fixed);
   out.heads++;
   for(let sign of [-1,1]){
     let s=BigInt(sign),old=0n,first=0n,both=0n;
     for(let j=0;j<24;j++){
       let x=W[j]+s*W[j+24],z=x+((sign===1&&j===0)?D/8n:0n),b=z+((sign===-1&&j===1)?D/8n:0n);
       old+=x*x;first+=z*z;both+=b*b
     }
     need([old,first,both].every(n=>n<=1000000n*D*D),'slope budget');
     const norm=u=>Math.sqrt(Number(u))/Number(D);
     out.unmodified_peak=Math.max(out.unmodified_peak,norm(old));out.first_peak=Math.max(out.first_peak,norm(first));out.combined_peak=Math.max(out.combined_peak,norm(both));out.conditional_forms++
   }
   let bias=w[49];
   for(let j of [0,1]){
     let sign=j===0?1:-1;
     let next=F(bias+(c[j]+sign*c[j+24])/16);
     let a=fixed(F(w[j]+1/16))-W[j],b=fixed(F(w[j+24]+sign/16))-W[j+24];
     let leak=(fixed(next)-fixed(bias))*D-a*C[j]-b*C[j+24],slope=a-BigInt(sign)*b;
     let violation=leak!==0n||slope!==0n;
     out[j?'rounded_second_leaks':'rounded_first_leaks']+=+violation;
     out.rounded_slope_leaks+=+(slope!==0n);out.max_rounded_intercept_leak=Math.max(out.max_rounded_intercept_leak,Math.abs(Number(leak))/Number(D*D));bias=next
   }
 }
 return out
}
function contextCheck(t,h,prefix,out){
 let W=h[prefix+'__weights'].arr,C=h[prefix+'__center'].arr,R=h[prefix+'__raw_center'].arr;
 need(W.length===50&&C.length===49&&R.length===24,'readout shape');
 let memo={};
 for(let q of [-1,1]){
   let b=W[49]+(q-C[48])*W[48],A=[];
   for(let j=0;j<24;j++){
     b-=C[j]*W[j]+C[24+j]*W[24+j];A.push(W[j]+q*W[j+24])
   }
   memo[q]={A,b}
 }
 let alpha=1/16,deltaW=new Float64Array(50);
 for(let [k,s]of [[0,1],[1,-1]]){
   deltaW[k]+=alpha;deltaW[24+k]+=s*alpha;deltaW[49]+=alpha*(C[k]+s*C[k+24])
 }
 let X=t.features.arr,P=t.predictions.arr,Q=t.queries.arr,Y=t.targets.arr;
 return (condition,arm)=>{
   let power=0,wrong=0,re=0,errors=0;
   for(let j=0;j<512;j++){
     let index=condition*512+j,q=Q[index],z=Y[index],off=(condition*9+arm)*512+j;
     need(q===1||q===-1,'binary query');
     let p=P[(condition*9+arm)*1024+512+j];
     let sum=memo[q].b,flip=memo[-q].b,edited=W[49]+deltaW[49]+(q-C[48])*W[48];
     for(let k=0;k<24;k++){
       let x=X[24*off+k]-R[k];sum+=memo[q].A[k]*x;flip+=memo[-q].A[k]*x;
       edited+=(x-C[k])*(W[k]+deltaW[k])+(q*x-C[24+k])*(W[24+k]+deltaW[24+k])
     }
     let a=(X[24*off]-R[0])/8,b=(X[24*off+1]-R[1])/8;
     let target=q===1?a:b;
     let afterFirst=q===1?Math.fround(p+a):p,afterSecond=q===-1?Math.fround(afterFirst+b):afterFirst;
     need(q===1?Object.is(afterSecond,afterFirst):Object.is(afterFirst,p),'branch');
     out.branches_checked++;
     out.actual_float_change+=+(p!==afterSecond);
     out.residual_rounding=Math.max(out.residual_rounding,Math.abs(afterSecond-p-target));
     out.fold_gap=Math.max(out.fold_gap,Math.abs(sum-p));out.edit_gap=Math.max(out.edit_gap,Math.abs(edited-sum-target));
     out.count++;out.applied_power+=target*target;out.max_edit=Math.max(out.max_edit,Math.abs(target));
     if(q===1){out.plus++;out.blind_sse+=b*b;out.blind_peak=Math.max(out.blind_peak,Math.abs(b));out.blind_moved+=+(b!==0)}
     power+=z*z;wrong+=(flip-z)**2;re+=(sum-z)**2;errors+=(sum-p)**2
   }
   return {flipped_nmse:wrong/power,folded_nmse:re/power,folded_mse:errors/512}
 }
}
function comparePop(map,read,mode=0){
 const receipt=i=>JSON.parse(utf(checked(read(map['R'+i]),map['R'+i])));
 const sources=Object.fromEntries(Object.keys(map).filter(k=>k[0]==='R').map(k=>[k.slice(1),receipt(+k.slice(1))]));
 const controls={count:0,bytes:0,arrays:0,words:0,sha_checked:0,numerical_issues:0};
 const keynames={"2173":"candidates.npz","2174":"fit_predictions.npz","2175":"frozen_tables.npz","2176":"candidate_870211_current_control.npz","2177":"candidate_870211_moving_boundary.npz","2178":"candidate_870217_current_control.npz","2179":"candidate_870217_moving_boundary.npz","2180":"candidate_870223_current_control.npz","2181":"candidate_870223_moving_boundary.npz","2182":"data_870211.npz","2183":"data_870217.npz","2184":"data_870223.npz","2185":"population_870509.npz","2186":"population_870521.npz","2187":"predictions_870509_870211_current_control.npz","2188":"predictions_870509_870211_moving_boundary.npz","2189":"predictions_870509_870217_current_control.npz","2190":"predictions_870509_870217_moving_boundary.npz","2191":"predictions_870509_870223_current_control.npz","2192":"predictions_870509_870223_moving_boundary.npz","2193":"predictions_870521_870211_current_control.npz","2194":"predictions_870521_870211_moving_boundary.npz","2195":"predictions_870521_870217_current_control.npz","2196":"predictions_870521_870217_moving_boundary.npz","2197":"predictions_870521_870223_current_control.npz","2198":"predictions_870521_870223_moving_boundary.npz","2199":"geometry.npz","2356":"candidates.npz","2357":"fit_arrays.npz","2358":"population_860501.npz","2359":"population_860503.npz","2360":"predictions_860501_860201.npz","2361":"predictions_860501_860203.npz","2362":"predictions_860501_860209.npz","2363":"predictions_860501_860213.npz","2364":"predictions_860501_860221.npz","2365":"predictions_860501_860239.npz","2366":"predictions_860503_860201.npz","2367":"predictions_860503_860203.npz","2368":"predictions_860503_860209.npz","2369":"predictions_860503_860213.npz","2370":"predictions_860503_860221.npz","2371":"predictions_860503_860239.npz","2372":"training_data.npz","2373":"candidates.npz","2374":"fit_arrays.npz","2375":"population_860701.npz","2376":"population_860703.npz","2377":"predictions_860701_860201.npz","2378":"predictions_860701_860203.npz","2379":"predictions_860701_860209.npz","2380":"predictions_860701_860213.npz","2381":"predictions_860701_860221.npz","2382":"predictions_860701_860239.npz","2383":"predictions_860703_860201.npz","2384":"predictions_860703_860203.npz","2385":"predictions_860703_860209.npz","2386":"predictions_860703_860213.npz","2387":"predictions_860703_860221.npz","2388":"predictions_860703_860239.npz","2389":"training_data.npz","2390":"validation_data.npz","2716":"population_890701.npz","2717":"population_890703.npz","2718":"predictions_890701_860201.npz","2719":"predictions_890701_860203.npz","2720":"predictions_890701_860209.npz","2721":"predictions_890701_860213.npz","2722":"predictions_890701_860221.npz","2723":"predictions_890701_860239.npz","2724":"predictions_890703_860201.npz","2725":"predictions_890703_860203.npz","2726":"predictions_890703_860209.npz","2727":"predictions_890703_860213.npz","2728":"predictions_890703_860221.npz","2729":"predictions_890703_860239.npz"};
 function tensors(i,study=null){
   let b=map['P'+i],raw=checked(read(b),b),a=unpack(raw);
   controls.count++;controls.bytes+=raw.length;controls.arrays+=Object.keys(a.tensors).length;controls.words+=a.words;
   if(study){
     let digests=study.artifact_sha256||study.artifacts;
     need(digest(raw)===digests[keynames[i]],'original binding '+i);controls.sha_checked++
   }
   else{
     let hashes=i<=2174?sources[6300].sha256:i>=2176&&i<=2181?sources[6305].candidate_sha256:i>=2182&&i<=2184?sources[6305].data_sha256:i>=2356&&i<=2372?sources[9626].sha256:i>=2373&&i<=2390?sources[9634].sha256:null;
     if(hashes&&hashes[keynames[i]]){need(digest(raw)===hashes[keynames[i]],'candidate binding '+i);controls.sha_checked++}
   }
   return a.tensors
 }
 let pre=[2173,2174,2175,2176,2177,2178,2179,2180,2181,2182,2183,2184,2199,2356,2357,2372,2373,2389,2390];
 const h=tensors(2173);
 for(let i of pre.slice(1))tensors(i);
 const edit={fold_gap:0,edit_gap:0,count:0,branches_checked:0,actual_float_change:0,residual_rounding:0,applied_power:0,max_edit:0,plus:0,blind_sse:0,blind_peak:0,blind_moved:0};
 let result={controls,edit,exact:exactSlopeChecks(h)};
 function moving(){
   const original=sources[6306];let count=0,maxerror=0,groups={};
   const names=['id','amplitude','timing','noise','half_step','quarter_step'];
   for(let block=0;block<2;block++){
      let pop=tensors(2185+block,original);
      for(let j=0;j<6;j++){
        let ord=2187+block*6+j,[population,seed]=keynames[ord].match(/\d+/g).map(Number);
        let item=tensors(ord,original),arm=keynames[ord].includes('moving_boundary')?'moving_boundary':'current_control';
        for(let condition of names)for(let variant of ['selected','frozen']){
           let ref=original.rows.find(t=>t.population===population&&t.seed===seed&&t.arm===arm&&t.variant===variant&&t.condition===condition);
           need(!!ref,'reference');
           let actual=item[variant+'_'+condition+'_prediction'].arr;
           let base=condition;
           let target=pop[base+'_y'].arr,sum=0,zero=0;
           need(target.length===actual.length&&target.length===256,'task size');
           for(let i=0;i<target.length;i++){
             let x=target[i],y=actual[i];sum+=(x-y)*(x-y);zero+=x*x
           }
           let error=Math.max(Math.abs(sum/256-ref.mse),Math.abs(zero/256-ref.zero_predictor_mse),Math.abs(sum/zero-ref.nmse));
           need(error<1e-6,'moving error '+error);maxerror=Math.max(maxerror,error);count++;
           let samples=groups[condition]??={},tag=arm+'_'+variant;(samples[tag]??=[]).push(sum/zero)
        }
      }
   }
   for(let scores of Object.values(groups))for(let [k,v]of Object.entries(scores))scores[k]=v.reduce((s,x)=>s+x,0)/v.length;
   need(count===144,'moving task count');return {count,maxerror,groups}
}
 if(mode!==2)result.moving=moving();
 const arms=['hcsn','financial_polynomial','generic_financial','generic_polynomial','affine_financial','affine_polynomial','quadratic_financial','quadratic_polynomial','tanh'];
 function task(i,n,offset){
   let original=sources[i],variants=i===10732?['linear_cap_1000','context_gate']:['base'];
   let rows=original.rows,conditions=['id','amplitude','timing','distractor','half_step','quarter_step','eighth_step'].slice(0,n);
   let cases={},counter=0,maxerr=0,zeroerr=0,flips={};
   let keys={};for(let row of rows)keys[[row.population||row.population_seed,row.seed,row.condition,row.arm,row.variant||'base'].join(',')]=row;
   for(let block=0;block<2;block++){
     let pop=tensors(offset+block,original);
     for(let j=0;j<6;j++){
       let ord=offset+2+6*block+j,[popseed,seed]=keynames[ord].match(/\d+/g).map(Number);
       let data=tensors(ord,original),P=data.predictions.arr,Y=data.targets.arr;
       need(P.length===n*9*variants.length*512&&Y.length===n*512,'row count');
       for(let a=0;a<arms.length;a++){
         let arm=arms[a],fn=i===10732?contextCheck(data,h,seed+'_'+arm,edit):null;
         for(let k=0;k<n;k++){
           let condition=conditions[k],target=Y.subarray(k*512,(k+1)*512),fold=fn?fn(k,a):null;
           if(fold){
             let key=condition+'/'+arm;flips[key]??=[];flips[key].push(fold.flipped_nmse)
           }
           for(let v=0;v<variants.length;v++){
             let variant=variants[v],start=((k*9+a)*variants.length+v)*512;
             let row=keys[[popseed,seed,condition,arm,variant].join(',')];
             need(!!row,'original row');
             let mse=0,zero=0;
             for(let j=0;j<512;j++){let q=target[j],e=P[start+j]-q;mse+=e*e;zero+=q*q}
             mse/=512;zero/=512;
             let gap=Math.abs(mse-row.mse),d0=Math.abs(zero-(row.zero_predictor_mse??row.zero_mse));
             need(Number.isFinite(gap+d0)&&gap<1e-5&&d0<1e-5,'metric mismatch '+i+' '+gap+' '+d0);
             maxerr=Math.max(maxerr,gap);zeroerr=Math.max(zeroerr,d0);counter++;
             let bucket=cases[condition]??={};let props=bucket[variant]??={};(props[arm]??=[]).push(mse/zero);
           }
         }
       }
     }
   }
   need(counter===rows.length,'rows');
   for(let nested of Object.values(cases))for(let vat of Object.values(nested))for(let [key,list]of Object.entries(vat))vat[key]=list.reduce((s,x)=>s+x,0)/list.length;
   for(let [key,list]of Object.entries(flips))flips[key]=list.reduce((s,x)=>s+x,0)/list.length;
   result['R'+i]={cases,counter,maxerr,zeroerr,flips}
 }
 if(mode!==2){task(9627,6,2358);task(9635,7,2375)}
 if(mode!==1)task(10732,7,2716);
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
writeFileSync(target,JSON.stringify(comparePop(map,read))+'\n',{flag:'wx'});
