'use strict';
const fs=require('node:fs'),path=require('node:path'),ok=require('node:assert/strict').ok;
const raw=fs.readFileSync(path.join(__dirname,'pf_complete.json'));
const archivedDigest=require('node:crypto').createHash('sha256').update(raw).digest('hex');
ok(archivedDigest==='0920be287597b8f0d522b28dac9e7580c620fee1d3ba9ffc812807fb62e7b692');
const doc=JSON.parse(raw.toString('utf8'));
// The Bareiss, rounding, clock and guard primitives follow pf_complete.cjs.
const S=2**100, Z=x=>{ok(Number.isInteger(S*x));return BigInt(S*x)};
function idet(A){
  const M=A.map(a=>a.slice()),n=M.length;
  if(!n)return 1n;
  let prev=1n,sign=1n;
  for(let i=0;i<n-1;i++){
    let k=i;while(k<n&&!M[k][i])k++;
    if(k===n)return 0n;
    if(i!==k){[M[k],M[i]]=[M[i],M[k]];sign=-sign}
    for(let j=i+1;j<n;j++)for(let l=i+1;l<n;l++){
      const v=M[j][l]*M[i][i]-M[j][i]*M[i][l];
      ok(!(v%prev));M[j][l]=v/prev;
    }
    prev=M[i][i];
  }
  return sign*M[n-1][n-1];
}
const absZ=x=>x<0n?-x:x;
function rne(x,y){
  ok(y>0n);
  if(!x)return 0;
  const a=absZ(x);
  let e=a.toString(2).length-y.toString(2).length;
  if((e>=0?a<y<<BigInt(e):a<<BigInt(-e)<y))e--;
  const k=Math.max(-149,e-23);
  const p=a<<BigInt(Math.max(-k,0)),q=y<<BigInt(Math.max(k,0));
  let n=p/q;const v=2n*(p%q);
  if(v>q||v===q&&n%2n)n++;
  const out=(x<0n?-1:1)*Number(n)*2**k;
  ok(Number.isFinite(out)&&Math.fround(out)===out);
  return out;
}


