// A read-only independent CPU implementation. No imported project code or third-party packages.
import {readFileSync,writeFileSync,lstatSync} from "node:fs";
import {join} from "node:path";
const checked=(function receipt(raw, oid, jsonl){
 const abc='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
 const buf=new Uint8Array((raw.length>>2)*3);
 let value=0,n=0,num=0;
 for(const c of raw){if(c==='=')break;const i=abc.indexOf(c);if(i<0)throw new Error('base64');value=value<<6|i;n+=6;if(n>=8)buf[num++]=value>>(n-=8)}
 const data=buf.subarray(0,num);
 const label='blob '+num+'\0',total=label.length+num;
 const wire=new Uint8Array((total+72)&~63);
 for(let k=0;k<label.length;k++)wire[k]=label.charCodeAt(k);
 wire.set(data,label.length);wire[total]=128;
 const dv=new DataView(wire.buffer);dv.setUint32(wire.length-4,total*8);
 const state=new Int32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]);
 const word=new Int32Array(80);
 for(let pos=0;pos<wire.length;pos+=64){
  for(let j=0;j<16;j++)word[j]=dv.getUint32(pos+4*j);
  for(let j=16;j<80;j++){let v=word[j-3]^word[j-8]^word[j-14]^word[j-16];word[j]=(v<<1)|(v>>>31)}
  let [a,b,c,d,e]=state;
  for(let j=0;j<80;j++){
   const term=j<20?((b&c)|((~b)&d))+0x5a827999:j<40?(b^c^d)+0x6ed9eba1:j<60?((b&c)|(c&d)|(b&d))+0x8f1bbcdc:(b^c^d)+0xca62c1d6;
   let z=(((a<<5)|(a>>>27))+term+e+word[j])|0;
   e=d;d=c;c=(b<<30)|(b>>>2);b=a;a=z;
  }
  state[0]+=a;state[1]+=b;state[2]+=c;state[3]+=d;state[4]+=e;
 }
 if(Array.from(state,x=>(x>>>0).toString(16).padStart(8,'0')).join('')!==oid)throw Error('Git identity');
