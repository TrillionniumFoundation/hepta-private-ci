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
function patchContents(map,read){
 let b=map.P1245,raw=checked(read(b),b),files={};
 let table=central(raw);
 for(let {name,m,off,size,length,crc} of table){
   need(m===8,'expected deflate');
   let v=inflate(raw.subarray(off,off+length),size,crc);
   let d=files[name]={sha:digest(v),n:v.length};
   if(name.endsWith('.json'))d.obj=JSON.parse(utf(v));
   else if(name.endsWith('.npz'))d.val=unpack(v).tensors
 }
 return files
}function roleProbe(map,read){
 const receipt={};
 for(let [k,b]of Object.entries(map))if(k[0]==='R')receipt[k.slice(1)]=JSON.parse(utf(checked(read(b),b)));
 const files=patchContents(map,read),obj=k=>files[k+'.json'].obj,arrays=k=>files[k+'.npz'].val;
 const index=obj('FILE_INDEX');
 need(!index.full_parent_weight_copies_included&&index.files.length===Object.keys(files).length-1&&new Set(index.files.map(x=>x.path)).size===index.files.length,'file inventory');
 for(let row of index.files){
    let t=files[row.path];need(t.sha===row.sha256&&t.n===row.bytes,'file');
 }
 const model=obj('hepta_roles_v4/manifest'),facts=model.knowledge_propositions;
 const role=arrays('hepta_roles_v4/bank/weights'),sh=t=>digest(t.data);
 need(sh(role.K)===model.K_sha256&&sh(role.V)===model.V_sha256&&receipt[1180].bank.digest===model.bank.digest&&receipt[1182].git_blob===model.source.git_blob&&files['hepta_roles_v4/cell_role.rs'].sha===model.source.sha256,'role digest');
 need(facts.length===11&&role.K.arr.length===352&&role.V.arr.length===352&&model.codec.decoder_max_abs_error===.2,'role');
 const oldVectors=[];
 for(let [i,f]of facts.entries()){
   need(i===f.source_fact.tag&&f.positive_value_coordinates.length===2&&f.positive_value_coordinates[0]===i,'tag');
   let bits=parseInt(f.key_word_hex,16),value=[];
   for(let j=0;j<32;j++){
     let target=Number(f.positive_value_coordinates.includes(j));
     need(role.K.arr[32*i+j]===((bits>>>j)&1?1:-1)&&role.V.arr[32*i+j]===target,'role values');value.push(target)
   }
   oldVectors.push(value)
 }
 const prep=obj('prepared_v2/preparation'),ev=arrays('prepared_v2/evaluation'),B=['bank','edited_bank','revoked_bank','zeroed_bank'];
 const [initial,edited,revoked,zero]=B.map(k=>arrays('prepared_v2/'+k+'/weights'));
 const mm=B.map(k=>obj('prepared_v2/'+k+'/bank'));
 need(mm[2].parent_digest===mm[1].digest&&mm[3].parent_digest===mm[0].digest&&prep.evaluation_sha256===files['prepared_v2/evaluation.npz'].sha,'revisions');
 let changes=0,erased=0;
 for(let i=0;i<2048;i++){
   let row=Math.floor(i/32),v=initial.V.arr[i],e=edited.V.arr[i],r=revoked.V.arr[i],changed=mm[1].metadata[row].revision===2,remove=mm[2].metadata[row].revoked;
   for(let bank of [initial,edited,revoked,zero])need(ev.keys.arr[i]===bank.K.arr[i],'K');
   need(v===ev.values.arr[i]&&e===ev.edited_values.arr[i]&&e===(changed?-v:v)&&r===(remove?0:e)&&zero.V.arr[i]===0,'edit');
   changes+=+(v!==e);erased+=+(e!==r)
 }
 need(changes===prep.corrected_pairs*32&&erased===32,'versions');
 const alphabet=[-1,-.375,.375,1],middle=[-.75,-.25,.25,.75],codes=[],bank=[];
 for(let b=0;b<4;b++)for(let c=0;c<4;c++){
    if(Math.abs(middle[b])+Math.abs(middle[c])>1||codes.length===11)continue;
    let q=alphabet[b^c],r=middle[b],s=middle[c],t=alphabet[b^[0,2,3,1][c]];
    codes.push([q,r,s,t]);
    let v=Array(32).fill(0);v[4]=v[28]=q;v[5]=v[29]=v[30]=r+s;v[6]=s-r;v[7]=v[31]=t;
    need(v.every(x=>Math.abs(x)<=1),'box');bank.push(v)
 }
 const decode=y=>{
   if(!y.every(Number.isFinite))return -1;
   let ids=[];
   for(let i=0;i<11;i++)if(codes[i].filter((x,k)=>Math.abs(y[k]-x)<=.2).length>=3)ids.push(i);
   return ids.length===1?ids[0]:-1
 };
 let distance=4,gap=2,counter=0,abstain=0,mistaken=0,negative=null;
 for(let [i,v]of codes.entries())for(let [j,w]of codes.entries())if(i!==j){
    let ds=v.map((x,k)=>Math.abs(x-w[k])).filter(Boolean);
    distance=Math.min(distance,ds.length);gap=Math.min(gap,...ds);
    for(let a=0;a<3;a++)for(let b=a+1;b<4;b++)if(v[a]!==w[a]&&v[b]!==w[b]){
       let y=v.slice();y[a]=w[a];y[b]=w[b];
       let k=decode(y);counter++;abstain+=+(k<0);mistaken+=+(k>=0&&k!==i);
       if(k!==i&&k>=0&&!negative)negative={i,j,changed:[a,b],returned:k};
    }
 }
 need(distance===3&&gap>=.5&&negative!==null,'code design');
 let native_error=0,one_defect=0,zero_reject=0;
 let families={},groups={};
 const F=Math.fround;
 function maxAbs(v){return Math.max(...v.map(x=>Math.abs(x)))}
 function fMat(A,x,n){
   let out=[];
   for(let j=0;j<A.length/n;j++){
    let y=0;for(let k=0;k<n;k++)y=F(y+F(A[j*n+k]*x[k]));out.push(y)
   }return out;
 }
 for(let scale of ['smoke','0.1B','0.5B','1B']){
   let root='prepared_v2/patches/'+scale+'/',pm=obj('parent_manifests/'+scale+'/manifest'),m=obj(root+'manifest');
   let n=pm.metadata.config.width,w=arrays(root+'weights'),inp=new Float32Array(n*32);
   let probe=pm.metadata.typed_contract.heads.MEM.input_probe_matrix;
   let origin=pm.tensors.find(x=>x.name==='input_projection.weight');
   need(n===m.width&&m.weights_sha256===files[root+'weights.npz'].sha&&m.base_manifest_sha256===files['parent_manifests/'+scale+'/manifest.json'].sha,'origin');
   for(let [k,t]of Object.entries(w))need(t.k==='<f4'&&sh(t)===m.arrays[k].sha256&&t.dims.join()===m.arrays[k].shape.join(),'patch');
   for(let k of ['weight','bias'])need(sh(w['original_'+k])===pm.tensors.find(x=>x.name==='heads.MEM.'+k).payload_sha256,'parent MEM');
   let changed=w.weight.arr.filter((x,i)=>x!==w.original_weight.arr[i]).length;
   need(changed===m.changed_parent_scalars&&w.projection.arr.length===m.added_readout_scalars&&w.bias.arr.every(x=>!x)&&w.original_bias.arr.every(x=>!x),'sizes');
   for(let j=0;j<32;j++)for(let i=0;i<n;i++){
     let c=Math.sqrt((j?2:1)/n)*Math.cos(Math.PI*(i+.5)*j/n);
     inp[i*32+j]=(Math.sqrt(n)/8)*c;
     need(w.projection.arr[j*n+i]===F(8/Math.sqrt(n)*c),'readout DCT');
     if(j<4)need(w.weight.arr[j*n+i]===w.projection.arr[j*n+i],'slice')
   }
   need(digest(new Uint8Array(inp.buffer))===origin.payload_sha256,'input DCT');
   const prod=v=>probe.map(row=>row.reduce((s,z,k)=>s+z*v[k],0));
   const classes=rows=>new Set(rows.map(v=>JSON.stringify(v))).size;
   let old_classes=classes(oldVectors.map(prod)),new_classes=classes(oldVectors.map(v=>v.slice(0,4)));
   let max_error=0,patch_error=0,probe_error=0;
   let family={};
   for(let [id,v]of bank.entries()){
     need(prod(v).every((z,k)=>z===codes[id][k]),'direct synthesis');
     let y=fMat(w.original_weight.arr,fMat(inp,v,32),n);
     let z=fMat(w.projection.arr,fMat(inp,oldVectors[id],32),n);
     let q=fMat(w.original_weight.arr,fMat(inp,oldVectors[id],32),n);
     max_error=Math.max(max_error,maxAbs(y.map((x,k)=>x-codes[id][k])));
     probe_error=Math.max(probe_error,maxAbs(q.map((x,k)=>x-prod(oldVectors[id])[k])));
     patch_error=Math.max(patch_error,maxAbs(z.map((x,k)=>x-oldVectors[id][k])));
     need(decode(y)===id,'clean');
     for(let j=0;j<4;j++)for(let w of codes.map(t=>t[j]).concat([0,1.5,-1.5]))for(let mask=0;mask<8;mask++){
         let r=y.slice(),bit=0;
         for(let k=0;k<4;k++)r[k]=k===j?w:y[k]+(((mask>>bit++)&1)?1:-1)*.19;
         need(decode(r)===id,'single defect');one_defect++
     }
   }
   let bound=pm.metadata.ideal_bounds.head_abs_deviation_from_input_probe;
   need(bound<.15,'ideal budget');
   for(let mask=0;mask<16;mask++){
      let z=Array.from({length:4},(_,k)=>((mask>>k)&1)?bound:-bound);
      need(decode(z)===-1,'zero');zero_reject++
   }
   let record=receipt[1181].results[scale];
   if(record){
      need(record.base_parameters===pm.counts.parameter_scalars&&record.MEM_parent_coefficients_changed===changed&&record.model_with_readout-record.base_parameters===32*n&&record.with_role_bank-record.model_with_readout===704,'receipt totals');
      family.historical_full_mse=record.memory_mse;family.historical_zero_mse=record.zero_body_mse;
      family.historical_ratio=record.memory_mse/record.zero_body_mse;
   }
   native_error=Math.max(native_error,max_error);
   families[scale]={n,old_classes,new_classes,probe_error,patch_error,max_error,bound,changed,avoided_projection:32*n,...family}
 }
 need(!receipt[1181].general_foundation_validated&&!receipt[1181].rsi_complete,'scope');
 return {origin:index.source_code_commit,patch_members:index.files.length,changes,erased,distance,gap,codes,bank,one_defect,zero_reject,counter,abstain,mistaken,negative,native_error,families,prior_reports:{review_status:receipt[1179].status,adapter:receipt[1183].second.status,earlier_test:receipt[1194].result}}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3600000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(roleProbe(map,read))+'\n',{flag:'wx'});