const SCALE=BigInt(S);
const range=n=>Array.from({length:n},(_,j)=>j);
const sum=(v)=>v.reduce((x,y)=>x+y,0n);
const inner=(u,v)=>sum(u.map((a,i)=>a*v[i]));
const pos=n=>n>0n?n:0n;
const half=[0,1,0,0,0,0,1];
const original=[0,0,1,-1,0,0,0],W=original.map(BigInt);
const twice=v=>[2n*v[0],v[1],2n*v[2],2n*v[3],2n*v[4],2n*v[5],v[6],v[6],0n,0n,v[1]];
function features(x,b,t){
  ok(b[2]===b[3]&&t[2]===t[3]);
  return [x,1,...b.slice(0,2).map(y=>Math.fround(1/3)*(3*(y-.375))),...t.map(v=>2*v-1),0,0,1];
}
function geometry(retain){
  const P=retain.map(row=>row.slice(0,7).map(Z));
  return range(7).map(i=>range(7).map(j=>(i===j?SCALE*SCALE>>BigInt(half[i]):0n)+sum(P.map(r=>r[i]*r[j]))));
}
// Bareiss integer elimination on the symmetric saddle-point matrix.
function solve(G,C,b){
  const m=C.length,d=7+m;
  const M=G.map((r,j)=>r.concat(C.map(c=>c[j]),0n));
  for(let i=0;i<m;i++)M.push(C[i].concat(Array(m).fill(0n),b[i]));
  let prev=1n;
  for(let k=0;k<d;k++){
    const p=M[k][k];
    if(!p)return null;
    for(let i=k+1;i<d;i++)for(let j=k+1;j<=d;j++){
      const num=M[i][j]*p-M[i][k]*M[k][j];
      ok(num%prev===0n);M[i][j]=num/prev;
    }
    prev=p;
  }
  const den=absZ(prev),u=Array(d).fill(0n);
  for(let i=d-1;i>=0;i--){
    const z=M[i][d]*den-inner(M[i].slice(i+1,d),u.slice(i+1));
    ok(z%M[i][i]===0n);u[i]=z/M[i][i];
  }
  const x=u.slice(0,7),lambda=u.slice(7).map(v=>-v);
  ok(C.every((c,i)=>inner(c,x)===b[i]*den));
  ok(G.every((g,j)=>inner(g,x)===sum(C.map((c,i)=>c[j]*lambda[i]))));
  return {x,lambda,den};
}
const fraction=(n,d)=>{
  if(!n)return 0;
  const shift=v=>BigInt(Math.max(0,absZ(v).toString(2).length-53));
  const a=shift(n),b=shift(d);
  return Number(n>>a)/Number(d>>b)*2**Number(a-b);
};
const E=1n<<40n,B=1n<<47n,U=B*SCALE*SCALE;
const parent=[0,0,1,-1,0,0,0,0,0,0,0].map(Z);
function metrics(v,T,R){
  const cost=6n*sum(v.map((x,i)=>(x-parent[i])**2n));
  const drift=R.map(a=>inner(a,v)-inner(a,parent)),risk=sum(drift.map(z=>6n*z*z));
  const objective=cost*SCALE**2n+risk;
  const uncertainty=sum(v.map(absZ))*(B+1n)*(SCALE/E);
  let min=null,minRaw=null;
  for(const a of T){
    const val=inner(a,v);
    const error=uncertainty+sum(a.map((x,j)=>absZ(x*v[j])));
    const floor=2n*(B*val-error);
    if(min===null||min>floor)min=floor;
    if(minRaw===null||minRaw>val)minRaw=val;
  }
  return {cost,risk,objective,min,minRaw};
}
function stepper(time){
  const dt=.02+.98/(1+Math.exp(-time));
  const kernels=[-1,0,1].map(s=>{
    const z=.825-.25*s/Math.sqrt(.500001),e=Math.exp(-z),r=-Math.expm1(-z);
    const c=r**2*(469/2474*(2+e)+2944/11133*(3+2*e+e*e))+640/3711*(z*e**4-r);
    const h=(.625+.5*z)*e*e,p=(1+3*z)*Math.exp(-3*z);
    const λ=.5+h,u=.5/λ,D=Math.exp(-.75*dt),A=Math.exp(-λ*dt),g=.1875*h*(D-A)/(λ-.75);
    return {D,A,g,s:(1-A)*u,t:(1-D)*(3*c+9*p+4*u*h)/16-g*u};
  });
  const a=Array(4).fill(.5),b=a.slice(),q=a.slice();
  return x=>{
    ok(x===1||x===-1);
    for(let i=0;i<4;i++){
      const k=kernels[i===0?1+x:i===1?1-x:1];
      b[i]=k.D*b[i]+k.g*a[i]+k.t;
      a[i]=k.A*a[i]+k.s;
      q[i]=Math.exp(-1)*q[i]-Math.expm1(-1)*b[i];
    }
    return features(x,b,q);
  };
}
function consume(time,input,row,Y,X){
  const field=new Float32Array(28*11);
  for(const j of [8,12,20])for(let i=0;i<11;i++){
    field[11*j+i]=-row[i];field[11*(j+1)+i]=row[i];
  }
  const step=stepper(time);
  let x=input,peak=0,m=Infinity,firstWrong=0;
  const output=[];
  for(let i=0;i<Y.length;i++){
    const h=step(x);
    if(!firstWrong)peak=Math.max(peak,...h.map((z,k)=>Math.abs(z-X[i][k])));
    const logits=range(28).map(k=>h.reduce((s,t,j)=>s+t*field[k*11+j],0));
    const diff=[8,12,20].map(k=>logits[k+1]-logits[k]);
    ok(diff.every(z=>z===diff[0]));
    m=Math.min(m,diff[0]*Y[i]);
    x=diff[0]>0?1:-1;
    output.push(x);
    if(!firstWrong&&x!==Y[i])firstWrong=i+1;
  }
  ok(peak<=2**-40);
  return {firstWrong,minimumSigned:m,inputDrift:peak,output};
}


