import {readFileSync,writeFileSync,lstatSync} from 'node:fs';
import {join} from 'node:path';
import {checked,digest,need,mean,same} from './history_probe.mjs';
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
 let raw=String.fromCharCode(...v.slice(10,10+len)),h=/^\{'descr': '(<f4|<f8|<i8|<i4|<i2|<u4|<U\d+|\|b1|\|u1)', 'fortran_order': (False|True), 'shape': \(([\d ,]*)\), \}\s*$/.exec(raw);
 if(!h||h[2]!=='False')throw Error("numeric structure");
 let dims=h[3].split(',').map(z=>z.trim()).filter(Boolean).map(Number);
 let n=dims.reduce((a,b)=>a*b,1),k=h[1],step=k.startsWith('<U')?Number(k.slice(2))*4:Number(k.slice(2));
 if(10+len+n*step!==v.length)throw Error('payload');
 let data=v.slice(10+len),arr=null;
 if(k=='<f4')arr=new Float32Array(data.buffer);
 if(k=='<f8')arr=new Float64Array(data.buffer);
 if(k=='<i2')arr=new Int16Array(data.buffer);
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
  if(!/^[a-z0-9_]+\.npy$/i.test(t.name))throw Error('not an array');
  let x=parseNPY(raw);result[t.name.slice(0,-4)]=x;words+=x.arr?.length??0;
 }
 return {tensors:result,words};
}
const CRC=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});