return data;}),central=a=>{let dv=new DataView(a.buffer,a.byteOffset,a.byteLength),u=i=>dv.getUint16(i,true),U=i=>dv.getUint32(i,true),j=a.length-22;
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
 let raw=String.fromCharCode(...v.slice(10,10+len)),h=/^\{'descr': '(<f4|<f8|<i8|<i4|<u4|<U\d+|\|b1|\|u1)', 'fortran_order': (False|True), 'shape': \(([\d ,]*)\), \}\s*$/.exec(raw);
 if(!h||h[2]!=='False')throw Error("numeric structure");
 let dims=h[3].split(',').map(z=>z.trim()).filter(Boolean).map(Number);
 let n=dims.reduce((a,b)=>a*b,1),k=h[1],step=k.startsWith('<U')?Number(k.slice(2))*4:Number(k.slice(2));
 if(10+len+n*step!==v.length)throw Error('payload');
 let data=v.slice(10+len),arr=null;
 if(k=='<f4')arr=new Float32Array(data.buffer);
 if(k=='<f8')arr=new Float64Array(data.buffer);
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
function digest(data){
 const H=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
 const K=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
 0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
 0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
 0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
 0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
 0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
 0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
 0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
 if(data.length>32000000)throw Error('digest limit');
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

function need(v,s){if(!v)throw Error(s)}
const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
const same=(a,b,s)=>need(a.length===b.length&&a.every((v,j)=>v===b[j]),s);
const logitsToOutput=(values,labels,K)=>{
 const N=labels.length;
 need(values.length===N*K,'class count');
 let ll=0,n=0;
 const winners=new Uint8Array(N),hit=new Uint8Array(N);
 for(let i=0;i<N;i++){
   let t=i*K,b=0,s=0;
   for(let k=1;k<K;k++)if(values[t+k]>values[t+b])b=k;
   let u=values[t+b];
   for(let k=0;k<K;k++)s+=Math.exp(values[t+k]-u);
   ll+=Math.log(s)+u-values[t+labels[i]];
   winners[i]=b;hit[i]=b===labels[i]?1:0;n+=hit[i];
 }
 need(Number.isFinite(ll),'finite NLL');
 return {hit,winners,accuracy:n/N,loss:ll/N};
};
function paired(a,b){
 let wins=0,losses=0,different=0;
 for(let i=0;i<a.hit.length;i++){
  if(a.hit[i]&&!b.hit[i])wins++;
  if(!a.hit[i]&&b.hit[i])losses++;
  if(a.winners[i]!==b.winners[i])different++;
 }
 // Two-tailed exact binomial p for discordance. At most 1,000 paired items.
 const n=wins+losses;
 let term=2**-n,sum=term;
 for(let i=1;i<=Math.min(wins,losses);i++){term*=((n+1-i)/i);sum+=term}
 return {wins,losses,different,uncorrected_p:Math.min(2*sum,1)};
}
function source(map,reader){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(map)))==='4cf69a30d3bd740c1648ce2e6aaf9d078116ef862bdca2c5527feab7a2032c42','rank binding');
 const bytes=key=>{let b=map[key];return checked(reader(b),b)};
 const raw=i=>bytes('P'+i);
 const record=i=>JSON.parse(utf(bytes('R'+i)));
 const byhash=(lo,hi)=>{
   let m=new Map();
   for(let i=lo;i<=hi;i++){
     const b=raw(i),s=digest(b);
     need(!m.has(s),'hash reuse');
     m.set(s,{...unpack(b),size:b.length,i});
   }
   return h=>{let p=m.get(h);need(p,'checkpoint SHA-256');m.delete(h);return p};
 };
 return {map,raw,record,byhash,bytes};
}
function restore(j,io,m){
 const {map,raw,record}=io;
 const src=record(18007).datasets[j];
 const lo=j===0?10074:10093,hi=j===0?10092:10116;
 need(src.parts.length===hi-lo+1&&src.dataset===m.dataset&&src.size_bytes<20000000,'chart');
 let buf=new Uint8Array(src.size_bytes),start=0;
 for(let i=lo;i<=hi;i++){
   const t=src.parts[i-lo],z=raw(i);
   need(t.index===i-lo&&map['P'+i]===t.git_blob_sha&&z.length===t.size_bytes&&digest(z)===t.sha256,'part');
   buf.set(z,start);start+=z.length;
 }
 need(start===buf.length&&digest(buf)===src.sha256&&src.sha256===m.features_sha256,'restored');
 return {...unpack(buf),size:buf.length,sha256:src.sha256,part_count:src.parts.length};
}
function linear_logits(x,K,p){
 const rows=x.length/(64*17);
 const logits=new Float64Array(rows*K);
 same(p.coef.dims,[K,64],'linear head shape');
 for(let i=0;i<rows;i++)for(let k=0;k<K;k++){
  let z=p.intercept.arr[k];
  for(let v=0;v<64;v++)z+=p.coef.arr[k*64+v]*x[(i*17+16)*64+v];
  logits[i*K+k]=z;
 }
 return logits;
}
function pairtotals(a,b){
 return a.reduce((q,x,i)=>{let v=paired(x,b[i]);return [q[0]+v.wins,q[1]+v.losses,q[2]+v.different]},[0,0,0]);
}
function combo(list,labels,K){
 const x=new Float64Array(labels.length*K);
 for(let v of list)for(let i=0;i<x.length;i++)x[i]+=v[i]/list.length;
 return logitsToOutput(x,labels,K);
}

