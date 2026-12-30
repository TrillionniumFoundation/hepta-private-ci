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
function gridStudy(map,read){
 const records={},hex={},raw={},id={};
 for(let [k,oid]of Object.entries(map)){
   let z=checked(read(oid),oid),n=k.slice(1),s=utf(z);
   if(k[0]==='R')records[n]=JSON.parse(s);
   else{
      need(/^(?:[0-9a-f]{2})+(?:\n(?:[0-9a-f]{2})+)*\n$/.test(s),'hex');
      hex[n]=digest(z);raw[n]=Uint8Array.from(s.match(/../g),x=>parseInt(x,16));id[n]=digest(raw[n]);
   }
 }
 const join=(...nn)=>Uint8Array.from(nn.flatMap(i=>[...raw[i]])),keys=(...nn)=>nn.map(i=>records[i]);
 const [packet,g,base,report]=keys(14759,14764,15301,15302);
 const body=join(9130,9131),bank=join(9135,9136,9137,9138);
 need(digest(body)===packet.packet&&packet.bytes===body.length&&packet.source===Array.from(body.slice(8,40),x=>x.toString(16).padStart(2,'0')).join(''),'packet');
 let encoded=0,summary_matches=0;
 for(let j=0;j<3;j++){
    let x=records[14760+j];need(!x.backprop_steps&&!x.optimizer_steps&&id[9132+j]===x.frame_sha256,'frame');
    encoded+=raw[9132+j].length
 }
 need(hex[9139]===records[15020].artifacts['compact.hex']&&hex[9140]===records[15051].files['history.hex'],'receipts');
 need(!records[15020].adopted_models&&!records[15051].production_adoptions&&!records[15051].live_next_use,'limits');
 for(let j=0;j<2;j++){
   let x=records[15303+j],model=base.results.fp32.long.models[x.name],v=new Float32Array(raw[9144+j].buffer);
   need(v.length===x.targets&&x.targets===2918&&v.every(p=>0<=p&&p<=1)&&id[9144+j]===model.input_sha256&&x.fixture===id[9140],'long')
 }
 const e=new Float64Array(raw[9146].buffer);
 need(e.length===256&&e.every(p=>0<=p&&p<=1)&&id[9146]===records[15305].raw_sha256&&id[9146]===base.results.fp32.short.expert_f64.four,'four');
 for(let v of packet.results)for(let f of ['fp32','q24']){
    let m=base.results[f][v.tag].models[v.name].methods,w=m[v.method+'_half'],q=v[f];
    need(q.brier[0]===m.parent.brier&&q.brier[1]===w.brier&&q.fp===w.fp&&q.fn===w.fn,'scores');
    need(report.results[v.tag][f].comparisons[v.method+'_half'].brier[['0.1B','0.5B','1B'].indexOf(v.name)]===q.brier[1],'summary');
    summary_matches++
 }
 need(digest(bank)===g.bank_sha256&&g.parts.every((p,i)=>hex[9135+i]===p.sha256&&raw[9135+i].length===p.count*1024)&&g.prefixes===256&&bank.length===g.column_count*1024,'bank');
 let dv=new DataView(bank.buffer),used={},limits={};
 const Q=2**24,readAt=(c,k,i,delta=0)=>{
   let col=c.columns[k],at=1024*col+i*4,u=dv.getUint32(at,true)+delta;
   need(!used[col]||used[col]===c.encoding,'typed');used[col]=c.encoding;
   let b=new DataView(new ArrayBuffer(4));b.setUint32(0,u);
   let y=c.encoding==='fp32'?b.getFloat32(0):u/Q;
   need(y>=0&&y<=1,'encoded');return y
 };
 let rawFlips=0,projectedFlips=0,brittle=0,pairs=0,rawAcross=0,inconsistent=0;
 for(let c of g.cells){
   for(let name of Object.keys(c.columns))for(let i=0;i<256;i++)readAt(c,name,i);
   for(let m of g.treatments){
     let a=0,p=0,k=0,d=0;
     for(let i=0;i<256;i++){
       let alarm=x=>x*(1+c.cost)<c.cost,expected=alarm(readAt(c,'parent',i)),v=readAt(c,m,i),z=readAt(c,'raw_'+m,i);
       a+=+(expected!==alarm(z));p+=+(expected!==alarm(v));k+=+(z!==v);d+=+(v!==readAt(c,'parent',i));
       brittle+=+([-1,1].some(t=>alarm(readAt(c,m,i,t))!==expected));pairs++
     }
     let s=c.counts[m];
     need(k===a&&k===s.projected&&d===s.moves&&p===256-s.unchanged_alarms,'count');
     rawFlips+=a;projectedFlips+=p
   }
 }
 const bitWidths=[2,3,4,5,6,7,8],versions={};
 for(let bits of bitWidths)versions[bits]={infeasible:0,groups:0,checks:0,flips:0,max_abs_from_raw:0,max_abs_from_projected:0};
 const codes=[],merged={};
 for(let size of ['0.1B','0.5B','1B'])for(let m of g.treatments)for(let i=0;i<256;i++){
    let scope=g.cells.filter(c=>c.size===size);
    need(scope.length===4,'scopes');
    let desired=scope.map(c=>readAt(c,'raw_'+m,i)),current=scope.map(c=>readAt(c,m,i)),guards=scope.map(c=>[c.cost,readAt(c,'parent',i)*(c.cost+1)>=c.cost]);
    for(let j of [0,1])need(desired[j]===desired[j+2]&&guards[j][0]!==guards[j+2][0],'same raw');
    rawAcross+=+(desired[0]!==desired[1]);
    inconsistent+=+(guards[0][1]!==guards[1][1]||guards[2][1]!==guards[3][1]);
    for(let b of bitWidths){
       let rec=versions[b],K=2**b-1,l=1,h=K-1;
       rec.groups++;
       for(let [cost,above]of guards){
         let split=Math.ceil(K*cost/(1+cost));
         if(above)l=Math.max(l,split+1);else h=Math.min(h,split-2)
       }
       if(l>h){rec.infeasible++;continue}
       let v=(Math.min(...desired)+Math.max(...desired))/2;
       let code=Math.max(l,Math.min(h,Math.round(v*K)));
       if(b===4){
         codes.push(code);
         let row=merged[m+'/'+i]??={l:1,h:K-1,all:[],guards:[]};
         row.l=Math.max(l,row.l);row.h=Math.min(h,row.h);
         row.all.push(...desired);row.guards.push(...guards)
       }
       for(let [cost,above]of guards)for(let offset of [-1,0,1]){
          rec.flips+=+(((code+offset)*(cost+1)>=cost*K)!==above);rec.checks++
       }
       rec.max_abs_from_raw=Math.max(rec.max_abs_from_raw,...desired.map(t=>Math.abs(t-code/K)));
       rec.max_abs_from_projected=Math.max(rec.max_abs_from_projected,...current.map(t=>Math.abs(t-code/K)))
    }
 }
 let mergedCodes=[],joint={groups:0,infeasible:0,tests:0,flips:0,max_abs:0};
 for(let {l,h,all,guards}of Object.values(merged)){
    joint.groups++;
    if(l>h){joint.infeasible++;continue}
    let a=Math.min(...all),b=Math.max(...all),q=Math.min(h,Math.max(l,Math.round(15*(a+b)/2)));
    mergedCodes.push(q);
    let loss=t=>Math.max(Math.abs(a*15-t),Math.abs(b*15-t));
    for(let d=l;d<=h;d++)need(loss(q)<=loss(d),'minimax');
    joint.max_abs=Math.max(joint.max_abs,loss(q)/15);
    for(let [cost,above]of guards)for(let s of [-1,0,1]){
       joint.tests++;joint.flips+=+(((q+s)*(cost+1)>=cost*15)!==above)
    }
 }
 let mw=Uint8Array.from({length:mergedCodes.length/2},(_,i)=>mergedCodes[2*i]*16+mergedCodes[2*i+1]);
 joint.shared_bytes=mw.length;joint.shared_hash=digest(mw);
 const rows=Object.values(merged),mask=new Uint8Array(64),stream=[];
 let cursor=0,hits=0,checks=0,miss=0;
 for(let [i,row]of rows.entries()){
    if(row.l<=row.h)stream.push(mergedCodes[cursor++]);
    else{
      mask[i>>3]|=1<<(i&7);hits++;
      need(row.guards.some(a=>row.guards.some(b=>a[0]===b[0]&&a[1]!==b[1])),'size conflict');
      for(let z=0;z<3;z++)stream.push(codes[z*512+i])
    }
 }
 need(stream.length%2===0&&rows.length===512,'mixed');
 const mixed=Uint8Array.from([...mask,...Array.from({length:stream.length/2},(_,i)=>stream[i*2]*16+stream[i*2+1])]);
 cursor=0;
 for(let [i,row]of rows.entries()){
    let exceptional=mixed[i>>3]>>(i&7)&1;
    for(let [j,[cost,above]]of row.guards.entries()){
      let at=cursor+(exceptional?j>>2:0),c=mixed[64+(at>>1)]>>(at&1?0:4)&15;
      for(let s of [-1,0,1]){checks++;miss+=+(((c+s)*(cost+1)>=cost*15)!==above)}
    }
    cursor+=exceptional?3:1
 }
 need(cursor===stream.length,'coverage');
 joint.mixed={bytes:mixed.length,checks,miss,exceptions:hits,hash:digest(mixed)};
 let wire=Uint8Array.from({length:codes.length/2},(_,i)=>16*codes[2*i]+codes[2*i+1]);
 return {hex_count:Object.keys(raw).length,packet_bytes:body.length,frame_bytes:encoded,summary_matches,
    bank_columns:Object.keys(used).length,blocks:g.cells.length,labels_read:0,automatic_admissions:report.admitted,
    pairs,rawFlips,projectedFlips,brittle,rawAcross,inconsistent,joint,versions,nibble_codes:codes.length,nibble_bytes:wire.length,nibble_sha256:digest(wire)}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(gridStudy(map,read))+'\n',{flag:'wx'});
