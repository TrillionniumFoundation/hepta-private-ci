import {digest} from './history_probe.mjs';
import {readFileSync} from 'node:fs';
const shapes={"1":["05 27 59 69 67 50","04 47 89 80","05 48 89 30","06 38 69 88 85 30","07 49 89 56 00","69 00","09 90","59 50","38 68 79 80","05 38 59 50 00 90","05 59 60 20 90","16 59 40 10 90","15 59 20 90"],"2":["06 18 39 69 88 86 74 00 90","07 28 59 88 96 85 10 90","07 48 79 98 96 85 21 00 40 91","06 29 69 87 74 32 00 90","05 17 39 77 76 63 31 10 00 11 40 90","07 29 58 77 54 11 00 11 31 61 80 90","05 17 49 77 65 22 00 02 12 21 50 90","08 59 98 96 02 00 41 92","06 18 39 69 87 75 31 11 00 21 90","06 29 59 78 66 12 00 20 91"],"3":["07 29 69 88 86 55 35 65 94 92 70 30 01","08 49 99 55 34 64 93 91 60 10","08 59 98 87 45 24 65 94 92 70 40 00","06 18 49 78 75 44 34 55 84 93 71 40 01","08 39 89 45 74 92 60 01","07 39 78 96 64 32 54 82 61 10","09 79 87 55 64 92 70 30 00","09 59 78 56 34 75 93 80 30 00"],"4":["39 03 93 | 79 60","29 03 93 | 69 70","59 13 94 | 69 50","29 03 83 93 75 79 60","39 03 83 | 67 60","49 04 94 | 78 60","79 03 93 | 69 50","89 03 93 75 79 60","79 03 92 72 69 60","69 00 94 | 69 60","29 04 64 79 70","09 14 94 | 79 60","79 50 | 59 03 93","89 50 | 49 03 93"],"5":["99 19 05 45 74 93 91 60 20 00","98 18 15 55 84 92 70 30 01","99 39 15 04 36 66 95 93 71 30 01","89 29 05 35 74 92 70 30 00","29 05 36 66 95 93 71 30 01 | 19 99","29 05 55 84 92 70 30 01 | 99 19","39 05 46 75 94 82 50 10 | 28 99","99 49 19 05 65 93 71 30 01","99 09 04 45 84 92 60 10","99 19 05 74 92 80 20 01"],"6":["89 69 37 14 02 20 60 82 84 65 35 04","89 46 13 10 50 82 84 65 35 13","89 69 38 16 03 11 30 60 92 94 65 25 04","69 48 16 02 10 40 91 94 65 35 04","79 49 18 06 03 20 60 92 94 75 35 13 11","89 48 25 03 12 30 70 92 94 75 55 13","89 47 02 00 50 92 85 55 24 02","69 27 04 01 30 70 93 75 34 03"],"7":["08 49 99 85 30","08 99 40","09 99 20","07 18 59 99 20","05 18 49 99 40","08 59 99 89 35 00","09 48 98 40","18 38 98 70","08 99 30 | 24 84","07 29 99 20 | 14 85","09 99 30 | 75 24","07 19 99 30 | 13 84","09 99 54 04 84 54 30"],"8":["79 49 28 16 44 82 91 70 40 10 02 34 76 98 89 59","49 18 07 36 84 92 80 50 20 01 13 55 97 88 59","49 78 96 85 23 01 10 50 80 92 64 16 07 19 49","59 28 06 24 82 91 70 30 01 02 34 76 88 69","59 88 96 64 12 00 40 80 92 84 36 17 28 59","55 18 29 59 88 86 44 03 01 20 60 92 74 55","55 86 98 69 29 07 16 54 82 90 60 20 01 13 55"],"9":["88 69 39 17 05 14 44 75 98 99 81 60","89 49 18 07 14 45 77 89 91 80","89 59 28 06 04 44 85 99 50","88 69 39 17 06 14 35 87 98 40","99 59 18 06 15 45 77 99 50 20","88 59 28 06 04 55 87 99 82 60 30 01","89 49 19 06 04 45 86 99 82 60 20","87 69 39 07 15 36 86 99 80","85 98 79 49 18 06 24 55 87 99 30","19 06 24 65 99 60","26 47 78 96 85 44 14 06 17 59 89 96 83 60"]};
function templates(){
 let rows=[];
 for(const [n,paths]of Object.entries(shapes))for(let path of paths){
   let x=[],jump=[],lift=false;
   for(let token of path.split(' ')){
     if(token==='|'){lift=true;continue}
     if(x.length)jump.push(lift);
     x.push(token.split('').map(Number));lift=false
   }
   rows.push([Number(n),x,jump])
 }
 for(let dir of [-1,1])for(let i=0;i<10;i++){
    const z=Array.from({length:49},(_,j)=>2*Math.PI*(i/10+dir*j/48));
    rows.push([0,z.map(x=>[Math.cos(x),Math.sin(x)]),Array(48).fill(false)])
 }
 let out=[];
 for(let [y,pts,jump]of rows){
    const lo=[0,1].map(j=>Math.min(...pts.map(z=>z[j]))),span=[0,1].map(j=>Math.max(...pts.map(z=>z[j]))-lo[j]);
    const z=pts.map(arr=>arr.map((v,j)=>span[j]?(v-lo[j])/span[j]:.5));
    for(let width of [.55,.95])for(let speed of jump.some(Boolean)?[.28,1]:[1]){
       let t=[0];for(let i=1;i<z.length;i++){
         let a=width*(z[i][0]-z[i-1][0]),b=z[i][1]-z[i-1][1];t.push(t.at(-1)+Math.sqrt(a*a+b*b)*(jump[i-1]?speed:1))
       }
       let s=t.map(x=>x/t.at(-1));
       const at=h=>{
          let i=0;while(i<z.length-2&&s[i+1]<=h)i++;
          return [0,1].map(j=>z[i][j]+(z[i+1][j]-z[i][j])*(h-s[i])/(s[i+1]-s[i]))
       };
       let q=[],near=[];
       for(let i=0;i<8;i++){
          q.push(...at(i/7));
          for(let j=-2;j<=2;j++)near.push(...at(Math.min(1,Math.max(0,i/7+j/28))))
       }
       out.push({y,q,near})
    }
 }
 return out
}
const Q=2**24,P=2**27,drives=[[1,0],[1,1],[0,1],[-1,1],[-1,0],[-1,-1],[0,-1],[1,-1]];
const c0=[1073741824,-662337939,68093890,-2800249,61691,-846,8].map(BigInt);
const c1=[1192627307,-245224161,15126659,-444328,7613,-85,1].map(BigInt);
function advanceIter(d,p,q,buf,i){
 const horner=xs=>{let v=xs[6];for(let j=5;j>=0;j--)v=xs[j]+((v*d+8388608n)>>24n);return v};
 let c=horner(c0),s=horner(c1),u=c*p+((s*d+8388608n)>>24n)*q,v=c*q-s*p;
 const ab=x=>x<0n?-x:x,round=(a,b,k)=>{let z=(a<<(k+1n))+b;return z>=0n?z/(2n*b):-((-z+2n*b-1n)/(2n*b))};
 let den=ab(u)>ab(v)?ab(u):ab(v);
 p=round(u,den,27n);q=round(v,den,27n);
 den=p*p+q*q;
 buf[i]=Number(round(2n*p*q,den,24n));buf[i+1]=Number(round(-2n*p*p,den,24n));return[p,q]
}
function forward(x,feedback){
 let p=Array(24).fill(0n),q=Array(24).fill(134217728n),out=new Int32Array(384);
 const xy=x.map(v=>Math.floor((2*v-1)*Q+.5));
 for(let i=0;i<8;i++)for(let j=0;j<24;j++){
    let base=16*(drives[j%8][0]*xy[2*i]+drives[j%8][1]*xy[2*i+1])+32*(1+(j>>3))*Q;
    if(i>0&&feedback)base+=out[48*(i-1)+j*2]-out[48*(i-1)+((j+23)%24)*2];
    let d=BigInt(Math.floor((base+64)/128));[p[j],q[j]]=advanceIter(d,p[j],q[j],out,48*i+2*j)
 }
 return out
}
function dt(x){
 let q=[];
 for(let j=2;j<16;j+=2){
   const a=x[j]-x[j-2],b=x[j+1]-x[j-1],z=Math.max(.1,Math.sqrt(a*a+b*b));q.push(a/z,b/z)
 }
 return q
}
function variance(rows,n){
 const k=rows[0].length,d=k/n;
 let v=Array(n).fill(0);
 for(let j=0;j<k;j++){
    const mu=rows.reduce((s,t)=>s+t[j],0)/rows.length;
    v[Math.floor(j/d)]+=rows.reduce((s,t)=>s+(t[j]-mu)**2,0)/rows.length/d
 }
 return v
}
function crossRun(raw){
 const T=templates(),p=T.map(x=>x.q),u=p.map(dt),n=T.map(x=>x.near);
 const v=variance(p,1)[0],r=variance(u,1)[0];
 const labels=T.map(t=>t.y),p1=p.map(x=>forward(x,true)),p0=p.map(x=>forward(x,false));
 const w1=variance(p1,8),w0=variance(p0,8);const runs=raw.length/16;
 const names=['position','stroke','phase','silent','joint','joint_silent'];
 const preds=Object.fromEntries(names.map(n=>[n,new Uint8Array(runs)]));
 const trace=new Int32Array(runs*384),mute=new Int32Array(runs*384);
 for(let i=0;i<runs;i++){
    let x=Array.from(raw.slice(16*i,16*i+16)).map(a=>a/100),dx=dt(x),z1=forward(x,true),z0=forward(x,false);
    trace.set(z1,i*384);mute.set(z0,i*384);
    const lowest=Array(6).fill(Infinity),best=Array(6).fill(10);
    for(let c=0;c<T.length;c++){
       const t=p[c],a=u[c],b=n[c],h1=p1[c],h0=p0[c];let base=0,dir=0,lo=0,high=0,off=0;
       for(let j=0;j<16;j++)base+=(x[j]-t[j])**2;
       for(let j=0;j<14;j++)dir+=(dx[j]-a[j])**2;
       for(let j=0;j<8;j++){
          let m=Infinity;
          for(let k=0;k<5;k++)m=Math.min(m,((x[2*j]-b[10*j+2*k])**2+(x[2*j+1]-b[10*j+2*k+1])**2)/2+.0015*(k-2)**2);
          lo+=m;
          let s1=0,s0=0;
          for(let k=48*j;k<48*j+48;k++){
             let q=z1[k]-h1[k],p=z0[k]-h0[k];
             s1+=q*q;s0+=p*p
          }
          high+=s1/w1[j];off+=s0/w0[j]
       }
       const geo=.45*base/(16*v)+.35*lo/(8*v)+.20*dir/(14*r);
       high/=384;off/=384;
       const metrics=[base,geo,high,off,.75*geo+.25*high,.75*geo+.25*off];
       for(let j=0;j<6;j++)if(metrics[j]<lowest[j]||metrics[j]===lowest[j]&&labels[c]<best[j]){
          lowest[j]=metrics[j];best[j]=labels[c]
       }
    }
    for(let j=0;j<6;j++)preds[names[j]][i]=best[j]
 }
 return {preds,trace:digest(new Uint8Array(trace.buffer)),mute:digest(new Uint8Array(mute.buffer)),templates:T.length}
}
const raw=readFileSync(process.argv[2]);
if(digest(raw)!=='bfd62bc6ad99807ff62d55b9a70c89a301f663dc99a433dd80fdbc190f8d0a54'||new Uint8Array(new Uint32Array([1]).buffer)[0]!==1)throw Error('input or endian');
const fixed=JSON.parse(readFileSync(process.argv[3],'utf8')).frozen;
const r=crossRun(raw);
if(r.trace!==fixed.trace||r.mute!==fixed.mute||r.templates!==fixed.templates)throw Error('trace');
for(const [key,values] of Object.entries(r.preds)){
 if(digest(values)!==fixed.prediction_digests[key])throw Error(key)
}
console.log(JSON.stringify({rows:raw.length/16,templates:r.templates,trace:r.trace,muted_trace:r.mute,predictions:Object.keys(r.preds)}));
