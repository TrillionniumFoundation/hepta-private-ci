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
function studyScores(map,read){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(map)))==='215fa98c9c307989ac0972a4bb8ecab379f5f079db0d254a0253d6a40c5dfdae','selection');
 const table=[["forward-137-16",2430,2431,9992,9991],["forward-137-4",2432,2433,9996,9995],["forward-311-16",2434,2435,10000,9999],["forward-311-4",2436,2437,10004,10003],["forward-557-16",2438,2439,10008,10007],["forward-557-4",2440,2441,10012,10011],["head-137-16",2442,2443,10016,10015],["head-137-4",2444,2445,10020,10019],["head-311-16",2446,2447,10024,10023],["head-311-4",2448,2449,10028,10027],["head-557-16",2450,2451,10032,10031],["head-557-4",2452,2453,10036,10035],["keep-137-4",2454,2455,10040,10039],["keep-311-4",2456,2457,10044,10043],["keep-557-4",2458,2459,10048,10047],["same_site_bp-137-16",2460,2461,10053,10052],["same_site_bp-137-4",2462,2463,10057,10056],["same_site_bp-311-16",2464,2465,10061,10060],["same_site_bp-311-4",2466,2467,10065,10064],["same_site_bp-557-16",2468,2469,10069,10068],["same_site_bp-557-4",2470,2471,10073,10072],["shuffled-137-16",2472,2473,10077,10076],["shuffled-137-4",2474,2475,10081,10080],["shuffled-311-16",2476,2477,10085,10084],["shuffled-311-4",2478,2479,10089,10088],["shuffled-557-16",2480,2481,10093,10092],["shuffled-557-4",2482,2483,10097,10096]];
 let records=0,bytes=0,maxDevError=0;
 function loadOne(tag){let h=map[tag],raw=checked(read(h),h);records++;bytes+=raw.length;return raw}
 const des=loadOne('R9986'),d=JSON.parse(utf(des)),s=JSON.parse(utf(loadOne('R9987')));
 need(digest(des)===s.design_sha256,'protocol anchor');
 const counts=d.train_histogram;
 need(counts.length===72&&counts.every(t=>t>0)&&counts.reduce((s,t)=>s+t)===4984,'histogram');
 const bias=counts.map(t=>Math.log(t/4984));
 const size=d.full_parameters,editable=d.eligible_parameters;
 need(size===1016475200&&editable===4980736,'scope');
 function score(t,cal,n){
    const logits=t.scores.arr,y=t.labels.arr;
    need(y.length===n&&logits.length===72*n&&Number.isFinite(cal)&&cal>=0,'data');
    const losses=[0,0,0,0],correct=[0,0,0,0];
    for(let i=0;i<n;i++){
       const truth=y[i],offset=i*72;
       need(Number.isInteger(truth)&&truth>=0&&truth<72,'label');
       let mean=0,variance=0;
       for(let j=0;j<72;j++)mean+=logits[offset+j]/72;
       for(let j=0;j<72;j++)variance+=(logits[offset+j]-mean)**2/72;
       const scale=1/Math.sqrt(1+variance);
       let baseline=-1;
       for(let p=0;p<4;p++){
          let factor=[1,cal,scale,0][p];
          const value=j=>factor*logits[offset+j]+((p===1||p===3)?bias[j]:0);
          let winner=0,m=value(0);
          for(let j=1;j<72;j++){let z=value(j);if(z>m){winner=j;m=z}}
          if(p===0)baseline=winner;
          if(p===2)need(winner===baseline,'positive scaling');
          let total=0;for(let j=0;j<72;j++)total+=Math.exp(value(j)-m);
          losses[p]+=Math.log(total)+m-value(truth);
          correct[p]+=+(truth===winner);
       }
    }
    const obj=k=>({nll:losses[k]/n,top1:correct[k]/n});
    return {raw:obj(0),secondary:obj(1),authored:obj(2),training_prior:obj(3),uniform:{nll:Math.log(72)}};
 }
 let splits={},items={},traces={},arms={};
 for(let [key,pc,pd,rf,rd] of table){
   const fit=JSON.parse(utf(loadOne('R'+rf))),dev=JSON.parse(utf(loadOne('R'+rd)));
   need(fit.sha256===dev.weights_sha256&&dev.cell===key&&key===fit.method+'-'+fit.seed+'-'+fit.steps,'arm');
   need(fit.full_parameters===size&&fit.eligible_parameters===editable,'scope');
   const cmp=s.candidates[fit.method+'-'+fit.seed].find(t=>t.cell===key);
   need(JSON.stringify(cmp)===JSON.stringify(dev),'sealed record');
   const split=(i,mode,n)=>{
      const raw=loadOne('P'+i);
      if(mode==='dev')need(digest(raw)===dev.dev_score_sha256,'score identity');
      const t=unpack(raw).tensors;
      let ids=digest(t.ids.data)+digest(t.labels.data);
      if(splits[mode])need(splits[mode]===ids,'aligned records');else splits[mode]=ids;
      return score(t,dev.secondary.multiplier,n);
   };
   const a=split(pd,'dev',1147),b=split(pc,'cold',1311);
   for(let name of ['raw','secondary'])for(let index of ['nll','top1']){
      let actual=a[name][index],want=(name==='raw'?dev.raw:dev.secondary.dev)[index];
      maxDevError=Math.max(maxDevError,Math.abs(actual-want));
   }
   const changed=Object.values(fit.changed).reduce((x,y)=>x+y,0);
   need(changed<=editable,'changed');
   const rms=Math.sqrt(Object.values(fit.delta_frobenius).reduce((x,y)=>x+y*y,0));
   items[key]={cell:key,R:[rf,rd],P:[pd,pc],changed,delta_norm:rms,
      examples:fit.examples,unique:fit.unique_examples,dev:a,cold:b};
   const input=fit.seed+'-'+fit.steps;
   if(traces[input])need(traces[input]===fit.input_index_sha256,'input sequences');
   else traces[input]=fit.input_index_sha256;
 }
 for(let arm of d.arms){
   let out={};
   for(let name of ['raw','secondary','authored']){
     let rows=[];
     for(let seed of d.seeds){
       const key=arm+'-'+seed,mode=name==='authored'?'raw':name;
       const pick=s.picks[key][mode];
       const best=s.candidates[key].map(t=>items[t.cell]).sort((a,b)=>a.dev[mode].nll-b.dev[mode].nll||a.examples-b.examples)[0];
       need(pick===best.cell,'selection');
       rows.push(items[pick]);
     }
     const mean=(scope,k)=>rows.reduce((s,t)=>s+t[scope][name][k],0)/rows.length;
     out[name]={chosen:rows.map(t=>t.cell),dev_nll:mean('dev','nll'),cold_nll:mean('cold','nll'),
       dev_top1:mean('dev','top1'),cold_top1:mean('cold','top1'),joint_4_1:rows.filter(r=>Math.max(r.dev[name].nll,r.cold[name].nll)<=4.1).length};
   }
   arms[arm]=out;
 }
 let first=Object.values(items)[0];
 return {records,bytes,size,editable,fraction:editable/size,dev_check_max_error:maxDevError,
    n_dev:1147,n_cold:1311,classes:72,arms,uniform:first.cold.uniform,prior:first.cold.training_prior,items:Object.values(items)};
}

const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(studyScores(map,read))+'\n',{flag:'wx'});
