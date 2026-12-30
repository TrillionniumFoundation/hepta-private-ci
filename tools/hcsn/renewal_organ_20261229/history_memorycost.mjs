import {checked,digest,need} from './history_probe.mjs';
import {readFileSync,lstatSync,writeFileSync} from 'node:fs';
import {join}from 'node:path';
const central=a=>{let dv=new DataView(a.buffer,a.byteOffset,a.byteLength),u=i=>dv.getUint16(i,true),U=i=>dv.getUint32(i,true),j=a.length-22;
if(U(j)!==0x06054b50||u(j+20)!==0||u(j+4)+u(j+6)!==0||u(j+8)!=u(j+10)||u(j+8)>500)throw Error("eocd");let t=U(j+16),total=0,list=[];
let end=t+U(j+12);if(end!==j&&!(end==j-76&&U(end)===0x06064b50&&U(j-20)===0x07064b50))throw Error('extent');
for(let k=0;k<u(j+8);k++){
 if(U(t)!==0x02014b50||u(t+8)&1)throw Error('central');
 let q=U(t+42),m=u(t+10),crc=U(t+16),size=U(t+24),length=U(t+20),n=u(t+28),p=t+46,off=q+30+u(q+26)+u(q+28),name=String.fromCharCode(...a.subarray(p,p+n));
 if(U(q)!==0x04034b50||u(q+8)!==m||u(q+6)&1||off+length>U(j+16)||String.fromCharCode(...a.subarray(q+30,q+30+u(q+26)))!==name||[0,8].indexOf(m)<0||name.includes('..')||name.startsWith('/'))throw Error('local');
 total+=size;if(total>26000000)throw Error('aggregate');
 list.push({name,m,crc,size,length,off});t=p+n+u(t+30)+u(t+32);
}
if(t!==end||new Set(list.map(x=>x.name)).size!==list.length)throw Error('invalid');
return list},inflate=(raw,len,checksum)=>{let n=raw.length,pos=0;if(len<0||len>40000000)throw Error('length');let out=new Uint8Array(len),j=0,bit=pos*8;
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
  if(!/^[a-z0-9_./-]+\.npy$/i.test(t.name))throw Error('not an array');
  let x=parseNPY(raw);result[t.name.slice(0,-4)]=x;words+=x.arr?.length??0;
 }
 return {tensors:result,words};
}
const CRC=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});
function digestLarge(data){
 const H=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
 const K=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
 0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
 0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
 0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
 0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
 0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
 0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
 0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
 if(data.length>48000000)throw Error('digest limit');
 const wire=new Uint8Array((data.length+72)&~63),dv=new DataView(wire.buffer),r=(x,b)=>(x>>>b)|(x<<(32-b)),W=new Uint32Array(64);
 wire.set(data);wire[data.length]=128;dv.setUint32(wire.length-4,data.length*8);
 for(let pos=0;pos<wire.length;pos+=64){
   for(let i=0;i<16;i++)W[i]=dv.getUint32(pos+4*i);
   for(let i=16;i<64;i++){let x=W[i-15],y=W[i-2];W[i]=(r(x,7)^r(x,18)^(x>>>3))+W[i-16]+(r(y,17)^r(y,19)^(y>>>10))+W[i-7]}
   let [a,b,c,d,e,f,g,h]=H;
   for(let i=0;i<64;i++){
     const t1=(h+(r(e,6)^r(e,11)^r(e,25))+((e&f)^(~e&g))+K[i]+W[i])|0;
     const t2=((r(a,2)^r(a,13)^r(a,22))+((a&b)^(b&c)^(a&c)))|0;
     h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0;
   }
   H[0]+=a;H[1]+=b;H[2]+=c;H[3]+=d;H[4]+=e;H[5]+=f;H[6]+=g;H[7]+=h;
 }
 return Array.from(H,v=>v.toString(16).padStart(8,'0')).join('');
}