const M=1000000n,BM=B*M,Q=BM*SCALE,Z2=SCALE**2n;
function setup(profile,n,key){
  const base=profile.cases[n-1][key],teacher=key==='teacher',query=key==='query',H=profile.archivedHidden;
  const R=H.map(h=>h.map(Z)),T=R.slice(0,n).map((r,i)=>r.map(x=>x*BigInt(profile.targets[i]))),q=R[12];
  const G=geometry(teacher?H:[]),ids=base.active.map(i=>i-1);
  const sg=base.nearestRow.slice(0,7).map(x=>BigInt(Math.sign(x)));
  const kappa=v=>(absZ(v)+(B+1n)*(SCALE/E))*M;
  const plane=(a,j)=>a*BM-kappa(a)*sg[j];
  const C=T.map(v=>v.slice(0,7).map(plane));
  const b=C.map(c=>Q/8n-inner(c,W));
  const probe=query?[1n,-1n]:[0n];
  for(const direction of probe){
    const c=ids.map(i=>C[i]),h=ids.map(i=>b[i]);
    if(query){
      const qr=q.slice(0,7);
      const p=qr.map((x,j)=>plane(direction*x,j));
      c.push(p); h.push(inner(qr,W)*direction*BM-Q/M+inner(qr.map(kappa),W.map(absZ))-inner(p,W));
    }
    const sol=solve(G,c,h);
    if(!sol||sol.lambda.some(v=>v<0n))continue;
    const {x,lambda,den}=sol,center=x.map((z,i)=>z+W[i]*den);
    ok(center.every((v,j)=>v*sg[j]>0n));
    ok(C.every((a,i)=>inner(a,x)>=b[i]*den));
    if(query){
      const qr=q.slice(0,7);
      const price=inner(qr.map(kappa),center.map(absZ))+den*inner(qr.map(kappa),W.map(absZ));
      ok(BM*absZ(inner(qr,x))+price<=den*Q/M);
    }
    const u=twice(center),dv=2n*den;
    const oldCost=metrics(base.positiveRow.map(Z),T,teacher?R:[]).objective;
    const lower=6n*inner(x,G.map(g=>inner(g,x)));
    const d=den*den*Z2;
    const value=fraction(lower,d);
    ok(oldCost*d>=lower*Z2*Z2);
    const norm=Math.sqrt(fraction(3n*inner(x.map((z,j)=>z*BigInt(2-half[j])),x),den**2n));
    return {profile,n,key,base,teacher,query,H,R,T,q,G,ids,sg,C,b,c,h,sol,u,dv,center,oldCost,lower,d,value,norm,direction};
  }
  throw Error('failed '+[profile.time,n,key]);
}


