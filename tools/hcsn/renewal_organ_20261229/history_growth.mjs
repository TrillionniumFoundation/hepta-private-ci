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
function selectedZip(oid,read,pick){
 const raw=checked(read(oid),oid),result={};
 for(let t of central(raw)){
   if(!pick.test(t.name))continue;
   let name=t.name,s=raw.subarray(t.off,t.off+t.length),b;
   if(t.m===8)b=inflate(s,t.size,t.crc);
   else{
     need(t.m===0&&t.size===s.length,'store');b=s.slice();let v=-1;
     for(let x of b)v=v>>>8^CRC[(v^x)&255];
     need((~v)>>>0===t.crc,'CRC')
   }
   need(!Object.hasOwn(result,name),'duplicate');let hash=digest(b);
   result[name]={hash,data:name.endsWith('.npz')?unpack(b).tensors:name.endsWith('.npy')?parseNPY(b):name.endsWith('.json')?JSON.parse(utf(b)):null};
 }
 return result
}
function growthStudy(map,read){
 const A=selectedZip(map.P8902,read,/\/(?:parent-weights\.npy|weights\.npy|timing-equations\.npz|freshness-equations\.npz|negative-control-(?:weights\.npy|equations\.npz)|evaluation-traces\.json|readouts\.json|protocol\.json|result\.json)$/);
 const B=selectedZip(map.P8891,read,/^(?:COLD_READOUTS\.json|RESULT\.json|inputs\/(?:cases|population-before|population-after)\.json)$/);
 const get=n=>A['feature_growth_probe/run_v1/'+n].data,hia=n=>A['feature_growth_probe/hia_readout_v1/'+n+'.json'].data;
 const cases=get('evaluation-traces.json'),outputs=hia('readouts'),protocol=hia('protocol');
 need(protocol.feature_trace_sha256===A['feature_growth_probe/run_v1/evaluation-traces.json'].hash,'trace hash');
 const Q=2**24,nearest=x=>{let t=x*Q,v=Math.floor(t);return t-v===.5?v+(v&1):Math.round(t)};
 const heads={};
 for(let [i,name]of ['base','first','second'].entries()){
    let n=i+26,file=['parent-weights.npy','freshness-model/weights.npy','timing-model/weights.npy'][i],record=A['feature_growth_probe/run_v1/'+file],x=record.data;
    need(record.hash===protocol.actual_weights_file_sha256[name]&&x.dims.join(',')==='11,4,'+n,'weights');
    heads[name]=Array.from({length:44},(_,j)=>Array.from(x.arr.slice(j*n,(j+1)*n),nearest));
    if(i){
      let p=get((i===1?'freshness':'timing')+'-equations.npz').weights;
      for(let j=0;j<44;j++)for(let k=0;k<n;k++)need(x.arr[j*n+k]===p.arr[44*k+j],'transpose');
    }
 }
 const dot=(x,w)=>{need(x.length===w.length,'width');let a=0n;
    for(let i=0;i<x.length;i++)a+=BigInt(x[i])*BigInt(w[i]);
    need(a>=-(1n<<63n)&&a<1n<<63n,'int64');return Number(a/16777216n)
 };
 const same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
 for(let j=0;j<44;j++){
   need(same(heads.base[j],heads.first[j].slice(0,26))&&same(heads.first[j],heads.second[j].slice(0,27)),'inherited');
   if(j!==18&&j!==34)need(!heads.second[j][26],'unrelated f');
   if(j!==17&&j!==33)need(!heads.second[j][27],'unrelated t');
 }
 for(let j=0;j<4;j++)need(same(heads.second[j+16],heads.second[j+32]),'roles');
 const old=heads.second.slice(16,20),extra=[0,1].map(k=>old.map(w=>w[26+k]));
 const active=Array.from({length:25},(_,k)=>k+1).filter(k=>old.some(w=>w[k]));
 need(active.join(',')==='1,2,3,4,5,10,16','features');
 // The only coordinate entering with two nonzero signs has opposite signs.
 for(let j=0;j<4;j++)for(let k=0;k<j;k++)for(let i of active)need(old[j][i]*old[k][i]<=0,'common extremum');
 const box=Array.from({length:1<<active.length},(_,i)=>[Q,...Array(25).fill(0)].map((x,k)=>active.includes(k)?Q*((i>>active.indexOf(k))&1):x));
 const base=box.map(x=>old.map(w=>dot(x,w.slice(0,26))));
 const bound=(i,j)=>Math.max(...base.map(s=>s[i]-s[j]));
 const F=Math.floor(59*Q/100)+1,T=Math.floor(49*Q/100)+1;
 const d=bound(1,2)+F,b=bound(2,1)+d+T,c=Math.ceil(b/2);
 const f=[d-bound(0,2)-F,0,d,d-bound(3,2)-F],t=[0,c,c-b,0];
 const patch=[f,t],maxabs=m=>Math.max(...m.flat().map(Math.abs));
 need(c===maxabs(patch)&&2*(c-1)<b,'minimax');
 const mat=old.map((w,j)=>[...w.slice(0,26),f[j],t[j]]);
 const margin=(matrix)=>{
   const mins=[Infinity,Infinity,Infinity];
   for(let x of box)for(let [i,s]of [[0,[Q,0]],[1,[0,Q]],[2,[Q,Q]]]){
      let q=i?1:2,a=matrix.map(w=>dot([...x,...s],w));
      mins[i]=Math.min(mins[i],a[q]-Math.max(...a.filter((_,j)=>j!==q)));
   }
   return mins
 };
 const min=margin(mat);need(min[0]>=F&&Math.min(...min.slice(1))>=T,'target');
 const all=[];
 for(let v of cases.old_domain)for(let j=0;j<2;j++)for(let name of ['base','stage1','stage2'])all.push(v[name][j]);
 for(let v of cases.freshness)all.push(v.first,v.retained);
 for(let v of cases.timing)all.push(v.current);
 need(all.length===outputs.length&&outputs.length===330,'size');
 const oldMargins=margin(old);
 function preserve(F0,T0,T1){
    let y=bound(1,2)+F0;
    let g=Math.max(bound(2,1)+T0,bound(2,1)+y+T1),h=Math.ceil(g/2);
    let a=[y-bound(0,2)-F0,0,y,y-bound(3,2)-F0];
    let v=[Math.min(0,h-bound(0,1)-Math.max(T0,T1+a[0])),h,h-g,Math.min(0,h-bound(3,1)-Math.max(T0,T1+a[3]))];
    let w=old.map((p,j)=>[...p.slice(0,26),a[j],v[j]]),m=margin(w);
    need(m[0]>=F0&&m[1]>=T0&&m[2]>=T1&&maxabs([a,v])===h&&2*(h-1)<g,'inherited minimax');
    return {peak:h,weights:[a,v],margins:m}
 }
 const taskFloor=preserve(oldMargins[0],oldMargins[2],oldMargins[2]),perCaseFloor=preserve(...oldMargins);
 let unchanged=0,newCases=0,full=0,altered=0,oldSums=0;
 for(let [i,trace]of all.entries()){
    const out=outputs[i],x=trace.features.map(nearest),h=heads[out.model];
    need(x[0]===Q&&x.length===out.columns&&x.slice(1).every(e=>e>=0&&e<=Q),'input domain');
    let a=h.map(w=>dot(x,w));need(same(a,out.integer_readouts),'origin '+i);full+=44;
    let xx=[...x,...Array(28-x.length).fill(0)],edited=mat.map(w=>dot(xx,w));
    let allPatched=heads.second.map((w,j)=>dot(xx,(j>=16&&j<20)||(j>=32&&j<36)?mat[j%4]:w)); 
    if(i<162)need(same(a,allPatched),'legacy scores');
    for(let j=0;j<44;j++)if(!(j>=16&&j<20||j>=32&&j<36))need(a[j]===allPatched[j],'other role');
    if(i>=162)need(xx[26]===(i<258?Q:xx[26])&&(xx[26]===0||xx[26]===Q)&&xx[27]===(i>=258?Q:0),'gate');
    if(i<162){need(same(edited,a.slice(16,20))&&same(edited,a.slice(32,36)),'old');unchanged++;oldSums+=44}
    else{
       let k=i<258?2:1,expected=i<258?'OBSERVE':'WAIT';
       need(out.expected_action===expected&&trace.action===expected&&edited[k]>Math.max(...edited.filter((_,j)=>j!==k)),'winner');
       newCases++;altered+=+(!same(edited,a.slice(16,20)))
    }
 }
 const readouts=B['COLD_READOUTS.json'].data,report=B['RESULT.json'].data;let scalars=0;
 for(let p of B['inputs/cases.json'].data.profiles){
    const q=B['inputs/population-'+p.name+'.json'];
    need(q.hash===p.population_sha256&&q.data.input_width===26,'profile hash');
    const head=q.data.heads[0],ww=head.weights_q24;
    for(let row of p.cases){
       let y=head.bias_q24.map((e,j)=>e+dot(row.features_q24,ww.slice(j*26,26*j+26)));
       let raw=readouts.find(z=>z.profile===p.name&&z.case===row.case&&z.event_index===row.event_index);
       need(same(y,row.expected_scores_q24)&&same(y,raw.actual_scores_q24)&&same(raw.features_q24,row.features_q24),'cold');
       scalars+=y.length
    }
 }
 need(scalars===648&&report.integer_scalar_comparisons===scalars&&!report.stateful_hcsn_runtime_encoder_installed,'qualification');
 const bad=get('negative-control-weights.npy'),neg=get('negative-control-equations.npz'),anchors=neg.anchors.arr,unseen=Array.from(neg.unseen_feature.arr,nearest);
 const zero=Array.from({length:4},(_,k)=>Array.from(bad.arr.slice((k+16)*27,(k+17)*27),nearest));
 const exact=old.map(w=>[...w.slice(0,26),0]);
 for(let i=0;i<54;i++){
   let x=Array.from(anchors.slice(i*27,27*i+27),nearest);
   need(same(zero.map(w=>dot(x,w)),exact.map(w=>dot(x,w))),'anchor')
 }
 let before=exact.map(w=>dot(unseen,w)),after=zero.map(w=>dot(unseen,w)),winner=x=>x.indexOf(Math.max(...x));
 need(winner(before)===0&&winner(after)===2,'witness');
 return {cold_scalars:scalars,native_record_checks:full,old_rows:unchanged,old_scalars_after_patch:oldSums,new_rows:newCases,new_rows_changed_scores:altered,
    negative:{anchors:54,before,after},unit:Q,old_active:active,base_decision:old.map(w=>w.slice(0,26)),margin_requirements:[F,T],old_margin:margin(old),new_margin:min,taskFloor,perCaseFloor,
    diff_required:[d,b],max_abs_before:maxabs(extra),max_abs_after:c,former:extra,patch}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(growthStudy(map,read))+'\n',{flag:'wx'});