const avg=a=>a.reduce((s,z)=>s+z,0)/a.length;
function gzip(raw){
 need(raw.length>18&&raw[0]===31&&raw[1]===139&&raw[2]===8,'gzip');
 let flag=raw[3],m=10;
 if(flag&4)m+=2+raw[m]+256*raw[m+1];
 if(flag&8)while(m<raw.length&&raw[m++]);
 if(flag&16)while(m<raw.length&&raw[m++]);
 if(flag&2)m+=2;
 need(!(flag&224)&&m<raw.length-8,'header');
 const dv=new DataView(raw.buffer),n=raw.length;
 return inflate(raw.subarray(m,n-8),dv.getUint32(n-4,true),dv.getUint32(n-8,true))
}
function tar(bytes){
 let i=0,files=Object.create(null);
 while(i+512<=bytes.length&&bytes[i]){
    const get=(k,n)=>String.fromCharCode(...bytes.subarray(i+k,i+k+n)).split('\0')[0];
    let key=get(0,100),kind=get(156,1),sum=0;
    const number=s=>{let t=s.trim();need(/^[0-7]+$/.test(t),'integer');return parseInt(t,8)};
    const length=number(get(124,12));for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
    need(number(get(148,8))===sum&&length<=3000000&&i+512+length<=bytes.length,'header');
    need(kind==='x'||kind==='0'||kind==='','tar member type');
    if(kind!=='x'){
       need(!Object.hasOwn(files,key)&&/^[A-Za-z0-9_./-]+\.(?:json|npz)$/.test(key)&&!key.startsWith('/')&&!key.includes('..'),'name');
       let b=bytes.slice(i+512,i+512+length);
       files[key]={hash:digest(b),size:length,data:key.endsWith('.json')?JSON.parse(utf(b)):unpack(b).tensors}
    }
    i+=512*(1+Math.ceil(length/512))
 }
 need(bytes.subarray(i).every(a=>!a),'trailing');return files
}
function readRecords(map,read){
 const r={},h={};
 for(let [k,oid]of Object.entries(map))if(k[0]==='R'){
    const x=checked(read(oid),oid);r[k.slice(1)]=JSON.parse(utf(x));h[k.slice(1)]=digest(x)
 }
 return {r,h}
}
function archive(map,read,m,start,n,size,nFiles){
 const raw=new Uint8Array(size);
 need((m.length||m.bytes)===size&&m.parts.length===n,'archive header');
 let pos=0;
 for(let [i,u]of m.parts.entries()){
    let oid=map['P'+(start+i)],b=checked(read(oid),oid);
    need((u.bytes||u.size)===b.length&&digest(b)===u.sha256,'archive part');
    raw.set(b,pos);pos+=b.length
 }
 need(pos===size&&digestLarge(raw)===m.sha256,'archive checksum');
 let z=gzip(raw),all=tar(z);need(Object.keys(all).length===nFiles,'entries');
 if(m.files){
   need(Object.keys(m.files).length===nFiles,'member count');
   for(let [key,v]of Object.entries(m.files))need(all[key].hash===v,'member')
 }
 return {all,plain:z.length}
}
function zipReplay(a,pick){
 let out=Object.create(null),count=0,total=0;
 let slots=central(a).sort((u,v)=>u.off-v.off),last=0;
 for(let t of slots){
   need(t.off>=last&&t.size<24000000,'extent');last=t.off+t.length;
   const key=t.name;
   count++;
   if(!pick(key))continue;
   let bytes;
   if(t.m===8)bytes=inflate(a.subarray(t.off,t.off+t.length),t.size,t.crc);
   else {
     bytes=a.slice(t.off,t.off+t.length);
     let crc=-1;
     for(let x of bytes)crc=(crc>>>8)^CRC[(crc^x)&255];
     need(((~crc)>>>0)===t.crc&&bytes.length===t.size,'crc')
   }
   total+=bytes.length;
   if(pick(key))out[key]={bytes,sha:digest(bytes)}
 }
 return {out,count,total}
}