// Directly specified HIA comparison predictor. No fitting, gradients or external code.
const methods=['count','suffix','recorded','tree','float_tree','suffix_tree','suffix_recorded','all_three'];
const normalize=p=>{let s=p.reduce((x,y)=>x+y,0);return Array.from(p,x=>x/s)};
const winner=p=>p.indexOf(Math.max(...p));
const prior=Array.from({length:32},()=>normalize([1,1,1,1,1,1]));
for(let [keys,row] of [
 [[0,1,2,5,7],[2,2,9,3,3,1]],[[3,6,16,23,24],[11,3,2,2,1,1]],
 [[4,8,12,17,18,19,26,27],[8,8,1,1,1,1]],[[9,10,11],[1,2,9,2,5,1]],
 [[13,20],[6,5,1,1,6,1]],[[14,21],[3,1,7,7,1,1]],[[15,22],[3,1,1,1,7,7]],[[25,28,29],[4,2,5,4,4,1]]
])for(let k of keys)prior[k]=normalize(row);
function mix(experts,logs){
 const best=Math.max(...logs),p=normalize(logs.map(z=>Math.exp(z-best)));
 return Array.from({length:6},(_,i)=>experts.reduce((s,v,j)=>s+v[i]*p[j],0));
}
class Tree{
 constructor(){
   this.hist=[];this.nodes=new Map();this.matrix=new Float32Array(6*32);
   this.pending=null;
 }
 predict(j){
   need(!this.pending&&Number.isInteger(j)&&j>=0&&j<32,'context protocol');
   let key=''+j,path=[],suffix;
   for(let h=0;h<=4;h++){
     if(h)key+='.'+(this.hist.at(-h)??192);
     if(!this.nodes.has(key))this.nodes.set(key,{c:Array(6).fill(0),l0:0,l1:0});
     const v=this.nodes.get(key);
     const base=normalize(v.c.map((n,i)=>n+2*prior[j][i]));
     if(h===0)suffix=base;
     else if(h<=this.hist.length&&v.c.some(Boolean)){
        const b=1+h/2+v.c.filter(Boolean).length;
        suffix=normalize(v.c.map((n,i)=>n+b*suffix[i]));
     }
     path.push({v,base});
   }
   let p=path.at(-1).base;
   for(let i=3;i>=0;i--){
      let node=path[i],v=node.v;
      node.split=p;
      p=mix([node.base,p],[v.l0,v.l1]);
   }
   // With input e_j the rank-one write changes precisely column j.
   const log=p.map(Math.log),z=mean(log);
   for(let i=0;i<6;i++)this.matrix[32*i+j]=log[i]-z;
   const fi=normalize(Array.from({length:6},(_,i)=>Math.exp(this.matrix[32*i+j])));
   this.pending={j,path};
   return {count:path[0].base,suffix,tree:p,float_tree:fi};
 }
 reveal(y){
   need(this.pending&&Number.isInteger(y)&&y>=0&&y<6,'label protocol');
   let {j,path}=this.pending;
   for(let {v,base,split} of path){
     v.l0+=Math.log(base[y]);
     if(split)v.l1+=Math.log(split[y]);
     v.c[y]++;
   }
   this.hist.push(6*j+y);
   if(this.hist.length>4)this.hist.shift();
   this.pending=null;
 }
}
function combineScores(files){
 let q={};
 for(let name of methods){
  let correct=0,wins=0,losses=0,n=0,mass=0,better=0,worse=0;
  const per=[];
  for(let f of files){
    let row=f.scores[name];correct+=row.correct;n+=f.length;mass+=row.loss;
    wins+=row.wins;losses+=row.losses;per.push(row.loss/f.length);
    let d=(row.loss-f.scores.suffix.loss)/f.length;
    if(d< -1e-10)better++;if(d>1e-10)worse++;
  }
  q[name]={files:files.length,n,correct,equal_file_nll:mean(per),pooled_nll:mass/n,corrected_vs_suffix:wins,harmed_vs_suffix:losses,better_files_vs_suffix:better,worse_files_vs_suffix:worse};
 }
 return q;
}
function compareHIA(report,arrays){
 let X=(arrays.keys||arrays.contexts).arr,Y=(arrays.classes||arrays.labels).arr,P=arrays.primary.arr;
 const ranges=Object.values(report.group_indices||report.file_ranges).sort((a,b)=>a[0]-b[0]);
 need(Y.length===X.length&&P.length===6*Y.length&&report.events===Y.length,'panel');
 let files=[],dedup=new Map(),pos=0,maxError=0,maxBoundSlack=-Infinity,maxMixErr=0,fpDisagreements=0,maxNodes=0;
 const menus={suffix_tree:['suffix','tree'],suffix_recorded:['suffix','recorded'],all_three:['suffix','tree','recorded']};
 for(let [lo,hi] of ranges){
   need(lo===pos&&hi>lo,'range');
   const model=new Tree(),roots=new Set(),signature=[],scores={};
   for(let k of methods)scores[k]={loss:0,correct:0,wins:0,losses:0};
   for(let t=lo;t<hi;t++){
      const j=X[t],p=model.predict(j);
      roots.add(j);
      p.recorded=Array.from(P.subarray(6*t,6*t+6));
      for(let [k,names] of Object.entries(menus))p[k]=mix(names.map(u=>p[u]),names.map(u=>-scores[u].loss));
      const guessed={};
      for(let k of methods){
        let v=p[k];
        need(v.every(t=>Number.isFinite(t)&&t>0)&&Math.abs(v.reduce((a,b)=>a+b)-1)<1e-5,'probability');
        guessed[k]=winner(v);
      }
      maxError=Math.max(maxError,...p.tree.map((x,i)=>Math.abs(x-p.float_tree[i])));
      if(guessed.tree!==guessed.float_tree)fpDisagreements++;
      // Fetch the current label only after computing every probability and prediction.
      const y=Y[t];
      model.reveal(y);signature.push(j*6+y);
      for(let k of methods){
        let a=scores[k];a.loss-=Math.log(p[k][y]);
        if(guessed[k]===y){a.correct++;if(guessed.suffix!==y)a.wins++}
        else if(guessed.suffix===y)a.losses++;
      }
   }
   let f={length:hi-lo,scores};files.push(f);pos=hi;
   if(!dedup.has(signature.join(',')))dedup.set(signature.join(','),f);
   maxNodes=Math.max(maxNodes,model.nodes.size);
   maxBoundSlack=Math.max(maxBoundSlack,scores.tree.loss-scores.count.loss-roots.size*Math.log(2));
   for(let [k,names]of Object.entries(menus)){
      let l=names.map(u=>scores[u].loss),best=Math.min(...l);
      let exact=best-Math.log(mean(l.map(z=>Math.exp(best-z))));
      maxMixErr=Math.max(maxMixErr,Math.abs(exact-scores[k].loss));
   }
 }
 need(pos===Y.length&&maxMixErr<1e-8&&maxBoundSlack<1e-8,'online identities');
 let all=combineScores(files),unique=combineScores([...dedup.values()]),upstream={};
 for(let [k,r] of [['count','prior_count'],['suffix','suffix'],['recorded','0.1B']]){
   const t=report.metrics[r];if(!t)continue;
   let nll=all[k].equal_file_nll-t.equal_file_nll;
   need(Math.abs(nll)<1e-7,'reported log-loss');
   upstream[k]={nll_diff:nll,correct_diff:all[k].correct-t.correct};
 }
 return {all,unique,upstream,max_probability_delta_fp32:maxError,fpDisagreements,maxNodes,max_tree_minus_count_minus_roots_ln2:maxBoundSlack,max_abs_mixture_identity_error:maxMixErr};
}