// Independent real-arithmetic evaluation of the published FullHX dynamics.
// Width-major traversal, CPU Float64 accumulation, inputs and operator tables rounded to Float32.
// No JAX, no execution of historical files. Perturbations do not retrain weights.
function gates(table){
 const s=k=>Math.fround(table[k].arr[0]);
 const epsilon=s("epsilon_scaled"),limit=s("risk_limit"),Rend=s("risk_end"),Rrate=s("risk_tail_rate"),
       Dlimit=s("call_distance_limit"),scale=s("diffusion_scale"),Cend=s("call_end"),Crate=s("call_tail_rate");
 function cubic(x,y,z,m,n){return y+(z-y)*(3-2*x)*x*x+x*(1-x)*((1-x)*m-x*n)}
 function basis(coef,d,end,slope){
   const c=Float32Array.from(table[coef].arr),N=c.length/4,h=s(d);
   need(N===4096&&h>0,"spline shape");
   return v=>{
     const i=Math.min(N-1,Math.max(0,Math.floor(v/h))),t=(v-i*h)/h;
     return cubic(t,c[i+3*N],i+1===N?end:c[i+1+3*N],h*c[i+2*N],h*(i+1===N?slope:c[i+1+2*N]));
   };
 }
 const y0=Math.fround(table.risk_coeff.arr[3*4096]),m0=Math.fround(table.risk_coeff.arr[2*4096]);
 const R=basis('risk_coeff','risk_step',Rend,-Rend*Rrate),C=basis('call_coeff','call_step',Cend,Crate*(1-Cend)*(scale+Dlimit));
 function risk(z){
   const u=Math.abs(z);
   const v=u<epsilon?cubic(u/epsilon,1,y0,0,epsilon*m0):
           u>limit?Rend*Math.exp(Rrate*(limit-u)):R(u-epsilon);
   return z<0?v/2:1-v/2;
 }
 function call(z){
   if(z>=0)return 0;
   const d=-z*scale;
   return d>Dlimit?1-(1-Cend)*Math.exp(-Crate*(d-Dlimit)):C(Math.log1p(-z));
 }
 function ordinary(z){return .5+.5*z*Math.abs(z)/(1+z*z)}
 function alt(z){return z<0?z*z/(1+z*z):0}
 return {risk,call,ordinary,alt};
}
function recurrent(p,g,x,linear,K,N){
 const W=p.out.dims[0],T=17,U=64,dim=U+1;
 const A=f=>Float64Array.from({length:W},(_,j)=>f(j));
 const sig=x=>1/(1+Math.exp(-x));
 const V=Object.fromEntries(Object.entries(p).map(([name,t])=>[name,t.arr]));
 const {inp,boundary_weights:bd,candidate_weights:cd,recurrent:rec,out,bias,boundary}=V;
 need(inp.length===W*dim&&rec.length===W*W&&out.length===K*W&&x.length===N*T*U,'operator shape');
 const fast=A(j=>Math.exp(-1/(.2+4.8*sig(V.tau_fast[j])))),slow=A(j=>Math.exp(-1/(2+98*sig(V.tau_slow[j]))));
 const regen=A(j=>4*sig(V.regen[j])),recover=A(j=>6*sig(V.recover[j])),call=A(j=>2*sig(V.call[j]));
 const feedback=A(j=>Math.tanh(V.memory_feedback[j])),rf=A(j=>Math.tanh(V.read_fast[j])),rs=A(j=>Math.tanh(V.read_slow[j]));
 const B=new Float64Array(W*T),D=new Float64Array(W*T),C=new Float64Array(W*T);
 const xx=new Float64Array(W),yy=xx.slice(),mm=xx.slice(),Q=xx.slice(),A0=xx.slice(),F=xx.slice(),R=xx.slice(),rd=xx.slice(),wr=xx.slice();
 const modes=['full','clear_store','last_only','gate_swap','reverse_local'];
 const predictions=Object.fromEntries(modes.map(name=>[name,new Float64Array(K*N)]));
 const dt=Math.log(2);
 for(let n=0;n<N;n++){
  B.fill(0);D.fill(0);C.fill(0);
  for(let t=0;t<T;t++){
   const start=(n*T+t)*U,z=t*W;
   for(let i=0;i<dim;i++){
     const u=i===U?dt:x[start+i],offset=i*W;
     for(let j=0;j<W;j++){B[z+j]+=u*bd[offset+j];D[z+j]+=u*inp[offset+j];C[z+j]+=u*cd[offset+j]}
   }
  }
  for(let mode=0;mode<modes.length;mode++){
   xx.fill(0);yy.fill(0);mm.fill(0);
   const risk=mode===3?g.ordinary:g.risk,option=mode===3?g.alt:g.call;
   for(let t=mode===2?T-1:0;t<T;t++){
    let z=(mode===4&&t<T-1?T-2-t:t)*W;
    for(let j=0;j<W;j++){
      let h=boundary[j]+B[z+j]+feedback[j]*mm[j],u=xx[j]-h;
      Q[j]=risk(u);A0[j]=option(u);rd[j]=risk(-h);wr[j]=rd[j]*option(h);R[j]=0;
    }
    for(let i=0;i<W;i++){
      let q=2*Q[i]-1;
      for(let j=0;j<W;j++)R[j]+=q*rec[i*W+j];
    }
    for(let j=0;j<W;j++){
      let drive=3*Math.tanh(D[z+j]+R[j]+bias[j]);
      xx[j]=fast[j]*xx[j]+(1-fast[j])*(call[j]*A0[j]+regen[j]*Q[j]-yy[j]+drive);
      yy[j]=slow[j]*yy[j]+(1-slow[j])*recover[j]*Q[j];
      if(t===T-1)F[j]=rd[j]*mm[j]+rf[j]*Math.tanh(xx[j])+rs[j]*Math.tanh(yy[j]);
      if(mode!==1)mm[j]+=wr[j]*(Math.tanh(C[z+j]+xx[j])-mm[j]);
    }
   }
   let dest=predictions[modes[mode]];
   for(let k=0;k<K;k++){
     let v=V.out_bias[k]+(linear?linear[n*K+k]:0);
     for(let j=0;j<W;j++)v+=F[j]*out[j*K+k];
     dest[n*K+k]=v;
   }
  }
 }
 return predictions;
}

