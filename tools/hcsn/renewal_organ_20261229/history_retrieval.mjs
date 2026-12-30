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
 total+=size;if(total>66000000)throw Error('aggregate');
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
  if(!/^[a-z0-9_./-]+\.npy$/i.test(t.name))throw Error('not an array');
  let x=parseNPY(raw);result[t.name.slice(0,-4)]=x;words+=x.arr?.length??0;
 }
 return {tensors:result,words};
}
const CRC=Array.from({length:256},(_,i)=>{for(let m=0;m<8;m++)i=(i>>>1)^(i&1?0xedb88320:0);return i});
// Only the single LZMA2 block used in these sealed XZ files. Hash both layers.
function boundedXZ(data,expected){
 need(expected>0&&expected<=48000000&&data.length<8000000,'xz size');
 need([253,55,122,88,90,0].every((v,i)=>v===data[i]),'xz magic');
 let off=12;
 const out=new Uint8Array(expected),blockEnd=off+4*(1+data[off]);
 need(data[off+1]===0&&data[off+2]===33&&data[off+3]===1,'xz filter');off=blockEnd;
 let used=0,base=0,model=null,lc=0,lp=0,pb=0,prior=0,rep=[0,0,0,0],state=0;
 const probs=n=>new Uint16Array(n).fill(1024);
 function initialize(){
    model={match:probs(192),rep:probs(12),g0:probs(12),g1:probs(12),g2:probs(12),short:probs(192),
      literals:probs(768<<(lc+lp)),len:probs(520),rlen:probs(520),dist:probs(256),footer:probs(128),align:probs(16)};
    state=0;rep=[0,0,0,0]
 }
 const read16=()=>data[off++]*256+data[off++];
 while(off<data.length){
    let control=data[off++];if(control===0)break;
    need(control>=128||control===1||control===2,'xz control');
    let count=((control&31)<<16)+read16()+1;
    if(control<128)count-=control<<16;
    let target=used+count;need(target<=expected,'xz output');
    if(control===1||control>=224)base=used;
    if(control<128){
       need(off+count<=data.length,'raw');out.set(data.subarray(off,off+count),used);used=target;off+=count;continue
    }
    let size=read16()+1;
    if(control>=192){
       let n=data[off++];lc=n%9;n=Math.floor(n/9);lp=n%5;pb=Math.floor(n/5);
       need(lc+lp<=4&&pb<=4,'xz properties')
    }
    if(control>=160)initialize();
    let end=off+size;need(model&&end<=data.length&&size>=5&&data[off++]===0,'xz range');
    let range=4294967295,code=0;for(let j=0;j<4;j++)code=code*256+data[off++];
    const norm=()=>{if(range<16777216){need(off<end,'range exhausted');range*=256;code=code*256+data[off++]}};
    const bit=(table,i)=>{
       norm();let p=table[i],t=(range>>>11)*p;
       if(code<t){range=t;table[i]=p+((2048-p)>>5);return 0}
       code-=t;range-=t;table[i]=p-(p>>5);return 1
    };
    const tree=(p,b,n)=>{let m=1;for(let i=0;i<n;i++)m=2*m+bit(p,b+m);return m-(1<<n)};
    const reverse=(p,b,n)=>{let m=1,t=0;for(let i=0;i<n;i++){let a=bit(p,b+m);m=2*m+a;t+=a<<i}return t};
    const length=(p,j)=>!bit(p,0)?2+tree(p,2+j*8,3):!bit(p,1)?10+tree(p,130+j*8,3):18+tree(p,258,8);
    while(used<target){
       let pos=used-base,j=pos&((1<<pb)-1),ix=16*state+j;
       if(!bit(model.match,ix)){
          let prev=pos?out[used-1]:0,b=768*(((pos&((1<<lp)-1))<<lc)+(prev>>(8-lc))),p=model.literals,sym=1;
          if(state>=7){
             need(rep[0]<pos,'literal distance');let v=out[used-rep[0]-1];
             while(sym<256){let mv=(v>>7)&1;v*=2;let z=bit(p,b+sym+(1+mv)*256);sym=sym*2+z;if(z!==mv)break}
          }
          while(sym<256)sym=sym*2+bit(p,b+sym);
          out[used++]=sym-256;
          state=state<4?0:state<10?state-3:state-6;continue
       }
       let n=0;
       if(bit(model.rep,state)){
          if(!bit(model.g0,state)){
             if(!bit(model.short,ix)){state=state<7?9:11;n=1}
          }else{
             let index=!bit(model.g1,state)?1:!bit(model.g2,state)?2:3;
             let v=rep[index];for(let i=index;i>0;i--)rep[i]=rep[i-1];rep[0]=v
          }
          if(!n){n=length(model.rlen,j);state=state<7?8:11}
       }else{
          n=length(model.len,j);state=state<7?7:10;
          let slot=tree(model.dist,64*Math.min(n-2,3),6),d=slot;
          if(slot>=4){
             let nbits=(slot>>1)-1;d=(2+(slot&1))*2**nbits;
             if(slot<14)d+=reverse(model.footer,d-slot-1,nbits);
             else{
                let codeBits=0;
                for(let k=0;k<nbits-4;k++){norm();range>>>=1;codeBits*=2;if(code>=range){code-=range;codeBits++}}
                d+=16*codeBits+reverse(model.align,0,4)
             }
          }
          rep[3]=rep[2];rep[2]=rep[1];rep[1]=rep[0];rep[0]=d
       }
       need(rep[0]<pos&&used+n<=target,'xz copy');
       let from=used-1-rep[0];for(let k=0;k<n;k++)out[used++]=out[from++]
    }
    norm();need(off===end&&code===0,'xz block terminal')
 }
 need(used===expected,'xz result');return out
}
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