const gcd=(x,y)=>{while(y){let r=x%y;x=y;y=r}return absZ(x)};
const floordiv=(a,b)=>a/b-(a%b<0n?1n:0n);
const nearestInt=(a,b)=>floordiv(2n*a+b,2n*b);
const K=range(7),dup=half.map(x=>1n<<BigInt(x));
function gridFor(s){
  return K.map(i=>{
    const v=rne(s.u[i],s.dv);
    const e=Math.floor(Math.log2(Math.abs(v)));
    ok(-70<=e&&e<=70);
    return Z(2**(e-23));
  });
}
function pair(total){
  // Integer units of one local F32 spacing. Both magnitudes >= 2^23.
  const N=absZ(total),a=1n<<23n;
  const sign=total<0n?-1n:1n;
  if(N<2n*a)return null;
  let z=N/2n,y=N-z;
  if(y<=2n*a)return [sign*z,sign*y];
  for(let q=1n;q*a<N;q*=2n){
    for(let p=q;p;p/=2n){
      if(N%p)continue;
      // y >= z, q*a <= y < 2*q*a, p*a <= z < 2*p*a.
      const lo=[(N+1n)/2n,q*a,N-2n*p*a+1n].reduce((x,y)=>x>y?x:y);
      y=(lo+q-1n)/q*q;
      if(y<2n*q*a&&y<=N-p*a)return [sign*(N-y),sign*y];
    }
  }
  return null;
}
function material(n,step){
  let row=[];
  for(const j of K){
    if(dup[j]===1n)row[j]=n[j]*step[j];
    else{
      const split=pair(n[j]);
      if(!split)return null;
      row[j]=split[0]*step[j];
      row[j===1?10:7]=split[1]*step[j];
    }
  }
  row[8]=row[9]=0n;
  return row.every(x=>Z(Math.fround(Number(x)/S))===x)?row:null;
}
function guard(v,q){
  const e=a=>sum(a.map(absZ))*(B+1n)*(SCALE/E)+sum(a.map((x,j)=>absZ(x*q[j])));
  return 2n*(B*absZ(inner(q,v)-inner(q,parent))+e(v)+e(parent));
}
function assess(s,v){
  if(!v)return;
  const m=metrics(v,s.T,s.teacher?s.R:[]);
  if(m.min<U/4n||(s.query&&guard(v,s.q)*500000n>U))return;
  ok(m.objective*s.d>=s.lower*Z2*Z2);
  return {...m,v};
}
// Necessary ellipsoid for all candidates with objective <= target / S^4.
function ellipsoid(s,target,step){
  const {den,lambda}=s.sol;
  const budget=target*den**2n-s.lower*Z2;
  ok(budget>=0n);
  const r=BM*(1n+budget/(den*den));
  const L=s.c.map((a,i)=>12n*SCALE*(lambda[i]*Q/(den*SCALE)));
  const O=s.center.map(v=>nearestInt(SCALE*v,den));
  const nz=K.map(j=>nearestInt(O[j],step[j]));
  const start=K.map(j=>nz[j]*step[j]);
  const dirs=K.map(i=>K.map(j=>i===j?step[j]:0n).concat(0n));
  dirs.push(start.concat(1n));
  const w=dirs.map(a=>s.c.map((c,i)=>L[i]*(inner(c,a)-a[7]*SCALE*(inner(c,W)+s.h[i]))));
  const coeff=L.map((v,i)=>s.query&&i===L.length-1?4n*r/(2n*Q/M*SCALE*v):0n);
  const idx=L.length-1;
  const cap=s.query?r/(2n*Q/M*SCALE*L[idx]):0n;
  const y=dirs.map(a=>K.map(j=>a[j]-a[7]*O[j]));
  const z=w.map(sum);
  // 256 (3r q + 4 sum d_i^2 - r sum d_i - 3r^2).
  const mat=dirs.map((a,i)=>dirs.map((b,j)=>{
    const one=a[7]*b[7];
    const quad=6n*BM*Z2*sum(K.map(k=>((255n*y[i][k]*y[j][k]-65536n*one)*2n)/dup[k]))/2n;
    return 3n*r*quad+256n*sum(K.slice(0,L.length).map(k=>w[i][k]*w[j][k]*(coeff[k]>4n?coeff[k]:4n)))-128n*r*(z[i]*b[7]+a[7]*z[j])-768n*r*r*one
      + (cap>1n?128n*((2n*cap*w[i][idx]-r*a[7])*(2n*cap*w[j][idx]-r*b[7])-r*r*one):0n);
  }));
  const g=mat.flat().reduce(gcd);
  return {A:mat.map(t=>t.map(x=>x/g)),nz};
}
function isqrt(n){
  if(n<2n)return n;
  let b=1n<<BigInt((n.toString(2).length+1)>>1);
  for(;;){const a=(b+n/b)>>1n;if(a>=b)return b;b=a;}
}
function reduce(A){
  // Integer row operations. Fraction-free Gram elimination with nearest-integer reductions.
  const P=K.map(i=>K.map(j=>i===j?1n:0n));
  const G=A.slice(0,7).map(a=>a.slice(0,7));
  let it=0;
  for(let k=1;k<7;){
    ok(++it<=1000,'basis reduction');
    const a=G.slice(0,k+1).map(r=>r.slice(0,k+1));
    let p=1n;
    for(let j=0;j<k;j++){
      const d=a[j][j];ok(d>0n);
      for(let i=j+1;i<=k;i++)for(let l=j+1;l<=k;l++)a[i][l]=(a[i][l]*d-a[i][j]*a[j][l])/p;
      p=d;
    }
    for(let j=k-1;j>=0;j--){
      const q=nearestInt(a[j][k],a[j][j]);
      if(!q)continue;
      P[k]=P[k].map((v,i)=>v-q*P[j][i]);
      for(let i=0;i<j;i++)a[i][k]-=q*a[i][j];
      a[j][k]-=q*a[j][j];
      for(let i=0;i<7;i++)G[k][i]-=q*G[j][i];
      for(let i=0;i<7;i++)G[i][k]-=q*G[i][j];
    }
    const pp=k===1?1n:a[k-2][k-2];
    if(4n*(a[k][k]*pp+a[k-1][k]**2n)>=3n*p*p){k++;continue}
    [P[k],P[k-1]]=[P[k-1],P[k]];
    [G[k],G[k-1]]=[G[k-1],G[k]];
    for(const t of G)[t[k],t[k-1]]=[t[k-1],t[k]];
    k=Math.max(1,k-1);
  }
  ok(absZ(idet(P))===1n);
  return P;
}
function search(s,target,step,limit=4000,quick=false){
  const {A,nz}=ellipsoid(s,target,step);
  const P=reduce(A),V=P.map(r=>r.concat(0n)).concat([Array(7).fill(0n).concat(1n)]);
  const D=V.map(a=>A.map(r=>inner(a,r)));
  let H=V.map(a=>D.map(t=>inner(a,t)));
  const X=V.map(u=>K.map(j=>(u[j]+nz[j]*u[7])*step[j]-u[7]*SCALE*W[j]));
  const J=X.map(x=>s.G.map(g=>inner(g,x)));
  const J0=X.map((x,i)=>J.map((g,j)=>6n*inner(x,g)-(i===7&&j===7?target:0n)));
  const R=[];
  const inequalities=s.c.map((a,i)=>{
    const row=K.map(k=>a[k]*step[k]);
    const g=V.map(u=>inner(u.slice(0,7),row)+u[7]*(inner(nz,row)-SCALE*(s.h[i]+inner(a,W))));
    const d=g.reduce(gcd);
    return {g:g.map(x=>x/d)};
  });
  let p=1n;
  for(let k=0;k<7;k++){
    R.push(H);
    const q=H[0][0];ok(q>0n);
    H=H.slice(1).map(r=>r.slice(1).map((v,j)=>{const t=q*v-r[0]*H[0][j+1];ok(t%p===0n);return t/p}));
    p=q;
  }
  let nodes=0,leaves=0,best=null,full=true;
  function walk(k,tail){
    if(++nodes>limit){full=false;return}
    if(k<0){
      leaves++;
      const n=K.map(j=>nz[j]+sum(K.map(i=>P[i][j]*tail[i])));
      const v=n.map((x,i)=>x*step[i]-SCALE*W[i]);
      if(s.c.some((a,i)=>inner(a,v)<SCALE*s.h[i]))return;
      const m=assess(s,material(n,step));
      if(m&&m.objective<=target&&(!best||m.objective<best.objective))best=m;
      return;
    }
    const r=R[k],a=r[0][0],b=inner(r[0].slice(1),tail);
    const c=inner(tail,r.slice(1).map(row=>inner(row.slice(1),tail)));
    const disc=b*b-a*c;
    if(disc<0n)return;
    const t=isqrt(disc);let lo=-floordiv(t+b,a),hi=floordiv(t-b,a);
    if(k===0){
      const a0=J0[0][0],b0=inner(J0[0].slice(1),tail);
      const c0=inner(tail,J0.slice(1).map(row=>inner(row.slice(1),tail)));
      const delta=b0*b0-a0*c0;
      if(delta<0n)return;
      const radius=isqrt(delta),l=-floordiv(radius+b0,a0),h=floordiv(radius-b0,a0);
      if(l>lo)lo=l;if(h<hi)hi=h;
      if(lo>hi)return;
      for(const {g} of inequalities){
        const m=g[0],z=inner(g.slice(1),tail);
        if(m===0n&&z<0n)return;
        if(m>0n){const x=-floordiv(z,m);if(x>lo)lo=x}
        if(m<0n){const x=floordiv(z,-m);if(x<hi)hi=x}
      }
    }
    const m=nearestInt(-b,a),mid=m<lo?lo:m>hi?hi:m;
    if(lo>hi)return;
    for(let j=0n;mid+j<=hi||mid-j>=lo;j++){
      for(const x of j?[mid+j,mid-j]:[mid])if(x>=lo&&x<=hi){
        walk(k-1,[x,...tail]);
        if(!full)return;
        if(best&&quick){full=false;return}
      }
    }
  }
  walk(6,[1n]);
  return {best,nodes,leaves,full};
}


