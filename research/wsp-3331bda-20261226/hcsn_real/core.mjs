// Independent implementation for the fixed HCSNQ001 profile, binary64 only.
export function makeQvi() {
  const mu=-.5, sigma=.25, R=.5, Q=1, reset=.2, tau=.1, lo=-.45, hi=-.05;
  const rate=1.5, length=2, dx=.05, dt=tau/8, span=hi-lo;
  const A=40, N=8, D=.5*sigma*sigma, kill=2*D/(dx*dx);
  const diff=D/(dx*dx), k=(Math.sqrt(mu*mu+2*R*sigma*sigma)+mu)/(sigma*sigma);
  const delta=Math.exp(-R*tau), gap=-Math.expm1(-R*tau);
  const V=n=>new Float64Array(n);
  const field=y=>Q/(R*k)*(k*y+Math.expm1(-k*y));
  const scale=field(length);
  const call=V(A), psi=V(A), waits=V(8);
  for(let i=0;i<A;i++) {
    const y=(i+.5)*dx, p=Math.exp(-k*y);
    call[i]=field(y)/scale;
    psi[i]=p*(2-p);
  }
  for(let i=0;i<8;i++)waits[i]=Math.exp(-R*(i+.5)*dt);
  function insist(ok,what="fixture") {if(!ok)throw Error(what)}
  function sigmoid(x) {
    const e=Math.exp(-Math.abs(x));
    return x>=0?1/(1+e):e/(1+e);
  }
  const soft=x=>Math.max(x,0)+Math.log1p(Math.exp(-Math.abs(x)));
  function reader(u,sz,magic) {
    insist(u.byteLength===sz && String.fromCharCode(...u.subarray(0,8))===magic);
    return new DataView(u.buffer,u.byteOffset,u.byteLength);
  }
  function decode(raw) {
    const v=reader(raw,1526,"HCSNQ001");
    let p=8;
    for(const x of [1,1,7,166,1]) {insist(v.getUint32(p)===x);p+=4}
    for(const x of [8,4,5,10,40,8]) {insist(v.getUint16(p)===x);p+=2}
    for(const x of [mu,sigma,R,Q,reset,tau,lo,hi,rate,length,dx]) {
      insist(v.getFloat64(p,true)===x);p+=8;
    }
    for(const [rank,n,m] of [[2,4,5],[1,8,1],[2,8,2],[1,24,1],[1,8,1],[2,8,10],[1,10,1]]) {
      for(const x of [rank,n,m]){insist(v.getUint16(p)===x);p+=2}
      insist(v.getUint32(p)===n*m); p+=4;
    }
    insist(p===198);
    const w=V(166);
    for(let j=0;j<166;j++){w[j]=v.getFloat64(p,true);p+=8}
    insist(w.every(Number.isFinite) && w.slice(28,44).every(x=>soft(x)>0));
    return w;
  }
  function serialize(parent,w) {
    insist(w.length===166 && w.every(Number.isFinite));
    const out=Uint8Array.from(parent),d=new DataView(out.buffer);
    for(let j=0;j<166;j++)d.setFloat64(198+8*j,w[j],true);
    insist(decode(out).every((x,j)=>Object.is(x,w[j])));
    return out;
  }
  function data(raw,n) {
    const d=reader(raw,20+161*n,"HCSNI01\0");
    insist(d.getUint32(8)===n && d.getUint32(12)===8 && d.getUint32(16)===10);
    const x=V(n*40), y=raw.slice(20+n*160);
    for(let j=0;j<n*40;j++)x[j]=d.getFloat32(20+4*j,true);
    insist(y.every(t=>t<=9)&&x.every(Number.isFinite));
    return {x,y,n};
  }
  function reference(raw,n) {
    const v=reader(raw,16+n*40,"HCSNP01\0");
    insist(v.getUint32(8)===n && v.getUint32(12)===10);
    const out=V(n*10);
    for(let i=0;i<out.length;i++)out[i]=v.getFloat32(16+4*i,true);
    insist(out.every(Number.isFinite));
    return out;
  }
  function deposit(buf,base,b,m) {
    if(m===0)return;
    const z=(reset-b)/dx-.5, j=Math.floor(z), u=z-j;
    const t=1-u, a=t*t*t/6, e=u*u*u/6;
    const c=(3*u*u*u-6*u*u+4)/6, d=(-3*u*u*u+3*u*u+3*u+1)/6;
    const h=a+c+d+e;
    insist(j>=1 && j+2<A && Math.min(a,c,d,e)>=0);
    buf[base+j-1]+=m*(a/h); buf[base+j]+=m*(c/h);
    buf[base+j+1]+=m*(d/h); buf[base+j+2]+=m*(e/h);
  }
  const modes=["parent","noCall","noRisk","noBoth","noSelf","noCross","noInput",
               "oldFrame","noRelease","noAge"];
  function body(w,data,mode="parent",hook=null) {
    insist(modes.includes(mode));
    const {x,n}=data, phi=V(n*8), g=w.slice(28,44).map(soft);
    let u=V(N*A), dst=V(N*A);
    const a=V(64), b=V(8), norm=V(8), exited=V(8), parked=V(8);
    let maxMass=0, minP=1, totalEvent=0, released=0, totalEscape=0, retained=0;
    for(let s=0;s<n;s++) {
      u.fill(0); a.fill(0);exited.fill(0);parked.fill(0);
      for(let c=0;c<8;c++) {
        b[c]=lo+span*sigmoid(w[68+c]);
        deposit(u,A*c,b[c],1);
      }
      for(let t=0;t<80;t++) {
        const start=s*40+5*Math.floor(t/10);
        dst.fill(0);
        for(let c=0;c<8;c++)norm[c]=2*(b[c]-lo)/span-1;
        for(let c=0;c<8;c++) {
          const ix=c*A, ir=c*8, old=b[c], z=reset-old;
          const hit=Math.exp(-k*z), pr=hit*(2-hit), amp=gap/(1-delta*pr);
          const iv=Q/R*(old+sigma*sigma*k/(2*R)), rv=iv+field(z);
          let ca=0, risk=0;
          for(let j=0;j<A;j++) {
            ca+=u[ix+j]*call[j];risk+=u[ix+j]*psi[j];
          }
          risk*=amp;
          for(let j=0;j<8;j++) {
            ca+=a[ir+j]*(waits[j]*rv-iv)/scale;
            risk+=a[ir+j]*waits[j]*(amp*pr);
          }
          let value=w[20+c];
          if(c<4 && mode!=="noInput")for(let j=0;j<5;j++)value+=x[start+j]*w[5*c+j];
          value+=-(mode==="noCall"||mode==="noBoth"?0:g[2*c])*ca+
                  (mode==="noRisk"||mode==="noBoth"?0:g[2*c+1])*risk;
          if(mode!=="noSelf")value+=w[44+c]*norm[c];
          if(c>=4 && mode!=="noCross")for(let j=0;j<4;j++)value+=norm[j]*w[52+4*(c-4)+j];
          const velocity=rate*(lo+span*sigmoid(value)-old);
          b[c]=old+dt*velocity;
          const relative=mu-velocity, right=diff+relative/(2*dx), left=diff-relative/(2*dx);
          insist(b[c]>=lo && b[c]<=hi && left>=0 && right>=0);
          const event=dt*kill*u[ix], due=a[ir];
          totalEvent+=event;
          for(let j=0;j<A;j++) {
            const out=(j<A-1?right:kill)+(j>0?left:kill);
            const mass=u[ix+j];
            dst[ix+j]+=mass*(1-dt*out);
            if(j+1<A)dst[ix+j+1]+=dt*right*mass;
            else exited[c]+=dt*kill*mass;
            if(j)dst[ix+j-1]+=dt*left*mass;
          }
          const re=mode==="noAge"?event:due;
          if(mode==="noRelease")parked[c]+=due;
          else {deposit(dst,ix,mode==="oldFrame"?old:b[c],re);released+=re}
          for(let j=0;j<7;j++)a[ir+j]=a[ir+j+1];
          a[ir+7]=mode==="noAge"?0:event;
          let sum=0;
          for(let j=0;j<A;j++){sum+=dst[ix+j];minP=Math.min(minP,dst[ix+j])}
          for(let j=0;j<8;j++){sum+=a[ir+j];minP=Math.min(minP,a[ir+j])}
          maxMass=Math.max(maxMass,Math.abs(sum+exited[c]+parked[c]-1));
          if(hook)hook(s,t,c,start,x,norm,ca,risk,value,event,due,b[c]);
          if(c>=4) {
            const v=2*(b[c]-lo)/span-1;
            phi[s*8+c-4]+=v;
            if(t===79)phi[s*8+c]=v;
          }
        }
        const tmp=u;u=dst;dst=tmp;
      }
      for(let j=0;j<4;j++)phi[s*8+j]/=80;
      for(let j=0;j<8;j++){totalEscape+=exited[j];retained+=parked[j]}
    }
    insist(maxMass<1e-9 && minP>=0 && phi.every(Number.isFinite));
    return {phi,metrics:{maxMass,minP,totalEvent,released,totalEscape,retained}};
  }
  function logits(w,phi) {
    const n=phi.length/8, z=V(n*10);
    for(let i=0;i<n;i++)for(let c=0;c<10;c++) {
      let y=w[156+c];
      for(let j=0;j<8;j++)y+=phi[8*i+j]*w[76+10*j+c];
      z[i*10+c]=y;
    }
    insist(z.every(Number.isFinite));return z;
  }
  function score(z,y,ref) {
    let ce=0, correct=0, changes=0, max=0, sq=0, first=0, recovered=0, damaged=0;
    for(let i=0;i<y.length;i++) {
      const s=i*10;
      let j=0,l=0;
      for(let k=1;k<10;k++) {
        if(z[s+k]>z[s+j])j=k;
        if(ref && ref[s+k]>ref[s+l])l=k;
      }
      correct+=+(j===y[i]);first+=+(j===0);
      changes+=+(!!ref && j!==l);
      damaged+=+(!!ref && j!==l && l===y[i]);
      recovered+=+(!!ref && j!==l && j===y[i]);
      let sum=0;
      for(let k=0;k<10;k++) {
        sum+=Math.exp(z[s+k]-z[s+j]);
        const d=ref?z[s+k]-ref[s+k]:0;
        max=Math.max(max,Math.abs(d));sq+=d*d;
      }
      ce+=Math.log(sum)+z[s+j]-z[s+y[i]];
    }
    return {ce:ce/y.length,correct,changes,damaged,recovered,max,rms:Math.sqrt(sq/z.length)};
  }
  return {data,decode,serialize,reference,modes,body,logits,score,insist};
}
