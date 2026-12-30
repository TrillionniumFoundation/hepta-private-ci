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
function checkRawCaps(data){
 const dv=new DataView(new ArrayBuffer(4)),F=Math.fround;
 function fi(v){
   need(F(v)===v&&Number.isFinite(v),'float32');
   dv.setFloat32(0,v);let u=dv.getUint32(0),e=(u>>>23)&255,m=u&0x7fffff;
   return (u>>>31?-1n:1n)*(e===0?BigInt(m):BigInt(m+0x800000)<<BigInt(e-1))
 }
 function fraction(w,s){
   let n=0n,d=1n;for(let j=0;j<24;j++){let a=fi(w[j]),b=fi(s[j]);need(b>0n,'scale');n=n*b*b+a*a*d;d*=b*b}return [n,d]
 }
 const valid=(w,s,K)=>{let [n,d]=fraction(w,s);return n<=BigInt(K*K)*d};
 let grid=data[2200],rows=Object.keys(grid).filter(k=>k.endsWith('__grid_weights')).map(k=>k.split('__')[0]);
 let report={heads:rows.length,stored:0,verified_bounded:0,unbounded:0,above_1000:0,initial_violations:0,rejected_unchanged:0,written:0,projection_steps:{},max_abs_step:0,min_abs_step:Infinity,raw_max_before:0,raw_max_after:0};
 for(let prefix of rows){
   let prev=grid[prefix+'__grid_weights'].arr;
   for(let [j,rank]of [2202,2203,2201,2204,2205].entries()){
      let a=data[rank],w=a[prefix+'__weights'].arr,s=a[prefix+'__scale'].arr,c=a[prefix+'__center'].arr;
      need(w.length===25&&s.length===24&&c.length===24,'shape');
      need(w.every((x,k)=>x===prev[j*25+k])&&s.every((x,k)=>x===grid[prefix+'__scale'].arr[k])&&c.every((x,k)=>x===grid[prefix+'__center'].arr[k]),'grid replay');
      report.stored++;let bound=[10,100,1000,10000,0][j];
      if(bound){need(valid(w,s,bound),'cap');report.verified_bounded++}
      else {report.unbounded++;report.above_1000+=+(!valid(w,s,1000))}
      if(rank!==2201)continue;
      const slope=u=>Array.from(s,(x,k)=>u[k]/x),mag=u=>Math.hypot(...slope(u));
      report.raw_max_before=Math.max(report.raw_max_before,mag(w));
      let slopes=slope(w).map(Math.abs),k=slopes.indexOf(Math.max(...slopes)),sign=w[k]===0?1:Math.sign(w[k]);
      let done=false;
      for(let shift=0;shift<=32;shift++){
        let u=w.slice();u[k]=F(w[k]+sign*s[k]*2**(-3-shift));
        if(u[k]===w[k])break;
        let ok=valid(u,s,1000);
        if(shift===0&&!ok)report.initial_violations++;
        if(!ok)continue;
        let step=Math.abs(u[k]-w[k])/s[k];
        report.written++;report.projection_steps[shift]=(report.projection_steps[shift]||0)+1;
        report.max_abs_step=Math.max(report.max_abs_step,step);report.min_abs_step=Math.min(report.min_abs_step,step);
        report.raw_max_after=Math.max(report.raw_max_after,mag(u));done=true;break
      }
      if(!done){report.rejected_unchanged++;report.raw_max_after=Math.max(report.raw_max_after,mag(w))}
   }
 }
 if(!report.written)report.min_abs_step=null;
 need(report.heads===54&&report.written+report.rejected_unchanged===54,'heads');
 return report
}
function clockStudy(d,hashes,up){
 let labels={"2118":"candidate_880211_linear_clock.npz","2119":"candidate_880211_renewal_clock.npz","2120":"candidate_880211_tanh_rnn.npz","2121":"candidate_880217_linear_clock.npz","2122":"candidate_880217_renewal_clock.npz","2123":"candidate_880217_tanh_rnn.npz","2124":"candidate_880223_linear_clock.npz","2125":"candidate_880223_renewal_clock.npz","2126":"candidate_880223_tanh_rnn.npz","2127":"evaluation_883501_880211_linear_clock_frozen.npz","2128":"evaluation_883501_880211_renewal_clock_frozen.npz","2129":"evaluation_883501_880211_renewal_clock_joint.npz","2130":"evaluation_883501_880211_tanh_rnn_frozen.npz","2131":"evaluation_883501_880211_tanh_rnn_joint.npz","2132":"evaluation_883501_880217_linear_clock_frozen.npz","2133":"evaluation_883501_880217_linear_clock_joint.npz","2134":"evaluation_883501_880217_renewal_clock_frozen.npz","2135":"evaluation_883501_880217_renewal_clock_joint.npz","2136":"evaluation_883501_880217_tanh_rnn_frozen.npz","2137":"evaluation_883501_880217_tanh_rnn_joint.npz","2138":"evaluation_883501_880223_linear_clock_frozen.npz","2139":"evaluation_883501_880223_linear_clock_joint.npz","2140":"evaluation_883501_880223_renewal_clock_frozen.npz","2141":"evaluation_883501_880223_renewal_clock_joint.npz","2142":"evaluation_883501_880223_tanh_rnn_frozen.npz","2143":"evaluation_883501_880223_tanh_rnn_joint.npz","2144":"evaluation_883503_880211_linear_clock_frozen.npz","2145":"evaluation_883503_880211_renewal_clock_frozen.npz","2146":"evaluation_883503_880211_renewal_clock_joint.npz","2147":"evaluation_883503_880211_tanh_rnn_frozen.npz","2148":"evaluation_883503_880211_tanh_rnn_joint.npz","2149":"evaluation_883503_880217_linear_clock_frozen.npz","2150":"evaluation_883503_880217_linear_clock_joint.npz","2151":"evaluation_883503_880217_renewal_clock_frozen.npz","2152":"evaluation_883503_880217_renewal_clock_joint.npz","2153":"evaluation_883503_880217_tanh_rnn_frozen.npz","2154":"evaluation_883503_880217_tanh_rnn_joint.npz","2155":"evaluation_883503_880223_linear_clock_frozen.npz","2156":"evaluation_883503_880223_linear_clock_joint.npz","2157":"evaluation_883503_880223_renewal_clock_frozen.npz","2158":"evaluation_883503_880223_renewal_clock_joint.npz","2159":"evaluation_883503_880223_tanh_rnn_frozen.npz","2160":"evaluation_883503_880223_tanh_rnn_joint.npz","2161":"evaluation_population_883501.npz","2162":"evaluation_population_883503.npz","2163":"evaluation_views_883501.npz","2164":"evaluation_views_883503.npz"};
 let hashed=Object.fromEntries(Object.entries(labels).map(([id,text])=>[hashes[id],+id]));
 let linked={};
 for(let [name,sha]of Object.entries(up.files_sha256)){
    need(sha in hashed,'missing clock file');linked[name]=hashed[sha]
 }
 let choices={},norm=(x,y,k)=>{
    let best=Infinity,index=-1;
    for(let j=0;j<k;j++){
      let loss=0;for(let i=0;i<y.length;i++)loss+=(x[j*y.length+i]-y[i])**2;
      if(loss<best){best=loss;index=j}
    }
    return index
 };
 let ops=0,selected={};
 for(let i=2118;i<2127;i++){
   let candidate=d[i],seed=[880211,880217,880223][Math.floor((i-2118)/3)],targets=d[2170+Math.floor((i-2118)/3)].target.arr;
   let arm=['linear_clock','renewal_clock','tanh_rnn'][(i-2118)%3];
   need(labels[i]==='candidate_'+seed+'_'+arm+'.npz','candidate order');
   let k=norm(candidate.checkpoint_validation_predictions.arr,targets,9),f=norm(candidate.frozen_validation_predictions.arr,targets,3);
   selected[seed+'_'+arm]={joint:k,frozen:f,rank:i,step:candidate.checkpoint_steps.arr[k]};
   ops+=candidate.optimizer_step.arr[0];
 }
 let max_loss_gap=0,head_max=0,head_max_scaled=0,failed=0,count=0,cells={};
 for(let item of up.rows){
   const {population,seed,arm,predictor,condition}=item;
   let file='evaluation_'+[population,seed,arm,predictor].join('_')+'.npz';
   let out=d[linked[file]],y=out[condition+'__target'].arr,x=out[condition+'__features'].arr,p=out[condition+'__prediction'].arr;
   let original=d[linked['evaluation_views_'+population+'.npz']][condition+'__target'].arr;
   need(y.length===256&&y.every((v,j)=>v===original[j]),'target');
   let loss=0,energy=0;
   let info=selected[seed+'_'+arm],candidate=d[info.rank],W=candidate[predictor==='joint'?'checkpoint_parameters':'frozen_parameters'].arr,C=candidate.center.arr,S=candidate.scale.arr,offset=121*info[predictor]+112,max=0;
   for(let j=0;j<y.length;j++){
      loss+=(p[j]-y[j])**2;energy+=y[j]**2;
      let q=W[offset+8],abs=Math.abs(q);
      for(let i=0;i<8;i++){let term=W[offset+i]*(x[j*8+i]-C[i])/S[i];q+=term;abs+=Math.abs(term)}
      max=Math.max(max,Math.abs(q-p[j])/(1+abs));head_max=Math.max(head_max,Math.abs(q-p[j]))
   }
   let gap=Math.max(Math.abs(loss/256-item.mse),Math.abs(energy/256-item.zero_mse),Math.abs(loss/energy-item.nmse));
   need(Number.isFinite(gap+max),'metric');
   max_loss_gap=Math.max(max_loss_gap,gap);head_max_scaled=Math.max(head_max_scaled,max);failed+=+(max>1e-5);count++;
   let g=cells[condition]??={};(g[arm+'_'+predictor]??=[]).push(loss/energy)
 }
 for(let z of Object.values(cells))for(let [k,v]of Object.entries(z))z[k]=v.reduce((s,x)=>s+x,0)/v.length;
 return {bindings:Object.keys(linked).length,unique:new Set(Object.values(linked)).size,ops,selected,count,max_loss_gap,head_max,head_max_scaled,failed,cells}
}function nextStudy(map,read){
 let r={},d={},hashes={},sizes={},stats={new_payloads:0,old_payloads:0,records:0,new_bytes:0,new_arrays:0,new_scalar_entries:0};
 for(let [key,b]of Object.entries(map)){
   let x=checked(read(b),b),i=+key.slice(1);
   if(key[0]==='R'){r[i]=JSON.parse(utf(x));stats.records++;continue}
   let {tensors,words}=unpack(x);
   if(i<2118||i>2160){stats.new_payloads++;stats.new_bytes+=x.length;stats.new_arrays+=Object.keys(tensors).length;stats.new_scalar_entries+=words}
   else stats.old_payloads++;
   d[i]=tensors;hashes[i]=digest(x);sizes[i]=x.length;
 }
 let out={stats,clock:clockStudy(d,hashes,r[6282]),caps:checkRawCaps(d)};
 function simplex(values){
   let out=new Float64Array(values.length);
   for(let j=0;j<values.length;j+=10){
     let x=Array.from(values.subarray(j,j+10)),d=x.slice().sort((a,b)=>b-a),s=0,tau=d[0]-1;
     for(let k=1;k<=10;k++){s+=d[k-1];if(d[k-1]>(s-1)/k)tau=(s-1)/k}
     for(let k=0;k<10;k++)out[j+k]=Math.max(x[k]-tau,0)
   }
   return out
 }
 let score=(v,y)=>{
   let loss=0,projected=0,ok=0,err=0,negative=0,zero_target=0,changes=0,bd=0,u=simplex(v);
   for(let i=0;i<y.length;i++){
     let start=10*i,w=start,l=start,sum=0;
     for(let j=0;j<10;j++){
       let idx=start+j,z=v[idx],p=u[idx],target=+(j===y[i]);sum+=z;negative+=+(z<0);if(z>v[w])w=idx;if(p>u[l])l=idx;
       loss+=(z-target)**2;projected+=(p-target)**2;bd+=(z-p)**2
     }
     err=Math.max(err,Math.abs(sum-1));ok+=+(w===start+y[i]);zero_target+=+(u[start+y[i]]===0);changes+=+(w!==l)
   }
   need(err<1e-9&&changes===0&&loss+1e-8>=projected+bd,'projection');
   return {squared:loss/y.length,brier:projected/y.length,accuracy:ok/y.length,max_sum_gap:err,negative,zero_target,changes}
 };
 let dev=out.development={};
 for(let [j,seed]of [271,577,911].entries()){
   let i=389+j,t=d[i],y=t.labels.arr;
   let declared=r[12186].files['development_predictions/seed_'+seed+'.npz'];
   need(sizes[i]===declared.bytes&&hashes[i]===declared.sha256,'development manifest');
   need(y.every((v,k)=>v===d[389].labels.arr[k])&&t.indices.arr.every((v,k)=>v===d[389].indices.arr[k]),'sample order');
   let a=t['frozen_'+seed].arr,b=t['direct_'+seed].arr,c=t['vp_adam_'+seed].arr;
   let B=simplex(b),C=simplex(c),equal=Float64Array.from(a,(_,j)=>(B[j]+C[j])/2);
   dev[seed]={n:y.length,frozen:score(a,y),direct:score(b,y),adam:score(c,y),equal:score(equal,y)};
 }
 let fixture=d[2763],net=r[12192],length=a=>a.reduce((s,k)=>s+fixture[k].arr.length,0);
 let hidden=length(['input','bias','raw_gains','links','initial_boundary']),head=length(['readout','offset']);
 need(hidden===net.hidden_parameter_count&&head===net.direct_readout_parameter_count&&length(['zoh_amplitudes'])===net.zoh_amplitude_count,'fixture');
 let ttl=r[566],T=d[2765].trace.arr,run=ttl.runs.periodic_rebase;
 need(T.length===11011&&run.steps===ttl.ticks&&run.steps===1e6,'trace extent');
 let n=0;
 for(let i=0;i<T.length;i+=11){need(T[i]===run.dt*ttl.record_stride*n,'trace cadence');n++}
 for(let [j,w]of [[2,run.final_boundary],[7,run.escaped_mass],[8,run.event_count],[9,run.released_mass]])need(w===T[T.length-11+j],'trace summary');
 out.fixture={hidden,head,trace_samples:n,original_ticks:ttl.ticks,last_time:T[T.length-11],active_final:d[2765].active_final.arr.length};
 let control=out.difference_tables={};for(let i of [2117,2165]){
   let tab=control[i]={};for(let arm of ['renewal_clock','linear_clock','tanh_rnn']){
     let a=d[i][arm+'__analytic'].arr,b=d[i][arm+'__finite_difference'].arr;
     tab[arm]={n:a.length,max_abs:Math.max(...Array.from(a,(x,j)=>Math.abs(x-b[j])))}
   }
 }
 return out
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(nextStudy(map,read))+'\n',{flag:'wx'});