function scoreDictionary(buf,ncol,x){
 need(x.length===ncol&&buf.length>256&&(buf.length-256)%(4*ncol)===0,'packed format');
 const weights=new Float32Array(buf.buffer,buf.byteOffset+256,(buf.length-256)/4);
 const scores=new Float64Array(weights.length/ncol);
 for(let i=0;i<scores.length;i++)for(let j=0;j<ncol;j++)scores[i]+=weights[i*ncol+j]*x[j];
 return Float64Array.from(buf.subarray(0,256),v=>{need(v<scores.length,'invalid row id');return scores[v]});
}
function concat(chunks){
 const out=new Uint8Array(chunks.reduce((a,b)=>a+b.length,0));
 let p=0;for(let c of chunks){out.set(c,p);p+=c.length}
 return out;
}
function rowsReport(np,order,ncol,want,emit){
 const chunks=order.map(i=>{const t=np[i].array;same(t.dims,[32,ncol],'shape');need(t.k==='<f4','readout');return t.data});
 const a=concat(chunks);
 need(digest(a)===want,'matrix digest');
 const ids=[],rows=[],keys=new Map();
 for(let i=0;i<256;i++){
    let row=a.subarray(4*ncol*i,4*ncol*(i+1)),k=digest(row);
    if(!keys.has(k)){keys.set(k,rows.length);rows.push(row)}
    let r=keys.get(k);same(row,rows[r],'row contents');ids.push(r);
 }
 let dictionary=concat([Uint8Array.from(ids),...rows]);
 let restored=concat(Array.from(dictionary.subarray(0,256),i=>dictionary.subarray(256+i*ncol*4,256+(i+1)*ncol*4)));
 same(a,restored,'lossless');
 let dense=new Float32Array(a.buffer);
 let keysizes=Array(rows.length).fill(0);
 for(let i of ids)keysizes[i]++;
 let count=0;
 for(let trial=0;trial<8;trial++){
  const x=Float64Array.from({length:ncol},(_,i)=>i===ncol-1?1:trial===0?0:(((trial+3)*i+trial)%257-128)/128);
  let w=scoreDictionary(dictionary,ncol,x);
  for(let i=0;i<256;i++){
    let v=0;
    for(let j=0;j<ncol;j++)v+=dense[i*ncol+j]*x[j];
    need(w[i]===v,'unequal output');count++;
  }
 }
 if(emit)emit(want,dictionary);
 return {matrix_sha256:want,columns:ncol,probe_logits_equal:count,largest_tie_group:Math.max(...keysizes),singletons:keysizes.filter(x=>x===1).length,rows:256,bytes:a.length,unique_rows:rows.length,row_dictionary_bytes:dictionary.length,row_dictionary_sha256:digest(dictionary)};
}
function lossPanel(np,report,first,windows,old){
 const levels=old?4:5,arms=old?7:10,reps=old?2:1,frozen=old?4:3;
 const exact=old?report.arms:report.methods;
 const chunks=Array.from({length:7},(_,i)=>np[first+i].loss);
 const dims=old?[3,3,2,windows,levels,arms]:[3,3,windows,levels,arms];
 for(let c of chunks){
    same(c.dims,dims,'loss panel');
    need(c.k==='<f8'&&c.arr.every(x=>x>=0),'loss values');
 }
 const packed=concat(chunks.map(c=>c.data));
 need(digest(packed)===(old?report.sha256:report.loss),'loss digest');
 const a=new Float64Array(packed.buffer);
 const view=(b,size,rep,w,k,j)=>a[(((((b*3+size)*reps+rep)*windows+w)*levels+k)*arms)+j];
 let worst=0,verified=0,maxAbs=0;
 const records=[];
 for(let s=0;s<3;s++)for(let k=0;k<levels;k++){
   const size=report.sizes[s],key=['0','32','128','256','all'][k];
   const n=k===4?320:64;
   for(let rep=0;rep<reps;rep++)for(let j=0;j<arms;j++){
      let byBook=[];
      for(let b=0;b<21;b++){
        let sum=0;
        for(let w=0;w<windows;w++)sum+=view(b,s,rep,w,k,j);
        byBook.push(sum/windows);
      }
      const ref=old?report.scores[size][rep?'formula':'physical'][key][exact[j]].nll:report.arms[size][key][exact[j]].mean;
      worst=Math.max(Math.abs(mean(byBook)-ref),worst);verified++;
   }
   let record={size,position:key,windows:windows*21,steps:n,edited_better:0,edited_worse:0,edited_ties:0,
      edited:0,frozen:0,mixture:0,mixture_better_books:0,edited_better_books:0,
      max_mixture_over_best_nats:0,max_edit_over_frozen_nats:0,max_abs_dynamic_minus_direct_per_byte:0};
   for(let b=0;b<21;b++){
      let net=0,netMix=0;
      for(let w=0;w<windows;w++){
        const val=j=>view(b,s,0,w,k,j);
        const e=val(0),f=val(frozen),direct=old?view(b,s,1,w,k,0):val(7);
        const min=Math.min(e,f),d=Math.abs(e-f)*n;
        // For one common observation stream, sum_t -log p_mix equals
        // -log((exp(-n*e)+exp(-n*f))/2). The experts remain independent.
        const overhead=Math.LN2-Math.log1p(Math.exp(-d));
        const mix=min+overhead/n;
        if(e<f)record.edited_better++;else if(e>f)record.edited_worse++;else record.edited_ties++;
        if(mix>min+Math.LN2/n+1e-12)throw Error('mixture bound');
        net+=f-e;netMix+=f-mix;
        record.edited+=e;record.frozen+=f;record.mixture+=mix;
        record.max_mixture_over_best_nats=Math.max(record.max_mixture_over_best_nats,overhead);
        record.max_edit_over_frozen_nats=Math.max(record.max_edit_over_frozen_nats,(e-f)*n);
        record.max_abs_dynamic_minus_direct_per_byte=Math.max(Math.abs(e-direct),record.max_abs_dynamic_minus_direct_per_byte);
      }
      if(net>0)record.edited_better_books++;
      if(netMix>0)record.mixture_better_books++;
   }
   for(let m of ['edited','frozen','mixture'])record[m]/=record.windows;
   maxAbs=Math.max(maxAbs,record.max_abs_dynamic_minus_direct_per_byte);
   if(k>=3)records.push(record);
 }
 need(worst<1e-11,'published means');
 return {compared_means:verified,max_abs_recalculation_error:worst,max_abs_edited_minus_direct:maxAbs,segments:records};
}