function checkBins(s,target,step){
  const excess=target*s.d-s.lower*Z2*Z2;
  const count=K.filter(j=>{
    const a=absZ(s.u[j])*SCALE-(step[j]<<23n)*s.dv;
    return a<0n||6n*a*a*s.d*Z2<excess*s.dv**2n;
  });
  if(!count.length)return [];
  const {A,nz}=ellipsoid(s,target,step);
  return count.filter(j=>{
    if(dup[j]===2n)return true;
    // Evaluate minimum restricted to v_j = sign * 2^23 ULP.
    const ids=K.filter(k=>k!==j),p=s.sg[j]*(1n<<23n)-nz[j];
    const det=t=>idet(ids.concat(7).map(i=>ids.concat(7).map(k=>A[i][k]
      +(i===7?t*A[j][k]:0n)+(k===7?t*A[i][j]:0n)+(k===7&&i===7?t*t*A[j][j]:0n))));
    return det(p)<=0n||det(p+s.sg[j])>=det(p-s.sg[j]);
  })
}


function optimize(s){
  const step=gridFor(s);
  const floor=(s.lower*Z2*Z2+s.d-1n)/s.d;
  const previous=assess(s,s.base.positiveRow.map(Z));
  let cur=previous;
  let calls=0,nodes=0,leaves=0;
  function run(bound,limit,quick){
    const r=search(s,bound,step,limit,quick);
    calls++;nodes+=r.nodes;leaves+=r.leaves;
    if(r.best&&r.best.objective<cur.objective)cur=r.best;
    return r;
  }
  for(let k=44;k>=5;k-=4){
    const t=floor+(floor>>BigInt(k));
    const res=run(t<cur.objective?t:cur.objective,600,true);
    if(res.best||t>=cur.objective)break;
  }
  for(let i=0;i<12;i++){
    const bound=cur.objective;
    const r=run(bound,1200,false);
    if(r.full||cur.objective===bound)break;
  }
  let fine=0;
  for(;;){
    const bad=checkBins(s,cur.objective,step);
    if(!bad.length)break;
    for(const j of bad){ok(dup[j]===1n&&++fine<=12);step[j]/=2n}
  }
  const bound=cur.objective;
  const r=run(bound,300000,false);
  ok(r.full&&r.best&&r.best.objective<=bound,'incomplete '+[s.profile.time,s.key,s.n,nodes,leaves]);
  return {row:cur.v.map(z=>Number(z)/S),norm:Math.sqrt(Number(cur.cost))/S,
    raw:cur.objective.toString(),saving:1-Math.sqrt(fraction(cur.objective,previous.objective)),effect:fraction(cur.objective-floor,floor),
    calls,nodes,leaves,fine,completeNodes:r.nodes,completeLeaves:r.leaves};
}

