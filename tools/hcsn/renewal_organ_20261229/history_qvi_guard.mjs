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
return list},inflate=(raw,len,checksum)=>{let n=raw.length,pos=0;if(len<0||len>20000000)throw Error('length');let out=new Uint8Array(len),j=0,bit=pos*8;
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
function readBundle(row,read){
 let raw=checked(read(row[2]),row[2]);need(raw.length===row[5]&&raw[0]===31&&raw[1]===139&&raw[2]===8,'gzip');
 let flag=raw[3],m=10;
 if(flag&4){m+=2+raw[m]+256*raw[m+1]}
 if(flag&8){while(m<raw.length&&raw[m++]);}
 if(flag&16){while(m<raw.length&&raw[m++]);}
 if(flag&2)m+=2;
 need(!(flag&224)&&m<raw.length-8,'header');
 const dv=new DataView(raw.buffer),n=raw.length;
 let size=dv.getUint32(n-4,true),crc=dv.getUint32(n-8,true);
 const tar=inflate(raw.subarray(m,n-8),size,crc);
 let items=[],i=0;
 const textAt=(s,k)=>String.fromCharCode(...tar.slice(i+s,i+s+k)).split('\0')[0];
 while(i+512<=size&&tar[i]){
    let name=textAt(0,100),type=textAt(156,1),len=parseInt(textAt(124,12).trim(),8),sum=0;
    for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:tar[i+j];
    need(sum===parseInt(textAt(148,8).trim(),8)&&i+512+len<=size,'tar');
    items.push([name,type,len,i+512]);i+=512+Math.ceil(len/512)*512;
 }
 return [items,tar];
}function guardLaw(pairs){
 const map=(A,f)=>A.map((r,i)=>r.map((x,j)=>f(x,i,j)));
 const scale=(A,c)=>map(A,x=>x*c),add=(A,B,s=1)=>map(A,(x,i,j)=>x+s*B[i][j]);
 const mm=(A,B)=>{need(A[0].length===B.length,'dimensions');return A.map(r=>B[0].map((v,j)=>r.reduce((s,x,k)=>s+x*B[k][j],0)))};
 const bias=(A,b)=>map(A,(x,i,j)=>x+b[i]),col4=A=>A.map(r=>r.slice(0,4));
 const abs=A=>Math.max(...A.flat().map(Math.abs)),diff=(A,B)=>abs(add(A,B,-1));
 const mat=x=>{need(x.dims.length===2,'matrix');let [m,n]=x.dims;return Array.from({length:m},(_,i)=>Array.from(x.arr.slice(i*n,i*n+n)))};
 const I=Array.from({length:4},(_,i)=>Array.from({length:4},(_,j)=>+(i===j)));
 const ZERO=scale(I,0),Q4=e=>I.map(r=>[r[e]]);
 const report={};let check=0,maxDiff=0,columns=0;
 function sameTensor(A,tensor){
   let B=mat(tensor);need(A.length===B.length&&A[0].length===B[0].length,'matrix shape');
   let d=diff(A,B);need(d<1e-11,'replay '+d);maxDiff=Math.max(maxDiff,d);check+=A.length*A[0].length
 }
 for(let tag of ['guarded_nontrivial','risk_only_old_head_changes','full_rank_guard_forces_zero','out_of_guard_risk_drift']){
  const get=name=>pairs['results_original_v1/'+tag+'/'+name+'.npz'];
  const data=get('inputs_and_parameters'),edits=get('applied_edit_and_fit_checks'),R=mat(edits.applied_R);
  const read=k=>mat(data[k]),B=[0,1,2].map(i=>read('layer_'+i+'_B')),D=[0,1,2].map(i=>read('layer_'+i+'_D'));
  const H=read('head_H_call'),P=read('head_H_risk'),Q=read('protection_basis'),G=[I];
  let guard=[];
  for(let j=1;j<=2;j++){
   guard.push(...mm(col4(B[j]),G.at(-1)));
   G.push(scale(mm(col4(D[j]),G.at(-1)),-1))
  }
  let heads=mm(H,G[2]),A=tag==='risk_only_old_head_changes'?guard:[...guard,...heads];
  sameTensor(A,get('guard').guard);
  for(let j=0;j<3;j++)sameTensor(G[j],get('guard')['G_'+j]);
  const forward=(R,X,reference=null)=>{
    let out=[],Y=X;
    for(let j=0;j<3;j++){
      let key='layer_'+j+'_',q=bias(mm(B[j],Y),data[key+'b'].arr);
      let v=bias(mm(j?D[j]:add(D[j],R,-1),Y),data[key+'d'].arr);
      let c=map(q,(a,i,k)=>{let z=Math.exp(a);return Math.log(z+Math.expm1(-z))-v[i][k]});
      let p=map(q,a=>{let z=Math.exp(a),u=Math.log1p(z)-z;return u-Math.log(-Math.expm1(u))});
      if(reference){for(let [k,V]of Object.entries({input:Y,log_z:q,log_decay:v,log_call:c,risk_logit:p,channels:[...c,...p]}))sameTensor(V,reference[key+k])}
      out.push({q,v,c,p});Y=[...c,...p]
    }
    let head=bias(add(mm(H,out[2].c),mm(P,out[2].p)),data.head_bias.arr);
    if(reference){sameTensor(head,reference.old_head_logits);sameTensor(Y,reference.terminal_channels)}
    return {layers:out,head}
  };
  let r={max_R:abs(R),risk_residual:abs(mm(guard,R)),head_residual:abs(mm(heads,R)),basis_residual:abs(mm(R,Q)),q:0,risk:0,head:0,call:0,formula:0,protected:0,independent_directions:A[0].filter((v,j)=>A.every(row=>row[j]===0)).length};
  for(let set of ['train','probe','protected']){
    let X=read(set+'_inputs'),base=forward(ZERO,X,get('baseline/'+set));
    for(let [s,t]of data.path_scales.arr.entries()){
      let w=scale(R,t),prefix='path_0'+s+'/';
      let p=get(prefix+'parameters');sameTensor(add(D[0],w,-1),p.layer_0_D);
      let a=forward(w,X,get(prefix+set)),h=diff(base.head,a.head);columns+=X[0].length;
      r.head=Math.max(r.head,h);
      for(let [j,y]of a.layers.entries()){
        let z=base.layers[j],q=diff(y.q,z.q),risk=diff(y.p,z.p),call=diff(y.c,z.c),prediction=mm(mm(G[j],w),X);
        let formula=diff(add(y.c,z.c,-1),prediction);
        r.q=Math.max(r.q,q);r.risk=Math.max(r.risk,risk);r.call=Math.max(r.call,call);r.formula=Math.max(r.formula,formula);
        if(set==='protected')r.protected=Math.max(r.protected,h,q,risk,call,diff(y.v,z.v))
      }
    }
  }
  report[tag]=r;
  if(tag==='guarded_nontrivial'){
   const write=(a,b,c)=>ZERO.map((r,j)=>j===3?[a,b,c,0]:r);
   let e1=write(1/4,0,0),e2=write(0,1/8,0),with_protection=add(e1,e2),without=add(e1,write(-1/4,1/8,0));
   let old=forward(ZERO,I),first=forward(e1,I),good=forward(with_protection,I),bad=forward(without,I);
   let previous=z=>diff(mm(z.layers[2].c,Q4(0)),mm(first.layers[2].c,Q4(0)));
   let target=z=>add(z.layers[2].c,old.layers[2].c,-1)[3][1];
   let stats=z=>({old_head:diff(z.head,old.head),max_risk:Math.max(...z.layers.map((y,i)=>diff(y.p,old.layers[i].p))),legacy_delta:previous(z),new_target:target(z),first_preserved:add(z.layers[2].c,old.layers[2].c,-1)[3][0]});
   let seq={protected:stats(good),unprotected:stats(bad),first:stats(first)};
   need(seq.first.first_preserved===3/8&&Math.abs(target(good)-3/16)<1e-12&&Math.abs(target(bad)-3/16)<1e-12&&previous(good)===0&&previous(bad)>.37,'sequential');
   report.direct=seq
  }
 }
 return {columns,check,maxDiff,report}
}
function inspectXZ(raw){
 const n=raw.length,dv=new DataView(raw.buffer),u32=i=>dv.getUint32(i,true),crc=(i,e)=>{let c=-1;for(;i<e;i++)c=c>>>8^CRC[(c^raw[i])&255];return (~c)>>>0};
 need([253,55,122,88,90,0,0,4].every((a,i)=>raw[i]===a)&&raw[n-1]===90&&raw[n-2]===89&&raw[n-3]===4&&raw[n-4]===0,'xz');
 need(crc(6,8)===u32(8)&&crc(n-8,n-2)===u32(n-12),'xz header/footer');
 let off=n-12-4*(u32(n-8)+1),i=off;
 need(off>=12&&raw[i++]===0&&crc(off,n-16)===u32(n-16),'xz index');
 function vli(){let val=0,m=1;for(let j=0;j<7&&i<n-16;j++,m*=128){let b=raw[i++];val+=m*(b&127);if(b<128)return val}throw Error('vli')}
 let count=vli();need(count===1,'blocks');
 let sparse=vli(),bytes=vli(),h=4*(1+raw[12]);
 need(12+Math.ceil(sparse/4)*4===off&&i<=n-16&&raw.slice(i,n-16).every(x=>x===0),'index');
 need(h>=8&&crc(12,12+h-4)===u32(12+h-4),'block header');
 return {xz_index_bytes:bytes,blocks:count}
}
function compilation(source,read){
 let result={payloads:{},controls:[],rows:{},original:{}},entries=Object.create(null);
 for(let [key,oid]of Object.entries(source)){
   let r=+key.slice(1),raw=checked(read(oid),oid);
   if(key[0]==='R'){
     let x=JSON.parse(utf(raw));
     result.rows[key]=Object.fromEntries(Object.entries(x).filter(([k,v])=>['passed','checks_total','checks_failed','producer_gate_count','new_edit_solves','original_result_npz','original_archive_sha256','npz_files_loaded','failed','reconstructed_producer_gates','original_npz_read'].includes(k)&&(['boolean','number'].includes(typeof v)||k==='original_archive_sha256')));
     continue
   }
   let info={bytes:raw.length,sha256:digest(raw)};
   result.payloads[key]=info;
   if(r===8765||r===8770){Object.assign(info,inspectXZ(raw));continue}
   let [items,b]=readBundle([null,null,oid,null,null,raw.length],read);
   Object.assign(info,{tar_bytes:b.length,headers:items.length,npz:0,json:0,arrays:0,words:0,nonfinite:0});
   for(let [name,type,n,i]of items){
     if(!name.endsWith('.npz')&&!name.endsWith('.json'))continue;
     let file=b.slice(i,i+n);
     if(name.endsWith('.json')){JSON.parse(utf(file));info.json++;continue}
     let {tensors,words}=unpack(file);info.npz++;info.words+=words;info.arrays+=Object.keys(tensors).length;
     if(r===8766){need(!(name in entries),'duplicate');entries[name]=tensors}
     for(let [k,t]of Object.entries(tensors)){
       if(!t.arr)continue;
       for(let v of t.arr)if(!Number.isFinite(v)){
         let reject=r===8771&&name==='results_original_v1/reject_inputs_nonfinite_terminal_map.npz'&&k==='M'&&Number.isNaN(v);
         reject||=r===10601&&name==='results_v1/control_forward_nonfinite_u_input.npz'&&k==='value'&&v===Infinity;
         reject||=r===10601&&name==='results_v1/control_inverse_nonfinite_eta_input.npz'&&k==='value'&&Number.isNaN(v);
         need(reject,'unexpected nonfinite');
         result.controls.push([key,name.split('/').at(-1),k,String(v)]);info.nonfinite++
       }
     }
   }
 }
 need(result.controls.length===3,'control count');
 const y=result.rows,w=result.payloads;
 need(w.P8766.npz===y.R10984.original_result_npz&&w.P8769.npz===y.R11002.npz_files_loaded&&w.P8769.sha256===y.R11002.original_archive_sha256,'upstream links');
 need(w.P8771.npz===y.R11020.original_npz_read&&y.R11020.reconstructed_producer_gates===y.R11022.passed,'terminal');
 result.original=guardLaw(entries);
 return result
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(compilation(map,read))+'\n',{flag:'wx'});