function readAll(map,load){
 const raw=id=>checked(load(map[id]),map[id]);
 const record=i=>JSON.parse(utf(raw('R'+i)));
 const np={};
 let stats={bytes:0,objects:0,arrays:0,numeric:0,unicode_arrays:0,dtypes:{}};
 need(digest(Uint8Array.from(JSON.stringify(map),x=>x.charCodeAt(0)))==='fda3096f31e567f18cfb67f8cd293f8fb6e0bd5ba86e93a6b9d8aac2d56f5339','manifest binding');
 for(let k of Object.keys(map)){
  if(k[0]!=='P')continue;
  let b=raw(k);
  let arr=b[0]===147?{array:parseNPY(b)}:unpack(b).tensors;
  stats.bytes+=b.length;
  stats.objects++;
  for(let v of Object.values(arr)){
     stats.arrays++;stats.numeric+=v.arr?.length||0;
     if(!v.arr)stats.unicode_arrays++;
     stats.dtypes[v.k]=(stats.dtypes[v.k]||0)+1;
  }
  np[Number(k.slice(1))]=arr;
 }
 need(stats.objects===110&&stats.bytes===20882084,'size');
 return {np,stats,record};
}
function full(map,load,emit){
 let {np,stats,record}=readAll(map,load);
 let orig=record(15085);
 const byteHead=[1025,2049,2561].map((n,j)=>rowsReport(np,Array.from({length:8},(_,i)=>2789+8*j+i),n,orig.models[j].head,emit));
 const hiaHead=rowsReport(np,[449,450,451,452,453,453,453,453],1025,record(15042).head.head,emit);
 const lag={old:lossPanel(np,record(15090),2864,128,true),new_windows:lossPanel(np,record(15088),2857,48,false),new_authors:lossPanel(np,orig,2850,128,false)};
 const language=compareHIA(record(15095),np[2875]);
 const context=compareHIA(record(14883),np[2822]);
 return {stats,byteHead,hiaHead,lag,language,context};
}