// Positive margins at shorter lengths in the *real*, fixed-feature problem.
function shorter(time){
  const rows=[];
  for(let n=1;n<=8;n++){
    let rankN=0,mixed=0,constant=0;
    for(let code=0;code<2**n;code++){
      const y=range(n).map(i=>code>>i&1?1:-1),step=stepper(time);
      const A=y.map((s,i)=>step(i?y[i-1]:1).slice(0,7).map(v=>Z(v)*BigInt(s)));
      if(y.slice(0,-1).every(s=>s===1)){
        // The constant-input trajectory can change once at the end.
        const vals=A.map((row,i)=>row[6]*BigInt(y[i]));
        if(n>1)ok(vals.slice(0,-1).every(v=>v<vals[n-1])||vals.slice(0,-1).every(v=>v>vals[n-1]));
        constant++;
      }else if(n<=7){
        ok(idet(A.map(r=>A.map(a=>inner(r,a))))>0n);
        rankN++;
      }else{
        const q=A.map((r,i)=>idet(A.filter((_,j)=>i!==j))*(i%2?-1n:1n));
        ok(q.some(x=>x>0n)&&q.some(x=>x<0n));
        ok(K.every(j=>inner(q,A.map(r=>r[j]))===0n));
        mixed++;
      }
    }
    ok(rankN+mixed+constant===2**n);
    rows.push({n,rankN,mixed,constant});
  }
  return rows;
}
function obstruction(){
  const y=[1,-1,1,-1,1,1,-1,-1,-1],ids=[0,1,2,3,4,5,7,8];
  const fast=doc.profiles.fast.time,step=stepper(fast);
  const H=y.map((v,i)=>step(i?y[i-1]:1));
  const A=ids.map(i=>H[i].slice(0,7).map(x=>Z(x)*BigInt(y[i])));
  const q=A.map((r,i)=>idet(A.filter((_,k)=>k!==i))*(i%2?-1n:1n));
  if(q.every(x=>x<0n))q.forEach((x,j)=>q[j]=-x);
  ok(q.every(x=>x>0n));
  ok(range(11).every(j=>sum(ids.map((i,k)=>Z(H[i][j])*BigInt(y[i])*q[k]))===0n));
  const bound=A.map((r,i)=>{
    const minor=A.filter((_,k)=>k!==i);
    let m=0n;
    for(const j of K){
      const norm=sum(K.map(l=>absZ(idet(minor.filter((_,k)=>k!==l).map(v=>v.filter((_,k)=>k!==j))))));
      if(m<norm)m=norm;
    }
    ok(7n*SCALE*m<E*q[i]);
    return fraction(7n*SCALE*m,E*q[i]);
  });
  const slow=doc.profiles.slow.time,advance=stepper(slow);
  const rows=y.map((_,i)=>advance(i?y[i-1]:1));
  const T=rows.map((h,i)=>h.map(x=>Z(x)*BigInt(y[i])));
  // A separate F32 witness, no claim of least cost for this variant.
  const row=[-0.27667391300201416,128.1656036376953,-629.7127685546875,-1457.2413330078125,
    -287.66375732421875,547.17041015625,319.5992736816406,319.5992736816406,0,0,128.1656036376953];
  ok(row.every(v=>Math.fround(v)===v));
  const m=metrics(row.map(Z),T,[]),consumer=consume(slow,1,row,y,rows);
  ok(m.min>=U/4n&&consumer.minimumSigned>=.25&&!consumer.firstWrong);
  const fastShorter=shorter(fast);
  return {y,ids,fastShorter,fastHidden:H,multipliers:q.map(String),inversePerturbationBounds:bound,
    slow:{row,rows,norm:Math.sqrt(Number(m.cost))/S,robustMargin:fraction(m.min,U),consumer}};
}


