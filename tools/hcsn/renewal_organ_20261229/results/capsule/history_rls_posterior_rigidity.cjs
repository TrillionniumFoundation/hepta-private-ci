// Local deterministic audit of a 72-way HCSN posterior preservation.
// Run with node history_rls_posterior_rigidity.cjs DIRECTORY_CONTAINING_THE_THREE_TARS
"use strict";
const refs={"137":["basis-parent-137.tar","1890c242a54b4f96446828edbe8d947e2af9ebed",6205440,"012de46ecaf47d330e32b44ad8792b8189777cf58d2cd93c3156d0f9396ddb35"],"311":["basis-parent-311.tar","170630c661eab3bfa3781576a47c93c59017aec0",6205440,"341d3596e6c02d79909438912031ffa5c6ef27c6ee4234453ca64d6e7e6e16b0"],"557":["basis-parent-557.tar","c1b6a7549bce70b17ae8d2ff8c8093f6f25e6a94",6205440,"43a2a786bd26291f092e43a12e60341ae2eede5c59f9a5b3aecfb1c8d210aa74"]};
const {sha1,sha256}=(()=>{
const byteString=s=>Uint8Array.from(s,c=>{if(c.charCodeAt(0)>127)throw Error("ASCII");return c.charCodeAt(0)})
const hex=z=>[...z].map(v=>(v>>>0).toString(16).padStart(8,"0")).join("")
function pad(b,git=false){
 if(typeof b==='string')b=byteString(b)
 const p=byteString(git?"blob "+b.length+"\0":""),n=b.length+p.length
 if(n>=1<<28)throw Error("length")
 const x=new Uint8Array((n+72)&~63);x.set(p);x.set(b,p.length);x[n]=128
 let d=new DataView(x.buffer);d.setUint32(x.length-4,n*8);return d
}
const lr=(v,n)=>(v<<n)|(v>>>(32-n)),rr=(v,n)=>(v>>>n)|(v<<(32-n))
function sha1(x,git=false){
 let z=new Uint32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]),w=new Uint32Array(80),u=pad(x,git)
 for(let i=0;i<u.byteLength;i+=64){
  let [a,b,c,d,e]=z
  for(let j=0;j<80;j++){
   w[j]=j<16?u.getUint32(i+4*j):lr(w[j-3]^w[j-8]^w[j-14]^w[j-16],1)
   let f=j<20?((b&c)|(~b&d))+0x5a827999:j<40?(b^c^d)+0x6ed9eba1:j<60?((b&c)|(b&d)|(c&d))+0x8f1bbcdc:(b^c^d)+0xca62c1d6
   let t=(lr(a,5)+f+e+w[j])|0;e=d;d=c;c=lr(b,30);b=a;a=t
  }
  z[0]+=a;z[1]+=b;z[2]+=c;z[3]+=d;z[4]+=e
 }
 return hex(z)
}
const K=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2])
function sha256(x){
 const z=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64),u=pad(x)
 for(let i=0;i<u.byteLength;i+=64){
  let [a,b,c,d,e,f,g,h]=z
  for(let j=0;j<64;j++){
   if(j<16)w[j]=u.getUint32(i+4*j)
   else{let v=w[j-15],p=w[j-2];w[j]=w[j-16]+(rr(v,7)^rr(v,18)^(v>>>3))+w[j-7]+(rr(p,17)^rr(p,19)^(p>>>10))}
   let t=h+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+K[j]+w[j]
   let q=(rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c))
   h=g;g=f;f=e;e=(d+t)|0;d=c;c=b;b=a;a=(t+q)|0
  }
  z[0]+=a;z[1]+=b;z[2]+=c;z[3]+=d;z[4]+=e;z[5]+=f;z[6]+=g;z[7]+=h
 }
 return hex(z)
}
return {sha1,sha256,byteString}
})();
const {check,tar,npz}=(()=>{
const check=(v,reason="shape")=>{if(!v)throw Error(reason)},chars=b=>String.fromCharCode(...b),view=b=>new DataView(b.buffer,b.byteOffset,b.byteLength),U32=(d,i)=>d.getUint32(i,true),U16=(d,i)=>d.getUint16(i,true)
let crc=new Uint32Array(256);for(let i=0;i<256;i++){let c=i;for(let j=0;j<8;j++)c=(c>>>1)^((c&1)?0xedb88320:0);crc[i]=c}
let checksum=b=>{let c=-1;for(let i=0;i<b.length;i++)c=crc[(c^b[i])&255]^(c>>>8);return (~c)>>>0}
function inflate(x,n){
 check(n>=0&&n<8*1024*1024)
 const y=new Uint8Array(n),lens=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258],dists=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577]
 let i=0,o=0
 function peek(k){let j=i>>>3;return ((x[j]|(x[j+1]<<8)|(x[j+2]<<16))>>>(i&7))&((1<<k)-1)}
 function get(k){let v=peek(k);i+=k;check(i<=x.length*8,'eof');return v}
 function table(ls){
  const m=Math.max(...ls);check(m<=15);let ans=new Uint32Array(1<<m),z=0
  for(let j=1;j<=m;j++){
   z*=2
   for(let k=0;k<ls.length;k++)if(ls[k]===j){
    check(z<(1<<j),'prefix')
    let r=0;for(let b=0;b<j;b++)r=r*2+((z>>>b)&1)
    for(let h=r;h<ans.length;h+=1<<j)ans[h]=(k<<5)|j
    z++
   }
  }
  return ()=>{let w=ans[peek(m)];i+=w&31;check(w>0&&i<=x.length*8,'symbol');return w>>>5}
 }
 let stop=0
 while(!stop){
  stop=get(1);let type=get(2)
  if(type===0){i=(i+7)&~7;let len=get(16);check(get(16)===65535-len);check(o+len<=n);for(let j=0;j<len;j++)y[o++]=get(8);continue}
  let lit,dist
  if(type===1){lit=table(Array.from({length:288},(_,j)=>j<144?8:j<256?9:j<280?7:8));dist=table(Array(32).fill(5))}
  else{
   check(type===2);let hl=get(5)+257,hd=get(5)+1,hc=get(4)+4,order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],c=Array(19).fill(0)
   for(let j=0;j<hc;j++)c[order[j]]=get(3)
   let run=table(c),a=[]
   while(a.length<hl+hd){let sym=run();if(sym<16){a.push(sym);continue}check(sym!==16||a.length>0);let cnt=sym===16?3+get(2):sym===17?3+get(3):11+get(7);while(cnt--)a.push(sym===16?a.at(-1):0)}
   check(a.length===hl+hd&&a[256]>0);lit=table(a.slice(0,hl));dist=table(a.slice(hl))
  }
  while(true){
   const v=lit();if(v===256)break;if(v<256){check(o<n);y[o++]=v;continue}
   const a=v-257;check(a<=28);let len=lens[a]+get(a===28?0:Math.max(0,(a>>2)-1));let d=dist();check(d<30);let back=dists[d]+get(Math.max(0,(d>>1)-1));check(o>=back&&o+len<=n)
   while(len--){y[o]=y[o-back];o++}
  }
 }
 check(o===n&&((i+7)>>3)===x.length,'end')
 return y
}
function npz(b){
 const d=view(b),e=b.length-22;check(e>=0&&U32(d,e)===0x06054b50)
 let z=U16(d,e+10),ptr=U32(d,e+16),ret={},total=0
 check(z<=32&&ptr+U32(d,e+12)===e)
 for(let j=0;j<z;j++){
  check(U32(d,ptr)===0x02014b50)
  let method=U16(d,ptr+10),h=U32(d,ptr+16),n=U32(d,ptr+20),m=U32(d,ptr+24),k=U16(d,ptr+28),a=U32(d,ptr+42),name=chars(b.slice(ptr+46,ptr+46+k))
  ptr+=46+k+U16(d,ptr+30)+U16(d,ptr+32)
  total+=m;check(total<=16*1024*1024&&/^[a-zA-Z0-9_]+[.]npy$/.test(name)&&U32(d,a)===0x04034b50&&U16(d,a+6)===0&&U16(d,a+8)===method&&[0,8].includes(method))
  let head=a+30+U16(d,a+26)+U16(d,a+28);check(head+n<=b.length&&m<8*1024*1024)
  const y=method===8?inflate(b.subarray(head,head+n),m):b.slice(head,head+n)
  check(y.length===m&&checksum(y)===h,"crc")
  const key=name.slice(0,-4);check(!(key in ret));let g=view(y)
  check(chars(y.slice(1,6))==="NUMPY"&&y[0]===147&&y[6]===1&&y[7]===0)
  let base=10+U16(g,8);check(base<4096&&base<=m);let hdr=chars(y.slice(10,base))
  let t=hdr.match(/'descr': '(<[ifU][0-9]+)'/),s=hdr.match(/'shape': \(([0-9 ,]+)\)/);check(t&&s&&hdr.includes("'fortran_order': False"))
  const shape=s[1].split(',').map(w=>w.trim()).filter(Boolean).map(Number),count=shape.reduce((a,b)=>a*b,1)
  check(Number.isSafeInteger(count)&&count>=0&&shape.length<=2)
  let data
  if(t[1]==="<f4")data=new Float32Array(y.buffer,base)
  else if(t[1]==="<f8")data=new Float64Array(y.buffer,base)
  else if(t[1]==="<i8")data=Int32Array.from(new BigInt64Array(y.buffer,base),v=>{check(v>=0n&&v<72n);return Number(v)})
  else{check(t[1]==="<U15"&&m-base===count*60);ret[key]={shape,data:y.slice(base)};continue}
  check(data.length===count&&data.every(Number.isFinite))
  ret[key]={shape,data}
 }
 check(ptr===e)
 return ret
}
function tar(b){
 let z={},i=0
 while(i+512<=b.length&&b[i]){
  let block=b.subarray(i,i+512),field=(j,k)=>chars(block.subarray(j,j+k)).split("\0")[0]
  let n=parseInt(field(124,12),8);check(n>=0&&n<=8*1024*1024&&i+512+n<=b.length)
  let sum=0;for(let j=0;j<512;j++)sum+=j>=148&&j<156?32:block[j]
  check(sum===parseInt(field(148,8),8))
  let name=field(0,100).split("/").at(-1)
  if(["basis.npz","held.npz"].includes(name)){
   check((block[156]===48||block[156]===0)&&!(name in z));z[name]=b.subarray(i+512,i+512+n)
  }
  i+=512+Math.ceil(n/512)*512
 }
 check(i<=b.length&&b.subarray(i).every(v=>!v));return z
}
return {check,tar,npz}
})();
function prove(seed,data){
 const [,oid,n,digest]=refs[seed]
 check(data.length===n&&sha1(data,true)===oid&&sha256(data)===digest,"parent")
 check(new Uint8Array(new Uint16Array([1]).buffer)[0]===1,"endianness")
 const src=npz(tar(data)["basis.npz"])
 check(src.train.shape+""==="4984,96"&&src.W0.shape+""==="96,256"&&
       src.train_y.shape+""==="4984"&&src.train.data instanceof Float32Array&&
       src.W0.data instanceof Float32Array&&src.train_y.data instanceof Int32Array,"train")
 check(src.text.shape+""==="72,96"&&src.text.data instanceof Float32Array,"text")
 return (seed=>{
 check(src.train_y.data.length===4984,"labels")
 const frac=384n,Q=1n<<frac,D=1n<<64n,adj=frac-256n
 const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i))
 const mat=(m,n,f)=>seq(m,i=>seq(n,j=>f(i,j)))
 const tr=A=>mat(A[0].length,A.length,(i,j)=>A[j][i])
 const abs=x=>x<0n?-x:x,max=(x,y)=>x>y?x:y,min=(x,y)=>x<y?x:y
 const floor=(x,y)=>{check(y>0n);return x>=0n?x/y:-((-x+y-1n)/y)}
 const ceil=(x,y)=>-floor(-x,y)
 const root=x=>{
   check(x>0n)
   let a=1n<<BigInt((x.toString(2).length+1)>>1)
   while(true){
    let b=(a+x/a)>>1n
    if(b>=a){check(a*a<=x&&(a+1n)*(a+1n)>x);return a}
    a=b
   }
 }
 const pt=x=>[x,x],neg=a=>[-a[1],-a[0]],sub=(a,b)=>[a[0]-b[1],a[1]-b[0]],add=(a,b)=>[a[0]+b[0],a[1]+b[1]]
 const mul=(a,b)=>{
  let w=a[0]*b[0],x=a[0]*b[1],y=a[1]*b[0],z=a[1]*b[1]
  return [min(min(w,x),min(y,z))>>frac,-((-max(max(w,x),max(y,z)))>>frac)]
 }
 const div=(a,b)=>{
   if(b[1]<0n)return div(neg(a),neg(b))
   check(b[0]>0n,"pivot interval")
   return [floor(a[0]*Q,a[0]<0n?b[0]:b[1]),ceil(a[1]*Q,a[1]>0n?b[0]:b[1])]
 }
 const dot=(x,y)=>{let z=0n;for(let j=0;j<x.length;j++)z+=x[j]*y[j];return z}
 const imul=(A,B)=>{const C=tr(B);check(A[0].length===C[0].length);return mat(A.length,C.length,(i,j)=>dot(A[i],C[j]))}
 const ensol=(A,n)=>{
   const m=A[0].length
   for(let j=0;j<n;j++){
     let k=j
     for(let i=j+1;i<n;i++)if(abs(A[i][j][0]+A[i][j][1])>abs(A[k][j][0]+A[k][j][1]))k=i
     if(k!==j)[A[k],A[j]]=[A[j],A[k]]
     const pivot=A[j][j]
     for(let h=j+1;h<m;h++)A[j][h]=div(A[j][h],pivot)
     for(let i=j+1;i<n;i++){
      const r=A[i][j]
      for(let h=j+1;h<m;h++)A[i][h]=sub(A[i][h],mul(r,A[j][h]))
     }
   }
   for(let j=n-1;j>=0;j--)for(let i=0;i<j;i++){
     const r=A[i][j]
     for(let h=n;h<m;h++)A[i][h]=sub(A[i][h],mul(r,A[j][h]))
   }
   return A.map(row=>row.slice(n))
 }
 const certified=(A,rhs=null)=>{
   const m=A.length,n=A[0].length
   check(m>=n)
   // Ordinary approximate pivoting chooses rows and proposes an inverse only.
   let order=seq(m,i=>i),Y=seq(m,i=>Float64Array.from(seq(n*2,j=>j<n?Number(A[i][j][0]+A[i][j][1])/Number(2n*Q):0)))
   for(let j=0;j<n;j++){
    let q=j
    for(let i=j+1;i<m;i++)if(Math.abs(Y[i][j])>Math.abs(Y[q][j]))q=i
    if(q!==j){[Y[j],Y[q]]=[Y[q],Y[j]];[order[j],order[q]]=[order[q],order[j]]}
    let p=Y[j][j];check(p!==0&&Number.isFinite(p),"numeric rank")
    Y[j][n+j]=1
    for(let h=j;h<n*2;h++)Y[j][h]/=p
    for(let i=0;i<m;i++)if(i!==j){
      let t=Y[i][j];for(let h=j;h<n*2;h++)Y[i][h]-=t*Y[j][h]
    }
   }
   // Integer enclosure of the infinity norm of the exact square left residual.
   const bits=96n,U=1n<<bits,shift=frac-bits
   const rows=order.slice(0,n).map(i=>A[i]),L=rows.map(row=>row.map(v=>v[0]>>shift))
   const widths=rows.map((row,i)=>row.reduce((s,v,j)=>{check(v[0]<=v[1]);return s-((-v[1])>>shift)-L[i][j]},0n))
   const C=tr(L)
   let R=0n,inv=[]
   for(let i=0;i<n;i++){
     const y=seq(n,j=>BigInt(Math.round(Y[i][n+j]*Number(U))))
     inv.push(y)
     let z=0n
     for(let j=0;j<n;j++){
       z+=abs(y[j])*widths[j]+abs(dot(y,C[j])-(i===j?U*U:0n))
     }
     R=max(R,z)
   }
   check(R<U*U,"residual "+n+" "+String(ceil(R*1000000000n,U*U)))
   const report={rank:n,bound_ppb:Number(ceil(R*1000000000n,U*U))}
   if(rhs){
    check(m===n)
    const rhsL=order.map(i=>rhs[i][0]>>shift)
    const rhsW=order.map((i,k)=>-((-rhs[i][1])>>shift)-rhsL[k])
    let g=seq(n,()=>0n)
    for(let it=0;it<18;it++){
     const e=seq(n,i=>rhsL[i]*U-dot(L[i],g))
     const dg=inv.map(row=>dot(row,e))
     if(it<17){g=g.map((u,i)=>u+(dg[i]>>(2n*bits)));continue}
     let gmax=g.reduce((s,w)=>max(s,abs(w)),0n)
     let err=seq(n,i=>rhsW[i]*U+widths[i]*gmax),worst=0n
     for(let i=0;i<n;i++)worst=max(worst,abs(dg[i])+dot(inv[i].map(abs),err))
     const eps=ceil(worst,U*U-R)
     const lb=floor((g[n-1]-eps)*1000000n,U),ub=ceil((g[n-1]+eps)*1000000n,U)
     report.coefficient_bounds_micro=[Number(lb),Number(ub)]
     check(lb>0n,"sign "+String(lb)+"/"+String(ub))
    }
   }
   return report
 }
 const yi=src.train_y.data,pp=Array.from(yi.keys()).filter(i=>yi[i]>=36)
 const X=mat(325,96,(i,j)=>BigInt(src.train.data[96*pp[i]+j]*Number(D)))
 const W=mat(96,256,(i,j)=>BigInt(src.W0.data[256*i+j]*Number(D)))
 const T=mat(72,96,(i,j)=>BigInt(src.text.data[96*i+j]*Number(D)))
 const conv=x=>pt(x<<(frac-64n))
 const xw=imul(X,W),tw=imul(T,W),H=imul(xw,tr(tw))
 const x2=xw.map(row=>pt(dot(row,row)<<adj))
 const ell=tw.map(row=>{let y=root(dot(row,row)<<(2n*frac-256n));return [y,y+1n]})
 const R=tr(ensol(tr(X.slice(0,98)).map(row=>row.map(conv)),96))
 const centered=H.map(row=>{
   const col=row.map((a,j)=>div(pt(a<<adj),ell[j]))
   return col.slice(1).map(z=>sub(z,col[0]))
 })
 check(centered.every(row=>row.some(v=>v[0]>0n||v[1]<0n)),"centered visibility")
 const L=mat(142,97,(i,j)=>{
   const a=Math.floor(i/71),b=i%71
   return j<96?mul(R[a][j],centered[j][b]):(a===0?neg(centered[96][b]):pt(0n))
 })
 const scale=certified(L)
 const F=ensol(T.map((v,i)=>v.map(conv).concat([ell[i]])),72)
 const V=mat(325,25,(i,k)=>{
   let z=k<24?conv(X[i][72+k]):pt(0n)
   for(let j=0;j<72;j++){
     const b=mul(conv(X[i][j]),F[j][k])
     z=k<24?sub(z,b):add(z,b)
   }
   return z
 })
 const Z=V.map((v,i)=>{
   let row=[]
   for(let j=0;j<25;j++)for(let k=j;k<25;k++){let z=mul(v[j],v[k]);row.push(j===k?z:add(z,z))}
   row.push(x2[i]);return row
 })
 const first324=certified(Z.slice(0,324).map(row=>row.slice(0,324)))
 const first325=certified(Z.map(row=>row.slice(0,325)),x2)
 return {seed,protected:pp.length,used:325,centered_visible:325,scale,first324,first325,rigid:true}
})(seed)
}
const frame=(getBytes)=>Object.keys(refs).map(seed=>prove(Number(seed),getBytes(...refs[seed])))
if(typeof module!=="undefined"&&require.main===module){
 const dir=process.argv[2],fs=require("node:fs"),path=require("node:path")
 check(dir&&process.argv.length===3,"directory")
 const results=frame((name,oid,n)=>{
   const p=path.join(dir,name),st=fs.lstatSync(p)
   check(st.isFile()&&st.size===n,"parent")
   return new Uint8Array(fs.readFileSync(p))
 })
 console.log(JSON.stringify(results))
}
