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
function ustar(bytes){
 need(bytes.length<=3500000&&bytes.length%512===0,'tar length');
 let i=0,files={};
 const ascii=(off,n)=>String.fromCharCode(...bytes.subarray(i+off,i+off+n)).split('\0')[0];
 const oct=(off,n)=>{let s=ascii(off,n).trim();need(/^[0-7]+$/.test(s),'octal');return parseInt(s,8)};
 while(i+512<=bytes.length){
   let name=ascii(0,100);
   if(!name)break;
   need(/^(?:stage[0-5]\.(?:json|npz)|held[0-5]\.npz)$/.test(name)&&!(name in files),'fixed members');
   need(ascii(257,6)==='ustar'&&ascii(345,155)===''&&[0,48].includes(bytes[i+156]),'file');
   let sum=0;for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:bytes[i+j];
   need(sum===oct(148,8),'header');
   const n=oct(124,12);
   need(n<=900000&&n>0&&i+512+n<=bytes.length,'size');
   files[name]=bytes.slice(i+512,i+512+n);i+=512+Math.ceil(n/512)*512;
 }
 need(Object.keys(files).length===18&&i+1024<=bytes.length&&bytes.subarray(i).every(t=>!t),'tail');
 return files;
}function editReplay(map,read,weights){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(map)))==='e5efc85d41a7d8d29ed27d7d30a8e243b6fc798482d17844f3fe27ec9dd19ca1','index');
 need(digest(ascii(JSON.stringify(weights)))==='83ee084ec2ff5ba5799477bdeedbf753cc9fb025c21abea89125bc24fe1b1f4b','weights');
 const rules=weights.weights;
 for(let [s,cols] of rules.entries()){
   need(cols.length===72&&new Set(cols).size===72&&cols.every((v,j)=>v===(Math.floor(j/6)<=s?6*Math.floor(j/6)+(j%6+1)%6:j)),'permutation');
 }
 let stats={objects:0,bytes:0,cases:0,weights:0,old_logits:0,new_logits:0,top_ties:0,transfer_nll_max_error:0,protected_top1_flips:0};
 function source(k){let b=map[k],raw=checked(read(b),b);stats.objects++;stats.bytes+=raw.length;return raw}
 const seal=JSON.parse(utf(source('R10503'))),check=JSON.parse(utf(source('R10506')));
 need(seal.mu===32&&check.mu===32&&check.verified,'follow-up');
 const rows=[],n=1311,classes=72;
 function score(z,base,y,step){
   let out={};
   for(let j=0;j<n;j++){
      const block=Math.floor(y[j]/6),target=rules[step][y[j]];
      const g=block===step?'current':block<step?'past':block>=6?'protected':'future';
      let peak=-Infinity,old=-Infinity,w=-1,b=-1,second=-Infinity;
      for(let i=0;i<classes;i++){
         const v=z[j*classes+i],p=base[j*classes+i];
         if(v>peak){peak=v;w=i}if(p>old){old=p;b=i}
         if(i!==target)second=Math.max(second,v);
      }
      let a=0,c=0,k=0;
      for(let i=0;i<classes;i++){
         const v=z[j*classes+i],p=base[j*classes+i];
         let mass=Math.exp(p-old);
         c+=mass;a+=Math.exp(v-peak);k+=mass*(p-v);
      }
      let raw={nll:Math.log(a)+peak-z[j*classes+target],top1:+(w===target),agree:+(w===b),kl:k/c+peak-old+Math.log(a)-Math.log(c),margin:z[j*classes+target]-second};
      for(const group of [g,'all']){
         let row=out[group]??={n:0,nll:0,top1:0,agree:0,kl:0,margin:0};
         row.n++;for(let [key,v] of Object.entries(raw))row[key]+=v;
      }
   }
   for(let row of Object.values(out))for(let key of ['nll','top1','agree','kl','margin'])row[key]/=row.n;
   return out;
 }
 function gate(z,b){
   return (b.current.nll-z.current.nll>=.1&&(!b.past||b.past.nll-z.past.nll>=.05)&&
       z.protected.nll-b.protected.nll<=.1&&b.protected.top1-z.protected.top1<=.02);
 }
 for(let [seedNo,seed] of [137,311,557].entries()){
   const parent=ustar(source('P'+[8431,8440,8449][seedNo]));
   const model=source('P'+(2706+seedNo));
   need(digest(model)===seal.weight_sha256[seed],'checkpoint digest');
   const ws=unpack(model).tensors,hs=unpack(source('P'+(2709+seedNo))).tensors;
   let checkpoint,original;
   for(let s=0;s<6;s++){
     const raw=parent['stage'+s+'.npz'],record=JSON.parse(utf(parent['stage'+s+'.json']));
     need(record.archive_sha256===digest(raw)&&record.arm==='parent'&&record.stage===s&&record.owner_seed===seed,'receipt');
     const past=unpack(raw).tensors.W0;
     const prior=unpack(parent['held'+s+'.npz']).tensors;
     const fitted=ws['W'+s],scores=hs['scores'+s],base=prior.scores0;
     need(digest(hs.ids.data)===digest(prior.ids.data)&&digest(hs.y.data)===digest(prior.original_y.data),'alignment');
     need(hs.y.arr.length===n&&hs.y.arr.every((v,i)=>rules[s][v]===prior.edited_y.arr[i]),'target');
     need(fitted.arr.length===24576&&past.arr.length===24576&&base.arr.length===n*classes&&scores.arr.length===n*classes,'shape');
     if(s===0){checkpoint=digest(past.data);original=digest(base.data)}
     need(digest(past.data)===checkpoint&&digest(base.data)===original,'parent');
     stats.cases++;stats.weights+=fitted.arr.length;stats.old_logits+=base.arr.length;stats.new_logits+=scores.arr.length;
     let rel=0,norm=0,changed=0;
     for(let i=0;i<24576;i++){
       rel+=(fitted.arr[i]-past.arr[i])**2;norm+=past.arr[i]**2;changed+=+(fitted.arr[i]!==past.arr[i]);
     }
     const transfer=new Float32Array(base.arr.length);
     for(let i=0;i<n;i++)for(let j=0;j<classes;j++)transfer[i*classes+rules[s][j]]=base.arr[i*classes+j];
     for(let i=0;i<n;i++){
        const v=base.arr.subarray(i*classes,(i+1)*classes),u=transfer.subarray(i*classes,(i+1)*classes);
        let m=Math.max(...v),a=0,b=0,ties=0;
        for(let j=0;j<classes;j++){a+=Math.exp(v[j]-m);b+=Math.exp(u[j]-m);ties+=+(v[j]===m)}
        stats.top_ties+=+(ties>1);
        let y=hs.y.arr[i];
        stats.transfer_nll_max_error=Math.max(stats.transfer_nll_max_error,Math.abs((Math.log(a)+m-v[y])-(Math.log(b)+m-u[rules[s][y]])));
        if(y>=36)stats.protected_top1_flips+=+((v.indexOf(m)===y)!==(u.indexOf(m)===y));
     }
     const start=score(base.arr,base.arr,hs.y.arr,s);
     const head=score(scores.arr,base.arr,hs.y.arr,s),permute=score(transfer,base.arr,hs.y.arr,s);
     rows.push({seed,step:s,start,head,permute,head_gate:gate(head,start),permute_gate:gate(permute,start),
       changed,relative_frobenius:Math.sqrt(rel/norm)});
   }
 }
 let gates={},final={};
 for(let tag of ['head','permute']){
   const k=r=>r[tag+'_gate'];
   gates[tag]=Array.from({length:6},(_,s)=>rows.filter(r=>r.step===s&&k(r)).length);
 }
 for(let tag of ['start','head','permute']){
    let d=final[tag]={};
    for(let group of ['current','past','protected','all']){
      const matched=rows.filter(t=>t.step===5).map(r=>r[tag][group]);
      d[group]=Object.fromEntries(Object.keys(matched[0]).map(k=>[k,matched.reduce((a,v)=>a+v[k],0)/3]));
    }
 }
 return {stats,gates,final,rows};
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>3350000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}
const weights=JSON.parse(readFileSync(new URL('./edit_permutation.json',import.meta.url),'utf8'));
const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(editReplay(map,read,weights))+'\n',{flag:'wx'});