function selected(b,pattern){
 const take=zipReplay(b,k=>pattern.test(k));const all=Object.create(null);
 for(let [k,v] of Object.entries(take.out)){
    all[k]={value:JSON.parse(utf(v.bytes)),sha:v.sha,size:v.bytes.length}
 }
 return all
}
const choose=/^(?:primary\/policies\/)?(?:confirm|fit)\/[a-z0-9_-]+-\d+\.json$/;
function fragments(bytes,which){
 let i=0,list=[],out={};
 while(i+512<=bytes.length&&bytes[i]) {
   const get=(k,n)=>String.fromCharCode(...bytes.subarray(i+k,i+k+n)).split('\0')[0];
   let key=get(0,100),kind=get(156,1),sum=0;
   const integer=s=>{let t=s.trim();need(/^[0-7]+$/.test(t),'octal');return parseInt(t,8)};
   const length=integer(get(124,12));
   for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
   need(integer(get(148,8))===sum&&length<=3000000&&i+512+length<=bytes.length,'header');
   need(kind==='x'||kind==='0'||kind==='','tar type');
   if(kind!=='x'&&which.test(key)){
      need(!Object.hasOwn(out,key)&&!key.startsWith('/')&&!key.includes('..'),'name');
      const raw=bytes.subarray(i+512,i+512+length);
      out[key]={hash:digest(raw),length};
      if(key.endsWith('.npz'))out[key].tensors=unpack(raw).tensors;
      if(key.endsWith('.json'))out[key].data=JSON.parse(utf(raw));
   }
   i+=512*(1+Math.ceil(length/512));
 }
 need(bytes.subarray(i).every(a=>!a),'trailing tar');
 return out
}
function legacy(map,read,records){
 const raw=k=>checked(read(map[k]),map[k]);
 const src=JSON.parse(utf(gzip(raw('P8841')))).files;
 const denseFile=p=>src[p].content;
 const packed=JSON.parse(utf(gzip(raw('P8858')))).files;
 const compact={};
 for(let row of packed){
    const data=Uint8Array.from(encodeURIComponent(row.text).replace(/%([0-9A-F]{2})/g,(_,h)=>String.fromCharCode(parseInt(h,16))),c=>c.charCodeAt(0));
    need(data.length===row.bytes&&digest(data)===row.sha256,'structured subfile');
    compact[row.path]=JSON.parse(row.text)
 }
 let direct=[];
 for(let p of ['0p1B','0p5B','1B']){
    let root='campaign_v1/models/'+p+'/manifest.json',a=denseFile(root),b=denseFile('campaign_v1/patches/'+p+'/manifest.json'),v=denseFile('evaluation_v2/'+p+'.json'),z=compact['models/'+p+'/manifest.json'];
    need(a.identity===v.model_identity&&a.identity===b.base_identity&&z.parent_identity===a.identity,'legacy model');
    need(src[root].sha256===b.parent_manifest_sha256&&src[root].sha256===z.parent_manifest_sha256,'manifest');
    need(a.total_parameters===v.actual_loaded_parameters&&v.actual_loaded_parameters===z.parent_stored_parameters,'parameters');
    need(!a.optimization_steps&&!a.training_examples&&!a.learned_parameters&&b.body_mutations===0,'gradient');
    need(b.changed_head_elements===v.patch.actual_changed_head_scalars&&v.patch.parent_weight_restored_exactly&&v.patch.rollback_output_error===0,'legacy patch');
    direct.push({entries:v.actual_loaded_parameters,patch:b.changed_head_elements,coefficients:a.installed_affine_rules,
       cases:v.cases,summary_passed:v.passed,rule:v.rule_max_abs_error,no_hcsn:v.ablation_without_hcsn_rule_error,
       fixed_affine:v.direct_affine_error,structured_scalar_count:z.stored_float32_scalars,
       semantic_axes:a.semantic_dimension,nonlinear_required:a.design.rule_outputs_depend_on_nonlinear_branch_in_exact_arithmetic})
 }
 let c=compact['evaluation/0p1B.json'];
 need(!c.all_checks_passed&&c.parent_identity===directID()&&c.hidden_max_abs_difference>c.protocol.hidden_equivalence_atol,'retained fail');
 function directID(){return denseFile('campaign_v1/models/0p1B/manifest.json').identity}
 let structure={tolerance:c.protocol.hidden_equivalence_atol,hidden_max:c.hidden_max_abs_difference,alternate_max:c.alternate_hidden_max_abs_difference,
     failed:Object.keys(c.checks).filter(k=>!c.checks[k])};
 const guard=[['P8788',11361],['P8789',11367]].map(([k,id])=>{
    let inside=Object.values(fragments(gzip(raw(k)),/development_summary\.json$/));need(inside.length===1&&inside[0].hash===records.h[id],'summary');
    let v=inside[0].data;return {cases:v.input_count,development:v.development_only,passed:v.passed}
 });
 const embedded=gzip(raw('P8854'));
 need(digest(embedded)===records.h[12753],'qualification receipt');
 const a=records.r[12753],chain=a.episodes.flatMap(t=>t.trajectory);
 for(let t of a.episodes)for(let [i,v]of t.trajectory.entries())need(v.input_q24===(i?t.trajectory[i-1].native_q24:t.initial_q24),'chain');
 need(chain.length===a.native_feedback_steps&&a.one_step_results.length===a.one_step_cases,'scope');
 let diff=chain.concat(a.one_step_results).filter(q=>q.native_q24!==q.oracle_q24).length;
 need(diff===a.integer_mismatches,'integer results');
 let history={steps:chain.length,isolated:a.one_step_cases,mismatch:diff,production:a.production_adoption};
 const files=selected(raw('P8884'),/^(?:INDEX|local_qualification|measurements|native_verification|qualification_summary)\.json$/);
 const index=files['INDEX.json'].value.files;
 for(let [k,x]of Object.entries(files))if(k!=='INDEX.json')need(index[k].sha256===x.sha&&index[k].bytes===x.size,'native receipt');
 const vm=files['measurements.json'].value,summary=files['qualification_summary.json'].value;
 let l=vm.native_runs.baseline.normal.report,h=vm.native_runs.candidate.normal.report;
 need(l.artifact_sha256===h.artifact_sha256&&l.artifact_sha256===summary.native_artifact_sha256,'coincident');
 need(l.observations.length===h.observations.length&&l.observations.every((z,i)=>JSON.stringify(z.values)===JSON.stringify(h.observations[i].values)),'comparison');
 const native={same_artifact:true,cases:l.observations.length,outcome:summary.outcome,adopted:summary.adopted,whole_model:summary.whole_model_hia};
 return {direct,structure,guard,history,native}
}function sufficiency(w){
 const unit=1n<<110n,ic=t=>Array.from(t.arr,x=>BigInt(x*Number(unit)));
 const v=ic(w.event_weights),alpha=ic(w.alpha),acts=w.policy_action.arr;
 const pc=new BigInt64Array(w.policy_cost_units.data.buffer),cc=new BigInt64Array(w.action_cost_units.data.buffer);
 const start=3*723,stop=4*723;
 for(let i=start;i<stop;i++)need(pc[i]+6n*cc[0]<=8n*(1n<<56n)&&w.policy_valid.arr[i]===1,'budget');
 let states=[[1n,1n]];
 for(let n=0;n<6;n++){
   let next=[];
   for(let [l,h]of states)for(let k of [0,4])next.push([l*v[k]+h*v[k+2],l*v[k+1]+h*v[k+3]]);
   states=next
 }
 const mass=states.reduce((s,[a,b])=>s+a+b,0n);
 const value=([a,b])=>{let top=-unit,id=-1;for(let i=start;i<stop;i++){
    let y=a*alpha[2*i]+b*alpha[2*i+1];if(y>top){top=y;id=i}
 }return [top,id]};
 const full=states.map(value),base=full.reduce((s,[v])=>s+v,0n),rows=[];
 let prior=null;
 for(let keep=0;keep<=6;keep++){
   let groups=Array.from({length:2**keep},()=>[0n,0n]);
   for(let [i,z]of states.entries())for(let s=0;s<2;s++)groups[i%groups.length][s]+=z[s];
   let brier=0,missed_action=0,missed_policy=0;
   const best=groups.map(value),gap=base-best.reduce((s,[v])=>s+v,0n);
   for(let [i,z]of states.entries()){
      let [a,b]=z,[x,y]=groups[i%groups.length],j=best[i%groups.length][1];
      brier+=Number(a+b)/Number(mass)*(Number(b)/Number(a+b)-Number(y)/Number(x+y))**2;
      missed_action+=+(acts[j]!==acts[full[i][1]]);
      missed_policy+=+(a*alpha[2*j]+b*alpha[2*j+1]<full[i][0]);
   }
   need(gap>=0n&&(prior===null||gap<=prior),'refinement');
   rows.push({keep,brier,gap:Number(gap)/Number(mass*unit),equal_to_previous:gap===prior,missed_action,missed_policy,
      policies:new Set(best.map(z=>z[1])).size,root_actions:new Set(best.map(z=>acts[z[1]])).size});
   prior=gap
 }
 return rows
}
function studyProjective(map,read,parts,records){
 const {r,h}=records, arrays={};
 for(let i of [398,2776,2777,2778,2779,2780]){
    const id=map['P'+i],raw=checked(read(id),id);
    arrays[i]=unpack(raw).tensors;
    if(i===398)need(digest(raw)===parts.weights.hash,'embedded bytes');
    else if(i===2780)need(digest(raw)===r[594].arrays_sha256,'ablation file');
    else need(digest(raw)===r[[582,584,586,592][i-2776]].forward_arrays_sha256,'forward file');
 }
 need(h[592]===r[594].compact_qualification_sha256,'qualification');
 const w=arrays[398],m=parts.model.data,cases=parts.cases.data;
 need(cases.model_identity===m.identity&&cases.fitting_examples===0&&m.optimizer_steps===0,'authorship');
 need(r[592].model_identity===m.identity&&r[594].model_identity===m.identity,'model identity');
 need(h[579]&&r[594].cases_sha256===parts.cases.hash,'cases');
 const coverage=Object.keys(w).map(k=>{
   let t=w[k],header=JSON.stringify([t.k,t.dims]),b=new Uint8Array(header.length+t.data.length);
   b.set(Array.from(header,c=>c.charCodeAt(0)));b.set(t.data,header.length);
   return [k,t.dims,t.k,digest(b)===m.arrays[k]];
 });
 let compact={events:0,action_errors:0,budget_errors:0,posterior_max_delta:0,feature_q24_errors:0,reset_actions_changed:0,brier:0,regret:0,stateful_q24_regret:0};
 const sum=a=>a.reduce((s,x)=>s+x,0),neq=(a,b)=>{need(a.length===b.length,'length');return a.reduce((s,x,i)=>s+(x!==b[i]),0)};
 const same64=(a,b)=>neq(new BigInt64Array(a.data.buffer),new BigInt64Array(b.data.buffer));
 const maxDiff=(a,b)=>{need(a.length===b.length,'length');let m=0;for(let i=0;i<a.length;i++)m=Math.max(m,Math.abs(a[i]-b[i]));return m};
 for(let g=0;g<8;g++){
   const z=k=>arrays[2779]['g'+g+'_'+k],v=k=>z(k).arr,u=k=>arrays[2780]['g'+g+'_'+k].arr;
   const y=v('posterior'),reset=u('reset_posterior');need(y.length===reset.length,'length');
   compact.events+=y.length;
   compact.action_errors+=neq(v('selected_action'),v('reference_action'));
   compact.budget_errors+=same64(z('spent_units'),z('reference_spent_units'));
   compact.posterior_max_delta=Math.max(compact.posterior_max_delta,maxDiff(y,v('reference_posterior')));
   compact.feature_q24_errors+=same64(z('feature_q24'),z('reference_feature_q24'));
   compact.reset_actions_changed+=neq(v('selected_action'),u('reset_action'));
   compact.brier+=y.reduce((s,q,i)=>s+(q-reset[i])**2,0);
   compact.regret+=sum(u('reset_regret'));
   compact.stateful_q24_regret+=sum(u('stateful_q24_regret'))
 }
 for(let k of ['brier','regret','stateful_q24_regret'])compact[k]/=compact.events;
 const total=r[594].totals;
 need(compact.events===total.events&&compact.reset_actions_changed===total.reset_vs_stateful_changed_actions,'memory');
 need(Math.abs(compact.brier-total.posterior_conditional_brier_excess_mean)<1e-12&&Math.abs(compact.regret-total.reset_policy_conditional_regret_mean)<1e-12,'means');
 const dense=[2776,2777,2778].map((i,j)=>{
   const report=r[582+2*j];need(report.core_identity===m.identity,'core');
   let result={parameters:report.original_dense_parameters,events:0,features:0,full_action_errors:0,lane_action_errors:0,full_changed:0,lane_changed:0,
     full_max_q24:0,lane_max_q24:0,altered_body_abs_error:null,full_over_compact_median_ratio:[]};
   for(let g=0;g<2;g++){
     const v=k=>arrays[i]['g'+g+'_'+k].arr,a=v('compact_action'),q=v('compact_q24'),row=report.groups[g];
     result.events+=a.length;result.features+=q.length;
     for(let k of ['full','lane']){
        const err=neq(a,v(k+'_action')),changed=neq(q,v(k+'_q24')),peak=maxDiff(q,v(k+'_q24'));
        need(err===row[k+'_decision_mismatches']&&changed===row[k+'_q24_changed_coordinates']&&peak===row[k+'_q24_max_units'],'dense');
        result[k+'_action_errors']+=err;result[k+'_changed']+=changed;result[k+'_max_q24']=Math.max(result[k+'_max_q24'],peak)
     }
     let {full,compact}=row.median_forward_seconds;
     result.full_over_compact_median_ratio.push(full/compact)
   }
   result.altered_body_abs_error=maxDiff(arrays[i].altered_body_outputs.arr,arrays[i].g0_compact.arr);
   return result
 });
 const history=sufficiency(w),old=r[594].optimal_latest_observation_lower_bound;
 need(Math.abs(history[1].brier-old.brier_excess_lower_bound)<1e-12&&Math.abs(history[1].gap-old.conditional_value_gap)<1e-12,'posterior');
 return {coverage,compact,dense,history}
}function checkArchive(map,read){
 const m=readRecords(map,read).r[4176];
 const raw=new Uint8Array(m.bytes);let pos=0;
 for(let [i,t]of m.parts.entries()){
    const oid=map['P'+(10141+i)],b=checked(read(oid),oid);
    need(t.git_blob===oid&&t.bytes===b.length&&t.offset===pos&&digest(b)===t.sha256,'part');
    raw.set(b,pos);pos+=b.length
 }
 need(pos===m.bytes&&digestLarge(raw)===m.sha256,'archive checksum');
 const files=selected(raw,/^q24_release\/(?:MANIFEST|expected\/(?:broad|stages)|source\/OBJECTS)\.json$/);

 const manifest=files['q24_release/MANIFEST.json'].value;
 const broad=files['q24_release/expected/broad.json'].value;
 const stages=files['q24_release/expected/stages.json'].value;
 const binds=[broad,stages].map(z=>manifest.evidence.find(t=>t.sha256===z.archive_sha256));
 need(binds.every(Boolean),'internal bindings');
 const counts=Object.values(stages.shards).map(z=>z.outer_result.match(/^ok. (\d+) passed; (\d+) failed; (\d+) ignored;/).slice(1).map(Number));
 let passed=0,failed=0,ignored=0;
 for(let [a,b,c]of counts){passed+=a;failed+=b;ignored+=c}
 const actions=broad.agentd_test_actions;
 return {bytes:raw.length,parts:m.parts.length,sha256:m.sha256,passed,failed,ignored,test_actions:actions.length,cache_hit:actions.filter(z=>z.cache_hit).length,
     historical_timeouts:manifest.evidence.filter(z=>z.classification==='historical_broad_timeout').length,
     rejected_repair:manifest.evidence.some(z=>z.classification==='candidate_rejected_as_timeout_fix')}
}
function finStudy(map,read){
const partFile=fragments(gzip(checked(read(map.P8855),map.P8855)),/\.(?:json|npz)$/);
const get=k=>Object.entries(partFile).find(([p,x])=>p.endsWith(k))[1];
const parts={weights:get('weights.npz'),model:get('manifest.json'),cases:get('cases_v2.json')};const r=readRecords(map,read);return {legacy:legacy(map,read,r),projective:studyProjective(map,read,parts,r),archive:checkArchive(map,read)}}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(finStudy(map,read))+'\n',{flag:'wx'});