function sanity(){
 let count=0;
 for(let seed=0;seed<12;seed++){
   const m1=new Tree(),m2=new Tree();
   const cut=7+seed*3;
   for(let t=0;t<48;t++){
     let j=(seed+11*t)%9,y=(2*t+seed)%6;
     let old=m1.matrix.slice();
     let p=m1.predict(j),q=m2.predict(t<=cut?j:(j+2)%32);
     for(let k=0;k<old.length;k++)if(k%32!==j)need(old[k]===m1.matrix[k],'nonlocal write');
     if(t<=cut){same(p.tree,q.tree,'prequential');same(p.float_tree,q.float_tree,'compiled');count++}
     m1.reveal(y);m2.reveal(t<cut?y:(y+3)%6);
   }
 }
 let m=new Tree(),early=false,duplicate=false;
 try{m.reveal(0)}catch{early=true}
 m.predict(0);
 try{m.predict(0)}catch{duplicate=true}
 need(early&&duplicate,'out-of-order guard');
 return {prefix_items_compared:count,write_events_checked:12*48,cross_column_changes:0,reveal_before_predict_rejected:early,duplicate_predict_rejected:duplicate};
}

const [mapPath,cache,target,directory]=process.argv.slice(2);
if(mapPath==='--test')console.log(JSON.stringify(sanity()));
else{
 if(!target)throw Error('use node history_causal_replay.mjs LOCAL_MAP CACHE NEW_OUTPUT');
 const map=JSON.parse(readFileSync(mapPath,'utf8'));
 function reader(oid){
   if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid identity');
   const f=join(cache,oid),st=lstatSync(f);
   if(!st.isFile()||st.isSymbolicLink()||st.size>2625000)throw Error('invalid cache file');
   return readFileSync(f).toString('base64');
 }
 writeFileSync(target,JSON.stringify({checks:sanity(),...full(map,reader,directory?(oid,v)=>writeFileSync(join(directory,oid+'.rows'),v,{flag:'wx'}):null)},null,2)+'\n',{flag:'wx'});
}