// Lower bound for a single measured replay (weaker contract). Units 2^-100.
function machineFloor(s,opt){
  const {den,lambda}=s.sol;
  ok(s.H.every(h=>h.every(v=>Math.abs(v)<=1)));
  const f=isqrt(opt/(6n*Z2*Z2))+1n;
  const l1=4n*(2n+f),beta=SCALE/B+SCALE/E+SCALE/(B*E);
  const dual=l1*sum(lambda)+(s.query?2n*lambda.at(-1):0n);
  const lower=s.lower*Z2*Z2/s.d-1n-24n*beta*SCALE*Q*dual/den;
  ok(lower>0n);
  return (isqrt(lower)/SCALE)-(s.teacher?9n*beta*(l1+2n):0n);
}
function runCase(name,key,n){
  const profile=doc.profiles[name],s=setup(profile,n,key),a=optimize(s);
  const {row}=a,m=assess(s,row.map(Z)),z=metrics(m.v,s.T,s.R);
  const old=metrics(s.base.positiveRow.map(Z),s.T,s.R);
  ok(m.objective<s.oldCost);
  const norm=Math.sqrt(Number(m.cost))/S,drift=Math.sqrt(Number(z.risk))/S**2;
  const signedQuery=2*Number(inner(s.q,m.v)-inner(s.q,parent))/S**2;
  const queryBound=guard(m.v,s.q);
  const target=profile.targets.slice(0,n);
  const consumer=consume(profile.time,profile.input,row,target,s.H);
  ok(!consumer.firstWrong&&consumer.minimumSigned>=.25);
  const naive=profile.cases[n-1].addRow;
  const greedy=consume(profile.time,profile.input,naive,target,s.H);
  const prev=consume(profile.time,profile.input,s.base.positiveRow,target,s.H);
  const nearest=consume(profile.time,profile.input,s.base.nearestRow,target,s.H);
  ok(!prev.firstWrong&&prev.minimumSigned>=.25);
  const before=parent.map(x=>Number(x)/S);
  const F=Math.fround,subtract=row.map((v,j)=>F(v-F(v-before[j])));
  const after=consume(profile.time,profile.input,before,target,s.H);
  ok(after.output.every((v,i)=>v===profile.base.output[i]));
  const bad=subtract.filter((v,j)=>v!==before[j]).length;
  const budget=m.cost<=144n*Z2;
  ok(s.base.storedWithin12===budget);
  const machine=machineFloor(s,m.objective);
  const root=Math.sqrt(Number(m.objective))/S**2;
  return {name,key,n,row,norm,drift,signedQuery,queryBound:fraction(queryBound,U),queryBoundNumerator:String(queryBound),
    signedFloor:fraction(m.min,U),marginNumerator:String(m.min),costNumerator:String(m.cost),
    objectiveNumerator:a.raw,previousNumerator:String(s.oldCost),root,previousRoot:Math.sqrt(Number(s.oldCost))/S**2,
    lowerReal:Math.sqrt(s.value),priorNorm:s.base.norm,priorDrift:s.base.driftNorm,physicsLowerNumerator:String(machine),
    physicsLower:Number(machine)/S,physicsRelativeRoom:1-Number(machine)/S/root,
    relativeGain:a.saving,costDown:z.cost<old.cost,driftDown:z.risk<old.risk,within12:budget,
    splitULP:a.fine,search:{calls:a.calls,nodes:a.nodes,leaves:a.leaves,
      certificateNodes:a.completeNodes,certificateLeaves:a.completeLeaves},
    consumer,priorMargin:prev.minimumSigned,nearestMargin:nearest.minimumSigned,independentSumFirstWrong:greedy.firstWrong,
    subtractedRowMismatches:bad};
}
function report(){
  const records=[];
  for(const name of ['fast','slow'])for(const key of ['joint','teacher','query'])
    for(let n=1;n<=11;n++)records.push(runCase(name,key,n));
  const groups={};
  for(const key of ['joint','teacher','query','all']){
    const rs=records.filter(r=>r.key===key||key==='all');
    const count=p=>rs.filter(p).length;
    groups[key]={count:rs.length,costDown:count(r=>r.costDown),driftDown:count(r=>r.driftDown),
      independentSumGreedy:count(r=>!r.independentSumFirstWrong),nearestStrict:count(r=>r.nearestMargin>=.25),
      subtractionFailures:count(r=>r.subtractedRowMismatches),budget12:count(r=>r.within12),
      maxQueryUpper:Math.max(...rs.map(r=>r.queryBound)),maxRelativeGain:Math.max(...rs.map(r=>r.relativeGain)),
      maxPhysicsRoom:Math.max(...rs.map(r=>r.physicsRelativeRoom)),
      greedySteps:rs.reduce((s,r)=>s+r.n,0),nodes:rs.reduce((s,r)=>s+r.search.nodes,0),
      completeNodes:rs.reduce((s,r)=>s+r.search.certificateNodes,0),
      completeLeaves:rs.reduce((s,r)=>s+r.search.certificateLeaves,0)};
  }
  return {archivedDigest,units:{margin:-247,cost:-200,objective:-400,physicsLower:-100},groups,records,obstruction:obstruction()};
}

process.stdout.write(JSON.stringify(report(),null,2)+'\n');