function probe(j,io,progress=()=>{}){
 const {record,raw,byhash}=io;
 const m=record(j?18003:17998),r=record(j?18004:17999),contrasts=record(18001).contrasts.filter(t=>t.dataset===m.dataset);
 const F=restore(j,io,m),a=F.tensors,K=j?10:4;
 need(m.dataset===r.dataset&&r.complete&&r.features_sha256===F.sha256&&r.runs.length===50&&contrasts.length===16,'experiment');
 const parameters=byhash(829+51*j,879+51*j),predictions=byhash(1311+50*j,1360+50*j);
 let stats={objects:F.part_count,bytes:F.size,numeric:F.words,arrays:Object.keys(F.tensors).length};
 const add=o=>{stats.objects++;stats.bytes+=o.size;stats.numeric+=o.words;stats.arrays+=Object.keys(o.tensors).length;return o};
 const p=add(parameters(r.linear_reference.checkpoint_sha256)),L={},output={};
 need(p.words===r.linear_reference.parameter_count,'linear size');
 let err={accuracy:0,loss:0,linear_loss:0,forward_max:0,forward_predictions:0,changed_by_roundoff:0,forward_logits:0};
 const splits=['validation','test','corrupted_test'],g=gates(unpack(raw(2949)).tensors);
 for(let name of ['train',...splits]){
   const x=a[name+'_x'],n=name==='train'?2000:name==='validation'?500:1000,Y=a[name+'_y'].arr;
   same(x.dims,[n,17,64],'features');same(a[name+'_dt'].dims,[n,17],'intervals');same(a[name+'_y'].dims,[n],'labels');
   need(a[name+'_dt'].arr.every(d=>d===1),'unit delta');
   same(Y,m.selection[name==='corrupted_test'?'test':name].map(v=>v.label),'selection');
   need(Y.every(y=>y>=0&&y<K),'label range');
   const logits=linear_logits(x.arr,K,p.tensors),v=logitsToOutput(logits,Y,K),t=r.linear_reference.metrics[name];
   need(v.accuracy===t.accuracy,'linear accuracy');
   err.linear_loss=Math.max(err.linear_loss,Math.abs(v.loss-t.loss));
   L[name]={logits,v};output[name]={accuracy:v.accuracy,loss:v.loss};
 }
 const regimes=['dynamic_head','linear_plus_dynamic'],kinds=['full_hx','ordinary_c1','same_call_sigmoid','gru','transformer'];
 const changes=['clear_store','last_only','gate_swap','reverse_local'];
 const all={},counts={};
 for(const run of r.runs){
   let {seed,regime,kind}=run;
   need(kinds.includes(kind)&&regimes.includes(regime)&&Number.isInteger(seed)&&seed>=11&&seed<=15,'grid');
   let ck=add(parameters(run.checkpoint_sha256)),pred=add(predictions(run.prediction_sha256));
   need(ck.words===run.trainable_parameters&&Object.values(ck.tensors).every(t=>t.k==='<f4'),'checkpoint');
   counts[kind]=ck.words;
   need(run.history.at(-1).step===300,'training record');
   for(let name of splits){
     let x=a[name+'_x'].arr,Y=a[name+'_y'].arr,n=Y.length;
     let z=pred.tensors[name];
     same(z.dims,[n,K],'outputs');
     let v=logitsToOutput(z.arr,Y,K),orig=run.metrics[name];
     err.accuracy=Math.max(err.accuracy,Math.abs(v.accuracy-orig.accuracy));
     err.loss=Math.max(err.loss,Math.abs(v.loss-orig.loss));
     all[[regime,kind,seed,name]]={logits:z.arr,v};
     if(kind==='full_hx'){
       let yh=recurrent(ck.tensors,g,x,regime===regimes[1]?L[name].logits:null,K,n);
       for(let l=0;l<z.arr.length;l++)err.forward_max=Math.max(err.forward_max,Math.abs(z.arr[l]-yh.full[l]));
       err.forward_predictions+=n;err.forward_logits+=K*n;
       const vh=logitsToOutput(yh.full,Y,K);
       err.changed_by_roundoff+=paired(v,vh).different;
       for(let mode of ['full',...changes])all[[regime,mode,seed,name]]={logits:yh[mode],v:logitsToOutput(yh[mode],Y,K)};
     }
   }
   if(kind==='full_hx')progress([m.dataset,regime,seed,err.forward_max]);
 }
 need(err.loss<1e-10&&err.accuracy===0&&err.linear_loss<1e-5&&err.forward_max<1e-3,'replay tolerance');
 const primary=[];
 let matched=0;
 for(let z of contrasts){
   let a=Array.from({length:5},(_,s)=>all[[z.regime,z.lhs,s+11,z.split]].v.accuracy-all[[z.regime,z.control,s+11,z.split]].v.accuracy);
   need(z.differences.length===a.length&&a.every((v,i)=>Math.abs(v-z.differences[i])<1e-12)&&Math.abs(mean(a)-z.mean)<1e-12,'paired contrasts');
   matched+=a.length;
   if(z.primary_family){
     need(z.lhs==='full_hx'&&z.control==='ordinary_c1','family');
     primary.push({regime:z.regime,split:z.split,deltas:a,mean:mean(a),reported_interval:z.bonferroni_family95});
   }
 }
 const groups=[];
 for(let regime of regimes)for(let split of splits.slice(1)){
   let Y=a[split+'_y'].arr;
   let means={},agg={},voted={},sizes={};
   for(let kind of ['linear',...kinds,'full',...changes]){
     const xs=Array.from({length:5},(_,s)=>kind==='linear'?L[split]:all[[regime,kind,11+s,split]]);
     let v=xs.map(t=>t.v);
     agg[kind]=v;
     voted[kind]=combo(xs.map(t=>t.logits),Y,K);
     means[kind]=[mean(v.map(t=>t.accuracy)),mean(v.map(t=>t.loss)),voted[kind].accuracy,voted[kind].loss];
   }
   const comparison={};
   for(let [kind,control] of [['full_hx','linear'],['ordinary_c1','linear'],['full_hx','ordinary_c1'],...changes.map(s=>[s,'full'])]){
     comparison[kind+'-vs-'+control]={seed_exposures:pairtotals(agg[kind],agg[control]),mean_logits:paired(voted[kind],voted[control])};
   }
   groups.push({regime,split,means,comparison});
 }
 return {dataset:r.dataset,stats,feature_sha256:F.sha256,features:F.words,parts:F.part_count,linear_fit_size:p.words,
   linear:output,trained_sizes:counts,runs:r.runs.length,checks:err,matched_seed_contrasts:matched,primary,groups};
}