function retrievalStudy(map,read){
 let r={},h={},f=i=>checked(read(map['P'+i]),map['P'+i]);
 for(let [k,oid]of Object.entries(map))if(k[0]==='R'){
   let z=checked(read(oid),oid);r[k.slice(1)]=JSON.parse(utf(z));h[k.slice(1)]=digest(z)
 }
 const totals={bytes:0,parts:0,zipBytes:0,archives:0,entries:0,observed:0,queries:0};
 const A=f(2392),category=unpack(A).tensors;
 need(digest(A)===r[299].ranks_sha&&r[299].all_query_rows===964,'categories');
 const metrics={},stored={},unique={},scores={};
 function measure(name,rows,ref,family){
    const v=rows.arr;
    need(rows.dims.join(',')==='2,964,3'&&rows.k==='<i2'&&v.every(a=>a>=1&&a<=964),'ranks '+name);
    const digit=(k,limit)=>v.reduce((n,x,j)=>n+((j%3===k&&x<=limit)?1:0),0);
    let vals={strict_R1:digit(0,1),title_R1:digit(1,1),strict_R5:digit(0,5),strict_R10:digit(0,10)};
    for(let k in vals)need(Math.abs(vals[k]/1928-ref[k])<1e-12,'score '+name+'/'+k);
    let t=metrics[family]??={runs:0,rows:0,strict:0,top5:0,top10:0};
    t.runs++;t.rows+=1928;t.strict+=vals.strict_R1;t.top5+=vals.strict_R5;t.top10+=vals.strict_R10;
    let digestRanks=digest(rows.data);(unique[family]??=new Set()).add(digestRanks);
    scores[name]=digestRanks;totals.observed++;totals.queries+=1928
 }
 let init=unpack(f(2391)).tensors;
 for(let [name,t]of Object.entries(init))measure('startup/'+name,t,r[295].metrics[name],'startup');
 for(let [i,start]of [[292,10290],[278,10269],[284,10274],[281,10271],[288,10276],[298,10304]]){
   let q=i===298?300:i+1;let m=r[i],buf=new Uint8Array(m.delivery_bytes||m.zip_bytes),position=0;
   for(let [j,u]of m.chunks.entries()){
      let d=f(start+j);need(d.length===u.size&&digest(d)===u.sha256,'fragment');
      buf.set(d,position);totals.parts++;position+=d.length
   }
   need(position===buf.length,'size');totals.bytes+=position;
   if(m.delivery_encoding)need(m.delivery_encoding==='xz'&&digest(buf)===m.delivery_sha256,'delivery');
   let raw=m.delivery_encoding?boundedXZ(buf,m.zip_bytes):buf;
   need(raw.length===m.zip_bytes&&digestLarge(raw)===m.zip_sha256,'zip hash');totals.archives++;totals.zipBytes+=raw.length;
   let table=central(raw),arch={},series;
   if(i===292||i===298){
      need(m.files===table.length&&r[i-1].sha256===m.zip_sha256,'count')
   }
   for(let t of table){
      totals.entries++;
      if((i===292||i===298)&&!(/^(?:states\/|(?:short|warm)\/(?:cold_ranks\.npz|results\.json|seal\.json)$)/.test(t.name)))continue;
      let u=raw.subarray(t.off,t.off+t.length);
      let data=t.m===8?inflate(u,t.size,t.crc):u.slice(),hash=digest(data);
      if(i!==292&&i!==298)need((m.members||m.files)[t.name]===hash,'file '+i);
      arch[t.name]=hash;
      if(t.name.startsWith('states/'))need(t.name.split('/')[1].split('.')[0]===hash,'state');
      if(/(?:cold_ranks|cold-\d+)\.npz$/.test(t.name)){
         series=unpack(data).tensors;
         need(hash===(r[q].rank_sha||r[q].ranks_sha),'rank '+i);
      }
   }
   if(i===288){
      need(arch['progress.json']===h[289]&&r[289].incomplete&&!r[289].test_data_access_in_this_audit,'stage');continue
   }
   if(i===292||i===298){
      let prefix=m.panel+'/';
      need(arch[prefix+'results.json']===h[q]&&arch[prefix+'seal.json']===h[q+1],'result');
      let seals=new Set(Object.values(arch));
      for(let [key,t]of Object.entries(series)){
         let [family,seed,step]=key.split('/');
         need(seals.has(r[q+1][key].sha256),'state copy');
         measure(key,t,r[q].scores[key],family+'/'+step);
         if(i===292){
            let c=category[key].arr;need(c.length===1928,'side array');
            let n=c.reduce((s,v)=>s+(v===1?1:0),0);
            need(Math.abs(n/1928-r[299].scores[key].image_weighted)<1e-12,'category score');
            const rec=metrics[family+'/'+step];rec.correct_category=(rec.correct_category||0)+n
         }
      }
   }else{
      let seconds={278:120,281:1800,284:600}[i],id='hybrid/'+seconds;
      need(arch['outcome-'+seconds+'.json']===h[q]&&arch['seal-'+seconds+'.json']===h[q+1],'hybrid');
      for(let [key,t]of Object.entries(series)){
         let ref=r[q+1][key];need(arch[key+'/'+ref.state]===ref.hash,'selected');
         measure(id+'/'+key,t,r[q].scores[key],id)
      }
   }
 }
 for(let [k,v]of Object.entries(metrics))v.distinct_rank_tables=unique[k].size;
 let matched=0;
 for(let seed of ['109','271','463'])matched+=+(scores['hybrid/600/'+seed]===scores['hybrid/1800/'+seed]);
 return {totals,metrics,matching_600_1800s_ranks:matched}
}
const [input,cache,target]=process.argv.slice(2);
function read(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid id');
 const p=join(cache,oid),s=lstatSync(p);
 if(!s.isFile()||s.isSymbolicLink()||s.size>2625000)throw Error('invalid size or file');
 return readFileSync(p).toString('base64');
}

const map=JSON.parse(readFileSync(input,'utf8'));
writeFileSync(target,JSON.stringify(retrievalStudy(map,read))+'\n',{flag:'wx'});