function memory(io){
 const a=io.record(18026),s=io.record(18027);
 need(a.complete&&a.runs.length===48&&s.development_results_sha256===digest(io.bytes("R18026")),"memory binding");
 const stats={objects:0,bytes:0,arrays:0,numeric:0},map={},check=io.byhash(931,978);
 for(let run of a.runs){
   const item=check(run.checkpoint_sha256);
   need(item.words===run.parameters&&Object.values(item.tensors).every(t=>t.k==='<f4'),'memory finite');
   stats.objects++;stats.bytes+=item.size;stats.arrays+=Object.keys(item.tensors).length;stats.numeric+=item.words;
   map[[run.task,run.variant,run.seed]]=run.metrics;
 }
 const deltas=[];
 for(let row of s.paired_mass_minus_fixed){
   const {family,task}=row;
   const pairs={};
   for(let t of ['diagnostic128','diagnostic512']){
     const diff=[];
     for(let seed of [11,29,47]){
       const v=mode=>map[[task,family+'_'+mode,seed]][t].accuracy;
       const delta=v('mass')-v('fixed');
       need(delta===row.paired_mass_minus_fixed[t].per_seed_delta[seed],'reported seed');
       diff.push(delta);
     }
     need(Math.abs(mean(diff)-row.paired_mass_minus_fixed[t].mean_delta)<1e-12,'reported mean');
     pairs[t]={changes:diff,mean:mean(diff)};
   }
   deltas.push({task,family,...pairs});
 }
 return {stats,deltas,reported_development_gate:s.development_gate_passed,reported_checks:s.development_gate_checks};
}

function legacy(io,legacyMap,read){
 const ascii=s=>Uint8Array.from(s,c=>c.charCodeAt(0));
 need(digest(ascii(JSON.stringify(legacyMap)))==='b91c64b2049876f27a50b5d3464ad0379c29bcf5e13d0849ba869a064e441bc0','prior binding');
 const original=i=>{const oid=legacyMap['R'+i];return JSON.parse(utf(checked(read(oid),oid)))};
 const stats={objects:0,bytes:0,arrays:0,numeric:0},refs=new Map(),training_steps={},param_discrepancies=[];
 for(let i of [1399,1401,1404,1406,14614,14620,14622,15901,16986,16994,16996,16998]){
   const r=original(i);
   need(r.complete,'incomplete legacy study');
   const data=[...r.runs];
   if(r.linear_reference?.checkpoint_sha256)data.push(r.linear_reference);
   for(let row of data){
     let d=row.checkpoint_sha256;
     need(d&&!refs.has(d)&&row.parameter_count>0,'legacy checkpoint identity');
     refs.set(d,{i,row});
     let step=row.history?.at(-1)?.step??'linear_fit';
     training_steps[step]=(training_steps[step]||0)+1;
   }
 }
 need(refs.size===387,'legacy object count');
 const used=new Set();
 for(let [lo,hi] of [[419,448],[458,477],[480,816],[2949,2949]]){
   for(let i=lo;i<=hi;i++){
     const bytes=io.raw(i),result=unpack(bytes),h=digest(bytes);
     stats.objects++;stats.bytes+=bytes.length;stats.arrays+=Object.keys(result.tensors).length;stats.numeric+=result.words;
     if(i===2949){
       need(result.words===32782&&Object.values(result.tensors).every(v=>v.k==='<f8'),'fixed gate table');
       continue;
     }
     need(refs.has(h)&&!used.has(h),'parameter file SHA-256');
     used.add(h);
     const expected=refs.get(h).row.parameter_count;
     if(expected!==result.words)param_discrepancies.push([i,expected,result.words]);
   }
 }
 need(used.size===387,'unreferenced weights');
 let challenges={},trials=0;
 for(let i of [16978,16991]){
   let a=original(i);
   need(a.complete&&a.training_performed===false,'challenge study');
   let scored={};
   for(let row of a.runs){
     let {kind,challenge,seed,checkpoint_sha256:hash}=row;
     const base=refs.get(hash);
     need(base&&used.has(hash)&&base.row.task===challenge.split('_')[0]&&base.row.kind===kind&&base.row.seed===seed,'challenge match');
     need((i===16978&&base.i===16986)||(i===16991&&[16994,16996,16998].includes(base.i)),'study matching');
     const v=row.metrics.accuracy;
     need(v>=0&&v<=1&&Number.isFinite(v)&&Number.isInteger(seed)&&seed>=0&&seed<5,'accuracy');
     let bucket=((scored[challenge]??={})[kind]??=new Array(5));
     need(bucket[seed]===undefined,'challenge duplicate');
     bucket[seed]=v;trials++;
   }
   for(let methods of Object.values(scored)){
     for(let [key,v] of Object.entries(methods)){
       need(v.filter(Number.isFinite).length===5,'missing seed');
       methods[key]={accuracy:mean(v),per_seed:v};
     }
   }
   challenges[i]=scored;
 }
 need(trials===260,'challenge grid');
 return {stats,training_steps,training_reports:refs.size,challenge_report_rows:trials,reported_challenge_accuracies:challenges,param_discrepancies};
}

function combine(probes,memory,legacy){
 const stats={objects:0,bytes:0,arrays:0,numeric:0};
 for(const item of [...probes,memory,legacy])for(const k of Object.keys(stats))stats[k]+=item.stats[k];
 need(stats.objects===681&&stats.bytes===53327937,'union sizes');
 return {format:1,branch_tip:'452bdc162b5f4543e9b4c0204a658b54456eb142',summary:stats,
   units:'Accuracies and deltas as fractions. Loss in nats. Mode full is the independent CPU replay. full_hx is the archived output.',
   group_order:['mean_seed_accuracy','mean_seed_loss','accuracy_of_mean_logits','loss_of_mean_logits'],
   seed_exposures_order:['corrections','regressions','changed_classes'],
   convention:'A-vs-B compares A to B on the same items. Seed exposures repeat the same 1,000 observations. McNemar two-sided unadjusted only on mean logits. Retrospective.',
   modes:{clear_store:'force associative memory to zero at every step',last_only:'discard every local vector and all earlier state',gate_swap:'substitute ordinary C1 with learned coefficients fixed',reverse_local:'reverse 16 local vectors, retain global vector last'},
   probes,memory,legacy};
}

import {pathToFileURL} from 'node:url';
export {checked,unpack,digest,need,mean,same,source,restore,gates,recurrent,linear_logits,logitsToOutput,paired,combo};
if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
const [mapPath,cache,target]=process.argv.slice(2);
if(!target)throw Error('use node history_probe.mjs LOCAL_MAP CACHE NEW_OUTPUT');
const [map,extra]=JSON.parse(readFileSync(mapPath,'utf8'));
function reader(oid){
 if(!/^[a-f0-9]{40}$/.test(oid))throw Error('invalid identity');
 const f=join(cache,oid),st=lstatSync(f);
 if(!st.isFile()||st.isSymbolicLink()||st.size>2625000)throw Error('invalid cache file');
 return readFileSync(f).toString('base64');
}
const io=source(map,reader);
if(target==='--partial-check'){
 const m=memory(io);
 const g=gates(unpack(io.raw(2949)).tensors);
 need(g.risk(0)===.5&&g.call(0)===0,'table');
 console.log(JSON.stringify(m.stats));
}else{
 const output=combine([probe(0,io),probe(1,io)],memory(io),legacy(io,extra,reader));
 writeFileSync(target,JSON.stringify(output,null,2)+'\n',{flag:'wx'});
}
}
